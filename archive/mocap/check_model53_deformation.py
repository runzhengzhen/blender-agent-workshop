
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
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
OUT = Path(_bw_path('mocap/output/blender/model53_deformation_check.json'))


TEST_BONES = {
    "spine": (0.0, 0.0, 0.35),
    "spine.003": (0.0, 0.25, 0.0),
    "spine.004": (0.0, 0.25, 0.0),
    "upper_arm.L": (0.0, 0.0, -0.6),
    "forearm.L": (0.0, 0.0, 0.6),
    "hand.L": (0.0, 0.0, 0.45),
    "upper_arm.R": (0.0, 0.0, -0.6),
    "forearm.R": (0.0, 0.0, 0.6),
    "hand.R": (0.0, 0.0, 0.45),
    "thigh.L": (0.0, 0.0, 0.45),
    "shin.L": (0.0, 0.0, -0.45),
    "foot.L": (0.0, 0.0, 0.45),
    "thigh.R": (0.0, 0.0, -0.45),
    "shin.R": (0.0, 0.0, 0.45),
    "foot.R": (0.0, 0.0, -0.45),
    "tail.001": (0.0, 0.0, 0.45),
    "tail.002": (0.0, 0.0, 0.45),
    "tail.003": (0.0, 0.0, 0.45),
    "tail.004": (0.0, 0.0, 0.45),
    "ear.L": (0.0, 0.0, 0.35),
    "ear.R": (0.0, 0.0, -0.35),
}


def evaluated_vertices(mesh, depsgraph):
    evaluated = mesh.evaluated_get(depsgraph)
    data = evaluated.to_mesh()
    try:
        return [evaluated.matrix_world @ vertex.co for vertex in data.vertices]
    finally:
        evaluated.to_mesh_clear()


def max_mean_delta(before, after):
    deltas = [(a - b).length for b, a in zip(before, after)]
    return {
        "max_delta": max(deltas) if deltas else 0.0,
        "mean_delta": sum(deltas) / len(deltas) if deltas else 0.0,
        "moved_vertices": sum(1 for delta in deltas if delta > 0.0005),
        "vertex_count": len(deltas),
    }


def vertex_group_stats(mesh):
    stats = {}
    groups_by_index = {group.index: group.name for group in mesh.vertex_groups}
    for vertex in mesh.data.vertices:
        for group_ref in vertex.groups:
            name = groups_by_index.get(group_ref.group)
            if not name:
                continue
            item = stats.setdefault(name, {"vertices": 0, "weight_sum": 0.0, "max_weight": 0.0})
            item["vertices"] += 1
            item["weight_sum"] += group_ref.weight
            item["max_weight"] = max(item["max_weight"], group_ref.weight)
    return stats


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    armature = bpy.data.objects.get(ARMATURE_NAME)
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    mesh = max(meshes, key=lambda obj: len(obj.data.vertices))
    depsgraph = bpy.context.evaluated_depsgraph_get()

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bpy.ops.pose.select_all(action="DESELECT")
    bpy.context.view_layer.update()
    before = evaluated_vertices(mesh, depsgraph)

    tests = {}
    for bone_name, rotation in TEST_BONES.items():
        bpy.ops.pose.select_all(action="SELECT")
        bpy.ops.pose.rot_clear()
        bpy.ops.pose.select_all(action="DESELECT")
        pose_bone = armature.pose.bones.get(bone_name)
        if not pose_bone:
            tests[bone_name] = {"exists": False}
            continue
        pose_bone.rotation_mode = "XYZ"
        pose_bone.rotation_euler = Euler(rotation, "XYZ")
        bpy.context.view_layer.update()
        after = evaluated_vertices(mesh, depsgraph)
        result = max_mean_delta(before, after)
        result["exists"] = True
        tests[bone_name] = result

    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()

    data = {
        "armature": armature.name if armature else None,
        "mesh": mesh.name,
        "mesh_vertices": len(mesh.data.vertices),
        "armature_modifiers": [
            {"mesh": obj.name, "modifier": mod.name, "object": mod.object.name if mod.object else None}
            for obj in meshes
            for mod in obj.modifiers
            if mod.type == "ARMATURE"
        ],
        "skinned_mesh_count": sum(1 for obj in meshes for mod in obj.modifiers if mod.type == "ARMATURE"),
        "vertex_group_stats": vertex_group_stats(mesh),
        "deformation_tests": tests,
    }
    OUT.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(json.dumps(data, indent=2))


main()
