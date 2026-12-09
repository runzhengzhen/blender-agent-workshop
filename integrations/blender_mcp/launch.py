"""Run the vendored historical BlenderMCP bridge with telemetry disabled."""

import os
from pathlib import Path
import sys

os.environ["DISABLE_TELEMETRY"] = "true"
root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "vendor/blender-mcp/src"))
from blender_mcp.server import main

if __name__ == "__main__":
    main()
