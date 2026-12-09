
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
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_right_hand_lasi_weight_fix_report.json'))
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
MESH_NAME = "Model53_Mesh"

RIGHT_LIMB_GROUPS = {"upper_arm.R", "forearm.R", "hand.R"}
BODY_FALLBACK_GROUP = "spine"
RIGHT_ARM_DEMO_ROTATIONS = {
    "upper_arm.R": (0.0, 0.0, -0.95),
    "forearm.R": (0.0, 0.0, -0.35325),
    "hand.R": (0.0, 0.0, 0.0),
}


def group_map(obj):
    return {group.name: group for group in obj.vertex_groups}


def vertex_weight(obj, vertex_index, group_name):
    group = obj.vertex_groups.get(group_name)
    if not group:
        return 0.0
    for ref in obj.data.vertices[vertex_index].groups:
        if ref.group == group.index:
            return ref.weight
    return 0.0


def vertex_total_weight(obj, vertex_index):
    return sum(ref.weight for ref in obj.data.vertices[vertex_index].groups)


def edge_stats(coords):
    lengths = []
    for index, co in enumerate(coords):
        for other in coords[index + 1 :]:
            lengths.append((co - other).length)
    longest = max(lengths) if lengths else 0.0
    shortest = min((value for value in lengths if value > 1e-8), default=0.0)
    return longest, longest / max(shortest, 1e-8)


def is_body_side_stray_vertex(obj, vertex_index):
    co = obj.data.vertices[vertex_index].co
    right_weight = sum(vertex_weight(obj, vertex_index, name) for name in RIGHT_LIMB_GROUPS)
    return (
        right_weight > 0.2
        and 0.20 <= co.x <= 0.34
        and 0.32 <= co.y <= 0.43
        and -0.06 <= co.z <= 0.05
    )


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    armature = bpy.data.objects[ARMATURE_NAME]
    mesh_obj = bpy.data.objects[MESH_NAME]
    groups = group_map(mesh_obj)
    fallback = groups[BODY_FALLBACK_GROUP]
    right_groups = [groups[name] for name in RIGHT_LIMB_GROUPS if name in groups]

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
        bad_faces = []
        bad_vertices = set()
        for poly in mesh_obj.data.polygons:
            if poly.index >= len(eval_mesh.polygons):
                continue
            posed_poly = eval_mesh.polygons[poly.index]
            posed_coords = [eval_obj.matrix_world @ eval_mesh.vertices[index].co for index in posed_poly.vertices]
            posed_longest, posed_aspect = edge_stats(posed_coords)
            if posed_longest < 0.18 or posed_aspect < 40:
                continue
            face_bad_vertices = [index for index in poly.vertices if is_body_side_stray_vertex(mesh_obj, index)]
            if not face_bad_vertices:
                continue
            bad_faces.append(poly.index)
            bad_vertices.update(face_bad_vertices)
    finally:
        eval_obj.to_mesh_clear()
        bpy.ops.pose.select_all(action="SELECT")
        bpy.ops.pose.rot_clear()
        bpy.ops.object.mode_set(mode="OBJECT")
        bpy.context.view_layer.update()

    before_weights = {
        str(index): {name: vertex_weight(mesh_obj, index, name) for name in RIGHT_LIMB_GROUPS}
        for index in sorted(bad_vertices)
    }

    for vertex_index in sorted(bad_vertices):
        for group in right_groups:
            try:
                group.remove([vertex_index])
            except RuntimeError:
                pass
        if vertex_total_weight(mesh_obj, vertex_index) < 0.01:
            fallback.add([vertex_index], 1.0, "REPLACE")
        else:
            fallback.add([vertex_index], max(vertex_weight(mesh_obj, vertex_index, BODY_FALLBACK_GROUP), 1.0), "REPLACE")

    report = {
        "bad_face_count": len(bad_faces),
        "fixed_vertex_count": len(bad_vertices),
        "fixed_vertex_indices_sample": sorted(bad_vertices)[:100],
        "body_fallback_group": BODY_FALLBACK_GROUP,
        "removed_groups": sorted(RIGHT_LIMB_GROUPS),
        "before_weights_sample": dict(list(before_weights.items())[:40]),
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    print(json.dumps(report, indent=2))


main()
