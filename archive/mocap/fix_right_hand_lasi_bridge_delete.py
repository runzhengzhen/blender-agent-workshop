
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
BACKUP = ROOT / "output/blender/model53_rigify_human_metarig.before_lasi_bridge_delete.blend"
OUT = ROOT / "output/blender/lasi_bridge_delete_report.json"
ARM = "Model53_Rigify_Human_Metarig"
MESH = "Model53_Mesh"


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


def find_sliver_polys(mesh, arm):
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bpy.ops.pose.select_all(action="DESELECT")
    for bn, rot in web_pose().items():
        b = arm.pose.bones.get(bn)
        if b:
            b.rotation_mode = "XYZ"
            b.rotation_euler = Euler(rot, "XYZ")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()

    deps = bpy.context.evaluated_depsgraph_get()
    em = mesh.evaluated_get(deps)
    me = em.to_mesh()
    rest = mesh.data.vertices
    pv = me.vertices
    bad = []
    for poly in me.polygons:
        vs = list(poly.vertices)
        coords = [pv[i].co for i in vs]
        edges = [(coords[a] - coords[b]).length for a in range(len(vs)) for b in range(a + 1, len(vs))]
        longest = max(edges)
        shortest = min(e for e in edges if e > 1e-9)
        rco = [rest[i].co for i in vs]
        redges = [(rco[a] - rco[b]).length for a in range(len(vs)) for b in range(a + 1, len(vs))]
        rlongest = max(redges)
        if longest > 0.12 and longest / max(shortest, 1e-6) > 8 and longest > rlongest * 3:
            bad.append(poly.index)
    em.to_mesh_clear()
    return bad


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    bpy.ops.wm.save_as_mainfile(filepath=str(BACKUP), copy=True)
    arm = bpy.data.objects[ARM]
    mesh = bpy.data.objects[MESH]

    bad = find_sliver_polys(mesh, arm)

    # clear pose before deleting (delete on rest mesh by index)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bpy.ops.pose.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = mesh
    faces_before = len(mesh.data.polygons)

    bm = bmesh.new()
    bm.from_mesh(mesh.data)
    bm.faces.ensure_lookup_table()
    badset = set(bad)
    to_del = [f for f in bm.faces if f.index in badset]
    bmesh.ops.delete(bm, geom=to_del, context="FACES")
    bm.to_mesh(mesh.data)
    bm.free()
    mesh.data.update()
    faces_after = len(mesh.data.polygons)

    bpy.ops.wm.save_mainfile()
    report = {"sliver_polys_found": len(bad), "faces_before": faces_before,
              "faces_after": faces_after, "faces_removed": faces_before - faces_after,
              "backup": str(BACKUP)}
    OUT.write_text(json.dumps(report, indent=2))
    print("REMOVED", faces_before - faces_after, "of", len(bad))


main()
