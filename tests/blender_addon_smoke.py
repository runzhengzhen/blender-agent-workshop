"""Optional Blender-side handler check, without installing or opening a port."""

import importlib.util
import json
from pathlib import Path
import bpy

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("workshop_blender_mcp_addon", root / "vendor/blender-mcp/addon.py")
addon = importlib.util.module_from_spec(spec)
spec.loader.exec_module(addon)
server = addon.BlenderMCPServer(host="127.0.0.1", port=0)
info = server.get_scene_info()
assert isinstance(info, dict)
assert "objects" in info
print("ADDON_HANDLER_OK " + json.dumps({"blender": bpy.app.version_string, "object_count": len(info["objects"]),
                                         "port_opened": False, "addon_installed": False}))
