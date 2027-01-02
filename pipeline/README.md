# 从 GEO 复现 ImmunoSTATE 主实验

[模型前向](../core/model.py) · [分组](geo.py) · [质控](preprocess.py) · [训练与推理](run.py) · [配对对照](controls.py) · [评分汇总](report.py)

只需仓库源码、公开 GEO 文件和下述软件。数据准备从公开的单细胞整数计数及受体注释开始。训练从随机初始化开始，评分使用新生成的 50 维预测。只有最后的 `--verify` 会读取仓库已有结果进行比较。

首次试用建议从 Wang 开始。该路线下载约 0.53 GB，有 6 名供体。Sound Life 下载 130 个表达文件，计算量更大。两项研究请分别准备独立的工作目录。公开来源与许可见 [DATA_SOURCES.md](../DATA_SOURCES.md)。

## 1. 创建环境

完整流程使用 Linux x86-64、Python 3.12、curl、Conda 和 R。参考计算使用单卡 24 GB 显存。每折只需要一张 GPU。CPU 可以做功能测试，全细胞的注意力和成对距离计算可能很慢。以下命令在仓库根目录的 Bash 中执行。

```bash
umask 077
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r core/requirements.txt -c pipeline/constraints-linux-py312.txt
python -m pip check
python -m core.test_pipeline
python -m pipeline.test_reproduction

conda create -y -p "$PWD/.qc-env" --file pipeline/qc-linux-64.txt
export PATH="$VIRTUAL_ENV/bin:$PWD/.qc-env/bin:$PATH"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
Rscript --version
python -c 'import torch; print(torch.__version__, torch.cuda.is_available())'
```

