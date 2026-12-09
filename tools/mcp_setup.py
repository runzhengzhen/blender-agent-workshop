"""Print BlenderMCP client configuration, or probe a local add-on read-only."""

import argparse
import json
from pathlib import Path
import socket
import sys

ROOT = Path(__file__).resolve().parents[1]


def server_config(root, host="127.0.0.1", port=9876, uv="uv"):
    root = Path(root).expanduser().resolve()
    return {
        "command": uv,
        "args": ["run", "--project", str(root / "integrations/blender_mcp"), "--frozen",
                 "python", str(root / "integrations/blender_mcp/launch.py")],
        "env": {"BLENDER_HOST": host, "BLENDER_PORT": str(port), "DISABLE_TELEMETRY": "true"},
    }


def render_config(client, config):
    if client == "codex":
        # JSON basic strings/arrays are valid for the values used in TOML here.
        lines = ["[mcp_servers.blender]", "command = " + json.dumps(config["command"]),
                 "args = " + json.dumps(config["args"]), "startup_timeout_sec = 60",
                 "tool_timeout_sec = 180", "", "[mcp_servers.blender.env]"]
        lines += [key + " = " + json.dumps(value) for key, value in config["env"].items()]
        return "\n".join(lines) + "\n"
    if client == "vscode":
        return json.dumps({"servers": {"blender": dict(config, type="stdio")}}, ensure_ascii=False, indent=2) + "\n"
    return json.dumps({"mcpServers": {"blender": config}}, ensure_ascii=False, indent=2) + "\n"


def probe(host="127.0.0.1", port=9876, timeout=5):
    """One get_scene_info request; never execute code or change the scene."""
    if host not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("Doctor probes only a local loopback add-on.")
    with socket.create_connection((host, port), timeout=timeout) as conn:
        conn.settimeout(timeout)
        conn.sendall(json.dumps({"type": "get_scene_info", "params": {}}).encode())
        chunks = bytearray()
        while len(chunks) < 4 * 1024 * 1024:
            data = conn.recv(8192)
            if not data:
                break
            chunks.extend(data)
            try:
                response = json.loads(chunks.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            if response.get("status") != "success" or not isinstance(response.get("result"), dict):
                raise ValueError("Add-on did not return successful scene info: " + str(response.get("message", response.get("status"))))
            return response
        raise ValueError("No complete scene-info response, or response exceeded 4 MiB.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    config = commands.add_parser("config", help="Print config only; does not modify client settings")
    config.add_argument("--client", choices=["codex", "cursor", "claude", "vscode"], required=True)
    config.add_argument("--repo", default=str(ROOT))
    config.add_argument("--uv", default="uv")
    config.add_argument("--port", type=int, default=9876)
    doctor = commands.add_parser("doctor", help="Read-only local add-on socket check; not a full MCP handshake")
    doctor.add_argument("--port", type=int, default=9876)
    doctor.add_argument("--timeout", type=float, default=5)
    doctor.add_argument("--details", action="store_true", help="Include scene names in local output")
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("Port must be between 1 and 65535")
    try:
        if args.command == "config":
            print(render_config(args.client, server_config(args.repo, port=args.port, uv=args.uv)), end="")
        else:
            response = probe(port=args.port, timeout=args.timeout)
            print(json.dumps(response if args.details else {"status": "success", "check": "local-addon-get_scene_info", "port": args.port}, ensure_ascii=False, indent=2))
    except (OSError, ValueError) as exc:
        parser.exit(1, "BlenderMCP: " + str(exc) + "\nStart Blender, enable the add-on, and check its port.\n")


if __name__ == "__main__":
    main()
