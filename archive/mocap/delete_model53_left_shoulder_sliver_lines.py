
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
OUT = Path(_bw_path('mocap/output/blender/model53_left_shoulder_sliver_line_delete_report.json'))
MESH_NAME = "Model53_Mesh"


def face_center(face):
    center = face.verts[0].co * 0
    for vert in face.verts:
        center += vert.co
    return center / len(face.verts)


def connected_face_components(faces):
    remaining = set(faces)
    components = []
    while remaining:
        seed = next(iter(remaining))
        remaining.discard(seed)
        queue = deque([seed])
        component = set()
        while queue:
            face = queue.popleft()
            component.add(face)
            for edge in face.edges:
                for linked in edge.link_faces:
                    if linked in remaining:
                        remaining.discard(linked)
                        queue.append(linked)
        components.append(component)
    return components


def component_summary(faces):
    verts = {vert for face in faces for vert in face.verts}
    centers = [face_center(face) for face in faces]
    center = sum(centers, centers[0] * 0.0) / max(len(centers), 1)
    min_x = min(v.co.x for v in verts)
    max_x = max(v.co.x for v in verts)
    min_y = min(v.co.y for v in verts)
    max_y = max(v.co.y for v in verts)
    min_z = min(v.co.z for v in verts)
    max_z = max(v.co.z for v in verts)
    return {
        "face_count": len(faces),
        "vertex_count": len(verts),
        "center": [center.x, center.y, center.z],
        "min": [min_x, min_y, min_z],
        "max": [max_x, max_y, max_z],
        "span": [max_x - min_x, max_y - min_y, max_z - min_z],
    }


def is_sliver(summary):
    cx, cy, cz = summary["center"]
    min_x, min_y, min_z = summary["min"]
    max_x, max_y, max_z = summary["max"]
    span_x, span_y, span_z = summary["span"]
    if summary["face_count"] > 900:
        return False
    if not (-0.24 <= cx <= -0.075):
        return False
    if not (0.60 <= cy <= 0.76):
        return False
    if not (0.075 <= cz <= 0.18):
        return False
    if min_x > -0.155:
        return False
    if max_x < -0.105:
        return False
    if span_x < 0.035:
        return False
    if span_y > 0.105 or span_z > 0.075:
        return False
    return True


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    mesh_obj = bpy.data.objects[MESH_NAME]
    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    candidate_faces = []
    for face in bm.faces:
        center = face_center(face)
        if -0.25 <= center.x <= -0.07 and 0.58 <= center.y <= 0.78 and 0.065 <= center.z <= 0.19:
            if any(len(edge.link_faces) == 1 for edge in face.edges):
                candidate_faces.append(face)

    components = connected_face_components(candidate_faces)
    selected_components = []
    faces_to_delete = set()
    for component in components:
        summary = component_summary(component)
        if is_sliver(summary):
            selected_components.append(summary)
            faces_to_delete.update(component)

    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    bmesh.ops.delete(bm, geom=list(faces_to_delete), context="FACES")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    bm.normal_update()
    bm.to_mesh(mesh_obj.data)
    bm.free()
    mesh_obj.data.update()

    report = {
        "candidate_faces": len(candidate_faces),
        "component_count": len(components),
        "selected_component_count": len(selected_components),
        "deleted_faces": len(faces_to_delete),
        "faces_before": before_faces,
        "faces_after": len(mesh_obj.data.polygons),
        "vertices_before": before_verts,
        "vertices_after": len(mesh_obj.data.vertices),
        "selected_components": [
            {
                "face_count": item["face_count"],
                "vertex_count": item["vertex_count"],
                "center": [round(v, 6) for v in item["center"]],
                "min": [round(v, 6) for v in item["min"]],
                "max": [round(v, 6) for v in item["max"]],
                "span": [round(v, 6) for v in item["span"]],
            }
            for item in selected_components[:30]
        ],
        "note": "Deleted only long, thin, boundary sliver components protruding from the left shoulder.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
