#!/usr/bin/env python3
"""List, inspect and run historical Blender scripts in a separate workspace."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def catalog():
    return json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))


def resolve_script(identifier):
    for entry in catalog()["scripts"]:
        if entry["id"] == identifier:
            return entry
    raise ValueError("Unknown script: " + identifier + ". Use 'list' to inspect available IDs.")


def initialize(path):
    root = Path(path).expanduser().resolve()
    marker = root / ".blender-workshop.json"
    if root.exists() and any(root.iterdir()):
        if marker.is_file():
            print("Already initialized: " + str(root))
            return
        raise ValueError("Choose a new or empty directory; existing files are never adopted automatically.")
    directories = [
        "inputs/models", "inputs/reference", "mocap/output/blender",
        "mocap/output/frontend/models", "mocap/cat-mocap-real-model/public/models",
        "landscape/assets", "landscape/renders", "sculpture/initial/过程文件",
        "sculpture/photo/过程文件", "sculpture/prototype", "demos",
    ]
    for directory in directories:
        (root / directory).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "examples/landscape-downloads.json", root / "landscape/assets/download_manifest.json")
    marker.write_text(json.dumps({"format": 1, "tool": "blender-agent-workshop"}) + "\n", encoding="utf-8")
    print("Initialized: " + str(root))


def find_blender(explicit=None):
    value = explicit or os.environ.get("BLENDER_BIN") or shutil.which("blender")
    if not value and Path("/Applications/Blender.app/Contents/MacOS/Blender").is_file():
        value = "/Applications/Blender.app/Contents/MacOS/Blender"
    if not value:
        raise ValueError("Blender not found. Set BLENDER_BIN or pass --blender PATH.")
    path = Path(value).expanduser()
    if not path.is_file():
        raise ValueError("Blender executable does not exist: " + str(path))
    return str(path.resolve())


def build_command(entry, args, script_args):
    workspace = Path(args.workspace).expanduser().resolve()
    if not (workspace / ".blender-workshop.json").is_file():
        raise ValueError("Run 'init' first with a new workspace directory.")
    # A Blender script may change or save the input scene. Require a workspace copy.
    source = None
    if args.input:
        source = Path(args.input).expanduser().resolve()
        source.relative_to(workspace)
        if not source.is_file():
            raise ValueError("Input scene does not exist: " + str(source))
    script = ROOT / entry["path"]
    if entry.get("runner") == "python":
        command = [sys.executable, str(script)]
    else:
        command = [find_blender(args.blender), "--background", "--factory-startup",
                   "--disable-autoexec", "--threads", str(args.threads)]
        if source:
            command.append(str(source))
        command += ["--python-exit-code", "1", "--python", str(script)]
        if script_args:
            command.append("--")
    command.extend(script_args)
    return command, workspace


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    listing = subs.add_parser("list", help="List the curated script catalog")
    listing.add_argument("--group", choices=["mocap", "landscape", "sculpture", "demo"])
    listing.add_argument("--json", action="store_true")
    info = subs.add_parser("show", help="Show prerequisites before running a script")
    info.add_argument("id")
    init = subs.add_parser("init", help="Initialize a NEW workspace; never copy private assets")
    init.add_argument("path")
    mcp = subs.add_parser("mcp", help="Print client config or check the local Blender add-on")
    mcp.add_argument("action", choices=["config", "doctor"])
    mcp.add_argument("--client", choices=["codex", "cursor", "claude", "vscode"], default="codex")
    mcp.add_argument("--port", type=int, default=9876)
    mcp.add_argument("--uv", default="uv")
    mcp.add_argument("--details", action="store_true")
    run = subs.add_parser("run", help="Run one script, not the whole historical repair sequence")
    run.add_argument("id")
    run.add_argument("--workspace", required=True)
    run.add_argument("--blender")
    run.add_argument("--input", help="Optional .blend copy inside the workspace")
    run.add_argument("--threads", type=int, default=4)
    run.add_argument("--dry-run", action="store_true", help="Print argv without executing or writing files")
    # Split only the explicit separator; reject misspelled launcher flags.
    values = list(sys.argv[1:] if argv is None else argv)
    split = values.index("--") if "--" in values else len(values)
    script_args = values[split + 1:] if split < len(values) else []
    args = parser.parse_args(values[:split])
    if script_args and args.command != "run":
        parser.error("Script arguments are supported only by 'run'.")
    try:
        if args.command == "list":
            entries = [x for x in catalog()["scripts"] if not args.group or x["group"] == args.group]
            if args.json:
                print(json.dumps(entries, ensure_ascii=False, indent=2))
            else:
                for entry in entries:
                    print("{:<64} {}".format(entry["id"], entry["purpose"]))
        elif args.command == "show":
            print(json.dumps(resolve_script(args.id), ensure_ascii=False, indent=2))
        elif args.command == "init":
            initialize(args.path)
        elif args.command == "mcp":
            from tools.mcp_setup import main as mcp_main
            values = [args.action, "--port", str(args.port)]
            if args.action == "config":
                values += ["--client", args.client, "--uv", args.uv]
            elif args.details:
                values.append("--details")
            mcp_main(values)
        elif args.command == "run":
            if args.threads < 1:
                raise ValueError("--threads must be positive")
            entry = resolve_script(args.id)
            command, workspace = build_command(entry, args, script_args)
            print(json.dumps({"id": args.id, "workspace": str(workspace), "argv": command}, ensure_ascii=False, indent=2), flush=True)
            if args.dry_run:
                return 0
            env = dict(os.environ, BW_WORKSPACE=str(workspace))
            return subprocess.run(command, cwd=str(workspace), env=env).returncode
    except (ValueError, OSError) as exc:
        parser.exit(2, "workshop: " + str(exc) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
