
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from collections import deque
from pathlib import Path

import bmesh
import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_shoulder_components_report.json'))
MESH_NAME = "Model53_Mesh"


def face_center(face):
    center = face.verts[0].co * 0
    for vert in face.verts:
        center += vert.co
    return center / len(face.verts)


def connected_components(faces):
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


def summarize(component):
    verts = {vert for face in component for vert in face.verts}
    centers = [face_center(face) for face in component]
    center = sum(centers, centers[0] * 0.0) / len(centers)
    min_x = min(v.co.x for v in verts)
    max_x = max(v.co.x for v in verts)
    min_y = min(v.co.y for v in verts)
    max_y = max(v.co.y for v in verts)
    min_z = min(v.co.z for v in verts)
    max_z = max(v.co.z for v in verts)
    return {
        "face_count": len(component),
        "vertex_count": len(verts),
        "center": [center.x, center.y, center.z],
        "min": [min_x, min_y, min_z],
        "max": [max_x, max_y, max_z],
        "span": [max_x - min_x, max_y - min_y, max_z - min_z],
        "boundary_edges": sum(1 for face in component for edge in face.edges if len(edge.link_faces) == 1),
    }


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    mesh_obj = bpy.data.objects[MESH_NAME]
    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    faces = []
    for face in bm.faces:
        c = face_center(face)
        if -0.26 <= c.x <= -0.055 and 0.56 <= c.y <= 0.82 and 0.02 <= c.z <= 0.22:
            if any(len(edge.link_faces) == 1 for edge in face.edges):
                faces.append(face)
    components = [summarize(component) for component in connected_components(faces)]
    components.sort(key=lambda item: (item["span"][0], item["face_count"]), reverse=True)
    report = {
        "candidate_faces": len(faces),
        "component_count": len(components),
        "top_components": [
            {
                **item,
                "center": [round(v, 6) for v in item["center"]],
                "min": [round(v, 6) for v in item["min"]],
                "max": [round(v, 6) for v in item["max"]],
                "span": [round(v, 6) for v in item["span"]],
            }
            for item in components[:80]
        ],
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    bm.free()


main()
