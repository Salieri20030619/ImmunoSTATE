# 从接种前 B 细胞预测随访分布

核心计算见 [ImmunoSTATE.forward](model.py)、[逐供体训练循环](train.py) 和 [D0 推理](predict.py)。模型以一名供体的整组细胞为输入。每行代表一个 50 维状态点。训练比较预测和随访两个点云的分布，允许两次采样的细胞数不同。

**[从公开 GEO 文件重跑完整主实验](../pipeline/README.md)**　下文介绍模型接口和自备计数矩阵的用法。

## 先跑通两条路线

在仓库根目录用独立的 Python 3.12 环境执行以下命令。建议使用 Linux。依赖与 [Shiny 演示](../README.md) 分开安装。

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r core/requirements.txt
python -m core.test_pipeline
```

测试在临时目录生成整数计数和受体特征，执行两条路线各一轮训练，再加载检查点、从 D0 预测、加入随访并评分。CPU 即可运行。测试结束会清理人工样本。真实数据的全细胞注意力和距离计算需要较多显存，模型命令支持 `--device cuda`。

## 核心计算

| 环节 | 文件 | 计算 |
| --- | --- | --- |
| 计数与受体输入 | [prepare.py](prepare.py) · [data.py](data.py) | 按细胞行序连接受体，保留配对标记、V/J 家族和 CDR3 长度，检查基因顺序与时间点 |
| 划分 | [splits.py](splits.py) | Sound Life 按 D0 批次留出并排除共享技术批次的训练供体，Wang 逐人留出 |
| 表达变换 | [preprocess.py](preprocess.py) | 每细胞总量归一到 10,000 后取 log1p，按供体等权选方差最高的 2,000 个基因，标准化后投影到 50 个主成分 |
| 纵向模型 | [model.py](model.py) | RNA 编码 → 可选 BCR 门控 → 双向 STATE 集合注意力 → 预测状态增量并加回输入 |
| 官方 ST 对照 | [official.py](official.py) | 直接实例化 arc-state 的 StateTransitionPerturbationModel，使用常量条件和带符号的 50 维潜在输出，冻结辅助基因解码器 |
| 强岭与融合 | [baselines.py](baselines.py) | 用供体特征预测均值位移和对数尺度变化，将两个等大小的点云合并为等权混合分布 |
| 训练与评估 | [train.py](train.py) · [loss.py](loss.py) · [predict.py](predict.py) · [evaluate.py](evaluate.py) | 每步一名供体，用能量距离优化。预测仅加载 D0，评估单独读取随访 |

**Sound Life，D0 → D90。** 先根据 8 个标记基因划分 4 个互斥组，在训练供体中计算各组参考中心。将每名供体相对参考中心的平均偏移向训练组原点收缩一半。RI 与 RO 共享这份输入。RI 的 RNA 编码和残差输出连接 64 维 STATE 骨干。官方 ST 对照从头训练，保持相同的供体顺序、损失和优化预算。RI 与 RO 分别有 64,370 和 64,306 个可训练参数。

**Wang，D0 → D7。** RNA 与配对标记得到状态 h，受体特征经线性投影得到 b。模型用 `h + m * sigmoid(W[h,b] + bias) * b` 融合两种模态，再送入 32 维 STATE 骨干。缺失配对时 m 为 0。三组实验在相同架构上分别训练，逐步加入配对标记和真实受体内容。

**训练目标。** 对预测点云 X 和随访点云 Y，计算 `V = (2 mean d(X,Y) − mean d(X,X) − mean d(Y,Y)) / s`。d 是欧氏距离，组内均值包含零对角线，s 是训练 D0 全部不同点对的距离中位数。V 越小，分布越接近。推理输出描述群体分布，不依赖纵向单细胞配对。

## 准备自己的数据

真实研究的入口见 [数据来源与许可](../DATA_SOURCES.md)。本模块从已完成质控、双细胞处理、B 细胞筛选和供体配对的整数计数开始。两项公开研究可用 [pipeline](../pipeline/README.md) 自动下载、筛选并生成本地代号。请把本地数据和输出保存在仓库外。

每名供体使用唯一的本地代号。计数矩阵为 **细胞 × 基因**，可传入 SciPy CSR，每次至少 64 个细胞。所有样本的基因 ID 和符号顺序须一致。读取 10x 的基因 × 细胞矩阵时先转置。使用下列 Python 接口导出，变量对应本地已准备好的矩阵和注释。

```python
from pathlib import Path
from core.prepare import pack, non_ig, paired_features

root = Path("../study/sound")
pack(root, "s01", 0, d0_counts, gene_ids, symbols)
pack(root, "s01", 90, d90_counts, gene_ids, symbols)
```

Sound Life 参考标记依次为 MZB1、JCHAIN、TCL1A、IGHD、FCER2、CD27、AIM2、TNFRSF13B。前两者均检出、接下来三者至少两个检出、最后三者任一检出、其余，按顺序分组。每组至少须覆盖两名训练供体。

Wang 路线在归一化前，从两次 RNA 计数中排除 GENCODE v28 与 HGNC 任一注释支持的免疫球蛋白基因及假基因。两个注释字典以去版本号的基因 ID 为键，值分别为 gene_type 和 locus_type。历史面板由 33,538 个基因去掉 414 个，保留 33,124 个。

```python
import csv

