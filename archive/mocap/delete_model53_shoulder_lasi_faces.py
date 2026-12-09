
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
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
PROBE = Path(_bw_path('mocap/output/blender/model53_shoulder_lasi_delete_probe.json'))
OUT = Path(_bw_path('mocap/output/blender/model53_shoulder_lasi_delete_report.json'))
MESH_NAME = "Model53_Mesh"


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    data = json.loads(PROBE.read_text(encoding="utf-8"))
    face_indices = sorted({item["face"] for item in data["top"]})
    # The probe output stores only the top sample for display. Re-read full candidates
    # by rerunning the same threshold would duplicate a lot of code, so delete the
    # highest-scoring visible thin sheets first.
    obj = bpy.data.objects[MESH_NAME]
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()

    target_faces = [bm.faces[index] for index in face_indices if index < len(bm.faces)]
    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    bmesh.ops.delete(bm, geom=target_faces, context="FACES_ONLY")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    after_faces = len(bm.faces)
    after_verts = len(bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    report = {
        "faces_removed": before_faces - after_faces,
        "vertices_removed": before_verts - after_verts,
        "source_probe": str(PROBE),
        "deleted_face_indices_sample": face_indices[:160],
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    print(json.dumps(report, indent=2))


main()
