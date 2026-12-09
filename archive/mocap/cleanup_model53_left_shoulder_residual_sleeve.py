
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import shutil
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_shoulder_residual_sleeve_cleanup.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_shoulder_residual_sleeve_cleanup_report.json'))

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
    bpy.context.view_layer.update()


def apply_pose(armature):
    reset_pose(armature)
    bpy.ops.object.mode_set(mode="POSE")
    for name, rotation in POSE.items():
        bone = armature.pose.bones.get(name)
        if bone:
            bone.rotation_mode = "XYZ"
            bone.rotation_euler = Euler(rotation, "XYZ")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def face_weight_average(obj, poly, names):
    indices = {group.index for group in obj.vertex_groups if group.name in names}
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


def collect_residual_faces(obj, armature):
    apply_pose(armature)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    mesh = eval_obj.to_mesh()
    selected = set()
    samples = []
    try:
        eval_vertices = [vertex.co.copy() for vertex in mesh.vertices]
        for poly in obj.data.polygons:
            c = poly.center
            in_upper_sleeve = -0.168 <= c.x <= -0.145 and 0.560 <= c.y <= 0.675 and -0.012 <= c.z <= 0.140
            in_outer_sleeve = -0.235 <= c.x <= -0.205 and 0.615 <= c.y <= 0.725 and -0.008 <= c.z <= 0.070
            if not (in_upper_sleeve or in_outer_sleeve):
                continue
            coords = [eval_vertices[index] for index in poly.vertices]
            longest, aspect = edge_stats(coords)
            arm = face_weight_average(obj, poly, ARM_GROUPS)
            torso = face_weight_average(obj, poly, TORSO_GROUPS)
            mixed = min(arm, torso)
            is_thin_old_sleeve = poly.area <= 0.000006 and longest >= 0.045 and aspect >= 18.0 and mixed >= 0.05
            is_lower_root_shard = c.z < 0.010 and longest >= 0.11 and mixed >= 0.05
            if not (is_thin_old_sleeve or is_lower_root_shard):
                continue
            selected.add(poly.index)
            if len(samples) < 100:
                samples.append(
                    {
                        "face": poly.index,
                        "center": [round(value, 6) for value in c],
                        "longest": round(longest, 6),
                        "aspect": round(aspect, 3),
                        "area": round(poly.area, 8),
                        "arm": round(arm, 4),
                        "torso": round(torso, 4),
                    }
                )
    finally:
        eval_obj.to_mesh_clear()
        reset_pose(armature)
    return selected, samples


def delete_faces(obj, indices):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()
    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    delete = [face for face in bm.faces if face.index in indices]
    bmesh.ops.delete(bm, geom=delete, context="FACES")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return {
        "deleted_faces": len(delete),
        "faces_before": before_faces,
        "faces_after": len(obj.data.polygons),
        "vertices_before": before_verts,
        "vertices_after": len(obj.data.vertices),
    }


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    if not BACKUP.exists():
        shutil.copy2(BLEND, BACKUP)

    obj = bpy.data.objects[MESH_NAME]
    armature = bpy.data.objects[ARMATURE_NAME]
    selected, samples = collect_residual_faces(obj, armature)
    delete_report = delete_faces(obj, selected)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)

    report = {
        "backup": str(BACKUP),
        "candidate_faces": len(selected),
        "delete": delete_report,
        "samples": samples,
        "note": "Removed the remaining thin mixed-weight left-shoulder sleeve fragments that still stood in front of the continuous bridge.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
