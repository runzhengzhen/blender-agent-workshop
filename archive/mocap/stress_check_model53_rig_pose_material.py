
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import math
from pathlib import Path

import bpy
from mathutils import Euler, Vector


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUT = Path(_bw_path('mocap/output/blender/model53_rig_stress_check.json'))
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
MESH_NAME = "Model53_Mesh"

PRIMARY_BONES = {
    "spine": (0.35, 0.0, 0.35),
    "spine.001": (0.35, 0.0, 0.25),
    "spine.002": (0.35, 0.25, 0.25),
    "spine.003": (0.45, 0.55, 0.35),
    "spine.004": (0.45, 0.60, 0.35),
    "upper_arm.L": (0.18, 0.20, -0.85),
    "forearm.L": (0.0, 0.0, 0.72),
    "hand.L": (0.0, 0.0, 0.55),
    "upper_arm.R": (0.18, -0.20, 0.85),
    "forearm.R": (0.0, 0.0, -0.72),
    "hand.R": (0.0, 0.0, -0.55),
    "thigh.L": (0.0, 0.0, 0.62),
    "shin.L": (0.0, 0.0, -0.62),
    "foot.L": (0.0, 0.0, 0.45),
    "thigh.R": (0.0, 0.0, -0.62),
    "shin.R": (0.0, 0.0, 0.62),
    "foot.R": (0.0, 0.0, -0.45),
    "tail.001": (0.0, 0.0, 0.58),
    "tail.002": (0.0, 0.0, 0.65),
    "tail.003": (0.0, 0.0, 0.70),
    "tail.004": (0.0, 0.0, 0.75),
    "ear.L": (0.0, 0.0, 0.45),
    "ear.R": (0.0, 0.0, -0.45),
}

POSES = {
    "left_arm_down": {
        "upper_arm.R": (0.0, 0.0, 0.95),
        "forearm.R": (0.0, 0.0, -0.18),
    },
    "right_arm_up": {
        "upper_arm.L": (0.0, 0.0, -0.82),
        "forearm.L": (0.0, 0.0, 0.48),
        "hand.L": (0.0, 0.0, 0.12),
    },
    "both_arms_wide": {
        "upper_arm.L": (-0.08, 0.14, -0.72),
        "forearm.L": (0.0, 0.0, 0.42),
        "upper_arm.R": (0.08, -0.14, 0.72),
        "forearm.R": (0.0, 0.0, -0.42),
    },
    "squat_legs": {
        "spine": (0.22, 0.0, 0.0),
        "thigh.L": (0.0, 0.0, 0.58),
        "shin.L": (0.0, 0.0, -0.62),
        "foot.L": (0.0, 0.0, 0.30),
        "thigh.R": (0.0, 0.0, -0.58),
        "shin.R": (0.0, 0.0, 0.62),
        "foot.R": (0.0, 0.0, -0.30),
    },
    "head_neck_turn": {
        "spine.003": (0.18, 0.45, 0.24),
        "spine.004": (0.22, 0.62, 0.28),
    },
    "tail_swing": {
        "tail.001": (0.0, 0.0, 0.32),
        "tail.002": (0.0, 0.0, 0.48),
        "tail.003": (0.0, 0.0, 0.58),
        "tail.004": (0.0, 0.0, 0.68),
    },
}


def evaluated_mesh_data(obj, depsgraph):
    eval_obj = obj.evaluated_get(depsgraph)
    mesh = eval_obj.to_mesh()
    try:
        vertices = [eval_obj.matrix_world @ vertex.co for vertex in mesh.vertices]
        polygons = [
            {
                "index": poly.index,
                "vertices": list(poly.vertices),
                "center": eval_obj.matrix_world @ poly.center,
            }
            for poly in mesh.polygons
        ]
        return vertices, polygons
    finally:
        eval_obj.to_mesh_clear()


def reset_pose(armature):
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bpy.ops.pose.select_all(action="DESELECT")
    bpy.context.view_layer.update()


def apply_pose(armature, rotations):
    reset_pose(armature)
    for name, rotation in rotations.items():
        bone = armature.pose.bones.get(name)
        if not bone:
            continue
        bone.rotation_mode = "XYZ"
        bone.rotation_euler = Euler(rotation, "XYZ")
    bpy.context.view_layer.update()


def delta_stats(before, after):
    deltas = [(a - b).length for b, a in zip(before, after)]
    return {
        "max_delta": max(deltas) if deltas else 0.0,
        "mean_delta": sum(deltas) / len(deltas) if deltas else 0.0,
        "moved_vertices": sum(1 for delta in deltas if delta > 0.0005),
    }


def edge_stats(coords):
    lengths = []
    for index, co in enumerate(coords):
        for other in coords[index + 1:]:
            lengths.append((co - other).length)
    longest = max(lengths) if lengths else 0.0
    shortest = min((value for value in lengths if value > 1e-8), default=0.0)
    return longest, longest / max(shortest, 1e-8)


