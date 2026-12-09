"""Optional real MCP handshake; run with the vendored MCP virtual environment."""

import asyncio
import json
import os
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def check():
    root = Path(__file__).resolve().parents[1]
    # No live scene is needed to validate initialize and tools/list.
    env = dict(os.environ, BLENDER_HOST="127.0.0.1", BLENDER_PORT="1", DISABLE_TELEMETRY="true")
    server = StdioServerParameters(command=sys.executable,
                                  args=[str(root / "integrations/blender_mcp/launch.py")], env=env)
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            result = await session.initialize()
            tools = await session.list_tools()
            names = sorted(tool.name for tool in tools.tools)
            assert "get_scene_info" in names
            assert "execute_blender_code" in names
            print(json.dumps({"check": "real-stdio-initialize-and-tools-list", "server": result.serverInfo.name,
                              "tool_count": len(names), "tools": names,
                              "live_blender_connection_tested": False}, indent=2))


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(check(), timeout=30))
