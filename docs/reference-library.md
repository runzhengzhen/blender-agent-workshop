# 工程与参考资料

工作台将可执行工具和用于解释工程行为的资料放在同一仓库。创作入口见 [README](../README.md)，参数与输入约定见 [工作流](workflows.md)。

## 资料位置

- [MCP 接入与排错](mcp-setup.md)：插件、STDIO 桥接、客户端配置及端口诊断。
- [MCP 源码快照](../vendor/blender-mcp/README.md)：MIT 上游源码、锁文件、安装示意及原始使用说明。
- [来源与兼容补丁记录](../integrations/blender_mcp/upstream-manifest.json)：15 个上游文件的原始／公开版摘要及补丁说明。
- [角色诊断记录](../archive/mocap/reports/)：107 份 JSON／日志，包含骨骼映射、权重、材质、异常面和修复检查结果。
- [最小模型预览前端](../archive/frontend/minimal-preview/)：Three.js 预览入口、样式、构建配置。
- [动捕前端](../archive/frontend/cat-mocap-web/)：MediaPipe、骨架驱动、角色组件和录制界面源码。
- [角色绑定实施说明](../archive/notes/cat-mocap-implementation.md)。
- [动捕开发参考](../archive/notes/cat-dance-dev-guide.md)。
- [动作技术选型参考](../archive/notes/motion-stack-research.md)。
- [交互设计参考](../archive/notes/cat-dance-prd.md)。
- [macOS 人脸测点辅助源码](../archive/sculpture/photo/measure_portrait.swift)：接收用户提供的输入和输出路径，不含照片或测点数据。

142 份配套源码／资料的文件摘要和分类在 [资料清单](../archive/history-manifest.json)。这些来自先前项目，报告反映当时特定模型的状态，不是对所有新输入的保证。源码保留已尝试过的路线，未按今天的标准倒改历史结论。

## 前端代码怎么使用

两个前端各自保留 `package.json`、锁文件与源码；进入对应目录后用 `npm ci` 安装，再按其 `scripts` 启动或构建。不要从仓库根目录假设有统一的前端 npm 工程。

模型二进制没有分发。真实模型视图引用的 GLB 和映射需要用户准备；程序化角色组件可作为不依赖个人模型的参考。摄像头由浏览器授权，MCP 连接和浏览器动捕是不同链路。当前版本未为这两个前端重新执行完整构建或摄像头验收。

## 其他已发现的组件

另有外部安装包自带的 `blender_previs.py`，用于将预演数据交给 Blender。它有两个同内容安装副本，未找到明确再分发许可证，也未确认实际使用记录。仓库保留它的摘要、用途和来源类别，见 `catalog.json` 的 `external_sources`。该脚本没有冒充自研代码或不经许可复制进来。

## 保留边界

收录的是源码、接入方式、工程数据结构和排错参考。个人照片、人物原始测点、原始大型模型、账号配置、密钥、完整聊天与电脑文件目录不在公开库里。本机绝对路径已替换为 `workspace/...` 等示例路径。原始文件没有移动或覆盖。
