"""Offline publication checks: catalog coverage, portable sources, file types."""
import ast
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    data = json.loads((ROOT / "catalog.json").read_text())
    scripts = data["scripts"]
    historical = [r for r in scripts if r.get("source_sha256")]
    assert len(historical) == data["historical_script_count"] == 139
    assert len({r["source_sha256"] for r in historical}) == 139
    assert len({r["id"] for r in scripts}) == len(scripts)
    external = data.get("external_sources", data.get("external_sources_not_vendored", []))
    assert sum(r["source_copies"] for r in historical) + sum(r["copies"] for r in external) == 289
    vendor_manifest = json.loads((ROOT / "integrations/blender_mcp/upstream-manifest.json").read_text())
    licensed_images = set()
    for row in vendor_manifest["files"]:
        source = ROOT / row["path"]
        assert hashlib.sha256(source.read_bytes()).hexdigest() == row["published_sha256"], row["path"]
        if source.suffix == ".png":
            licensed_images.add(source)
    for patch in vendor_manifest["patches"]:
        path = ROOT / patch["path"]
        assert path.is_file(), patch["path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == patch["published_sha256"], patch["path"]
    history_manifest = json.loads((ROOT / "archive/history-manifest.json").read_text())
    reviewed_history = {row["path"] for row in history_manifest["files"]}
    for row in scripts:
        path = (ROOT / row["path"]).resolve()
        path.relative_to(ROOT)
        assert path.is_file(), row["path"]
    bad = []
    private_path = re.compile(r"/" + r"Users/[^/\s]+|[A-Z]:\\" + r"Users\\")
    secret = re.compile(r"(?:gh[pousr]_" + r"[A-Za-z0-9]{25,}|sk-" + r"[A-Za-z0-9]{30,}|-----BEGIN " + r"(?:RSA |OPENSSH )?PRIVATE KEY-----)")
    blocked = {".blend", ".blend1", ".fbx", ".glb", ".gltf", ".sqlite", ".db", ".jpg", ".jpeg", ".zip"}
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in (".git", ".venv", "__pycache__", "blender_mcp.egg-info") for part in path.relative_to(ROOT).parts):
            continue
        if path.suffix in blocked or (path.stat().st_size > 5_000_000 and str(path.relative_to(ROOT)) not in reviewed_history):
            bad.append(str(path.relative_to(ROOT)))
            continue
        if path.suffix == ".png":
            assert path.parent == ROOT / "docs" or path in licensed_images, "Unreviewed image"
            continue
        text = path.read_text(encoding="utf-8")
        if private_path.search(text) or secret.search(text):
            bad.append(str(path.relative_to(ROOT)))
        if path.suffix == ".py":
            # The upstream server uses Python 3.10 match statements; the CLI supports 3.9.
            if "vendor" not in path.relative_to(ROOT).parts or sys.version_info >= (3, 10):
                ast.parse(text, filename=str(path))
        if path.suffix == ".json":
            json.loads(text)
    assert not bad, "Files requiring review: " + repr(bad)
    print("RELEASE_CHECK_OK: 139 historical scripts; all 289 source paths accounted for; catalog and sources portable.")


if __name__ == "__main__":
    main()
