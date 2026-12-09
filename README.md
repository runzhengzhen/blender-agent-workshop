# Blender Agent Workshop

**把 agent 控制 Blender 时积累的建模、动捕绑定、权重修复和渲染脚本，整理成一个能查、能读、能复用的工作台。**

139 个去重后的历史脚本，来自 2026 年 6 月至 12 月的实际项目；统一命令行入口、独立工作目录、完整脚本索引，以及不依赖个人素材的可运行示例。

![用公开合成轮廓生成的旋转曲面](docs/lathe-preview.png)

*上图由仓库自带的合成花瓶轮廓和 Blender 脚本生成，不使用照片或外部模型。*

## 三条工作流

- **动捕与角色修复 · 123 个脚本**：MediaPipe 33 点、骨架布局、Rigify metarig、权重分配、肩部／手部变形检查、几何修复和 glTF 导出。
- **程序化场景 · 10 个脚本**：山谷、林间小径、植被布置、扫描材质、灯光、多轮细化和渲染交付。
- **连续侧影 · 6 个脚本**：旋转曲面雕塑、照片条件轮廓提取、材质与光照、几何一致性检查。

另附两个公共入口：合成旋转曲面示例和通用场景检查器。重复源码只保留一份，不把 BlenderMCP 或其他外部工具当成原创脚本。

## 五分钟开始

需要 Python 3.9+ 和 Blender。公开示例已在 Blender 5.1.2 上运行验证。Python 侧的命令行入口仅用标准库；无需安装 MCP 或注册任何服务。

```bash
git clone https://github.com/runzhengzhen/blender-agent-workshop.git
cd blender-agent-workshop
python3 workshop.py init ../blender-workspace
python3 workshop.py run demo/lathe --workspace ../blender-workspace
```

结果保存在 `../blender-workspace/demos/lathe/`：

- `lathe.blend`：可编辑场景。
- `preview.png`：CPU 渲染预览。
- `geometry-report.json`：闭合网格与旋转半径误差检查。

若没有自动找到 Blender，设置 `BLENDER_BIN`，或增加 `--blender /path/to/blender`。macOS 默认识别标准 Applications 安装位置。

低负载预览或只生成几何：

```bash
python3 workshop.py run demo/lathe --workspace ../blender-workspace -- --resolution 256 --samples 8
python3 workshop.py run demo/lathe --workspace ../blender-workspace -- --no-render
python3 workshop.py run demo/inspect --workspace ../blender-workspace --input ../blender-workspace/demos/lathe/lathe.blend
```

## 找到并运行某个历史脚本

```bash
python3 workshop.py list --group mocap
python3 workshop.py show mocap/check_model53_deformation
python3 workshop.py run mocap/check_model53_deformation --workspace ../blender-workspace --dry-run
```

先看 [工作流与输入约定](docs/workflows.md) 和 [完整脚本目录](docs/catalog.md)。`--dry-run` 只打印命令，不执行脚本。使用 `--` 把参数传给脚本；它不是运行多个步骤的分隔符。

`archive/` 保留了项目特定的对象名、骨骼名、顶点选择与实验参数。**它们不是经过通用化验证的一键修复插件，也不应整目录顺序执行。** 很多 `temp_`、`delete_`、`rebuild_` 脚本是同一个问题的不同尝试。公开版已迁移本机绝对路径，但运行前仍需准备匹配的模型和前置结果。

## 给 agent 使用

让 agent 先阅读 [AGENTS.md](AGENTS.md)，通过 `list`、`show` 选步骤，再在新工作目录里执行。输入 `.blend` 只接受工作目录内的副本；命令默认使用后台模式、关闭文件自动执行，并限制为 4 个线程。它是本地脚本入口，不是远程服务，也不依赖特定聊天模型。

如果需要通过 MCP 操控正在打开的 Blender，可另行安装 [上游 BlenderMCP](https://github.com/ahujasid/blender-mcp)。本项目重点是复用工作脚本；MCP 安装与连接请遵循上游文档。

## 发布范围与来源

- 289 个本地脚本路径 → 146 种源码内容；其中 139 种属于这里的项目脚本。
- 其余 6 种为 BlenderMCP 上游源码，1 种为已安装的外部预演工具；仅记录来源，不随仓库重新分发。
- 139 个脚本保留原算法，做了工作目录迁移和少量入口适配；原始文件摘要与重复数量见 [catalog.json](catalog.json)。
- 不包含个人照片、测点、聊天、模型工程和凭据。场景扫描素材通过公开下载清单另行获取。

阅读 [第三方来源](THIRD_PARTY.md)、[迁移说明](docs/portability.md) 和 [验证范围](docs/validation.md)。本仓库代码采用 [MIT License](LICENSE)。

## 开发检查

```bash
python3 tools/check_release.py
python3 -m unittest discover -s tests -v
```

CI 运行 Python 静态与工作目录检查，不下载 Blender 或素材，不代替完整场景渲染验证。

---

**English:** A local, agent-friendly Blender scripting workbench: 139 deduplicated historical scripts covering motion-capture rigging, mesh/weight repair, procedural landscapes and lathe sculpture. Includes a standard-library CLI, isolated workspace conventions, provenance catalog and an asset-free Blender demo. Historical scripts remain model-specific experiments; see the workflow and validation notes before running them. No personal photos, chats or original model files are distributed.
