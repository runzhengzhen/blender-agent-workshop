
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
OUT = Path(_bw_path('mocap/output/blender/model53_shoulder_lasi_delete_probe.json'))
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
MESH_NAME = "Model53_Mesh"
GROUPS = {"spine", "spine.002", "spine.003", "spine.004", "upper_arm.L", "forearm.L", "hand.L", "upper_arm.R", "forearm.R", "hand.R"}

TEST_POSES = [
    {"upper_arm.L": (0, 0, 1.0), "forearm.L": (0, 0, 0.12), "upper_arm.R": (0, 0, 1.0), "forearm.R": (0, 0, -0.12)},
    {"upper_arm.L": (0, 0, -1.0), "forearm.L": (0, 0, 0.34), "upper_arm.R": (0, 0, 1.0), "forearm.R": (0, 0, -0.12)},
    {"upper_arm.L": (0, 0, 1.0), "forearm.L": (0, 0, 0.12), "upper_arm.R": (0, 0, -1.0), "forearm.R": (0, 0, -0.34)},
]


def edge_stats(coords):
    lengths = []
    for index, co in enumerate(coords):
        for other in coords[index + 1:]:
            lengths.append((co - other).length)
    longest = max(lengths) if lengths else 0.0
    shortest = min((value for value in lengths if value > 1e-8), default=0.0)
    return longest, longest / max(shortest, 1e-8)


def vertex_group_names(obj, vertex_index):
    by_index = {group.index: group.name for group in obj.vertex_groups}
    return {
        by_index[ref.group]
        for ref in obj.data.vertices[vertex_index].groups
        if ref.group in by_index and by_index[ref.group] in GROUPS and ref.weight > 0.2
    }


def apply_pose(armature, rotations):
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bpy.ops.pose.select_all(action="DESELECT")
    for name, rotation in rotations.items():
        bone = armature.pose.bones.get(name)
        if bone:
            bone.rotation_mode = "XYZ"
            bone.rotation_euler = Euler(rotation, "XYZ")
    bpy.context.view_layer.update()


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    armature = bpy.data.objects[ARMATURE_NAME]
    obj = bpy.data.objects[MESH_NAME]
    depsgraph = bpy.context.evaluated_depsgraph_get()

    candidates = {}
    for rotations in TEST_POSES:
        apply_pose(armature, rotations)
        eval_obj = obj.evaluated_get(depsgraph)
        eval_mesh = eval_obj.to_mesh()
        try:
            for poly in obj.data.polygons:
                posed_poly = eval_mesh.polygons[poly.index]
                posed_coords = [eval_obj.matrix_world @ eval_mesh.vertices[index].co for index in posed_poly.vertices]
                posed_long, posed_aspect = edge_stats(posed_coords)
                rest_coords = [obj.matrix_world @ obj.data.vertices[index].co for index in poly.vertices]
                rest_long, rest_aspect = edge_stats(rest_coords)
                if max(posed_long, rest_long) < 0.11 or max(posed_aspect, rest_aspect) < 30:
                    continue
                groups = set()
                for vertex_index in poly.vertices:
                    groups.update(vertex_group_names(obj, vertex_index))
                if not groups.intersection({"upper_arm.L", "forearm.L", "hand.L", "upper_arm.R", "forearm.R", "hand.R"}):
                    continue
                candidates[poly.index] = {
                    "face": poly.index,
                    "vertices": list(poly.vertices),
                    "groups": sorted(groups),
                    "rest_long": rest_long,
                    "rest_aspect": rest_aspect,
                    "posed_long": posed_long,
                    "posed_aspect": posed_aspect,
                    "center": list(poly.center),
                }
        finally:
            eval_obj.to_mesh_clear()

    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bpy.ops.object.mode_set(mode="OBJECT")
    top = sorted(candidates.values(), key=lambda item: max(item["posed_long"], item["rest_long"]), reverse=True)
    data = {"candidate_count": len(candidates), "top": top}
    OUT.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(json.dumps(data, indent=2))


main()
