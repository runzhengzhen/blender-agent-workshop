
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_arm_artifact_faces_report.json'))
MESH_NAME = "Model53_Mesh"
ARM_GROUPS = {"shoulder.L", "upper_arm.L", "forearm.L", "hand.L"}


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


def edge_stats(obj, poly):
    verts = [obj.data.vertices[index].co for index in poly.vertices]
    lengths = []
    for i, co in enumerate(verts):
        for other in verts[i + 1 :]:
            lengths.append((co - other).length)
    if not lengths:
        return 0.0, 0.0
    longest = max(lengths)
    shortest = min((value for value in lengths if value > 1e-8), default=longest)
    return longest, longest / max(shortest, 1e-8)


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    obj = bpy.data.objects[MESH_NAME]
    arm_indices = group_indices(obj, ARM_GROUPS)
    rows = []
    for poly in obj.data.polygons:
        c = poly.center
        if not (-0.22 <= c.x <= -0.055 and 0.50 <= c.y <= 0.78 and -0.04 <= c.z <= 0.20):
            continue
        arm_weight = face_group_average(obj, poly, arm_indices)
        if arm_weight < 0.05:
            continue
        longest, aspect = edge_stats(obj, poly)
        boundary = 0
        # Mesh polygon edge boundary is expensive through Python mesh data; use
        # geometry shape and location here, then delete through bmesh later.
        score = arm_weight * 2.0 + aspect * 0.08 + longest * 20.0
        if poly.area < 0.00002 or aspect > 3.0 or longest > 0.006:
            rows.append(
                {
                    "face": poly.index,
                    "center": [c.x, c.y, c.z],
                    "area": poly.area,
                    "arm_weight": arm_weight,
                    "longest": longest,
                    "aspect": aspect,
                    "score": score,
                    "vertices": list(poly.vertices),
                }
            )
    rows.sort(key=lambda item: (item["score"], item["arm_weight"]), reverse=True)
    report = {
        "candidate_count": len(rows),
        "top": [
            {
                **item,
                "center": [round(v, 6) for v in item["center"]],
                "area": round(item["area"], 8),
                "arm_weight": round(item["arm_weight"], 4),
                "longest": round(item["longest"], 6),
                "aspect": round(item["aspect"], 3),
                "score": round(item["score"], 4),
            }
            for item in rows[:160]
        ],
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


main()
