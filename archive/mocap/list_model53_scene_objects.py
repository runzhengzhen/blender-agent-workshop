
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUT = Path(_bw_path('mocap/output/blender/model53_scene_objects_report.json'))


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    rows = []
    for obj in bpy.data.objects:
        rows.append(
            {
                "name": obj.name,
                "type": obj.type,
                "visible_get": bool(obj.visible_get()),
                "hide_viewport": bool(obj.hide_viewport),
                "hide_render": bool(obj.hide_render),
                "parent": obj.parent.name if obj.parent else None,
                "vertex_count": len(obj.data.vertices) if hasattr(obj.data, "vertices") else None,
                "face_count": len(obj.data.polygons) if hasattr(obj.data, "polygons") else None,
            }
        )
    report = {"objects": rows}
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


main()
