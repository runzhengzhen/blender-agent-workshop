
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUT = Path(_bw_path('mocap/output/blender/model53_shoulder_patch_candidates_report.json'))
MESH_NAME = "Model53_Mesh"

RIGHT_GROUPS = {"shoulder.R", "upper_arm.R", "forearm.R", "hand.R"}
TORSO_GROUPS = {"spine.001", "spine.002", "spine.003"}


def group_indices(obj, names):
    return {group.index for group in obj.vertex_groups if group.name in names}


def face_group_average(obj, poly, indices):
    total = 0.0
    count = 0
    for vertex_index in poly.vertices:
        vertex = obj.data.vertices[vertex_index]
        for ref in vertex.groups:
            if ref.group in indices:
                total += ref.weight
        count += 1
    return total / max(count, 1)


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    obj = bpy.data.objects[MESH_NAME]
    right = group_indices(obj, RIGHT_GROUPS)
    torso = group_indices(obj, TORSO_GROUPS)
    cases = {}
    for name, params in {
        "tight": (0.06, 0.19, 0.58, 0.76, -0.04, 0.17, 0.16, 0.04),
        "medium": (0.04, 0.23, 0.55, 0.79, -0.07, 0.21, 0.10, 0.02),
        "wide": (0.03, 0.27, 0.53, 0.82, -0.10, 0.24, 0.06, 0.00),
    }.items():
        min_x, max_x, min_y, max_y, min_z, max_z, min_right, min_torso = params
        count = 0
        material_counts = {}
        for poly in obj.data.polygons:
            center = poly.center
            if not (min_x <= center.x <= max_x and min_y <= center.y <= max_y and min_z <= center.z <= max_z):
                continue
            right_weight = face_group_average(obj, poly, right)
            torso_weight = face_group_average(obj, poly, torso)
            if right_weight >= min_right or (right_weight >= min_right * 0.4 and torso_weight >= min_torso):
                count += 1
                material_counts[str(poly.material_index)] = material_counts.get(str(poly.material_index), 0) + 1
        cases[name] = {"face_count": count, "material_counts": material_counts}

    report = {"cases": cases, "materials": [mat.name if mat else None for mat in obj.data.materials]}
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


main()
