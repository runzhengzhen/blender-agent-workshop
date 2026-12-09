
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUT = Path(_bw_path('mocap/output/blender/model53_weighted_artifact_probe.json'))
MESH_NAME = "Model53_Mesh"
TARGET_GROUPS = {"forearm.R", "hand.R"}


def vertex_weight_sum(obj, vertex, group_indices):
    total = 0.0
    for ref in vertex.groups:
        if ref.group in group_indices:
            total += ref.weight
    return total


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    obj = bpy.data.objects[MESH_NAME]
    mesh = obj.data
    group_indices = {group.index for group in obj.vertex_groups if group.name in TARGET_GROUPS}

    probes = {}
    for threshold in [0.3, 0.5, 0.7, 0.9]:
        for zmax in [-0.02, 0.0, 0.02, 0.04]:
            key = f"w{threshold}_zmax{zmax}"
            face_indices = []
            vertex_indices = set()
            for poly in mesh.polygons:
                center = poly.center
                if not (0.14 <= center.x <= 0.325 and 0.32 <= center.y <= 0.64 and -0.08 <= center.z <= zmax):
                    continue
                weights = [vertex_weight_sum(obj, mesh.vertices[index], group_indices) for index in poly.vertices]
                if sum(weights) / len(weights) >= threshold:
                    face_indices.append(poly.index)
                    vertex_indices.update(poly.vertices)
            probes[key] = {
                "threshold": threshold,
                "zmax": zmax,
                "face_count": len(face_indices),
                "vertex_count": len(vertex_indices),
            }

    OUT.write_text(json.dumps(probes, indent=2), encoding="utf-8")
    print(json.dumps(probes, indent=2))


main()
