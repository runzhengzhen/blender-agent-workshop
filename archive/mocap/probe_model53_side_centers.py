
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

from pathlib import Path
from statistics import median

import bpy
from mathutils import Vector


OUTPUT_BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"


def world_bbox(meshes):
    bbox_min = Vector((float("inf"), float("inf"), float("inf")))
    bbox_max = Vector((float("-inf"), float("-inf"), float("-inf")))
    for obj in meshes:
        for corner in obj.bound_box:
            v = obj.matrix_world @ Vector(corner)
            bbox_min.x = min(bbox_min.x, v.x)
            bbox_min.y = min(bbox_min.y, v.y)
            bbox_min.z = min(bbox_min.z, v.z)
            bbox_max.x = max(bbox_max.x, v.x)
            bbox_max.y = max(bbox_max.y, v.y)
            bbox_max.z = max(bbox_max.z, v.z)
    return bbox_min, bbox_max, bbox_max - bbox_min


def collect_vertices(meshes):
    points = []
    for obj in meshes:
        for vertex in obj.data.vertices:
            points.append(obj.matrix_world @ vertex.co)
    return points


def slice_y(points, z, bbox_size, x_center, x_radius_factor=0.32, z_radius_factor=0.018):
    x_radius = bbox_size.x * x_radius_factor
    z_radius = bbox_size.z * z_radius_factor
    ys = [p.y for p in points if abs(p.z - z) <= z_radius and abs(p.x - x_center) <= x_radius]
    if len(ys) < 30:
        ys = [p.y for p in points if abs(p.z - z) <= z_radius * 2.0 and abs(p.x - x_center) <= x_radius * 1.4]
    if not ys:
        return None, 0, None, None
    ys_sorted = sorted(ys)
    return median(ys_sorted), len(ys_sorted), ys_sorted[0], ys_sorted[-1]


def main():
    if Path(bpy.data.filepath) != OUTPUT_BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(OUTPUT_BLEND))
    armature = bpy.data.objects[ARMATURE_NAME]
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    bbox_min, bbox_max, bbox_size = world_bbox(meshes)
    points = collect_vertices(meshes)
    x_center = (bbox_min.x + bbox_max.x) / 2 + bbox_size.x * 0.06

    print("bbox", tuple(round(v, 6) for v in bbox_min), tuple(round(v, 6) for v in bbox_max))
    for name in ("spine", "spine.001", "spine.002", "spine.003", "spine.004", "spine.005", "spine.006"):
        bone = armature.data.bones[name]
        for endpoint, co in (("head", bone.head_local), ("tail", bone.tail_local)):
            y, count, ymin, ymax = slice_y(points, co.z, bbox_size, x_center)
            print(
                name,
                endpoint,
                "z",
                round(co.z, 6),
                "bone_y",
                round(co.y, 6),
                "mesh_y",
                None if y is None else round(y, 6),
                "count",
                count,
                "range",
                None if ymin is None else round(ymin, 6),
                None if ymax is None else round(ymax, 6),
            )


main()
