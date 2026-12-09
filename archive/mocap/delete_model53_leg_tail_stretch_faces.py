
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
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_leg_tail_stretch_delete.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_leg_tail_stretch_delete_report.json'))
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
MESH_NAME = "Model53_Mesh"

TEST_POSES = {
    "thigh.L": {"thigh.L": (0.0, 0.0, 0.62)},
    "thigh.R": {"thigh.R": (0.0, 0.0, -0.62)},
    "tail.001": {"tail.001": (0.0, 0.0, 0.58)},
    "tail.002": {"tail.002": (0.0, 0.0, 0.65)},
    "squat_legs": {
        "spine": (0.22, 0.0, 0.0),
        "thigh.L": (0.0, 0.0, 0.58),
        "shin.L": (0.0, 0.0, -0.62),
        "foot.L": (0.0, 0.0, 0.30),
        "thigh.R": (0.0, 0.0, -0.58),
        "shin.R": (0.0, 0.0, 0.62),
        "foot.R": (0.0, 0.0, -0.30),
    },
    "tail_swing": {
        "tail.001": (0.0, 0.0, 0.32),
        "tail.002": (0.0, 0.0, 0.48),
        "tail.003": (0.0, 0.0, 0.58),
        "tail.004": (0.0, 0.0, 0.68),
    },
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


def edge_stats(coords):
    lengths = []
    for index, co in enumerate(coords):
        for other in coords[index + 1:]:
            lengths.append((co - other).length)
    longest = max(lengths) if lengths else 0.0
    shortest = min((value for value in lengths if value > 1e-8), default=0.0)
    return longest, longest / max(shortest, 1e-8)


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    if not BACKUP.exists():
        shutil.copyfile(BLEND, BACKUP)

    armature = bpy.data.objects[ARMATURE_NAME]
    obj = bpy.data.objects[MESH_NAME]
    depsgraph = bpy.context.evaluated_depsgraph_get()
    reset_pose(armature)
    face_indices = set()
    counts = {}

    rest_stats = {}
    for poly in obj.data.polygons:
        rest_coords = [obj.matrix_world @ obj.data.vertices[index].co for index in poly.vertices]
        rest_stats[poly.index] = edge_stats(rest_coords)

    for label, rotations in TEST_POSES.items():
        apply_pose(armature, rotations)
        eval_obj = obj.evaluated_get(depsgraph)
        eval_mesh = eval_obj.to_mesh()
        count = 0
        try:
            for poly in eval_mesh.polygons:
                posed_coords = [eval_obj.matrix_world @ eval_mesh.vertices[index].co for index in poly.vertices]
                posed_long, posed_aspect = edge_stats(posed_coords)
                rest_long, rest_aspect = rest_stats.get(poly.index, (0.0, 0.0))
                grew = posed_long > max(rest_long * 1.35, 0.20) or posed_aspect > max(rest_aspect * 2.0, 70.0)
                if not grew:
                    continue
                if posed_long < 0.20 or posed_aspect < 70:
                    continue
                face_indices.add(poly.index)
                count += 1
        finally:
            eval_obj.to_mesh_clear()
        counts[label] = count

    reset_pose(armature)
    bpy.ops.object.mode_set(mode="OBJECT")

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    target_faces = [bm.faces[index] for index in sorted(face_indices) if index < len(bm.faces)]
    bmesh.ops.delete(bm, geom=target_faces, context="FACES_ONLY")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    after_faces = len(bm.faces)
    after_verts = len(bm.verts)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    report = {
        "backup": str(BACKUP),
        "poses": counts,
        "unique_faces_removed": before_faces - after_faces,
        "vertices_removed": before_verts - after_verts,
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    print(json.dumps(report, indent=2))


main()
