
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from collections import Counter
from pathlib import Path

import bpy
from mathutils import Euler


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_shoulder_lasi_mixed_weight_fix_report.json'))
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
MESH_NAME = "Model53_Mesh"

SOURCE_GROUPS = {"spine", "spine.002", "spine.003", "spine.004"}
LIMB_GROUPS = {"upper_arm.L", "forearm.L", "hand.L", "upper_arm.R", "forearm.R", "hand.R"}

TEST_POSES = [
    {
        "name": "both_arms_down",
        "rotations": {
            "upper_arm.L": (0.0, 0.0, 1.0),
            "forearm.L": (0.0, 0.0, 0.12),
            "upper_arm.R": (0.0, 0.0, 1.0),
            "forearm.R": (0.0, 0.0, -0.12),
        },
    },
    {
        "name": "screen_right_arm_up",
        "rotations": {
            "upper_arm.L": (0.0, 0.0, -1.0),
            "forearm.L": (0.0, 0.0, 0.34),
            "upper_arm.R": (0.0, 0.0, 1.0),
            "forearm.R": (0.0, 0.0, -0.12),
        },
    },
    {
        "name": "screen_left_arm_up",
        "rotations": {
            "upper_arm.L": (0.0, 0.0, 1.0),
            "forearm.L": (0.0, 0.0, 0.12),
            "upper_arm.R": (0.0, 0.0, -1.0),
            "forearm.R": (0.0, 0.0, -0.34),
        },
    },
]


def vertex_weights(obj, vertex_index):
    by_index = {group.index: group.name for group in obj.vertex_groups}
    return {by_index[ref.group]: ref.weight for ref in obj.data.vertices[vertex_index].groups if ref.group in by_index}


def top_group(obj, vertex_index, allowed):
    weights = vertex_weights(obj, vertex_index)
    best_name = None
    best_weight = 0.0
    for name, weight in weights.items():
        if name in allowed and weight > best_weight:
            best_name = name
            best_weight = weight
    return best_name, best_weight


def edge_stats(coords):
    lengths = []
    for index, co in enumerate(coords):
        for other in coords[index + 1 :]:
            lengths.append((co - other).length)
    longest = max(lengths) if lengths else 0.0
    shortest = min((value for value in lengths if value > 1e-8), default=0.0)
    return longest, longest / max(shortest, 1e-8)


def apply_pose(armature, rotations):
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bpy.ops.pose.select_all(action="DESELECT")
    for bone_name, rotation in rotations.items():
        bone = armature.pose.bones.get(bone_name)
        if not bone:
            continue
        bone.rotation_mode = "XYZ"
        bone.rotation_euler = Euler(rotation, "XYZ")
    bpy.context.view_layer.update()


def clear_pose(armature):
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    armature = bpy.data.objects[ARMATURE_NAME]
    obj = bpy.data.objects[MESH_NAME]
    depsgraph = bpy.context.evaluated_depsgraph_get()

    fixes = {}
    candidate_faces = []

    for test_pose in TEST_POSES:
        apply_pose(armature, test_pose["rotations"])
        eval_obj = obj.evaluated_get(depsgraph)
        eval_mesh = eval_obj.to_mesh()
        try:
            for poly in obj.data.polygons:
                if poly.index >= len(eval_mesh.polygons):
                    continue
                posed_poly = eval_mesh.polygons[poly.index]
                posed_coords = [eval_obj.matrix_world @ eval_mesh.vertices[index].co for index in posed_poly.vertices]
                longest, aspect = edge_stats(posed_coords)
                if longest < 0.12 or aspect < 35:
                    continue

                source_vertices = []
                limb_votes = []
                for vertex_index in poly.vertices:
                    source_name, source_weight = top_group(obj, vertex_index, SOURCE_GROUPS)
                    limb_name, limb_weight = top_group(obj, vertex_index, LIMB_GROUPS)
                    if source_name and source_weight > 0.2 and not limb_name:
                        source_vertices.append(vertex_index)
                    if limb_name and limb_weight > 0.2:
                        limb_votes.append(limb_name)

                if not source_vertices or not limb_votes:
                    continue

                target, _ = Counter(limb_votes).most_common(1)[0]
                for vertex_index in source_vertices:
                    fixes.setdefault(vertex_index, target)
                candidate_faces.append(
                    {
                        "pose": test_pose["name"],
                        "face": poly.index,
                        "longest": longest,
                        "aspect": aspect,
                        "target": target,
                        "source_vertices": source_vertices,
                        "vertices": list(poly.vertices),
                    }
                )
        finally:
            eval_obj.to_mesh_clear()

    clear_pose(armature)

    before = {str(index): vertex_weights(obj, index) for index in sorted(fixes)}
    for vertex_index, target_name in sorted(fixes.items()):
        for source_name in SOURCE_GROUPS:
            group = obj.vertex_groups.get(source_name)
            if not group:
                continue
            try:
                group.remove([vertex_index])
            except RuntimeError:
                pass
        obj.vertex_groups[target_name].add([vertex_index], 1.0, "REPLACE")

    report = {
        "candidate_face_count": len(candidate_faces),
        "fixed_vertex_count": len(fixes),
        "target_counts": Counter(fixes.values()),
        "fixed_vertex_indices_sample": sorted(fixes)[:160],
        "candidate_faces_sample": sorted(candidate_faces, key=lambda item: item["longest"], reverse=True)[:80],
        "before_weights_sample": dict(list(before.items())[:80]),
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    print(json.dumps(report, indent=2))


main()
