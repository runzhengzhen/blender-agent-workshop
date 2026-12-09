
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import shutil
from pathlib import Path

import bpy
from mathutils.kdtree import KDTree


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_stitch_uv_material.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_stitch_uv_material_report.json'))

MESH_NAME = "Model53_Mesh"
SOURCE_MATERIAL = "Material.001"
PATCH_PREFIXES = (
    "Model53_Left_Shoulder_Stitch_Fur",
    "Model53_Left_Shoulder_Front_Sleeve_Fur",
)


def material_index(obj, name):
    for index, material in enumerate(obj.data.materials):
        if material and material.name == name:
            return index
    raise RuntimeError(f"Missing material: {name}")


def patch_material_indices(obj):
    return {
        index
        for index, material in enumerate(obj.data.materials)
        if material and any(material.name.startswith(prefix) for prefix in PATCH_PREFIXES)
    }


def build_uv_sampler(mesh, source_index, uv_layer):
    samples = []
    for poly in mesh.polygons:
        if poly.material_index != source_index:
            continue
        center = poly.center
        if not (-0.24 <= center.x <= -0.045 and 0.52 <= center.y <= 0.78 and -0.02 <= center.z <= 0.26):
            continue
        for loop_index in poly.loop_indices:
            loop = mesh.loops[loop_index]
            co = mesh.vertices[loop.vertex_index].co
            if not (-0.24 <= co.x <= -0.045 and 0.52 <= co.y <= 0.78 and -0.02 <= co.z <= 0.26):
                continue
            samples.append((co.copy(), uv_layer.data[loop_index].uv.copy()))

    kd = KDTree(len(samples))
    for index, (co, _uv) in enumerate(samples):
        kd.insert(co, index)
    kd.balance()
    return samples, kd


def transfer_patch_uvs(obj):
    mesh = obj.data
    if not mesh.uv_layers:
        raise RuntimeError("Mesh has no UV layers")
    uv_layer = mesh.uv_layers.active
    source_index = material_index(obj, SOURCE_MATERIAL)
    patch_indices = patch_material_indices(obj)
    samples, kd = build_uv_sampler(mesh, source_index, uv_layer)
    if not samples:
        raise RuntimeError("No source UV samples found near left shoulder")

    patched_faces = 0
    patched_loops = 0
    max_distance = 0.0
    for poly in mesh.polygons:
        if poly.material_index not in patch_indices:
            continue
        poly.material_index = source_index
        patched_faces += 1
        for loop_index in poly.loop_indices:
            loop = mesh.loops[loop_index]
            co = mesh.vertices[loop.vertex_index].co
            _co, sample_index, distance = kd.find(co)
            uv_layer.data[loop_index].uv = samples[sample_index][1]
            patched_loops += 1
            max_distance = max(max_distance, distance)

    mesh.update()
    return {
        "source_material": SOURCE_MATERIAL,
        "source_material_index": source_index,
        "patch_material_indices": sorted(patch_indices),
        "source_uv_samples": len(samples),
        "patched_faces": patched_faces,
        "patched_loops": patched_loops,
        "max_uv_sample_distance": round(max_distance, 6),
    }


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    if not BACKUP.exists():
        shutil.copy2(BLEND, BACKUP)

    obj = bpy.data.objects[MESH_NAME]
    report = {
        "backup": str(BACKUP),
        "uv_transfer": transfer_patch_uvs(obj),
        "note": "Patch faces now use the original fur material and nearby shoulder/arm UVs instead of flat solid materials.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
