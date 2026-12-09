
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

from pathlib import Path
import shutil
import bpy

ROOT = Path(__file__).resolve().parents[1]
BLEND = ROOT / "对.blend"
OUT_GLB = ROOT / "output/frontend/models/model53_rigify_human_metarig.glb"
OUTPUT_BLEND = ROOT / "output/blender/model53_rigify_human_metarig.blend"
FRONTEND_GLBS = [
    OUT_GLB,
    ROOT / "cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb",
    ROOT / "cat-mocap-real-model/dist/models/model53_rigify_human_metarig.glb",
    ROOT / "shouji/public/models/model53_rigify_human_metarig.glb",
]


def backup(path: Path):
    if not path.exists():
        return
    backup_path = path.with_name(f"{path.name}.bak_before_dui")
    shutil.copy2(path, backup_path)


def main():
    if not BLEND.exists():
        raise FileNotFoundError(BLEND)
    for path in FRONTEND_GLBS:
        path.parent.mkdir(parents=True, exist_ok=True)
        backup(path)
    OUTPUT_BLEND.parent.mkdir(parents=True, exist_ok=True)
    backup(OUTPUT_BLEND)

    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(
        filepath=str(OUT_GLB),
        export_format="GLB",
        use_selection=False,
        export_apply=False,
        export_skins=True,
        export_animations=False,
        export_yup=True,
    )
    for path in FRONTEND_GLBS:
        if path != OUT_GLB:
            shutil.copy2(OUT_GLB, path)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT_BLEND))
    print("EXPORTED", OUT_GLB, OUT_GLB.stat().st_size if OUT_GLB.exists() else "MISSING")
    for path in FRONTEND_GLBS:
        print("COPIED", path, path.stat().st_size if path.exists() else "MISSING")
    print("SAVED_BLEND", OUTPUT_BLEND)


main()
