
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import shutil
from collections import deque
from pathlib import Path

import bmesh
import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_shoulder_artifact_zone_report.json'))
MESH_NAME = "Model53_Mesh"


def face_center(face):
    center = face.verts[0].co * 0
    for vert in face.verts:
        center += vert.co
    return center / len(face.verts)


def in_artifact_zone(face):
    c = face_center(face)
    return -0.155 <= c.x <= -0.055 and 0.61 <= c.y <= 0.765 and 0.105 <= c.z <= 0.205


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    mesh_obj = bpy.data.objects[MESH_NAME]
    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    seed_faces = set()
    for face in bm.faces:
        if not in_artifact_zone(face):
            continue
        boundary_edges = sum(1 for edge in face.edges if len(edge.link_faces) <= 1)
        if boundary_edges or face.calc_area() < 0.0000035:
            seed_faces.add(face)

    faces_to_delete = set(seed_faces)
    queue = deque((face, 0) for face in seed_faces)
    while queue:
        face, depth = queue.popleft()
        if depth >= 2:
            continue
        for edge in face.edges:
            for linked in edge.link_faces:
                if linked in faces_to_delete or not in_artifact_zone(linked):
                    continue
                if linked.calc_area() <= 0.000018:
                    faces_to_delete.add(linked)
                    queue.append((linked, depth + 1))

    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    examples = []
    for face in list(faces_to_delete)[:40]:
        c = face_center(face)
        examples.append({"center": [round(c.x, 6), round(c.y, 6), round(c.z, 6)], "area": round(face.calc_area(), 8)})

    bmesh.ops.delete(bm, geom=list(faces_to_delete), context="FACES")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    bm.normal_update()
    bm.to_mesh(mesh_obj.data)
    bm.free()
    mesh_obj.data.update()

    report = {
        "seed_faces": len(seed_faces),
        "deleted_faces": len(faces_to_delete),
        "faces_before": before_faces,
        "faces_after": len(mesh_obj.data.polygons),
        "vertices_before": before_verts,
        "vertices_after": len(mesh_obj.data.vertices),
        "examples": examples,
        "note": "Cleaned only the outer left-shoulder artifact zone. Chest, neck, and arm length are outside the delete bounds.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
