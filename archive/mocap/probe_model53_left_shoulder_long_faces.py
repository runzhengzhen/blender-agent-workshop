
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bmesh
import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_shoulder_long_faces_report.json'))
MESH_NAME = "Model53_Mesh"


def face_center(face):
    center = face.verts[0].co * 0
    for vert in face.verts:
        center += vert.co
    return center / len(face.verts)


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    mesh_obj = bpy.data.objects[MESH_NAME]
    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    candidates = []
    for face in bm.faces:
        center = face_center(face)
        if not (-0.28 <= center.x <= -0.03 and 0.54 <= center.y <= 0.82 and -0.02 <= center.z <= 0.24):
            continue
        lengths = sorted((edge.calc_length() for edge in face.edges), reverse=True)
        if not lengths:
            continue
        area = face.calc_area()
        candidates.append(
            {
                "index": face.index,
                "center": [center.x, center.y, center.z],
                "lengths": lengths,
                "ratio": lengths[0] / max(lengths[-1], 1e-9),
                "area": area,
                "verts": [[v.co.x, v.co.y, v.co.z] for v in face.verts],
                "boundary_edges": sum(1 for edge in face.edges if len(edge.link_faces) == 1),
            }
        )
    candidates.sort(key=lambda item: (item["lengths"][0], item["ratio"]), reverse=True)
    report = {
        "candidate_count": len(candidates),
        "top_by_long_edge": [
            {
                **item,
                "center": [round(v, 6) for v in item["center"]],
                "lengths": [round(v, 6) for v in item["lengths"]],
                "ratio": round(item["ratio"], 3),
                "area": round(item["area"], 8),
                "verts": [[round(v, 6) for v in row] for row in item["verts"]],
            }
            for item in candidates[:80]
        ],
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    bm.free()


main()
