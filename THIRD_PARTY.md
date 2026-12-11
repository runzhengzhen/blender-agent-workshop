# 第三方来源与素材

作者持有版权的脚本、整理工具和文档采用根目录个人非商业许可，商用及再分发需授权。既有授权不追溯撤销，外部软件与素材仍适用其自身许可证。

## Blender

运行环境：[Blender](https://www.blender.org/)，由 Blender Foundation 及贡献者提供，遵循 GPL。此仓库不分发 Blender 程序、源码或 bpy 安装包。脚本通过用户本地安装的 Blender Python API 执行。

## BlenderMCP

旧项目中保存过 [ahujasid/blender-mcp](https://github.com/ahujasid/blender-mcp)，作者 Siddharth Ahuja，MIT License。该项目提供 MCP 服务和 Blender 插件。本仓库按 MIT 许可证将本地快照收录到 `vendor/blender-mcp/`，保留作者、许可证和上游说明；来源及兼容补丁记录在 `integrations/blender_mcp/upstream-manifest.json`。旧快照中的 6 种 Python 源文件及其 18 个副本路径独立记入来源清单，不计为本仓库原创的 139 个历史 Python 脚本。新增的兼容配置文件属于工作台补丁。

## Poly Haven

场景脚本使用 [Poly Haven](https://polyhaven.com/) 的扫描模型、材质与环境资产，按其 [CC0 说明](https://polyhaven.com/license) 使用。`examples/landscape-downloads.json` 记录原素材页面、公开下载 URL、相对路径、历史 MD5 及本地文件可读时计算的 SHA-256。本仓库仅分发清单，不随仓库分发这些模型、纹理和 HDR。下载是用户显式运行的独立步骤；上游链接、可用性及内容可能变化。

## 历史安装工具

本机还发现一个外部工具包中的 `blender_previs.py`，有两个相同内容的安装副本。没有验证其再分发许可证或实际使用记录，因此只在 `catalog.json` 中记录其文件名、摘要和来源类别，不发布该源代码，不作为本仓库功能。

## 照片与模型

历史照片、照片测点、人物轮廓数据、生成的侧面推测图、已有 `.blend`、FBX、GLB、聊天与本地日志均未随本仓库发布。使用照片工作流时，用户需自行提供有权使用的素材。公开旋转曲面示例使用独立编写的合成花瓶轮廓，与个人照片无关。

`requirements-photo.txt` 引用 NumPy、Pillow 和 SciPy；这些包分别保留其自己的许可证，按需另行安装。
