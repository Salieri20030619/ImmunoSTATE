# 私有数据与推理接口

默认入口读取内置的真实预测回放，可直接运行。下文面向已经持有兼容回放包或内部推理服务的维护者。请只加载自己信任的文件。数据目录、导出文件和权重保存在仓库外。

## 内置回放与外部数据

内置回放使用独立文件清单。所有 S 和 W 案例来自 `immunostate/replay/cases/`，默认导出只使用这批结果。GitHub Pages 也使用这一入口。下方目录只适用于显式传入的外部包。

## 目录约定

```text
bundle/
  public/                 # 历史目录名，文件仍按私有数据处理
    S01.json ... S12.json
    W01.json ... W06.json
  assets/
    summary.json
    evidence.json
    wang_seeds.json
    www/
      Fig1.svg ... Fig4.svg
  qa/
    expected.json         # 仅实时预测使用
```

现有部署可以直接保留 `app86/` 作为 `assets/` 的别名。程序只读取指定文件，未设置数据目录时始终使用内置真实回放。显式给出的路径或数据无效时会报错。

```sh
python -m immunostate serve --data-dir /path/to/bundle
python -m immunostate serve --data-dir /path/to/bundle --socket /path/to/predict.sock
```

导出私有单文件时必须另行指定输出路径和确认参数。输出目标必须在仓库之外，且尚不存在。

```sh
python -m immunostate export --data-dir /path/to/bundle --allow-private-export -o /private/path/replay.html
```

## 回放包

每个案例有 `key`、`day`、`base`、`target`、`grids`、`scores` 六个字段。S 和 W 分别对应随访日 90 和 7。当前适配器面向这两种固定任务，UI 中的条件标签和研究解读也按这两种任务编写。

| 字段 | 数据约定 |
| --- | --- |
| `base` 与 `target` | 每个分布含总点数 `n`、网格 `bins`、并入边缘的点数 `edge` |
| `bins` | 长度 2304 的非负整数数组，按行展开 48 × 48 网格，总和等于 n |
| `grids` | 方法名到预测分布的映射。每个单模型的点数等于起点，等权合并为两倍 |
| `scores` | 同一组方法名到正的有限误差值的映射。显示保留六位小数 |
| S 路线 | `RI`、`RO`、`F`、`ridge`、`copyR` |
| W 路线 | `rna`、`mask`、`table` |

`wang_seeds.json` 先按 W 案例编号索引，再按字符串种子 42、123、2026 索引。每次对应一组方法分数，42 的分数应与该案例的回放一致。图中案例仍使用种子 42。汇总页另从 `evidence.json` 读取逐种子和均值结果，`summary.json` 中的 pairs 按融合、架构、标记、内容、完整输入排列。可对照 `immunostate/replay/` 中的同名文件查看字段。外部包的 Fig1.svg 对应仓库的 `immunostate/web/architecture.svg`，其余三张图位于 replay 目录。

私有模式预期使用原任务的汇总、图和逐例回放。迁移到其他队列前需同步修改槽位、队列解释、图件及问答规则。网页不会重新计算原始研究指标。

## 实时预测协议

在线回放和实时预测共用会话逻辑。浏览器请求带有当前案例、动作和请求编号。服务端只在相同会话、相同案例和相同编号的预测成功之后返回随访。问答使用回放接口。

私有实时服务通过本机 Unix 流式套接字连接。客户端发送一个已知案例编号的 ASCII 字节，关闭写端并读到 EOF。服务端由维护者独立运行。客户端不传递随访、模型路径或命令。

每个输出状态是 50 个小端 float64，按以下固定顺序拼接，普通块含 n 个状态，F 和 OR 块均含 2n 个状态。

| 输入 | 响应块顺序 |
| --- | --- |
| S | F、RO、RI、ridge、AO、copyR、OR |
| W | rna、mask、table |

`qa/expected.json` 按案例保存 n、前两个坐标的正标准差 std、展示的方法列表 names 和参考响应的 BLAKE2b 十六进制摘要 digest。客户端核对摘要和形状后，将前两维按 std 缩放并投影到网格。验证失败时不会悄悄改用回放。测试中的合成二进制响应可用于检查接口，不需要提供模型。

## 文件边界

单文件包含数据和脚本，私有 HTML 应按源数据相同的权限保存。部署时请将服务绑定到回环地址。本项目不提供多用户登录、对外网关、GPU 环境安装或模型权重下载。不要把数据包、真实截图、推理日志或连接凭据加入版本控制。
