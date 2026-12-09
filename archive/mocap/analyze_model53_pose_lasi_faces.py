
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy
from mathutils import Euler, Vector


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
MESH_NAME = "Model53_Mesh"
OUT = Path(_bw_path('mocap/output/blender/model53_pose_lasi_face_candidates.json'))


RIGHT_ARM_DEMO_ROTATIONS = {
    "upper_arm.R": (0.0, 0.0, -0.95),
    "forearm.R": (0.0, 0.0, -0.35325),
    "hand.R": (0.0, 0.0, 0.0),
}

RIGHT_GROUPS = {"upper_arm.R", "forearm.R", "hand.R"}


def edge_stats(coords):
    lengths = []
    for index, co in enumerate(coords):
        for other in coords[index + 1 :]:
            lengths.append((co - other).length)
    longest = max(lengths) if lengths else 0.0
    shortest = min((value for value in lengths if value > 1e-8), default=0.0)
    aspect = longest / max(shortest, 1e-8)
    return longest, shortest, aspect


def vertex_weights(obj, vertex_index):
    groups_by_index = {group.index: group.name for group in obj.vertex_groups}
    result = {}
    vertex = obj.data.vertices[vertex_index]
    for ref in vertex.groups:
        name = groups_by_index.get(ref.group)
        if name:
            result[name] = ref.weight
    return result


def right_weight(obj, vertex_index):
    weights = vertex_weights(obj, vertex_index)
    return sum(weights.get(name, 0.0) for name in RIGHT_GROUPS)


def world_polygon_centers(mesh_obj, eval_mesh_obj, eval_mesh_data):
    original_centers = []
    posed_centers = []
    for poly in mesh_obj.data.polygons:
        original_centers.append(mesh_obj.matrix_world @ poly.center)
    for poly in eval_mesh_data.polygons:
        posed_centers.append(eval_mesh_obj.matrix_world @ poly.center)
    return original_centers, posed_centers


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    armature = bpy.data.objects[ARMATURE_NAME]
    mesh_obj = bpy.data.objects[MESH_NAME]

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bpy.ops.pose.select_all(action="DESELECT")
    for bone_name, rotation in RIGHT_ARM_DEMO_ROTATIONS.items():
        bone = armature.pose.bones.get(bone_name)
        if not bone:
            continue
        bone.rotation_mode = "XYZ"
        bone.rotation_euler = Euler(rotation, "XYZ")

    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = mesh_obj.evaluated_get(depsgraph)
    eval_mesh = eval_obj.to_mesh()

    try:
        rest_centers, posed_centers = world_polygon_centers(mesh_obj, eval_obj, eval_mesh)
        candidates = []
        for poly in mesh_obj.data.polygons:
            if poly.index >= len(eval_mesh.polygons):
                continue
            rest_coords = [mesh_obj.matrix_world @ mesh_obj.data.vertices[index].co for index in poly.vertices]
            posed_poly = eval_mesh.polygons[poly.index]
            posed_coords = [eval_obj.matrix_world @ eval_mesh.vertices[index].co for index in posed_poly.vertices]
            rest_long, rest_short, rest_aspect = edge_stats(rest_coords)
            posed_long, posed_short, posed_aspect = edge_stats(posed_coords)
            weights = [right_weight(mesh_obj, index) for index in poly.vertices]
            avg_weight = sum(weights) / len(weights)
            max_weight = max(weights)
            posed_center = posed_centers[poly.index]
            rest_center = rest_centers[poly.index]
            delta = (posed_center - rest_center).length

            if max_weight < 0.2:
                continue
            if posed_long < 0.18 and posed_aspect < 12:
                continue

            candidates.append(
                {
                    "face": poly.index,
                    "vertices": list(poly.vertices),
                    "rest_center": [rest_center.x, rest_center.y, rest_center.z],
                    "posed_center": [posed_center.x, posed_center.y, posed_center.z],
                    "center_delta": delta,
                    "rest_longest_edge": rest_long,
                    "posed_longest_edge": posed_long,
                    "rest_aspect": rest_aspect,
                    "posed_aspect": posed_aspect,
                    "avg_right_weight": avg_weight,
                    "max_right_weight": max_weight,
                    "weights": [vertex_weights(mesh_obj, index) for index in poly.vertices],
                }
            )

        candidates.sort(
            key=lambda item: (
                item["posed_longest_edge"],
                item["posed_aspect"],
                item["avg_right_weight"],
            ),
            reverse=True,
        )
        OUT.write_text(json.dumps({"count": len(candidates), "top": candidates[:250]}, indent=2), encoding="utf-8")
        print(json.dumps({"count": len(candidates), "top": candidates[:40]}, indent=2))
    finally:
        eval_obj.to_mesh_clear()
        bpy.ops.pose.select_all(action="SELECT")
        bpy.ops.pose.rot_clear()
        bpy.ops.object.mode_set(mode="OBJECT")


main()
