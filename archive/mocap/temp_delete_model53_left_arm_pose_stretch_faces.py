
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
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_arm_pose_stretch_cleanup.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_arm_pose_stretch_faces_temp_delete_report.json'))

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


def collect_stretch_faces(obj, armature):
    apply_pose(armature)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    mesh = eval_obj.to_mesh()
    try:
        eval_vertices = [vertex.co.copy() for vertex in mesh.vertices]
        selected = []
        for poly in obj.data.polygons:
            rest_center = poly.center
            if not (-0.245 <= rest_center.x <= -0.145 and 0.535 <= rest_center.y <= 0.770 and -0.020 <= rest_center.z <= 0.135):
                continue
            coords = [eval_vertices[index] for index in poly.vertices]
            posed_center = sum(coords, coords[0] * 0.0) / len(coords)
            longest, aspect = edge_stats(coords)
            arm = face_weight_sum(obj, poly, ARM_GROUPS)
            torso = face_weight_sum(obj, poly, TORSO_GROUPS)
            mixed = min(arm, torso)
            if longest >= 0.075 and aspect >= 18.0 and poly.area <= 0.000009 and mixed >= 0.08:
                selected.append(
                    {
                        "face": poly.index,
                        "rest_center": [rest_center.x, rest_center.y, rest_center.z],
                        "posed_center": [posed_center.x, posed_center.y, posed_center.z],
                        "longest": longest,
                        "aspect": aspect,
                        "area": poly.area,
                        "arm_weight": arm,
                        "torso_weight": torso,
                    }
                )
    finally:
        eval_obj.to_mesh_clear()
        reset_pose(armature)
    return selected


def delete_selected_faces(obj, selected):
    selected_indices = {item["face"] for item in selected}
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    delete_faces = [face for face in bm.faces if face.index in selected_indices]
    bmesh.ops.delete(bm, geom=delete_faces, context="FACES")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return {
        "deleted_faces": len(delete_faces),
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
    rounds = []
    all_selected = []
    for round_index in range(4):
        selected = collect_stretch_faces(obj, armature)
        selected.sort(key=lambda item: (item["longest"], item["aspect"]), reverse=True)
        if not selected:
            rounds.append({"round": round_index + 1, "deleted_faces": 0})
            break
        delete_report = delete_selected_faces(obj, selected)
        rounds.append({"round": round_index + 1, **delete_report})
        all_selected.extend(selected[:80])
        if delete_report["deleted_faces"] < 8:
            break

    all_selected.sort(key=lambda item: (item["longest"], item["aspect"]), reverse=True)
    report = {
        "deleted_faces": sum(item.get("deleted_faces", 0) for item in rounds),
        "faces_before": rounds[0]["faces_before"] if rounds and "faces_before" in rounds[0] else len(obj.data.polygons),
        "faces_after": len(obj.data.polygons),
        "vertices_before": rounds[0]["vertices_before"] if rounds and "vertices_before" in rounds[0] else len(obj.data.vertices),
        "vertices_after": len(obj.data.vertices),
        "rounds": rounds,
        "sample_deleted": [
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
            for item in all_selected[:100]
        ],
        "backup": str(BACKUP),
        "note": "Saved cleanup: deleted only the left-arm faces that become extremely long/thin in the frontend raised-arm pose. The mirrored arm length and shoulder root are unchanged.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
