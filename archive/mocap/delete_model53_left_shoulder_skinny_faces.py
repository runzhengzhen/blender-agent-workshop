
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


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_shoulder_skinny_faces_delete_report.json'))
MESH_NAME = "Model53_Mesh"


def face_center(face):
    center = face.verts[0].co * 0
    for vert in face.verts:
        center += vert.co
    return center / len(face.verts)


def edge_lengths(face):
    return sorted((edge.calc_length() for edge in face.edges), reverse=True)


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    mesh_obj = bpy.data.objects[MESH_NAME]
    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    faces_to_delete = []
    examples = []
    for face in bm.faces:
        center = face_center(face)
        if not (-0.25 <= center.x <= -0.055 and 0.57 <= center.y <= 0.79 and 0.045 <= center.z <= 0.20):
            continue
        lengths = edge_lengths(face)
        if not lengths or lengths[-1] <= 1e-6:
            continue
        ratio = lengths[0] / lengths[-1]
        skinny_area = face.calc_area() <= 0.000012
        long_enough = lengths[0] >= 0.026
        if long_enough and (ratio >= 18 or (ratio >= 10 and skinny_area)):
            faces_to_delete.append(face)
            if len(examples) < 25:
                verts = face.verts
                examples.append(
                    {
                        "center": [round(center.x, 6), round(center.y, 6), round(center.z, 6)],
                        "lengths": [round(v, 6) for v in lengths],
                        "ratio": round(ratio, 3),
                        "area": round(face.calc_area(), 8),
                        "verts": [[round(v.co.x, 6), round(v.co.y, 6), round(v.co.z, 6)] for v in verts],
                    }
                )

    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    bmesh.ops.delete(bm, geom=faces_to_delete, context="FACES")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    bm.normal_update()
    bm.to_mesh(mesh_obj.data)
    bm.free()
    mesh_obj.data.update()

    report = {
        "deleted_faces": len(faces_to_delete),
        "faces_before": before_faces,
        "faces_after": len(mesh_obj.data.polygons),
        "vertices_before": before_verts,
        "vertices_after": len(mesh_obj.data.vertices),
        "examples": examples,
        "note": "Deleted only extreme skinny faces in the left shoulder artifact zone.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
