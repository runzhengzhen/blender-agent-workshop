
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from collections import defaultdict, deque
from pathlib import Path

import bpy
from mathutils import Vector


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUT = Path(_bw_path('mocap/output/blender/model53_mesh_component_inspect.json'))
MESH_NAME = "Model53_Mesh"


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    obj = bpy.data.objects[MESH_NAME]
    mesh = obj.data
    vertex_to_faces = defaultdict(list)
    for poly in mesh.polygons:
        for vertex_index in poly.vertices:
            vertex_to_faces[vertex_index].append(poly.index)

    visited = bytearray(len(mesh.polygons))
    components = []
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

        coords = [mesh.vertices[index].co for index in vertex_indices]
        bbox_min = Vector((min(co.x for co in coords), min(co.y for co in coords), min(co.z for co in coords)))
        bbox_max = Vector((max(co.x for co in coords), max(co.y for co in coords), max(co.z for co in coords)))
        size = bbox_max - bbox_min
        dims = sorted([size.x, size.y, size.z], reverse=True)
        aspect = dims[0] / max(dims[-1], 1e-8)
        components.append(
            {
                "component_id": len(components),
                "face_count": len(face_indices),
                "vertex_count": len(vertex_indices),
                "bbox_min": [bbox_min.x, bbox_min.y, bbox_min.z],
                "bbox_max": [bbox_max.x, bbox_max.y, bbox_max.z],
                "bbox_size": [size.x, size.y, size.z],
                "bbox_aspect": aspect,
                "center": [(bbox_min.x + bbox_max.x) / 2, (bbox_min.y + bbox_max.y) / 2, (bbox_min.z + bbox_max.z) / 2],
            }
        )

    candidates = [
        component
        for component in components
        if component["face_count"] <= 5000 and max(component["bbox_size"]) > 0.05 and component["bbox_aspect"] > 6.0
    ]
    candidates.sort(key=lambda item: (item["bbox_aspect"], max(item["bbox_size"])), reverse=True)
    data = {
        "component_count": len(components),
        "mesh_faces": len(mesh.polygons),
        "mesh_vertices": len(mesh.vertices),
        "candidate_count": len(candidates),
        "top_candidates": candidates[:80],
    }
    OUT.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(json.dumps(data, indent=2))


main()
