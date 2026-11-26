# 一键发帖矩阵 matrix-poster

技术社区发帖的备稿工具：13 个平台 × 6 篇文章，一个格子一个平台，点一下打开编辑器、复制标题正文标签。只备文案，不自动发帖。

## 文件

- `matrix.json`：唯一事实来源。平台（活动、截止、奖励、标签、分类、账号、状态、编辑器地址）+ 文章（标题、正文文件、状态、配图、按平台区分的标签覆盖表 `tags_by_platform`）。
- `mcp_server.py`：MCP stdio 服务器，4 个工具：`list_platforms`、`list_articles`、`prepare_post`、`post_status`。只备文案，不发帖；未完成稿默认拒绝，除非 `allow_unfinished=true`。
- `build_space.py` + `space.html`：矩阵页面（Space）的生成脚本和生成结果。
- `smoke_test_client.py` + `mcp-smoke-log.txt`：烟测客户端和最近一次烟测日志。

## 配图走图床

文章配图一律放在 GitHub 库 `ValeriaWong/ImageHosting`（公开），内容社区里用 jsDelivr 当 CDN：

`https://cdn.jsdelivr.net/gh/ValeriaWong/ImageHosting@main/<文件名>`

Gitee 镜像库 `ValeriaWong/ImageHosting` 是备用。不要用本地相对路径，也不要用 Muse 临时链接（两天过期，还会被浏览器扩展拦截）；Gitee raw 链接嵌进掘金预览会破图，不当首选。`prepare_post` 会返回每篇文章已进图床的 jsDelivr 地址和待上传清单，没进图床的图不会给编造的地址。

## 标签按（文章 × 平台）定

Allen 2026-11-26 定：以后他说“可以发了”= 一键矩阵全平台发，不止掘金一家；前提是每篇在不同平台加该平台参加活动的标签，标签按（文章 × 平台）定。

- 配置位置：`matrix.json` 里每篇文章的 `tags_by_platform`，覆盖全部 13 个平台。有适用活动的给活动标签，没有的写明确的空列表 + 原因。
- 取用顺序：`prepare_post` 优先用该文章在该平台的覆盖标签；文章没有该平台的覆盖条目时才沿用平台默认标签，并打警告。绝不悄悄沿用平台默认标签。
- 反例：串聊（一）不是 AMD 实践稿，在 ModelScope 绝不能挂“AMD GPU激励计划”标签，它的 ModelScope 标签就是空列表 + 原因。
- 页面和 MCP 返回里都带 `tags_source`（override / platform-default）和 `tags_reason`，发之前核对一眼。

## 运行 MCP 服务器

`mcp` 包在 harness 的 venv 里，用这个解释器启动：

`~/workspace/modelscope-drafts/gpu-queue-harness/.venv/bin/python mcp_server.py`

烟测：`~/workspace/modelscope-drafts/gpu-queue-harness/.venv/bin/python smoke_test_client.py`

## 诚实说明

真正的一键自动发帖做不到：各平台登录、编辑器、验证码都不一样。这里的“一键”是指一个格子一键打开编辑器、文案和配图地址都已备好，粘贴即发。
