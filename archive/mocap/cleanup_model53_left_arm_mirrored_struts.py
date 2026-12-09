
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
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_arm_mirrored_strut_cleanup.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_arm_mirrored_strut_cleanup_report.json'))

MESH_NAME = "Model53_Mesh"


def face_center(face):
    center = face.verts[0].co * 0.0
    for vert in face.verts:
        center += vert.co
    return center / len(face.verts)


def face_edge_stats(face):
    lengths = sorted((edge.calc_length() for edge in face.edges), reverse=True)
    if not lengths:
        return 0.0, 0.0
    return lengths[0], lengths[0] / max(lengths[-1], 1e-9)


def in_primary_strut_zone(center):
    # This is the visible dangling triangular web under the rebuilt left upper arm.
    return -0.126 <= center.x <= -0.090 and 0.704 <= center.y <= 0.742 and 0.030 <= center.z <= 0.066


def in_secondary_strut_zone(center):
    # A few lower strands continue from the same web toward the armpit.
    return -0.118 <= center.x <= -0.083 and 0.690 <= center.y <= 0.727 and -0.004 <= center.z <= 0.046


def is_strut_face(face):
    center = face_center(face)
    if not (in_primary_strut_zone(center) or in_secondary_strut_zone(center)):
        return False

    longest, aspect = face_edge_stats(face)
    area = face.calc_area()
    boundary_edges = sum(1 for edge in face.edges if len(edge.link_faces) == 1)

    if len(face.verts) == 3 and longest >= 0.011 and aspect >= 5.0 and area <= 0.00004:
        return True
    if boundary_edges and longest >= 0.008 and aspect >= 6.0 and area <= 0.00003:
        return True
    return False


def expand_with_same_web(candidate_faces):
    selected = set(candidate_faces)
    queue = deque(candidate_faces)
    while queue:
        face = queue.popleft()
        for edge in face.edges:
            for linked in edge.link_faces:
                if linked in selected:
                    continue
                center = face_center(linked)
                longest, aspect = face_edge_stats(linked)
                area = linked.calc_area()
                boundary_edges = sum(1 for edge in linked.edges if len(edge.link_faces) == 1)
                if (
                    (in_primary_strut_zone(center) or in_secondary_strut_zone(center))
                    and longest >= 0.0075
                    and aspect >= 4.5
                    and area <= 0.000035
                    and boundary_edges <= 2
                ):
                    selected.add(linked)
                    queue.append(linked)
    return selected


def cleanup_mesh(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    seed_faces = [face for face in bm.faces if is_strut_face(face)]
    delete_faces = expand_with_same_web(seed_faces)
    deleted_samples = []
    for face in list(delete_faces)[:80]:
        center = face_center(face)
        longest, aspect = face_edge_stats(face)
        deleted_samples.append(
            {
                "index": face.index,
                "center": [round(center.x, 6), round(center.y, 6), round(center.z, 6)],
                "longest": round(longest, 6),
                "aspect": round(aspect, 3),
                "area": round(face.calc_area(), 8),
                "boundary_edges": sum(1 for edge in face.edges if len(edge.link_faces) == 1),
            }
        )

    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    bmesh.ops.delete(bm, geom=list(delete_faces), context="FACES")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    return {
        "seed_faces": len(seed_faces),
        "deleted_faces": len(delete_faces),
        "faces_before": before_faces,
        "faces_after": len(obj.data.polygons),
        "vertices_before": before_verts,
        "vertices_after": len(obj.data.vertices),
        "sample_deleted": deleted_samples,
    }


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    if not BACKUP.exists():
        shutil.copy2(BLEND, BACKUP)

    obj = bpy.data.objects[MESH_NAME]
    report = cleanup_mesh(obj)
    report["backup"] = str(BACKUP)
    report["note"] = "Removed only the high-aspect mirrored left-arm strut faces visible under the raised arm. Arm length, shoulder root bones, weights, UVs, and materials were not rebuilt or shortened."
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
