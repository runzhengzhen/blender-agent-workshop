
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
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_solid_socket_uv_material_report.json'))
MESH_NAME = "Model53_Mesh"
SOCKET_MATERIAL = "Model53_Left_Shoulder_Solid_Fur_Socket"
SOURCE_MATERIAL = "Material.001"


def material_index(obj, name):
    for index, material in enumerate(obj.data.materials):
        if material and material.name == name:
            return index
    return None


def build_uv_sampler(obj, source_index, uv_layer):
    samples = []
    for poly in obj.data.polygons:
        if poly.material_index != source_index:
            continue
        c = poly.center
        if not (-0.24 <= c.x <= -0.040 and 0.52 <= c.y <= 0.80 and 0.03 <= c.z <= 0.23):
            continue
        for loop_index in poly.loop_indices:
            loop = obj.data.loops[loop_index]
            co = obj.data.vertices[loop.vertex_index].co
            samples.append((co.copy(), uv_layer.data[loop_index].uv.copy()))
    kd = KDTree(len(samples))
    for index, (co, _uv) in enumerate(samples):
        kd.insert(co, index)
    kd.balance()
    return samples, kd


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    obj = bpy.data.objects[MESH_NAME]
    uv_layer = obj.data.uv_layers.active
    source_index = material_index(obj, SOURCE_MATERIAL)
    socket_indices = {
        index
        for index, material in enumerate(obj.data.materials)
        if material and material.name == SOCKET_MATERIAL
    }
    samples, kd = build_uv_sampler(obj, source_index, uv_layer)
    patched_faces = 0
    patched_loops = 0
    max_distance = 0.0
    for poly in obj.data.polygons:
        if poly.material_index not in socket_indices:
            continue
        poly.material_index = source_index
        patched_faces += 1
        for loop_index in poly.loop_indices:
            loop = obj.data.loops[loop_index]
            co = obj.data.vertices[loop.vertex_index].co
            _co, sample_index, distance = kd.find(co)
            uv_layer.data[loop_index].uv = samples[sample_index][1]
            max_distance = max(max_distance, distance)
            patched_loops += 1
    obj.data.update()
    report = {
        "source_material_index": source_index,
        "socket_material_indices": sorted(socket_indices),
        "source_uv_samples": len(samples),
        "patched_faces": patched_faces,
        "patched_loops": patched_loops,
        "max_uv_sample_distance": round(max_distance, 6),
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
