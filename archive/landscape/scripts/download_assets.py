
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[3]))
from blender_workshop.paths import workspace_path as _bw_path

import concurrent.futures
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(_bw_path("landscape"))
entries = json.loads((ROOT / 'assets/download_manifest.json').read_text())

def fetch(item):
    path = ROOT / item['path']
    path.resolve().relative_to(ROOT.resolve())
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and hashlib.md5(path.read_bytes()).hexdigest() == item['md5']:
        return 'Cached ' + path.name
    subprocess.run(['curl', '-fL', '--retry', '2', '--max-time', '240', '-sS', item['url'], '-o', str(path)], check=True)
    if hashlib.md5(path.read_bytes()).hexdigest() != item['md5']:
        raise RuntimeError('Checksum mismatch: ' + str(path))
    return 'Verified ' + path.name

with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
    for result in pool.map(fetch, entries):
        print(result, flush=True)
