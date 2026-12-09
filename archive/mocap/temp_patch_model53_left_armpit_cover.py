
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
OUT = Path(_bw_path('mocap/output/blender/model53_left_armpit_cover_temp_patch_report.json'))
MESH_NAME = "Model53_Mesh"


def group_index(obj, name):
    group = obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
    return group.index


def create_cover_material(obj):
    mat = bpy.data.materials.new("Model53_Left_Armpit_Cover_Fur")
    mat.diffuse_color = (0.34, 0.29, 0.25, 1.0)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.34, 0.29, 0.25, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.86
        bsdf.inputs["Alpha"].default_value = 1.0
    obj.data.materials.append(mat)
    return len(obj.data.materials) - 1


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    obj = bpy.data.objects[MESH_NAME]
    material_index = create_cover_material(obj)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    deform = bm.verts.layers.deform.verify()

    spine2 = group_index(obj, "spine.002")
    spine3 = group_index(obj, "spine.003")
    shoulder = group_index(obj, "shoulder.L")
    upper = group_index(obj, "upper_arm.L")

    # A shallow skin-colored cover over the left armpit web. Coordinates are in
    # the same model space used by the rest of the rig scripts: x=left/right,
    # y=height, z=front/back.
    coords = [
        (-0.202, 0.736, 0.152),
        (-0.126, 0.742, 0.169),
        (-0.075, 0.666, 0.169),
        (-0.086, 0.600, 0.158),
        (-0.134, 0.552, 0.136),
        (-0.205, 0.584, 0.118),
        (-0.218, 0.680, 0.130),
    ]
    verts = [bm.verts.new(co) for co in coords]
    bm.verts.ensure_lookup_table()

    for vert in verts:
        weights = vert[deform]
        y = vert.co.y
        upper_share = 0.06 if y > 0.64 else 0.03
        shoulder_share = 0.24 if y > 0.64 else 0.18
        spine3_share = 0.52 if y > 0.64 else 0.46
        spine2_share = 1.0 - upper_share - shoulder_share - spine3_share
        weights[spine2] = spine2_share
        weights[spine3] = spine3_share
        weights[shoulder] = shoulder_share
        weights[upper] = upper_share

    face_indices = [
        (0, 1, 2),
        (0, 2, 6),
        (6, 2, 3),
        (6, 3, 5),
        (5, 3, 4),
    ]
    created_faces = []
    for indices in face_indices:
        face = bm.faces.new([verts[index] for index in indices])
        if face.normal.z < 0:
            face.normal_flip()
        face.material_index = material_index
        face.smooth = True
        created_faces.append(face)

    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    report = {
        "created_vertices": len(verts),
        "created_faces": len(created_faces),
        "material": "Model53_Left_Armpit_Cover_Fur",
        "note": "Temporary cover export only; source blend is not saved.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
