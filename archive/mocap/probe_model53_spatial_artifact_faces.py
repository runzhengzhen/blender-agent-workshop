
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUT = Path(_bw_path('mocap/output/blender/model53_spatial_artifact_probe.json'))
MESH_NAME = "Model53_Mesh"


BOXES = {
    "right_forearm_lower_back": {
        "x": [0.145, 0.322],
        "y": [0.335, 0.625],
        "z": [-0.055, 0.025],
    },
    "right_forearm_mid_strip": {
        "x": [0.145, 0.322],
        "y": [0.390, 0.590],
        "z": [-0.020, 0.070],
    },
    "right_hand_low_strip": {
        "x": [0.210, 0.322],
        "y": [0.330, 0.535],
        "z": [-0.020, 0.055],
    },
}


def in_box(co, box):
    return (
        box["x"][0] <= co.x <= box["x"][1]
        and box["y"][0] <= co.y <= box["y"][1]
        and box["z"][0] <= co.z <= box["z"][1]
    )


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    obj = bpy.data.objects[MESH_NAME]
    mesh = obj.data
    result = {}
    for label, box in BOXES.items():
        face_indices = []
        vertex_indices = set()
        for poly in mesh.polygons:
            center = poly.center
            if in_box(center, box):
                face_indices.append(poly.index)
                vertex_indices.update(poly.vertices)
        result[label] = {
            "box": box,
            "face_count": len(face_indices),
            "vertex_count": len(vertex_indices),
            "sample_faces": face_indices[:20],
        }
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


main()
