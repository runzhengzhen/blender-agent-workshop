
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from collections import Counter
from pathlib import Path

import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUT = Path(_bw_path('mocap/output/blender/model53_shoulder_arm_weight_faces.json'))
MESH_NAME = "Model53_Mesh"
ARM_GROUPS = {"upper_arm.L", "forearm.L", "hand.L", "upper_arm.R", "forearm.R", "hand.R"}
TORSO_GROUPS = {"spine", "spine.001", "spine.002", "spine.003", "spine.004"}

BOXES = {
    "right_armpit_torso_edge": {"x": [0.06, 0.19], "y": [0.48, 0.78], "z": [-0.08, 0.12]},
    "left_armpit_torso_edge": {"x": [-0.20, -0.02], "y": [0.50, 0.82], "z": [0.08, 0.30]},
    "right_outer_shoulder_sheet": {"x": [0.10, 0.24], "y": [0.54, 0.78], "z": [-0.08, 0.05]},
    "left_outer_shoulder_sheet": {"x": [-0.24, -0.04], "y": [0.58, 0.82], "z": [0.14, 0.32]},
}


def in_box(co, box):
    return (
        box["x"][0] <= co.x <= box["x"][1]
        and box["y"][0] <= co.y <= box["y"][1]
        and box["z"][0] <= co.z <= box["z"][1]
    )


def vertex_weights(obj, vertex_index):
    by_index = {group.index: group.name for group in obj.vertex_groups}
    weights = {}
    for ref in obj.data.vertices[vertex_index].groups:
        name = by_index.get(ref.group)
        if name:
            weights[name] = ref.weight
    return weights


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    obj = bpy.data.objects[MESH_NAME]
    mesh = obj.data
    result = {}
    for label, box in BOXES.items():
        faces = []
        group_counts = Counter()
        for poly in mesh.polygons:
            if not in_box(poly.center, box):
                continue
            arm_weight = 0.0
            torso_weight = 0.0
            groups = Counter()
            for vertex_index in poly.vertices:
                weights = vertex_weights(obj, vertex_index)
                for name, weight in weights.items():
                    if weight <= 0.02:
                        continue
                    if name in ARM_GROUPS or name in TORSO_GROUPS:
                        groups[name] += 1
                    if name in ARM_GROUPS:
                        arm_weight = max(arm_weight, weight)
                    if name in TORSO_GROUPS:
                        torso_weight = max(torso_weight, weight)

            if arm_weight < 0.18:
                continue
            for name in groups:
                group_counts[name] += 1
            if len(faces) < 80:
                faces.append(
                    {
                        "face": poly.index,
                        "center": [poly.center.x, poly.center.y, poly.center.z],
                        "normal": [poly.normal.x, poly.normal.y, poly.normal.z],
                        "area": poly.area,
                        "arm_weight": arm_weight,
                        "torso_weight": torso_weight,
                        "groups": dict(groups),
                    }
                )

        result[label] = {
            "box": box,
            "candidate_face_count": sum(1 for poly in mesh.polygons if in_box(poly.center, box)),
            "arm_weight_sample_count": len(faces),
            "group_counts": dict(group_counts),
            "samples": faces,
        }

    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


main()
