
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path
import bpy
from mathutils import Euler, Vector

ROOT = Path(_bw_path('mocap'))
BLEND = ROOT / "output/blender/model53_rigify_human_metarig.blend"
OUT = ROOT / "output/blender/diag_lasi_geometry.json"
ARM = "Model53_Rigify_Human_Metarig"
MESH = "Model53_Mesh"
TORSO = {"spine", "spine.001", "spine.002", "spine.003", "spine.004",
         "spine.005", "spine.006", "chest", "torso"}
RARM = {"upper_arm.R", "forearm.R", "hand.R"}


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def web_pose(raise_=1.18, reach=1.0, forearm_reach=1.0, elbow=0.24):
    armReachX = clamp(-1 * reach * 0.22 + raise_ * 0.04, -0.3, 0.3)
    armLiftZ = clamp(0.14 + 0.04 - raise_ * 1.68, -1.72, 1.42)
    elbowFold = clamp(0.02 + elbow * 0.34 + raise_ * 0.1, -0.02, 0.58)
    foreReachX = clamp(-1 * forearm_reach * 0.16, -0.22, 0.22)
    return {"shoulder.R": (armReachX * 0.38, 0.0, raise_ * 0.18 - reach * 0.06),
            "upper_arm.R": (armReachX * 1.12, -reach * 0.08, armLiftZ),
            "forearm.R": (foreReachX * 1.2, -forearm_reach * 0.1, -elbowFold * 0.82),
            "hand.R": (-forearm_reach * 0.14, 0.0, -raise_ * 0.08 - reach * 0.05)}


def dom_group(v, gname):
    best, bw = None, 0
    for g in v.groups:
        if g.weight > bw:
            bw, best = g.weight, gname[g.group]
    return best, bw


def bbox(coords):
    xs = [c.x for c in coords]; ys = [c.y for c in coords]; zs = [c.z for c in coords]
    return {"min": [round(min(xs), 3), round(min(ys), 3), round(min(zs), 3)],
            "max": [round(max(xs), 3), round(max(ys), 3), round(max(zs), 3)],
            "n": len(coords)}


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    arm = bpy.data.objects[ARM]; mesh = bpy.data.objects[MESH]
    gname = {g.index: g.name for g in mesh.vertex_groups}

    # rest bone heads/tails for arm bones (object space ref)
    bpy.ops.object.mode_set(mode="OBJECT")
    ebones = {}
    for bn in RARM:
        pb = arm.pose.bones.get(bn)
        ebones[bn] = (pb.head.copy(), pb.tail.copy())

    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT"); bpy.ops.pose.rot_clear()
    bpy.ops.pose.select_all(action="DESELECT")
    for bn, rot in web_pose().items():
        b = arm.pose.bones.get(bn)
        if b:
            b.rotation_mode = "XYZ"; b.rotation_euler = Euler(rot, "XYZ")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()

    deps = bpy.context.evaluated_depsgraph_get()
    em = mesh.evaluated_get(deps); me = em.to_mesh()
    rest = mesh.data.vertices; pv = me.vertices

    torso_sliver_rest = []; arm_sliver_rest = []
    sliver_vset = set()
    for poly in me.polygons:
        vs = list(poly.vertices)
        coords = [pv[i].co for i in vs]
        edges = [(coords[a] - coords[b]).length for a in range(len(vs)) for b in range(a + 1, len(vs))]
        longest = max(edges); shortest = min(e for e in edges if e > 1e-9)
        rco = [rest[i].co for i in vs]
        redges = [(rco[a] - rco[b]).length for a in range(len(vs)) for b in range(a + 1, len(vs))]
        rlongest = max(redges)
        if longest > 0.12 and longest / max(shortest, 1e-6) > 8 and longest > rlongest * 3:
            sliver_vset.update(vs)
    for i in sliver_vset:
        dg, _ = dom_group(rest[i], gname)
        if dg in TORSO:
            torso_sliver_rest.append(rest[i].co.copy())
        elif dg in RARM:
            arm_sliver_rest.append(rest[i].co.copy())
    em.to_mesh_clear()

    report = {
        "arm_bone_rest_heads_tails": {k: [list(round(c, 3) for c in v[0]), list(round(c, 3) for c in v[1])] for k, v in ebones.items()},
        "torso_weighted_sliver_verts_rest_bbox": bbox(torso_sliver_rest) if torso_sliver_rest else None,
        "arm_weighted_sliver_verts_rest_bbox": bbox(arm_sliver_rest) if arm_sliver_rest else None,
    }
    OUT.write_text(json.dumps(report, indent=2))
    print("TORSO_SLIVER", len(torso_sliver_rest), "ARM_SLIVER", len(arm_sliver_rest))


main()
