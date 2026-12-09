
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from collections import defaultdict, deque
from pathlib import Path

import bpy
import bmesh


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_artifact_component_delete_report.json'))
MESH_NAME = "Model53_Mesh"
TARGET_COMPONENT_IDS = {
    31,
    225,
    474,
    490,
    515,
    1213,
    1401,
    3412,
    3962,
    4055,
    4414,
    4529,
    4535,
    4544,
    4568,
}


def find_target_face_indices(mesh):
    vertex_to_faces = defaultdict(list)
    for poly in mesh.polygons:
        for vertex_index in poly.vertices:
            vertex_to_faces[vertex_index].append(poly.index)

    visited = bytearray(len(mesh.polygons))
    target_faces = set()
    target_reports = []
    component_id = 0
    for poly in mesh.polygons:
        if visited[poly.index]:
            continue
        queue = deque([poly.index])
        visited[poly.index] = 1
        face_indices = []
        vertex_indices = set()
        while queue:
            face_index = queue.popleft()
            face = mesh.polygons[face_index]
            face_indices.append(face_index)
            for vertex_index in face.vertices:
                vertex_indices.add(vertex_index)
                for next_face_index in vertex_to_faces[vertex_index]:
                    if not visited[next_face_index]:
                        visited[next_face_index] = 1
                        queue.append(next_face_index)

        if component_id in TARGET_COMPONENT_IDS:
            target_faces.update(face_indices)
            coords = [mesh.vertices[index].co for index in vertex_indices]
            bbox_min = [min(co.x for co in coords), min(co.y for co in coords), min(co.z for co in coords)]
            bbox_max = [max(co.x for co in coords), max(co.y for co in coords), max(co.z for co in coords)]
            target_reports.append(
                {
                    "component_id": component_id,
                    "face_count": len(face_indices),
                    "vertex_count": len(vertex_indices),
                    "bbox_min": bbox_min,
                    "bbox_max": bbox_max,
                }
            )
        component_id += 1
    return target_faces, target_reports, component_id


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    obj = bpy.data.objects[MESH_NAME]
    mesh = obj.data
    target_faces, target_reports, component_count = find_target_face_indices(mesh)

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    faces_to_delete = [bm.faces[index] for index in target_faces]
    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    bmesh.ops.delete(bm, geom=faces_to_delete, context="FACES_ONLY")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    after_faces = len(bm.faces)
    after_verts = len(bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    report = {
        "mesh": obj.name,
        "target_component_ids": sorted(TARGET_COMPONENT_IDS),
        "component_count": component_count,
        "deleted_components": target_reports,
        "faces_before": before_faces,
        "faces_after": after_faces,
        "faces_removed": before_faces - after_faces,
        "vertices_before": before_verts,
        "vertices_after": after_verts,
        "vertices_removed": before_verts - after_verts,
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    print(json.dumps(report, indent=2))


main()