[Linux Python 3.12 版本清单](constraints-linux-py312.txt) 固定复现环境中的直接和间接依赖。其他平台做人工数据测试时使用 [核心模块安装方法](../core/README.md)。Python 依赖直接引用 [Arc Institute STATE 提交 9bbfe78](https://github.com/ArcInstitute/state/tree/9bbfe78a434a55205e4de834e1ea99f85f7a3add)。该提交的包版本为 0.11.3。首次安装需要能下载 GitHub 源码归档和 PyPI 包。R 环境通过公开渠道的 [显式包清单](qc-linux-64.txt) 固定 R 4.5.3、scDblFinder 1.24.0 及相关包。重开终端后需要重新激活 Python 环境并设置 PATH 和线程数。

## 2. 从下载运行到结果核对

工作根目录必须在仓库之外。两个命令各自独立，可以任选其一。示例使用 4 个并行质控进程，内存紧张时改成 1。训练按折串行执行。

```bash
python -m pipeline.reproduce wang ../study --workers 4 --controls
python -m pipeline.reproduce sound ../study --workers 4
```

Wang 的 `--controls` 增加推理分层错配、训练阶段错配重训和供体均值广播。去掉该参数仍会执行三组主模型和强岭参照。默认使用 CUDA。指定 `--device cpu` 可以切换到 CPU。

| 结果文件，相对于工作根目录 | 对应内容 |
| --- | --- |
| `sound-work/development/summary.csv` | 第 6、7 页。开发组的三种子结果、同批次与跨批次分层 |
| `sound-work/holdout/summary.csv` | 第 8、9 页。原留出划分的单种子比较、同批次分层。第 9 页读取两表的 same 组、种子 42、F 对 RI |
| `wang-work/development/summary.csv` | 第 10 页。恢复标记、受体内容和完整输入三项比较 |
| `wang-work/development/fold_*/controls.json` | 第 10 页。逐折的配对对照，仅开启 controls 时生成 |
| `*/development/fold_*/seed_*.pt` | 各折训练权重、训练集预处理参数、测试代号 |
| `*/development/fold_*/*.npz` | 每个种子、每名测试供体的预测点云 |

重跑既定留出划分只能检验计算复现性。该组已用于原研究的独立评测，重复计算不会产生新的独立证据。

## 3. 分步运行和断点恢复

以下命令与一键入口二选一。已有数据可将原文件放在对应的 raw 目录，保持 GEO 文件名。下载器复用已存在的文件，并核对所选全部补充文件的 SHA-256 组合值。下载不完整可重新执行 download。校验不一致时请检查上游版本和本地文件，使用新的空目录重新获取。

```bash
python -m pipeline.download wang ../study/wang-raw
python -m pipeline.preprocess wang ../study/wang-raw ../study/wang-work --workers 4
python -m pipeline.run ../study/wang-work
python -m pipeline.report ../study/wang-work --verify
python -m pipeline.controls ../study/wang-work --verify

python -m pipeline.download sound ../study/sound-raw
python -m pipeline.preprocess sound ../study/sound-raw ../study/sound-work --workers 4
python -m pipeline.run ../study/sound-work
python -m pipeline.report ../study/sound-work --verify
python -m pipeline.run ../study/sound-work --stage holdout
python -m pipeline.report ../study/sound-work --stage holdout --verify
```

只试跑一折可执行 `python -m pipeline.run ../study/wang-work --folds 0`。继续运行其余折时追加 `--folds 1 2 3 4 5`。并行使用多张 GPU 时，每个进程设置自己的 CUDA_VISIBLE_DEVICES，并分配互斥的折号。开发折号从 0 开始。评分汇总会拒绝缺折、重复供体和缺种子。完整的一键流程会拒绝覆盖已有 work 目录。单折中断时请先把该折目录移到工作目录外保留，然后单独重跑该折。

只从 D0 做一次推理可在完成第 0 折训练后执行以下命令。测试代号取自本地分组清单。此步骤不会读取 D7。

```bash
python -m core.predict ../study/wang-work/development/fold_00/seed_42.pt \
    ../study/wang-work/counts p00 ../study/forecast.npz --device cuda
```

## 4. 如何读取表格

每个组内，`method` 为待评方法，`baseline` 为参照，模型键见 [方法说明](../core/README.md)。误差 V 越小越好。每个种子先对供体等权平均，再计算 `100 × (1 − 待评平均 V / 参照平均 V)`。正值表示误差下降。折数、细胞数和种子数都不会增加独立供体数。

- 单个种子的行看 `reduction_pct` 和 `wins`。留出组仅使用 42。
- 三种子汇报看 `seed=mean` 行的 **mean_seed_pct** 和 **sd_seed_pp**。该行的 `reduction_pct` 用三次误差的均值计算比值，两种计算顺序可能给出不同百分比。
- `wins_all_seeds` 为三个种子都改善的供体数。`median_delta` 为参照减待评的供体配对差中位数。双侧配对 Wilcoxon 检验仅在无零差和绝对值并列时给出精确 P 值，作为探索性结果。平均行先对每名供体跨种子取均值。
- Wang 的主比较依次为 mask 对 rna、table 对 mask、table 对 rna。配对对照输出为对照 V 减去正常配对的 V。单独查看已完成的对照汇总可运行 `python -m pipeline.controls ../study/wang-work --summary --verify`。九项配对对照的平均 V 差值以绝对偏差不超过 1e-8 为核对条件。

核对步骤把重新计算的主比较逐种子降幅按两位小数、改善人数和供体数与公开汇总逐项比较。发生差异时程序保留本次结果并返回失败。不同 GPU、数学库和特征分解实现会影响数值，排查时先对照样本数、分组、软件版本和基因顺序。核对范围为上述主实验，不包含探索性动态门控及变化幅度校准。

## 5. 数据处理与隔离

[下载与队列逻辑](geo.py) 根据 GEO Series Matrix 在本地连接各时间点和文库。Sound Life 选择三个访视系列均有完整三次记录的供体，再按第一年接种随访间隔与期间其他接种记录筛选。D90 窗口为 75–115 天，D7 窗口为 5–10 天。若记录到起点前 30 天至随访期间的其他疫苗接种，则排除该供体。有效 D7 的技术批次只用于隔离，不下载其表达矩阵。

Sound Life 按有效访视的批次连通组划出 12 名留出供体，剩余 53 人按 D0 批次组成 20 折。每轮训练排除与测试供体任一有效访视共享批次的供体。Wang 用公开文库标题和 BioSample 确认 RNA 与 BCR 对应关系。质控种子和逐人留出的次序按原实验固定，D7 目标只使用 RNA。

[细胞筛选](preprocess.py) 对整数计数检查检出基因数、UMI 和线粒体比例，按标本内捕获孔运行 [scDblFinder](doublets.R)，再用标志基因和混合谱系排除规则选择 B 细胞。Wang 起点排除多重重链或轻链，按原细胞行序连接受体。Ig 排除区间由原 GENCODE v28 和 HGNC 联合注释生成，在基因 ID 和符号的全序列校验通过后使用。每折的 PCA、参考中心、距离尺度和受体词表只从该折的训练 D0 拟合。

请将下载文件、本地分组、权重、点云及所有逐人结果保留在私有工作区。工作目录中的代号不对应演示页面编号。不要向公共仓库提交这些文件。发布的交互演示继续使用 [已发布的回放数据](../DATA_SOURCES.md)。
