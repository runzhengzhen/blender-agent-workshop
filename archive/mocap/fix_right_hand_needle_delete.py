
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
BACKUP = ROOT / "output/blender/model53_rigify_human_metarig.before_needle_delete.blend"
OUT = ROOT / "output/blender/needle_delete_report.json"
ARM = "Model53_Rigify_Human_Metarig"
MESH = "Model53_Mesh"

# right side only: x>0.12 keeps left arm/torso slivers out
RX_MIN = 0.12
STRETCH_RATIO = 3.0
MIN_LEN = 0.06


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


def pose(arm):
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


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    bpy.ops.wm.save_as_mainfile(filepath=str(BACKUP), copy=True)
    arm = bpy.data.objects[ARM]
    mesh = bpy.data.objects[MESH]

    pose(arm)
    deps = bpy.context.evaluated_depsgraph_get()
    em = mesh.evaluated_get(deps)
    me = em.to_mesh()
    rest = mesh.data.vertices
    pv = me.vertices

    bad_polys = []
    for poly in me.polygons:
        vs = list(poly.vertices)
        # right side only (use rest x of any vertex)
        if max(rest[i].co.x for i in vs) < RX_MIN:
            continue
        stretched = False
        for i in range(len(vs)):
            a, b = vs[i], vs[(i + 1) % len(vs)]
            rl = (rest[a].co - rest[b].co).length
            pl = (pv[a].co - pv[b].co).length
            if rl > 1e-6 and pl > MIN_LEN and pl / rl > STRETCH_RATIO:
                stretched = True
                break
        if stretched:
            bad_polys.append(poly.index)
    em.to_mesh_clear()

    # clear pose then delete by index on rest mesh
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bpy.ops.pose.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")

    faces_before = len(mesh.data.polygons)
    bm = bmesh.new()
    bm.from_mesh(mesh.data)
    bm.faces.ensure_lookup_table()
    badset = set(bad_polys)
    to_del = [f for f in bm.faces if f.index in badset]
    bmesh.ops.delete(bm, geom=to_del, context="FACES")
    bm.to_mesh(mesh.data)
    bm.free()
    mesh.data.update()
    faces_after = len(mesh.data.polygons)

    bpy.ops.wm.save_mainfile()
    report = {"stretch_ratio": STRETCH_RATIO, "min_len": MIN_LEN,
              "rx_min": RX_MIN, "bad_polys": len(bad_polys),
              "faces_before": faces_before, "faces_after": faces_after,
              "faces_removed": faces_before - faces_after, "backup": str(BACKUP)}
    OUT.write_text(json.dumps(report, indent=2))
    print("REMOVED", faces_before - faces_after, "of", len(bad_polys))


main()
