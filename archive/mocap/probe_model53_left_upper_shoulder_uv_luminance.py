
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_upper_shoulder_uv_faces.json'))
MESH_NAME = "Model53_Mesh"


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    obj = bpy.data.objects[MESH_NAME]
    uv_layer = obj.data.uv_layers.active
    rows = []
    for poly in obj.data.polygons:
        c = poly.center
        if not (-0.19 <= c.x <= -0.07 and 0.58 <= c.y <= 0.76 and 0.07 <= c.z <= 0.18):
            continue
        rows.append(
            {
                "face": poly.index,
                "center": [c.x, c.y, c.z],
                "area": poly.area,
                "mat": poly.material_index,
                "uvs": [
                    [uv_layer.data[loop_index].uv.x, uv_layer.data[loop_index].uv.y]
                    for loop_index in poly.loop_indices
                ],
            }
        )
    OUT.write_text(json.dumps(rows), encoding="utf-8")
    print(json.dumps({"faces": len(rows), "out": str(OUT)}, indent=2))


main()
