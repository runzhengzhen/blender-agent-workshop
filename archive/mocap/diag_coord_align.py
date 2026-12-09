
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path
import bpy

ROOT = Path(_bw_path('mocap'))
BLEND = ROOT / "output/blender/model53_rigify_human_metarig.blend"
OUT = ROOT / "output/blender/diag_coord_align.json"
ARM = "Model53_Rigify_Human_Metarig"
MESH = "Model53_Mesh"


def centroid(coords):
    n = len(coords)
    if not n:
        return None
    return [round(sum(c[i] for c in coords) / n, 3) for i in range(3)]


def bbox(coords):
    if not coords:
        return None
    xs = [c[0] for c in coords]; ys = [c[1] for c in coords]; zs = [c[2] for c in coords]
    return {"min": [round(min(xs), 3), round(min(ys), 3), round(min(zs), 3)],
            "max": [round(max(xs), 3), round(max(ys), 3), round(max(zs), 3)], "n": len(coords)}


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    arm = bpy.data.objects[ARM]
    mesh = bpy.data.objects[MESH]
    gname = {g.index: g.name for g in mesh.vertex_groups}

    report = {
        "mesh_matrix_world": [list(round(c, 4) for c in row) for row in mesh.matrix_world],
        "arm_matrix_world": [list(round(c, 4) for c in row) for row in arm.matrix_world],
    }

    # pose bone heads/tails in MESH local space for fair comparison
    bones = {}
    for bn in ("hand.R", "forearm.R", "upper_arm.R", "shoulder.R",
               "spine", "spine.002", "spine.003"):
        pb = arm.pose.bones.get(bn)
        if pb:
            head_world = arm.matrix_world @ pb.head
            tail_world = arm.matrix_world @ pb.tail
            head_mesh = mesh.matrix_world.inverted() @ head_world
            tail_mesh = mesh.matrix_world.inverted() @ tail_world
            bones[bn] = {"head_mesh": [round(c, 3) for c in head_mesh],
                         "tail_mesh": [round(c, 3) for c in tail_mesh]}
    report["bones_in_mesh_space"] = bones

    # where is ALL geometry dominated by each group?
    by_group = {}
    for v in mesh.data.vertices:
        best, bw = None, 0
        for g in v.groups:
            if g.weight > bw:
                bw, best = g.weight, gname[g.group]
        if best:
            by_group.setdefault(best, []).append(tuple(v.co))
    summary = {}
    for bn in ("hand.R", "forearm.R", "upper_arm.R", "shoulder.R",
               "spine", "spine.002", "spine.003"):
        coords = by_group.get(bn, [])
        summary[bn] = {"centroid": centroid(coords), "bbox": bbox(coords)}
    report["dominant_group_geometry"] = summary

    OUT.write_text(json.dumps(report, indent=2))
    print("DONE")


main()
