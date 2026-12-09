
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
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_shoulder_forearm_weight_fix.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_shoulder_forearm_weight_fix_report.json'))
MESH_NAME = "Model53_Mesh"

FOREARM_HAND = {"forearm.L", "hand.L", "forearm.R", "hand.R"}
ARM_GROUPS = {"upper_arm.L", "forearm.L", "hand.L", "upper_arm.R", "forearm.R", "hand.R"}
TORSO_TARGET = "spine.002"

BOXES = [
    {
        "name": "right_shoulder_forearm_leak",
        "side": "R",
        "x": [0.055, 0.205],
        "y": [0.48, 0.80],
        "z": [-0.09, 0.14],
        "torso_if_x_below": 0.128,
    },
    {
        "name": "left_shoulder_forearm_leak",
        "side": "L",
        "x": [-0.215, -0.015],
        "y": [0.50, 0.84],
        "z": [0.07, 0.32],
        "torso_if_x_above": -0.095,
    },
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


def vertex_weights(obj, vertex):
    by_index = {group.index: group.name for group in obj.vertex_groups}
    return {by_index[ref.group]: ref.weight for ref in vertex.groups if ref.group in by_index}


def remove_groups(obj, vertex_index, names):
    for name in names:
        group = obj.vertex_groups.get(name)
        if group:
            group.remove([vertex_index])


def fix_vertex(obj, vertex, box):
    weights = vertex_weights(obj, vertex)
    if max((weights.get(name, 0.0) for name in FOREARM_HAND), default=0.0) < 0.12:
        return None

    side = box["side"]
    upper_arm = f"upper_arm.{side}"
    target = upper_arm
    if side == "R" and vertex.co.x < box["torso_if_x_below"]:
        target = TORSO_TARGET
    if side == "L" and vertex.co.x > box["torso_if_x_above"]:
        target = TORSO_TARGET

    if target == TORSO_TARGET:
        remove_groups(obj, vertex.index, ARM_GROUPS)
    else:
        remove_groups(obj, vertex.index, {f"forearm.{side}", f"hand.{side}"})

    ensure_group(obj, target).add([vertex.index], 1.0, "REPLACE")
    return target


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    if not BACKUP.exists():
        shutil.copyfile(BLEND, BACKUP)

    obj = bpy.data.objects[MESH_NAME]
    counts = {box["name"]: {"upper_arm": 0, "spine": 0} for box in BOXES}
    touched = set()

    for box in BOXES:
        for vertex in obj.data.vertices:
            if vertex.index in touched or not in_box(vertex.co, box):
                continue
            target = fix_vertex(obj, vertex, box)
            if not target:
                continue
            touched.add(vertex.index)
            key = "spine" if target == TORSO_TARGET else "upper_arm"
            counts[box["name"]][key] += 1

    report = {
        "backup": str(BACKUP),
        "vertices_touched": len(touched),
        "counts": counts,
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    print(json.dumps(report, indent=2))


main()