root = Path("../study/wang")
keep = non_ig(gene_ids, gencode_types, hgnc_types)
with open(contig_path, encoding="utf-8-sig", newline="") as f:
    bcr = paired_features(d0_barcodes, csv.DictReader(f))
pack(root, "w01", 0, d0_counts, gene_ids, symbols, keep=keep, bcr=bcr)
pack(root, "w01", 7, d7_counts, gene_ids, symbols, keep=keep)
```

按文库分别匹配 D0 的 filtered_contig_annotations.csv，条码顺序必须与 D0 矩阵逐行对应。配对要求一条重链和一条轻链，均满足高置信度、生产性、细胞来源和全长条件。家族顺序为重链 V、重链 J、轻链 V、轻链 J，长度顺序为重链、轻链。未知家族有独立编码。未配对行在文件中使用空家族及长度 −1，进入模型时以掩码关闭受体分支。输出文件为 `<root>/<alias>/d0.npz` 和 `d7.npz` 或 `d90.npz`，不写入条码或序列。

## 划分、训练、预测与评分

以下命令假设已经导出本地数据。每次调用训练一个分组、一个随机种子的全部主模型。按固定顺序提供供体代号，保证重复运行时随机顺序一致。

**自备数据的两访视示例。** 历史 Sound Life 的分组还会检查有效 D7 批次，重算该研究请用 [GEO 流程](../pipeline/README.md)。此处仅用两个时间点展示自定义分组。创建 `../study/sound.json`，每个开发供体对应 D0、D90 的技术批次。格式示例为 `{"s01":["A","B"],"s02":["C","C"],"s03":["D","D"],"s04":["E","E"]}`。每轮整批留出 D0，训练侧移除任一时间点接触该轮测试批次集合的供体。示例中第一轮留出 s01。

```bash
python -m core.splits sound ../study/sound.json ../study/sl-folds
python -m core.train sound ../study/sound ../study/sl-folds/fold_00.json ../study/sl.pt --seed 42
python -m core.predict ../study/sl.pt ../study/sound s01 ../study/sl.npz
python -m core.evaluate ../study/sl.pt ../study/sound s01
```

**Wang。** 创建 `../study/wang.json`，例如 `["w01","w02","w03","w04","w05","w06"]`。每轮将一人的全部时间点留在训练之外。

```bash
python -m core.splits wang ../study/wang.json ../study/w-folds
python -m core.train wang ../study/wang ../study/w-folds/fold_00.json ../study/w.pt --seed 42
python -m core.predict ../study/w.pt ../study/wang w01 ../study/w.npz
python -m core.evaluate ../study/w.pt ../study/wang w01
```

已有固定划分也可以直接提供 `{"train":["a","b","c"],"test":["d"]}` 格式的 JSON。训练入口检查代号互斥，批次隔离由分组生成器实施。检查点记录测试代号并限制预测范围。使用可信的本地检查点，不要公开检查点、输入文件或逐细胞输出。每次使用新的输出路径。

## 读取预测

```python
import numpy as np

with np.load("../study/sl.npz", allow_pickle=False) as result:
    print({key: result[key].shape for key in result.files})
    mixture = result["F"]
```

| 键 | 含义 |
| --- | --- |
| RI、RO、AO | 收缩输入的 ImmunoSTATE、同输入官方 ST、原始投影输入的官方 ST |
| copyR、ridge | 直接沿用收缩 D0、强岭 |
| F、OR | RI 或 RO 与强岭等权融合。两组各 N 行，合并后为 2N 个支持点，样本量仍是一名供体 |
| rna、mask、table | Wang 的 RNA、RNA 加恢复标记、再加同细胞受体内容 |
| copy、ridge_rna、ridge_mask、ridge_table | Wang 的 D0 与对应的强岭参照 |

`core.evaluate` 从同一检查点重新生成预测，随后读取该供体随访，返回每种方法的 V。每折的投影坐标独立拟合，应按供体汇总分数。训练默认 20 个 epoch，AdamW 学习率 0.0003，权重衰减 0.01。

## 复现范围

历史 Sound Life 开发组 53 人，20 轮批次分组。每个分组依次使用 42、123、2026 三个种子，并对每名测试供体单独评分。先按供体等权求各方法平均 V，再计算相对降幅 `100 × (1 − 模型平均 V / 对照平均 V)`。分别报告每个种子。另有 12 人一次性留出评测，仅使用种子 42。Wang 为 6 人逐人留出，同样使用三个种子。训练种子不增加独立供体数。

[完整流程](../pipeline/README.md) 根据公开元数据在本地重建固定分组，从头训练并核对主要比较。仓库的 Shiny 和离线 HTML 继续读取已发布的真实回放。二维回放网格无法还原训练使用的 50 维点云。
