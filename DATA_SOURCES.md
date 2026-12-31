# 数据来源与使用许可

## 回放的来源

两种运行方式和静态站点共用本仓库的 `immunostate/replay/`。其中的预测和分数由 ImmunoSTATE 项目计算，原研究提供了用于建模及随访比较的测量数据。演示编号由本项目分配。

| 路线 | 公开来源 | 本项目如何使用 |
| --- | --- | --- |
| Sound Life | Allen Institute for Immunology，[GEO GSE271896](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE271896)。Gong 等，[Multi-omic profiling reveals age-related immune dynamics in healthy adults](https://doi.org/10.1038/s41586-025-09686-5) | 使用 GEO 发布的处理后单细胞表达数据。以接种前 B 细胞预测第 90 天分布。开发组按批次分组评估，留出组的已完成预测单独回放。 |
| Wang | [GEO GSE175524](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE175524)，包含 [GSE175522 表达数据](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE175522) 和 [GSE175523 受体数据](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE175523)。Wang 等，[High-throughput single-cell profiling of B cell responses following inactivated influenza vaccination in young and older adults](https://doi.org/10.18632/aging.204778) | 使用公开的处理后 RNA 与 BCR 数据。逐人留出预测第 7 天分布，依次比较 RNA、配对恢复标记和受体特征。 |

建模方法参考 Adduri 等的 [State](https://doi.org/10.1016/j.cell.2026.07.052)。页面中的官方 ST 为本项目适配的对照。图、预测和案例解读由本项目产生。

## 仓库内的数据

1. `cases/` 保存 S01–S12 与 W01–W06 的起点、随访和各方法的预测网格、点数和误差。页面显示的是二维投影的 48 × 48 分箱计数。误差 V 来自原 50 维状态空间，无法从二维图重算。
2. `wang_seeds.json` 保存多模态案例各训练种子的误差。案例图统一回放种子 42。Sound Life 的三种子数据只涉及开发组。
3. `summary.json`、`evidence.json` 和 SVG 图提供队列汇总、比较依据与方法示意。研究页面按供体统计，训练种子不增加独立供体数。
4. 仓库未收录原始测序读段、表达矩阵、受体序列、细胞条码、原始样本编号对照表、逐细胞预测向量、模型权重或服务器凭据。合成数据生成器只用于自动化测试。

案例是按供体分开的派生结果。编号替换与分箱降低了直接暴露的细节，但精确计数和分布仍可能与其他公开资料关联。请勿尝试识别研究参与者。案例分布不能用于估计个人疫苗保护效果。

## 使用与引用

**原始数据。** [NCBI GEO 的声明](https://www.ncbi.nlm.nih.gov/geo/info/disclaimer.html)和 [NCBI 数据库政策](https://www.ncbi.nlm.nih.gov/home/about/policies/)说明，NCBI 本身不对数据库数据的使用和分发另设限制。提交者或其他权利方仍可能享有权利。请核对适用于用途和具体数据的条件，保留来源、登录号和引用。

**来源网站与论文。** 本项目使用上述 GEO 记录中的处理后数据。直接使用 Allen Institute 网站内容时，请另行遵守其[使用条款](https://alleninstitute.org/legal/terms-of-use)与[引用政策](https://alleninstitute.org/legal/citation-policy)。其网站条款对商业再分发另有要求。Wang 等的[论文页面](https://www.aging-us.com/article/204778/text)注明文章采用 CC BY 3.0。论文的许可不自动覆盖数据库、衍生成果或代码。

**应用代码。** 本项目自有的 Python、JavaScript、CSS、HTML 模板、测试和构建脚本适用 [MIT 许可证](LICENSE)。第三方依赖各自遵循其许可证。再分发软件或其重要部分（包括嵌入 HTML 的软件）时，请附上版权与许可声明。

**数据与图件。** `immunostate/replay/` 中的逐例网格、误差、汇总和 SVG，`immunostate/web/architecture.svg` 及 `docs/replay.png` 等图片不在上述 MIT 授权范围内。项目未对这些材料另授统一的数据许可证。使用、转发或商业利用数据与图件时，请核实上游及其他相关权利。导出的 HTML 和 Pages 静态站点也包含这些数据，适用相同的范围区分。

引用本演示时，请注明 ImmunoSTATE、所用提交版本、相应的 GEO 登录号与原论文，并说明展示的是项目的预计算预测和派生分布。

## 发布前检查

公开仓库会直接暴露已跟踪的回放文件。离线文件及 Pages 页面也会内嵌全部案例，包括随访和分数。“显示真实随访”只控制界面顺序。在线 Shiny 按需返回结果，同样不能代替用户认证。发布前应再次核对发布范围和适用权利，不要把其他数据包加入仓库。
