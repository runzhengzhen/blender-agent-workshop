
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path
import bpy
from mathutils import Euler

ROOT = Path(_bw_path('mocap'))
BLEND = ROOT / "output/blender/model53_rigify_human_metarig.blend"
OUT = ROOT / "output/blender/diag_stretched_edges.json"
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


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    arm = bpy.data.objects[ARM]
    mesh = bpy.data.objects[MESH]
    gname = {g.index: g.name for g in mesh.vertex_groups}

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

    # build edges from polygons
    edges = set()
    for poly in me.polygons:
        vs = list(poly.vertices)
        for i in range(len(vs)):
            a, b = vs[i], vs[(i + 1) % len(vs)]
            edges.add((min(a, b), max(a, b)))

    stretched_v = {}
    n_edges = 0
    for a, b in edges:
        rl = (rest[a].co - rest[b].co).length
        pl = (pv[a].co - pv[b].co).length
        # edge stretched far beyond rest = lasi signature
        if rl > 1e-6 and pl > 0.08 and pl / rl > 4.0:
            n_edges += 1
            for vi in (a, b):
                if vi not in stretched_v:
                    w = {gname[g.group]: round(g.weight, 3) for g in rest[vi].groups}
                    dom = max(w.items(), key=lambda kv: kv[1])[0] if w else None
                    stretched_v[vi] = {"rest": [round(c, 3) for c in rest[vi].co],
                                       "posed": [round(c, 3) for c in pv[vi].co],
                                       "dom": dom, "w": w}
    em.to_mesh_clear()

    group_freq = {}
    for d in stretched_v.values():
        group_freq[d["dom"]] = group_freq.get(d["dom"], 0) + 1

    report = {"stretched_edge_count": n_edges,
              "stretched_vert_count": len(stretched_v),
              "dom_group_freq": dict(sorted(group_freq.items(), key=lambda x: -x[1])),
              "sample": dict(list(stretched_v.items())[:40])}
    OUT.write_text(json.dumps(report, indent=2))
    print("STRETCHED_EDGES", n_edges, "VERTS", len(stretched_v))


main()