def face_artifacts(vertices, polygons, limit=20):
    count = 0
    samples = []
    for poly in polygons:
        coords = [vertices[index] for index in poly["vertices"]]
        longest, aspect = edge_stats(coords)
        if longest < 0.20 or aspect < 70:
            continue
        count += 1
        if len(samples) < limit:
            samples.append(
                {
                    "face": poly["index"],
                    "longest_edge": longest,
                    "aspect": aspect,
                    "center": [poly["center"].x, poly["center"].y, poly["center"].z],
                }
            )
    return {"count": count, "samples": samples}


def vertex_group_stats(obj):
    groups_by_index = {group.index: group.name for group in obj.vertex_groups}
    stats = {}
    for vertex in obj.data.vertices:
        for ref in vertex.groups:
            name = groups_by_index.get(ref.group)
            if not name:
                continue
            item = stats.setdefault(name, {"vertices": 0, "weight_sum": 0.0, "max_weight": 0.0})
            item["vertices"] += 1
            item["weight_sum"] += ref.weight
            item["max_weight"] = max(item["max_weight"], ref.weight)
    return stats


def material_report():
    result = []
    issues = []
    for material in bpy.data.materials:
        item = {"material": material.name, "uses_nodes": material.use_nodes, "images": []}
        if material.use_nodes and material.node_tree:
            for node in material.node_tree.nodes:
                if node.bl_idname != "ShaderNodeTexImage":
                    continue
                image = node.image
                links = []
                for output in node.outputs:
                    for link in output.links:
                        links.append({"from": output.name, "to_node": link.to_node.name, "to": link.to_socket.name})
                image_exists = bool(image and (image.packed_file or (image.filepath and Path(bpy.path.abspath(image.filepath)).exists())))
                item["images"].append(
                    {
                        "node": node.name,
                        "label": node.label,
                        "image": image.name if image else None,
                        "image_exists_or_packed": image_exists,
                        "links": links,
                    }
                )
                if not image_exists:
                    issues.append(f"{material.name}:{node.name} missing image")
        result.append(item)
    return result, issues


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    armature = bpy.data.objects[ARMATURE_NAME]
    obj = bpy.data.objects[MESH_NAME]
    depsgraph = bpy.context.evaluated_depsgraph_get()
    reset_pose(armature)
    before_vertices, before_polygons = evaluated_mesh_data(obj, depsgraph)

    group_stats = vertex_group_stats(obj)
    bone_tests = {}
    blocking = []
    for name, rotation in PRIMARY_BONES.items():
        exists = bool(armature.pose.bones.get(name))
        has_weights = group_stats.get(name, {}).get("vertices", 0) > 0
        if not exists:
            bone_tests[name] = {"exists": False, "has_weights": has_weights}
            blocking.append(f"{name} bone missing")
            continue
        apply_pose(armature, {name: rotation})
        after_vertices, after_polygons = evaluated_mesh_data(obj, depsgraph)
        stats = delta_stats(before_vertices, after_vertices)
        artifacts = face_artifacts(after_vertices, after_polygons, limit=6)
        real_deform = stats["max_delta"] > 0.006 and stats["moved_vertices"] > 20
        bone_tests[name] = {
            "exists": True,
            "has_weights": has_weights,
            "real_deform": real_deform,
            **stats,
            "artifact_count": artifacts["count"],
            "artifact_samples": artifacts["samples"],
        }
        if not real_deform:
            blocking.append(f"{name} does not visibly deform mesh")
        if artifacts["count"] > 0:
            blocking.append(f"{name} creates {artifacts['count']} long thin stretched faces")

    pose_tests = {}
    for pose_name, rotations in POSES.items():
        apply_pose(armature, rotations)
        after_vertices, after_polygons = evaluated_mesh_data(obj, depsgraph)
        stats = delta_stats(before_vertices, after_vertices)
        artifacts = face_artifacts(after_vertices, after_polygons)
        pose_tests[pose_name] = {**stats, "artifact_count": artifacts["count"], "artifact_samples": artifacts["samples"]}
        if artifacts["count"] > 0:
            blocking.append(f"{pose_name} creates {artifacts['count']} long thin stretched faces")

    reset_pose(armature)
    bpy.ops.object.mode_set(mode="OBJECT")
    materials, material_issues = material_report()
    blocking.extend(material_issues)

    data = {
        "blend": str(BLEND),
        "armature": ARMATURE_NAME,
        "mesh": MESH_NAME,
        "mesh_vertices": len(obj.data.vertices),
        "mesh_faces": len(obj.data.polygons),
        "primary_bone_count": len(PRIMARY_BONES),
        "bone_tests": bone_tests,
        "pose_tests": pose_tests,
        "materials": materials,
        "blocking_issues": blocking,
        "status": "PASS" if not blocking else "FAIL",
    }
    OUT.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(json.dumps(data, indent=2))


main()
