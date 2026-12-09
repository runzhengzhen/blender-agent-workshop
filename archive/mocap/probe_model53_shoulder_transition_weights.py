
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUT = Path(_bw_path('mocap/output/blender/model53_shoulder_transition_weights_report.json'))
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
    bins = {
        "0.00-0.06": 0,
        "0.06-0.12": 0,
        "0.12-0.18": 0,
        "0.18-0.24": 0,
        "0.24-0.35": 0,
        "0.35+": 0,
    }
    torso_bins = dict.fromkeys(bins, 0)
    for poly in obj.data.polygons:
        c = poly.center
        if not (0.03 <= c.x <= 0.18 and 0.56 <= c.y <= 0.76 and -0.02 <= c.z <= 0.18):
            continue
        w = face_group_average(obj, poly, right)
        t = face_group_average(obj, poly, torso)
        if w < 0.06:
            key = "0.00-0.06"
        elif w < 0.12:
            key = "0.06-0.12"
        elif w < 0.18:
            key = "0.12-0.18"
        elif w < 0.24:
            key = "0.18-0.24"
        elif w < 0.35:
            key = "0.24-0.35"
        else:
            key = "0.35+"
        bins[key] += 1
        if t >= 0.02:
            torso_bins[key] += 1
    report = {"right_weight_bins": bins, "torso_weight_bins": torso_bins}
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


main()
