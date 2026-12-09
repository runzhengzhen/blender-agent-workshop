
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
from mathutils import Vector


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_shoulder_gap_fill_report.json'))
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
MESH_NAME = "Model53_Mesh"


def edge_center(edge):
    return (edge.verts[0].co + edge.verts[1].co) * 0.5


def distance_to_segment(point, head, tail):
    segment = tail - head
    length_sq = segment.length_squared
    if length_sq <= 1e-10:
        return (point - head).length
    t = max(0.0, min(1.0, (point - head).dot(segment) / length_sq))
    closest = head + segment * t
    return (point - closest).length


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    armature = bpy.data.objects[ARMATURE_NAME]
    mesh_obj = bpy.data.objects[MESH_NAME]
    upper = armature.data.bones["upper_arm.L"]
    shoulder = armature.data.bones["shoulder.L"]

    # Convert armature-local guide points into mesh local space. The objects are
    # aligned in this file, but using matrices keeps the script robust.
    to_mesh = mesh_obj.matrix_world.inverted()
    shoulder_head = to_mesh @ (armature.matrix_world @ shoulder.head_local)
    upper_head = to_mesh @ (armature.matrix_world @ upper.head_local)
    upper_tail = to_mesh @ (armature.matrix_world @ upper.tail_local)

    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    boundary_edges = []
    for edge in bm.edges:
        if len(edge.link_faces) != 1:
            continue
        center = edge_center(edge)
        near_shoulder = (center - shoulder_head).length <= 0.19
        near_upper = distance_to_segment(center, upper_head, upper_tail) <= 0.13
        left_side = center.x < 0.04
        high_enough = center.y >= 0.48
        if left_side and high_enough and (near_shoulder or near_upper):
            boundary_edges.append(edge)

    before_faces = len(bm.faces)
    before_edges = len(bm.edges)
    before_verts = len(bm.verts)
    fill_result = bmesh.ops.holes_fill(bm, edges=boundary_edges, sides=0)
    new_faces = [item for item in fill_result.get("faces", []) if isinstance(item, bmesh.types.BMFace)]
    for face in new_faces:
        face.material_index = 0
        face.smooth = True

    after_faces = len(bm.faces)
    after_edges = len(bm.edges)
    after_verts = len(bm.verts)
    bm.normal_update()
    bm.to_mesh(mesh_obj.data)
    bm.free()
    mesh_obj.data.update()

    report = {
        "mesh": mesh_obj.name,
        "boundary_edges_selected": len(boundary_edges),
        "new_faces": len(new_faces),
        "faces_before": before_faces,
        "faces_after": after_faces,
        "edges_before": before_edges,
        "edges_after": after_edges,
        "verts_before": before_verts,
        "verts_after": after_verts,
        "guide_points": {
            "shoulder_head": [round(v, 6) for v in shoulder_head],
            "upper_head": [round(v, 6) for v in upper_head],
            "upper_tail": [round(v, 6) for v in upper_tail],
        },
        "note": "Filled boundary edges only around the mirrored left shoulder/upper-arm seam.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
