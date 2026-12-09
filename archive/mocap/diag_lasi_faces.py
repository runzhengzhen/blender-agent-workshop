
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
OUT = ROOT / "output/blender/diag_lasi_faces.json"
ARM = "Model53_Rigify_Human_Metarig"
MESH = "Model53_Mesh"


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def web_pose(raise_=1.18, reach=1.0, forearm_reach=1.0, elbow=0.24):
    armReachX = clamp(-1 * reach * 0.22 + raise_ * 0.04, -0.3, 0.3)
    armLiftZ = clamp(0.14 + 0.04 - raise_ * 1.68, -1.72, 1.42)
    elbowFold = clamp(0.02 + elbow * 0.34 + raise_ * 0.1, -0.02, 0.58)
    foreReachX = clamp(-1 * forearm_reach * 0.16, -0.22, 0.22)
    return {
        "shoulder.R": (armReachX * 0.38, 0.0, raise_ * 0.18 - reach * 0.06),
        "upper_arm.R": (armReachX * 1.12, -reach * 0.08, armLiftZ),
        "forearm.R": (foreReachX * 1.2, -forearm_reach * 0.1, -elbowFold * 0.82),
        "hand.R": (-forearm_reach * 0.14, 0.0, -raise_ * 0.08 - reach * 0.05),
    }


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

    # find sliver faces (one edge much longer than the others) in posed mesh
    sliver_verts = {}
    sliver_face_count = 0
    for poly in me.polygons:
        vs = list(poly.vertices)
        coords = [pv[i].co for i in vs]
        edges = []
        n = len(coords)
        for a in range(n):
            for b in range(a + 1, n):
                edges.append((coords[a] - coords[b]).length)
        longest = max(edges)
        shortest = min(e for e in edges if e > 1e-9) if any(e > 1e-9 for e in edges) else 0
        # rest longest edge for same face
        rcoords = [rest[i].co for i in vs]
        redges = [(rcoords[a] - rcoords[b]).length
                  for a in range(n) for b in range(a + 1, n)]
        rlongest = max(redges) if redges else 0
        # sliver = very long thin face that grew a lot vs rest
        if longest > 0.12 and (longest / max(shortest, 1e-6)) > 8 and longest > rlongest * 3:
            sliver_face_count += 1
            for i in vs:
                w = {gname[g.group]: round(g.weight, 3) for g in rest[i].groups}
                sliver_verts[i] = w
    em.to_mesh_clear()

    # summarize which groups appear in sliver verts
    group_hits = {}
    for w in sliver_verts.values():
        for k in w:
            group_hits[k] = group_hits.get(k, 0) + 1

    report = {
        "sliver_face_count": sliver_face_count,
        "sliver_vert_count": len(sliver_verts),
        "group_frequency": dict(sorted(group_hits.items(), key=lambda x: -x[1])),
        "sample_verts": dict(list(sliver_verts.items())[:40]),
    }
    OUT.write_text(json.dumps(report, indent=2))
    print("SLIVER_FACES", sliver_face_count, "SLIVER_VERTS", len(sliver_verts))


main()
