
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import shutil
from pathlib import Path

import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_shoulder_leak_to_spine.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_shoulder_leak_to_spine_report.json'))
MESH_NAME = "Model53_Mesh"
TARGET = "spine.002"
LEAK_GROUPS = {"upper_arm.L", "forearm.L", "hand.L", "upper_arm.R", "forearm.R", "hand.R"}

BOXES = [
    {"name": "right_body_shoulder_sheet", "x": [0.055, 0.195], "y": [0.48, 0.80], "z": [-0.09, 0.14]},
    {"name": "left_body_shoulder_sheet", "x": [-0.215, -0.015], "y": [0.50, 0.84], "z": [0.07, 0.32]},
]


def in_box(co, box):
    return (
        box["x"][0] <= co.x <= box["x"][1]
        and box["y"][0] <= co.y <= box["y"][1]
        and box["z"][0] <= co.z <= box["z"][1]
    )


def ensure_group(obj, name):
    group = obj.vertex_groups.get(name)
    if not group:
        group = obj.vertex_groups.new(name=name)
    return group


def has_leak_weight(obj, vertex):
    by_index = {group.index: group.name for group in obj.vertex_groups}
    for ref in vertex.groups:
        name = by_index.get(ref.group)
        if name in LEAK_GROUPS and ref.weight > 0.08:
            return True
    return False


def remove_groups(obj, vertex_index, names):
    for name in names:
        group = obj.vertex_groups.get(name)
        if group:
            group.remove([vertex_index])


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    if not BACKUP.exists():
        shutil.copyfile(BLEND, BACKUP)

    obj = bpy.data.objects[MESH_NAME]
    target_group = ensure_group(obj, TARGET)
    touched = set()
    counts = {box["name"]: 0 for box in BOXES}

    for box in BOXES:
        for vertex in obj.data.vertices:
            if vertex.index in touched or not in_box(vertex.co, box) or not has_leak_weight(obj, vertex):
                continue
            remove_groups(obj, vertex.index, LEAK_GROUPS)
            target_group.add([vertex.index], 1.0, "REPLACE")
            touched.add(vertex.index)
            counts[box["name"]] += 1

    report = {
        "backup": str(BACKUP),
        "target": TARGET,
        "vertices_touched": len(touched),
        "counts": counts,
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    print(json.dumps(report, indent=2))


main()
