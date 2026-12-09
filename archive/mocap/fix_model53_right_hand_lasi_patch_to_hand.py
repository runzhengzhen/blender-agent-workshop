
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_right_hand_lasi_patch_to_hand_report.json'))
MESH_NAME = "Model53_Mesh"
SOURCE_GROUP = "spine"
TARGET_GROUP = "hand.R"


def vertex_weight(obj, vertex_index, group_name):
    group = obj.vertex_groups.get(group_name)
    if not group:
        return 0.0
    for ref in obj.data.vertices[vertex_index].groups:
        if ref.group == group.index:
            return ref.weight
    return 0.0


def current_weights(obj, vertex_index):
    groups_by_index = {group.index: group.name for group in obj.vertex_groups}
    return {groups_by_index[ref.group]: ref.weight for ref in obj.data.vertices[vertex_index].groups}


def in_right_hand_lasi_patch(vertex):
    co = vertex.co
    return 0.22 <= co.x <= 0.33 and 0.33 <= co.y <= 0.43 and -0.02 <= co.z <= 0.09


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    obj = bpy.data.objects[MESH_NAME]
    source = obj.vertex_groups[SOURCE_GROUP]
    target = obj.vertex_groups[TARGET_GROUP]

    fixed = []
    before = {}
    for vertex in obj.data.vertices:
        if not in_right_hand_lasi_patch(vertex):
            continue
        if vertex_weight(obj, vertex.index, SOURCE_GROUP) <= 0.2:
            continue
        before[str(vertex.index)] = current_weights(obj, vertex.index)
        try:
            source.remove([vertex.index])
        except RuntimeError:
            pass
        target.add([vertex.index], 1.0, "REPLACE")
        fixed.append(vertex.index)

    report = {
        "fixed_vertex_count": len(fixed),
        "fixed_vertex_indices_sample": fixed[:160],
        "patch_local_bbox": {
            "x": [0.22, 0.33],
            "y": [0.33, 0.43],
            "z": [-0.02, 0.09],
        },
        "source_group_removed": SOURCE_GROUP,
        "target_group": TARGET_GROUP,
        "before_weights_sample": dict(list(before.items())[:60]),
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    print(json.dumps(report, indent=2))


main()
