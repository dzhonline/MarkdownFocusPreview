# MarkdownFocusPreview

版本：**0.1**

适用于 Sublime Text 4 的本地 Markdown 网页预览插件。目标版本为 Build 4215，预览页面运行在浏览器中，支持常用 Markdown、表格、图片和 Mermaid 图表。

## 功能

- 通过命令面板打开浏览器预览，支持尚未保存的编辑内容。
- 切回预览页面时检查内容，仅在内容变化后重新渲染。
- 按浏览器的 `F5` 手动刷新。
- 支持标题、列表、引用、代码块、表格、链接、本地图片和 Mermaid 代码块。
- 页面正文居中排版，侧边显示刷新说明；窄窗口会自动调整布局。
- Markdown 解析器、Mermaid 和页面资源均随插件提供，本地文档和图表不需要联网。

## 离线安装

1. 在 Sublime Text 4 中打开 `Preferences → Browse Packages…`。
2. 把完整的 `MarkdownFocusPreview` 文件夹复制到打开的 `Packages` 目录中。安装后目录应为 `Packages/MarkdownFocusPreview/MarkdownFocusPreview.py`。
3. 若命令没有立即出现，重启 Sublime Text。

也可以将发行压缩包解压到 `Packages` 目录，确保不要多出一层同名文件夹。安装不依赖 Package Control、Node.js 或单独的 Python。

## 使用

1. 在 Sublime Text 中打开 Markdown 文档。
2. 按 `Ctrl+Shift+P`，搜索 `markdown` 或 `md`。
3. 执行 `Markdown Focus Preview: Open in Browser`，也可以选择 `MD Focus Preview: Open in Browser`。
4. 编辑后切回浏览器，页面会自动检查更新；也可以在浏览器按 `F5`。

预览始终绑定到执行命令时的那个编辑标签，读取其中的当前内容，即使文件还未保存。未保存文件无法解析相对图片路径，保存文件后再次切回预览即可。关闭源标签后，需要重新打开该文件并再次执行预览命令。

保存文件本身不会让后台网页立即刷新。切回网页或按 `F5` 后，预览才会显示最新内容。

## 运行方式与限制

- 目标环境为 Sublime Text 4 Build 4215 内置的 Python 3.14 插件环境。
- 插件按需启动仅监听 `127.0.0.1` 的本地 HTTP 服务，端口由系统自动分配；退出 Sublime Text 或卸载插件时关闭服务。
- 不使用 SSE、WebSocket 或定时轮询，浏览器预览与 Sublime Text 是两个独立窗口。
- 本地图片路径以 Markdown 文件所在目录为基准。网络图片由浏览器加载，仍需要对应网络连接。
- 使用较新的 Chrome、Edge 或 Firefox。不同 Mermaid 版本支持的图表语法可能不同；本插件固定使用 Mermaid 12.4.1。
- Mermaid 语法错误时，对应位置显示提示和源代码，其余 Markdown 继续显示。
- 为安全起见，Markdown 中的脚本、表单和内联样式不会执行或保留。

## 依赖与许可

离线文件和上游许可证位于 `web/vendor`：

| 依赖 | 版本 | 用途 |
| --- | --- | --- |
| Marked | 18.4.0 | Markdown 解析 |
| Mermaid | 12.4.1 | Mermaid 图表渲染 |
| DOMPurify | 3.5.0 | 清理 Markdown 生成的 HTML |

第三方依赖按各自附带的许可证使用。本项目自身的开源许可证尚未指定；正式公开发布前需要确定。

## 计划发布到 Package Control

目前尚未上架。后续可以将本目录作为仓库根目录发布，补充项目许可证、仓库地址和语义化版本标签，并在 Package Control 的登记信息中添加 `markdown`、`md`、`preview`、`mermaid` 标签。
