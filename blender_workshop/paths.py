"""Resolve historical script paths inside an explicitly selected workspace."""

import os
from pathlib import Path


def workspace_root():
    value = os.environ.get("BW_WORKSPACE")
    if not value:
        raise RuntimeError("Set BW_WORKSPACE, or use: python3 workshop.py run ID --workspace PATH")
    root = Path(value).expanduser().resolve()
    if not (root / ".blender-workshop.json").is_file():
        raise RuntimeError("Workspace not initialized. Use: python3 workshop.py init PATH")
    return root


def workspace_path(relative):
    """Return a string for both pathlib and bpy; reject traversal and symlink escape."""
    root = workspace_root()
    path = (root / relative).resolve()
    path.relative_to(root)
    return str(path)
