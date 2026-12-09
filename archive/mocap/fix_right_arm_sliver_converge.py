
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path
import bpy
import bmesh
from mathutils import Euler

ROOT = Path(_bw_path('mocap'))
BLEND = ROOT / "output/blender/model53_rigify_human_metarig.blend"
BACKUP = ROOT / "output/blender/model53_rigify_human_metarig.before_sliver_converge.blend"
OUT = ROOT / "output/blender/sliver_converge_report.json"
ARM = "Model53_Rigify_Human_Metarig"
MESH = "Model53_Mesh"

# upper-body right region (rest/object space) — keep legs & left side safe
REGION = {"xmin": 0.10, "xmax": 0.45, "ymin": 0.30, "ymax": 0.80,
          "zmin": -0.20, "zmax": 0.30}
ABS_LONG = 0.09     # longest posed edge (m-ish, object scale)
ASPECT = 6.0        # longest/shortest in posed space
MAX_ROUNDS = 8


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

# a few extreme variants to expose slivers across the motion envelope
VARIANTS = [
    web_pose(1.18, 1.0, 1.0),
    web_pose(1.18, -1.0, -1.0),
    web_pose(0.6, 1.0, 0.0),
    web_pose(1.18, 0.0, 1.0),
]


def apply_pose(arm, pose):
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bpy.ops.pose.select_all(action="DESELECT")
    for bn, rot in pose.items():
        b = arm.pose.bones.get(bn)
        if b:
            b.rotation_mode = "XYZ"
            b.rotation_euler = Euler(rot, "XYZ")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def in_region(co):
    return (REGION["xmin"] <= co.x <= REGION["xmax"]
            and REGION["ymin"] <= co.y <= REGION["ymax"]
            and REGION["zmin"] <= co.z <= REGION["zmax"])


def find_slivers(mesh):
    bad = set()
    for pose in VARIANTS:
        apply_pose(bpy.data.objects[ARM], pose)
        deps = bpy.context.evaluated_depsgraph_get()
        em = mesh.evaluated_get(deps)
        me = em.to_mesh()
        rest = mesh.data.vertices
        pv = me.vertices
        for poly in me.polygons:
            vs = list(poly.vertices)
            if not any(in_region(rest[i].co) for i in vs):
                continue
            coords = [pv[i].co for i in vs]
            edges = [(coords[a] - coords[b]).length
                     for a in range(len(vs)) for b in range(a + 1, len(vs))]
            longest = max(edges)
            shortest = min(e for e in edges if e > 1e-9) if any(e > 1e-9 for e in edges) else 0
            if longest > ABS_LONG and shortest > 0 and longest / shortest > ASPECT:
                bad.add(poly.index)
        em.to_mesh_clear()
    return bad


def delete_faces(mesh, idxs):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.data.objects[ARM].select_set(True)
    bpy.context.view_layer.objects.active = bpy.data.objects[ARM]
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bpy.ops.pose.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    bm = bmesh.new()
    bm.from_mesh(mesh.data)
    bm.faces.ensure_lookup_table()
    to_del = [f for f in bm.faces if f.index in idxs]
    bmesh.ops.delete(bm, geom=to_del, context="FACES")
    bm.to_mesh(mesh.data)
    bm.free()
    mesh.data.update()


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    bpy.ops.wm.save_as_mainfile(filepath=str(BACKUP), copy=True)
    mesh = bpy.data.objects[MESH]
    faces0 = len(mesh.data.polygons)
    rounds = []
    dry = 0
    for r in range(MAX_ROUNDS):
        bad = find_slivers(mesh)
        rounds.append(len(bad))
        if not bad:
            dry += 1
            if dry >= 1:
                break
            continue
        delete_faces(mesh, bad)
    faces1 = len(mesh.data.polygons)
    bpy.ops.wm.save_mainfile()
    report = {"region": REGION, "abs_long": ABS_LONG, "aspect": ASPECT,
              "rounds_bad_counts": rounds, "faces_before": faces0,
              "faces_after": faces1, "faces_removed": faces0 - faces1,
              "backup": str(BACKUP)}
    OUT.write_text(json.dumps(report, indent=2))
    print("ROUNDS", rounds, "REMOVED", faces0 - faces1)


main()
