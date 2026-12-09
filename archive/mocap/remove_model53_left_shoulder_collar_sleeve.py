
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
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_shoulder_collar_remove_report.json'))

MESH_NAME = "Model53_Mesh"
COLLAR_GROUP = "Model53_Left_Shoulder_Collar_Sleeve"


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    obj = bpy.data.objects[MESH_NAME]
    group = obj.vertex_groups.get(COLLAR_GROUP)
    removed = 0
    if group:
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        deform = bm.verts.layers.deform.verify()
        selected = []
        for face in bm.faces:
            hits = sum(1 for vert in face.verts if vert[deform].get(group.index, 0.0) > 0.5)
            if hits >= 2:
                selected.append(face)
        removed = len(selected)
        bmesh.ops.delete(bm, geom=selected, context="FACES")
        bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
        bm.normal_update()
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()

    report = {"removed_collar_faces": removed}
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
