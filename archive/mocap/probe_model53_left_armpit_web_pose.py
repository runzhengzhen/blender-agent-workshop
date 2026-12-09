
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
OUT = Path(_bw_path('mocap/output/blender/model53_left_armpit_web_pose_report.json'))
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
MESH_NAME = "Model53_Mesh"


POSE = {
    "shoulder.L": (0.0, -0.042, -0.212),
    "upper_arm.L": (0.049, -0.035, -1.72),
    "forearm.L": (0.0, 0.0, 0.286),
    "hand.L": (0.0, 0.0, 0.06),
}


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
    group_indices = {group.index for group in obj.vertex_groups if group.name in group_names}
    total = 0.0
    count = 0
    for vertex_index in poly.vertices:
        vertex = obj.data.vertices[vertex_index]
        for ref in vertex.groups:
            if ref.group in group_indices:
                total += ref.weight
        count += 1
    return total / max(count, 1)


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
        eval_vertices = [eval_obj.matrix_world @ vertex.co for vertex in mesh.vertices]
        candidates = []
        for poly in obj.data.polygons:
            rest_center = obj.matrix_world @ poly.center
            if not (-0.32 <= rest_center.x <= 0.08 and 0.42 <= rest_center.y <= 0.84 and -0.14 <= rest_center.z <= 0.28):
                continue
            coords = [eval_vertices[index] for index in poly.vertices]
            posed_center = sum(coords, coords[0] * 0.0) / len(coords)
            longest, aspect = edge_stats(coords)
            arm_weight = face_weight_sum(obj, poly, {"shoulder.L", "upper_arm.L", "forearm.L", "hand.L"})
            torso_weight = face_weight_sum(obj, poly, {"spine", "spine.001", "spine.002", "spine.003"})
            mixed = min(arm_weight, torso_weight)
            if longest >= 0.006 and (aspect >= 2.4 or mixed >= 0.015):
                candidates.append(
                    {
                        "face": poly.index,
                        "rest_center": [rest_center.x, rest_center.y, rest_center.z],
                        "posed_center": [posed_center.x, posed_center.y, posed_center.z],
                        "longest": longest,
                        "aspect": aspect,
                        "area": poly.area,
                        "arm_weight": arm_weight,
                        "torso_weight": torso_weight,
                        "mixed": mixed,
                        "vertices": list(poly.vertices),
                    }
                )
        candidates.sort(key=lambda item: (item["mixed"], item["longest"], item["aspect"]), reverse=True)
    finally:
        eval_obj.to_mesh_clear()
        reset_pose(armature)

    report = {
        "candidate_count": len(candidates),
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
                "mixed": round(item["mixed"], 4),
            }
            for item in candidates[:120]
        ],
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


main()
