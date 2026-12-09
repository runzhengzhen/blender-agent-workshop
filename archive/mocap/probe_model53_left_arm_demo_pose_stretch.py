
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy
from mathutils import Euler


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_arm_demo_pose_stretch_report.json'))
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
MESH_NAME = "Model53_Mesh"

POSE = {
    "shoulder.L": (0.018, -0.045, -0.221),
    "upper_arm.L": (0.106, -0.049, -1.72),
    "forearm.L": (0.0, 0.0, 0.303),
    "hand.L": (0.0, 0.0, 0.094),
}
ARM_GROUPS = {"shoulder.L", "upper_arm.L", "forearm.L", "hand.L"}
TORSO_GROUPS = {"spine", "spine.001", "spine.002", "spine.003"}


def reset_pose(armature):
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bpy.ops.pose.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")


def apply_pose(armature):
    reset_pose(armature)
    bpy.ops.object.mode_set(mode="POSE")
    for name, rotation in POSE.items():
        bone = armature.pose.bones.get(name)
        if not bone:
            continue
        bone.rotation_mode = "XYZ"
        bone.rotation_euler = Euler(rotation, "XYZ")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def face_weight_sum(obj, poly, group_names):
    indices = {group.index for group in obj.vertex_groups if group.name in group_names}
    total = 0.0
    for vertex_index in poly.vertices:
        for ref in obj.data.vertices[vertex_index].groups:
            if ref.group in indices:
                total += ref.weight
    return total / max(len(poly.vertices), 1)


def edge_stats(coords):
    lengths = []
    for index, co in enumerate(coords):
        for other in coords[index + 1 :]:
            lengths.append((co - other).length)
    if not lengths:
        return 0.0, 0.0
    longest = max(lengths)
    shortest = min((value for value in lengths if value > 1e-8), default=longest)
    return longest, longest / max(shortest, 1e-8)


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    armature = bpy.data.objects[ARMATURE_NAME]
    obj = bpy.data.objects[MESH_NAME]
    apply_pose(armature)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    mesh = eval_obj.to_mesh()
    try:
        eval_vertices = [vertex.co.copy() for vertex in mesh.vertices]
        items = []
        for poly in obj.data.polygons:
            rest_center = poly.center
            if not (-0.30 <= rest_center.x <= -0.02 and 0.50 <= rest_center.y <= 0.82 and -0.06 <= rest_center.z <= 0.22):
                continue
            coords = [eval_vertices[index] for index in poly.vertices]
            posed_center = sum(coords, coords[0] * 0.0) / len(coords)
            if not (-0.35 <= posed_center.x <= 0.08 and 0.40 <= posed_center.y <= 0.90 and -0.16 <= posed_center.z <= 0.30):
                continue
            longest, aspect = edge_stats(coords)
            arm = face_weight_sum(obj, poly, ARM_GROUPS)
            torso = face_weight_sum(obj, poly, TORSO_GROUPS)
            if arm < 0.05 and torso < 0.05:
                continue
            if longest < 0.0025 and aspect < 3.0:
                continue
            items.append(
                {
                    "face": poly.index,
                    "rest_center": [rest_center.x, rest_center.y, rest_center.z],
                    "posed_center": [posed_center.x, posed_center.y, posed_center.z],
                    "longest": longest,
                    "aspect": aspect,
                    "area": poly.area,
                    "arm_weight": arm,
                    "torso_weight": torso,
                    "vertices": list(poly.vertices),
                }
            )
        items.sort(key=lambda item: (item["longest"], item["aspect"]), reverse=True)
    finally:
        eval_obj.to_mesh_clear()
        reset_pose(armature)

    report = {
        "candidate_count": len(items),
        "top": [
            {
                **item,
                "rest_center": [round(v, 6) for v in item["rest_center"]],
                "posed_center": [round(v, 6) for v in item["posed_center"]],
                "longest": round(item["longest"], 6),
                "aspect": round(item["aspect"], 3),
                "area": round(item["area"], 8),
                "arm_weight": round(item["arm_weight"], 4),
                "torso_weight": round(item["torso_weight"], 4),
            }
            for item in items[:200]
        ],
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


main()
