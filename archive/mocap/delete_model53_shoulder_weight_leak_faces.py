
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
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_shoulder_weight_leak_face_delete.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_shoulder_weight_leak_face_delete_report.json'))
MESH_NAME = "Model53_Mesh"
LEAK_GROUPS = {"forearm.L", "hand.L", "forearm.R", "hand.R"}

BOXES = [
    {
        "name": "right_inner_shoulder_sheet",
        "x": [0.115, 0.185],
        "y": [0.50, 0.68],
        "z": [-0.035, 0.085],
        "normal_x_abs_min": 0.72,
    },
    {
        "name": "left_inner_shoulder_sheet",
        "x": [-0.170, -0.105],
        "y": [0.62, 0.80],
        "z": [0.155, 0.245],
        "normal_x_abs_min": 0.70,
    },
]


def in_box(co, box):
    return (
        box["x"][0] <= co.x <= box["x"][1]
        and box["y"][0] <= co.y <= box["y"][1]
        and box["z"][0] <= co.z <= box["z"][1]
    )


def vertex_has_leak_weight(obj, vertex_index):
    by_index = {group.index: group.name for group in obj.vertex_groups}
    vertex = obj.data.vertices[vertex_index]
    for ref in vertex.groups:
        name = by_index.get(ref.group)
        if name in LEAK_GROUPS and ref.weight > 0.12:
            return True
    return False


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    if not BACKUP.exists():
        shutil.copyfile(BLEND, BACKUP)

    obj = bpy.data.objects[MESH_NAME]
    mesh = obj.data
    face_indices = set()
    counts = {box["name"]: 0 for box in BOXES}

    for poly in mesh.polygons:
        for box in BOXES:
            if not in_box(poly.center, box):
                continue
            if abs(poly.normal.x) < box["normal_x_abs_min"]:
                continue
            if not any(vertex_has_leak_weight(obj, vertex_index) for vertex_index in poly.vertices):
                continue
            face_indices.add(poly.index)
            counts[box["name"]] += 1
            break

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    bmesh.ops.delete(bm, geom=[bm.faces[index] for index in sorted(face_indices) if index < len(bm.faces)], context="FACES_ONLY")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    after_faces = len(bm.faces)
    after_verts = len(bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    report = {
        "backup": str(BACKUP),
        "faces_removed": before_faces - after_faces,
        "vertices_removed": before_verts - after_verts,
        "counts": counts,
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    print(json.dumps(report, indent=2))


main()
