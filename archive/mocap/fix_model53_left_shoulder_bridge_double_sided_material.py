
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import shutil
from pathlib import Path

import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_shoulder_bridge_double_sided_material.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_shoulder_bridge_double_sided_material_report.json'))

MESH_NAME = "Model53_Mesh"
SOURCE_MATERIAL = "Material.001"
BRIDGE_MATERIAL = "Model53_Left_Shoulder_Stitch_Fur_Textured"


def material_index(obj, name):
    for index, material in enumerate(obj.data.materials):
        if material and material.name == name:
            return index
    raise RuntimeError(f"Missing material: {name}")


def ensure_bridge_material(obj):
    source = bpy.data.materials.get(SOURCE_MATERIAL)
    if source is None:
        raise RuntimeError(f"Missing source material: {SOURCE_MATERIAL}")

    mat = bpy.data.materials.get(BRIDGE_MATERIAL)
    if mat is None:
        mat = source.copy()
        mat.name = BRIDGE_MATERIAL
    mat.use_backface_culling = False
    if mat.use_nodes:
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Alpha"].default_value = 1.0
            bsdf.inputs["Roughness"].default_value = 0.88

    for index, current in enumerate(obj.data.materials):
        if current and current.name == BRIDGE_MATERIAL:
            return index
    obj.data.materials.append(mat)
    return len(obj.data.materials) - 1


def assign_bridge_material(obj, bridge_index):
    selected = []
    for poly in obj.data.polygons:
        c = poly.center
        if not (-0.215 <= c.x <= -0.045 and 0.545 <= c.y <= 0.765 and 0.045 <= c.z <= 0.185):
            continue
        # The rebuilt bridge is intentionally coarser than the original fur mesh.
        # Dense original fur faces in this region are tiny, so keep them on the
        # base material and only mark the connected shoulder bridge surface.
        if poly.area < 0.000012:
            continue
        poly.material_index = bridge_index
        selected.append(poly.index)
    obj.data.update()
    return selected


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    if not BACKUP.exists():
        shutil.copy2(BLEND, BACKUP)

    obj = bpy.data.objects[MESH_NAME]
    source_index = material_index(obj, SOURCE_MATERIAL)
    bridge_index = ensure_bridge_material(obj)
    selected = assign_bridge_material(obj, bridge_index)

    report = {
        "backup": str(BACKUP),
        "source_material": SOURCE_MATERIAL,
        "source_material_index": source_index,
        "bridge_material": BRIDGE_MATERIAL,
        "bridge_material_index": bridge_index,
        "patched_faces": len(selected),
        "sample_faces": selected[:80],
        "note": "Assigned the rebuilt left-shoulder bridge to a copied original fur material whose name triggers DoubleSide rendering in the frontend, so the connected bridge is visible instead of being front-face culled.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
