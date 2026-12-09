
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUT = Path(_bw_path('mocap/output/blender/model53_group_bboxes.json'))
MESH_NAME = "Model53_Mesh"
GROUPS = ["upper_arm.R", "forearm.R", "hand.R", "upper_arm.L", "forearm.L", "hand.L", "tail.001", "tail.002"]


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    obj = bpy.data.objects[MESH_NAME]
    group_indices = {group.name: group.index for group in obj.vertex_groups}
    out = {}
    for name in GROUPS:
        index = group_indices.get(name)
        verts = []
        for vertex in obj.data.vertices:
            for ref in vertex.groups:
                if ref.group == index and ref.weight > 0.2:
                    verts.append(vertex.co.copy())
                    break
        if not verts:
            continue
        out[name] = {
            "count": len(verts),
            "min": [min(co.x for co in verts), min(co.y for co in verts), min(co.z for co in verts)],
            "max": [max(co.x for co in verts), max(co.y for co in verts), max(co.z for co in verts)],
        }
    OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


main()
