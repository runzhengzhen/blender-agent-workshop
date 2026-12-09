# Blender Agent 接入指南

这个工作台支持两种创作入口：`workshop.py run` 使用本地 Blender 后台执行脚本；MCP 入口让支持 MCP 的 agent 与正在运行的 Blender 交换工具请求。二者共用创作资料，但连接机制不同。

## 连接结构

```text
Codex / Cursor / Claude / VS Code
          │ MCP over stdio
          ▼
integrations/blender_mcp/launch.py
          │ vendored blender_mcp.server
          │ local TCP / JSON, default 127.0.0.1:9876
          ▼
Blender → BlenderMCP add-on → scene / Python API
```

`9876` 是 Blender 插件的本地 TCP 端口，不是 HTTP MCP URL。不要把它填成 `http://localhost:9876/mcp`。客户端应通过 STDIO 启动 Python 桥接进程，再由桥接连接插件。

## 1. 准备运行环境

安装 Blender、Python 与 [uv](https://docs.astral.sh/uv/getting-started/installation/)。工作台 CLI 使用 Python 3.9+，MCP 组件要求 Python 3.10+；连接运行环境推荐 Python 3.13。上游快照曾固定到 3.13.2，工作台在独立目录维护自己的运行环境。

从仓库根目录安装锁定依赖（只安装协议运行所需组件，不安装已禁用的遥测后端）：

```bash
uv sync --project integrations/blender_mcp --frozen
```

安装过程可能下载 Python 和 Python 包。先在终端完成一次安装，再让客户端启动桥接，可以避免首次启动时等待依赖导致超时。若已有 Python 3.13，可显式选择：

```bash
uv sync --project integrations/blender_mcp --frozen --python 3.13
```

## 2. 在 Blender 中启用插件

1. 打开 Blender 的 Preferences → Add-ons，选择从磁盘安装插件。不同 Blender 版本的按钮位置略有差异。
2. 选择本仓库的 `vendor/blender-mcp/addon.py`，启用 Blender MCP。
3. 返回 3D 视图，按 `N` 打开侧栏，进入 **BlenderMCP**。
4. 确认端口为 `9876`。插件按钮仍沿用上游的 **Connect to Claude** 文案，它开启的是通用本地桥接，不限于 Claude。
5. 连接后先使用场景副本尝试读取场景，再做创作。

本次保存的插件包含自动启动服务逻辑；启用后若已经显示运行中，无需重复启动。连接默认监听本机。不要把未经身份认证的执行接口暴露到公网。

![上游插件侧栏示意](../vendor/blender-mcp/assets/addon-instructions.png)

Poly Haven、Sketchfab、Hyper3D、Hunyuan3D 属于可选功能。基础场景读取和 Blender Python 执行不要求这些账号。需要密钥的功能由使用者自行配置，工作台不分发用户密钥或账号设置。

## 3. 生成客户端配置

从仓库根目录运行，命令会自动填入当前仓库的绝对位置：

```bash
python3 workshop.py mcp config --client codex
python3 workshop.py mcp config --client cursor
python3 workshop.py mcp config --client claude
python3 workshop.py mcp config --client vscode
```

它们**只输出配置**，不会改写现有配置文件。合并输出内容时保留其他服务器设置。若客户端找不到 `uv`，用 `--uv /absolute/path/to/uv` 生成完整命令路径。

可用静态模板见 `integrations/blender_mcp/configs/`。模板中的 `/path/to/blender-agent-workshop` 必须换成实际仓库路径。

### Codex

将生成的 TOML 合并到 `~/.codex/config.toml`，或受信任项目的 `.codex/config.toml`。然后重新启动客户端，使用 `codex mcp list` 查看配置，在交互客户端中使用 `/mcp` 查看服务。

也可以通过 CLI 注册，替换下面两处路径：

```bash
codex mcp add blender --env BLENDER_HOST=127.0.0.1 --env BLENDER_PORT=9876 --env DISABLE_TELEMETRY=true -- uv run --project /path/to/blender-agent-workshop/integrations/blender_mcp --frozen python /path/to/blender-agent-workshop/integrations/blender_mcp/launch.py
```

配置字段与命令格式依据 [OpenAI 官方 MCP 文档](https://developers.openai.com/codex/mcp)，核对日期 2026-12-10；页面当前重定向至 [ChatGPT Learn 的 MCP 指南](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)。不同客户端和远程执行环境的本地 MCP 可用性需分别检查。

### Cursor 与 Claude Desktop

Cursor 可合并到项目 `.cursor/mcp.json` 或用户 MCP 配置；Claude Desktop 可通过 Settings → Developer → Edit Config 合并到 `claude_desktop_config.json`。两者的模板都使用顶层 `mcpServers`。

Claude Code 也可参考上游 `claude mcp add` 接入方式，启动命令仍使用本仓库的 `uv run ... launch.py`。客户端命令行参数以已安装版本的帮助为准。

### VS Code

将 `vscode.json.example` 的内容合并到 `.vscode/mcp.json`。模板使用顶层 `servers` 和 `type: "stdio"`；是否可用取决于 VS Code 版本及启用的 MCP 功能。不要把 Cursor 的顶层 `mcpServers` 原样当作 VS Code 配置。

## 4. 验证连接

首先检查 Blender 插件侧：

```bash
python3 workshop.py mcp doctor
```

此命令仅向本机插件发送一次 `get_scene_info`。默认只报告是否成功，不打印工程对象名。用 `--details` 可查看本机场景信息；不同端口用 `--port 9877`。

然后在客户端检查 MCP 服务状态，并发送：

> 先读取当前 Blender 场景，列出对象数量和类型，暂时不要修改场景。

最后再尝试简单创作：

> 在当前测试场景添加一个立方体，命名为 WorkshopTest；读取场景确认它存在。

端口检查成功仅代表 **TCP → 插件** 链路正常；客户端出现工具列表代表 **STDIO → MCP** 链路正常。两层都通过后，才算 agent 到 Blender 的完整连接可用。对当前版本的实测范围见 [验证记录](validation.md)。

## 5. 常见连接问题

- **找不到 uv / Python**：在终端确认命令路径，用配置生成器的 `--uv` 填入绝对路径；先完成依赖安装。
- **Connection refused**：Blender 未运行、插件未启用或端口不同。查看侧栏运行状态与客户端 `BLENDER_PORT`。
- **端口占用**：先确认占用来自哪一个 Blender 实例；给测试场景选择另一个端口，两端同步修改。
- **能列工具但读取场景失败**：MCP 桥接已启动，插件链路仍有问题。用 `mcp doctor` 单独检查。
- **缺少 `blender_mcp.config`**：应从本仓库启动器运行。这份历史源码缺失的配置模块已经补齐；不要只复制原来的 `server.py`。
- **SyntaxError 出现在 match/case**：运行 MCP 的 Python 低于 3.10。工作台主 CLI 与 MCP 子进程的最低版本不同。
- **渲染或复杂操作超时**：拆成多个步骤，确认场景已保存，再按客户端能力调整 `tool_timeout_sec`。模板为 180 秒，不能保证所有渲染都会在该时间内完成。
- **截图无效或没有 3D 视图**：视口截图依赖可用的 Blender 界面上下文；后台脚本不保证支持该功能。
- **其他客户端同时连接**：调试时只保留一个客户端控制一个 Blender，避免并发请求混在同一场景里。

## 组件与补丁

组件来自 [ahujasid/blender-mcp](https://github.com/ahujasid/blender-mcp)，保留 [MIT 许可证](../vendor/blender-mcp/LICENSE)。这份本地快照的包配置为 1.6.0、README 写 1.5.5、插件声明为 1.2，三者本来就不一致；不要把它当成当前上游最新版。

完整文件摘要与记录的 Git HEAD 在 [来源清单](../integrations/blender_mcp/upstream-manifest.json)。其本地工作树与 Git HEAD 不完全一致，因此来源由文件摘要识别。

本仓库补了缺失的 `config.py`，固定关闭遥测且不配置收集端点；关闭遥测时也不生成身份文件。统一启动器同时设置 `DISABLE_TELEMETRY=true`。其他核心工具逻辑保留，未重新包装成自研 MCP 协议。上游 README 与 Terms 也随快照保留，便于对照。

接入运行环境位于 `integrations/blender_mcp/`，与原始快照的依赖文件分开。旧 MCP SDK 使用过 Pydantic 内部接口，因此本环境将 Pydantic 固定为 2.10.6，并锁定配套版本；不要跳过锁文件直接升级所有依赖。原始快照的锁文件保留作来源参考，不是工作台推荐的安装入口。
