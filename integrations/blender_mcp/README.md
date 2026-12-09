# BlenderMCP 接入组件

从 [接入指南](../../docs/mcp-setup.md) 开始。`launch.py` 是客户端启动入口，`configs/` 保存客户端模板，`upstream-manifest.json` 保存来源与补丁记录。

核心源码位于 `vendor/blender-mcp/`。该目录属于第三方 MIT 组件，不能计入本工作台原创脚本数量。模板默认连接 `127.0.0.1:9876`，启动器禁用遥测。配置生成命令不会改写用户现有设置。
