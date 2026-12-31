# GitHub Pages 部署

静态站点由离线导出器生成，只包含一个自带图表、样式、脚本和回放数据的 HTML。它在项目子路径下也能运行。网页中的「回放预测」读取已经计算的结果，不会启动服务器或调用 GPU。

## 验证本地构建

在全新的工作副本根目录运行

```sh
python -B -S -m unittest discover -s tests -v
python -B -S -m immunostate.pages
python -m http.server 8080 --bind 127.0.0.1 --directory _site
```

打开 [本地预览](http://127.0.0.1:8080/)，检查 W06 的随访、种子切换和模型对照。预览结束后按 Ctrl+C。构建器拒绝复用有其他内容的目录，重复检查可使用新的工作副本。

## 决定发布后

1. 先确认仓库可见性和[数据使用条件](../DATA_SOURCES.md)。GitHub Pages 可能对互联网公开，即使代码仓库为私有。请把仓库和站点分别评估。
2. 将仓库的 main 分支发布到选定的 GitHub 项目。在 Settings → Pages → Build and deployment 中选择 GitHub Actions。
3. 进入 Actions，选择 **Publish replay to GitHub Pages**，使用 Run workflow 手动从 main 执行。可在 github-pages 环境配置人工审批。
4. 部署成功后，从工作流的部署环境打开实际网址。检查手机与桌面布局及浏览器本地问答，再将网址写入项目介绍。

[发布工作流](../.github/workflows/pages.yml)只接受手动触发。构建任务以只读权限运行测试，再检查发布目录中只有 index.html。部署任务单独申请 Pages 写入和身份令牌权限。常规 CI 工作流只做测试和本地构建。

工作流不读取外部数据路径，不调用实时推理服务。不要把仓库根、私有导出、其他 HTML 或打包的运行环境作为站点上传目录。

参考 [GitHub Pages 发布源](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) 和 [官方自定义工作流说明](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)。
