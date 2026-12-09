
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy
import bmesh


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_right_hand_weighted_artifact_delete_report.json'))
MESH_NAME = "Model53_Mesh"
TARGET_GROUPS = {"forearm.R", "hand.R"}


def vertex_weight_sum(obj, vertex, group_indices):
    total = 0.0
    for ref in vertex.groups:
        if ref.group in group_indices:
            total += ref.weight
    return total


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    obj = bpy.data.objects[MESH_NAME]
    mesh = obj.data
    group_indices = {group.index for group in obj.vertex_groups if group.name in TARGET_GROUPS}

    target_faces = []
    for poly in mesh.polygons:
        center = poly.center
        if not (0.14 <= center.x <= 0.325 and 0.32 <= center.y <= 0.64 and -0.08 <= center.z <= -0.02):
            continue
        weights = [vertex_weight_sum(obj, mesh.vertices[index], group_indices) for index in poly.vertices]
        if sum(weights) / len(weights) >= 0.9:
            target_faces.append(poly.index)

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    bmesh.ops.delete(bm, geom=[bm.faces[index] for index in target_faces], context="FACES_ONLY")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    after_faces = len(bm.faces)
    after_verts = len(bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    report = {
        "mesh": obj.name,
        "target_groups": sorted(TARGET_GROUPS),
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
