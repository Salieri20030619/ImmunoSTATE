# ImmunoSTATE

ImmunoSTATE 从接种前 B 细胞的 RNA 和可用的 BCR 特征预测随访时的细胞状态分布。Sound Life 预测第 90 天，Wang 预测第 7 天。

**[模型前向与多模态门控](core/model.py) · [训练循环](core/train.py) · [D0 推理](core/predict.py) · [从 GEO 复现主实验](pipeline/README.md) · [模型接口](core/README.md)**

## 从公开数据重跑

[安装与复现指南](pipeline/README.md) 从 GEO 下载整数计数和 BCR 注释，在本地完成双细胞检测、B 细胞筛选、供体分组、模型训练及预测。汇总步骤会把新计算的误差降幅和改善人数与发布结果核对。首次运行建议先用规模较小的 Wang 队列。

安装 Python 和 R 依赖后，在仓库根目录执行以下命令。数据和模型保存在仓库之外。

```bash
python -m pipeline.reproduce wang ../study --workers 4 --controls
python -m pipeline.reproduce sound ../study --workers 4
```

## 核心算法

| 想查看的内容 | 源码 |
| --- | --- |
| 从计数矩阵到模型输入 | [RNA 与 BCR 对齐](core/prepare.py) · [研究分组](pipeline/geo.py) · [质控](pipeline/preprocess.py) · [归一化](core/data.py) · [供体等权 PCA 与群体参考收缩](core/preprocess.py) |
| 相比官方 STATE 的改造 | [官方 ST 对照](core/official.py) · [ImmunoSTATE 编码、受体门控及残差预测](core/model.py) |
| 预测和真实随访如何比较 | [分布损失](core/loss.py) · [强岭和等权融合](core/baselines.py) · [逐人评分](core/evaluate.py) |

使用 Python 3.12 独立环境，在仓库根目录运行两条路线的 CPU 测试。测试使用人工输入完成训练、保存、加载、预测和评分。

```sh
python -m pip install -r core/requirements.txt
python -m core.test_pipeline
python -m pipeline.test_reproduction
```

## 交互演示

从接种前的 B 细胞分布出发，查看模型预测，再与同一供体的真实随访对照。Shiny for Python 与独立 HTML 默认载入**同一批真实预计算结果**。打开回放无需下载原始数据、模型权重或使用 GPU。

![Wang 供体 W06 的起点、预测、真实随访与三种子查询](docs/replay.png)

### 启动方式

在仓库根目录执行以下命令。建议使用 Python 3.12。

### 离线单文件

```sh
python -m immunostate export
```

双击生成的 `dist/ImmunoSTATE.html`，浏览器可直接回放。构建只需 Python 标准库。导出工具保留已有文件，第二次构建可用 `-o dist/replay.html` 指定新文件名。

### 在线 Shiny

在已激活的 Python 虚拟环境中执行

```sh
python -m pip install -r requirements.txt
python -m immunostate serve
```

打开 [http://127.0.0.1:8000/](http://127.0.0.1:8000/)，按 Ctrl+C 停止服务。可加 `--port 8181` 改用其他端口。需要调用已有模型服务时，请看[外部回放包与实时推理接口](docs/runtime.md)。

### 快速演示

1. 在「预测演示」页，从「任务」选择 Wang，供体选择 W06，保留完整输入。
2. 点击「回放预测」，再点「显示真实随访」。点击分布图可查看大图。
3. 切换「预测方法」，比较仅 RNA、加入恢复标记和再加入受体内容时的误差。数值越低，预测分布越接近随访。
4. 打开「本地问答」，输入 **W06 三个种子的受体内容增益**。右侧显示不同训练种子下的误差，左侧仍保留种子 42 的分布。
5. 顶部的开发组、独立留出和 Wang 标签进入各自的汇总页。键盘左右方向键切换页面，Esc 收起大图或问答栏。

## 数据与模型

| 任务 | 回放范围 | 可比较的方法 |
| --- | --- | --- |
| Sound Life，D0 至 D90 | 同队列一次性留出的 12 个案例 | ImmunoSTATE、官方 ST 对照、固定等权融合、强岭回归、收缩起点 |
| Wang，D0 至 D7 | 6 个逐人留出案例 | RNA、RNA 加恢复标记、再加入受体内容 |

每种运行方式都可查看上述 18 个案例、78 组预测。真实随访来自不同时间的实测细胞。二维图用于观察分布，误差来自原评测。在线回放按步骤取数，离线 HTML 和静态网站会完整包含回放数据。

数据来自 [Sound Life](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE271896) 和 [Wang](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE175524)。项目方法参考 [State](https://doi.org/10.1016/j.cell.2026.07.052)。查看[数据来源、使用许可和引用方法](DATA_SOURCES.md)。

## 本地预览 GitHub Pages

```sh
python -m immunostate.pages
python -m http.server 8080 --bind 127.0.0.1 --directory _site
```

打开 [本地静态预览](http://127.0.0.1:8080/)。站点仅含 `_site/index.html`，完全独立于 Shiny 服务。为避免混入旧文件，构建器只写入新的或空的目录。发布工作流须手动触发，详见 [Pages 部署说明](docs/pages.md)。

## 演示源码与测试

| 位置 | 职责 |
| --- | --- |
| `immunostate/data.py`、`replay/` | 真实回放文件与输入校验 |
| `immunostate/views.py`、`web/` | 共享页面、绘图、导航和浏览器本地问答 |
| `immunostate/online.py`、`live.py` | Shiny 会话与可选的本机推理客户端 |
| `immunostate/offline.py`、`pages.py` | 单文件导出与 Pages 构建 |
| `tests/` | 真实回放一致性、服务边界与合成测试夹具 |

```sh
python -m unittest discover -s tests -v
```

默认入口只读仓库内的真实结果，缺失或损坏时会报错。合成输入仅供测试，不参与正常展示。仓库不包含原始研究数据、私有推理服务配置、模型权重或访问凭据。

## 许可范围

本项目自有的模型与应用源码、界面模板与样式、测试和构建脚本使用 [MIT 许可证](LICENSE)。分发代码时请保留版权和许可声明。

`immunostate/replay/` 内的真实回放数据、汇总、研究图件，以及架构图和截图均单独管理。单文件 HTML 同时包含代码和数据，代码许可不自动扩展到内嵌数据或第三方材料。详见 [DATA_SOURCES.md](DATA_SOURCES.md)。
