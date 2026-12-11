# Blender Agent Workshop

### Blender 创作工作台

**用脚本和 AI Agent 完成建模、角色绑定、场景搭建与渲染。**

Blender Agent Workshop 把创作脚本、MCP 接入、素材管理和场景检查放在同一个工作目录流程里：从一个可运行的模型开始，逐步构建自己的 Blender 工程，也可以连接 Codex、Cursor 或 Claude，在对话中操作 Blender。

![Blender 工作台生成的旋转曲面](docs/lathe-preview.png)

*内置示例：通过轮廓数据生成旋转曲面，完成材质、灯光、相机和渲染。*

## 创作模块

- **建模与几何**：参数化旋转曲面、模型处理、拓扑与几何一致性检查。
- **角色与动作**：骨架布局、MediaPipe 动捕映射、蒙皮权重、局部变形修复与 glTF 导出。
- **场景与渲染**：山谷、林间小径、植被布置、扫描材质、灯光与多视角交付。
- **Agent 接入**：内置 BlenderMCP 桥接代码，提供客户端配置生成、端口检查与连接说明。
- **工程资料**：配套前端预览代码、骨骼映射、诊断报告和技术参考，便于检查、复用与扩展。

## 立即创建第一个模型

准备 Python 3.9+ 与 Blender。下面的示例无需外部模型、账号或 API Key：

```bash
git clone https://github.com/runzhengzhen/blender-agent-workshop.git
cd blender-agent-workshop
python3 workshop.py init ../blender-workspace
python3 workshop.py run demo/lathe --workspace ../blender-workspace
```

在 `../blender-workspace/demos/lathe/` 得到可编辑的 `lathe.blend`、渲染图 `preview.png` 和几何报告 `geometry-report.json`。

未自动找到 Blender 时，设置 `BLENDER_BIN` 或传入 `--blender /path/to/blender`。macOS 可识别标准 Applications 安装位置。

```bash
# 快速预览
python3 workshop.py run demo/lathe --workspace ../blender-workspace -- --resolution 256 --samples 8

# 检查生成的场景
python3 workshop.py run demo/inspect --workspace ../blender-workspace --input ../blender-workspace/demos/lathe/lathe.blend
```

## 连接 AI Agent

MCP 桥接需要 Python 3.10+ 和 [uv](https://docs.astral.sh/uv/)。先准备本地服务环境：

```bash
uv sync --project integrations/blender_mcp --frozen
python3 workshop.py mcp config --client codex
```

再在 Blender 中安装并启用 `vendor/blender-mcp/addon.py`，点击侧栏的连接按钮，将生成的配置合并到客户端，重启连接。可选择 `--client cursor`、`claude` 或 `vscode`。

```bash
python3 workshop.py mcp doctor
```

完整步骤、各客户端配置、连通性分层和常见问题见 **[Agent 接入指南](docs/mcp-setup.md)**。配置命令只输出文本，不修改已有设置；自带启动器关闭遥测。

## 选择创作工具

```bash
python3 workshop.py list --group mocap
python3 workshop.py list --group landscape
python3 workshop.py list --group sculpture
python3 workshop.py show mocap/check_model53_deformation
```

选好工具后，可以先看命令，再执行：

```bash
python3 workshop.py run mocap/check_model53_deformation --workspace ../blender-workspace --dry-run
```

[工具目录](docs/catalog.md) · [创作流程与输入准备](docs/workflows.md) · [参考工程与实验资料](docs/reference-library.md)

部分角色工具按特定骨骼名、网格结构和输入文件工作。使用前查看对应参数与前置文件，在独立工作目录中处理模型副本；不要把所有修复工具依次执行。

## 项目结构

```text
workshop.py                 命令行入口
blender_workshop/            工作目录与路径管理
examples/                   可运行示例与公开素材清单
archive/mocap/              角色工具、映射与诊断报告
archive/landscape/          场景创作脚本
archive/sculpture/          旋转曲面与轮廓工具
archive/frontend/           动捕与模型预览配套代码
archive/notes/              工程参考
integrations/blender_mcp/   接入配置、启动器与版本记录
vendor/blender-mcp/         带上游许可证的 MCP 桥接代码
tools/                      接入、检查与发布辅助工具
```

## 文档与开发

- [Agent 接入](docs/mcp-setup.md)
- [建模、角色与场景工作流](docs/workflows.md)
- [工具目录](docs/catalog.md)
- [工程资料索引](docs/reference-library.md)
- [运行与验证范围](docs/validation.md)
- [第三方许可证](THIRD_PARTY.md)

```bash
python3 tools/check_release.py
python3 -m unittest discover -s tests -v
```

示例建模、渲染与场景检查已在 Blender 5.1.2 验证。其他工具的模型约定、平台条件和验证范围见对应文档。作者原创部分采用 [个人非商业许可](LICENSE)，商用、再分发需授权；第三方组件保留其许可证。输入素材由使用者自行准备。

---

**English:** A Blender creation workbench for modeling, rigging, scene building, rendering and AI-agent control. Includes a CLI, reusable tools, an asset-free demo, a vendored BlenderMCP bridge, client configuration helpers and technical references. See the workflow and validation documentation for model-specific requirements.
