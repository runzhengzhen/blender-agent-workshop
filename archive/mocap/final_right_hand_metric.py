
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
ORIG = ROOT / "output/blender/model53_rigify_human_metarig.before_lasi_weight_smooth.blend"
OUT = ROOT / "output/blender/final_right_hand_metric.json"
ARM = "Model53_Rigify_Human_Metarig"
MESH = "Model53_Mesh"

# right hand/forearm/upper-arm region in rest (object) space
RX_MIN = 0.12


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


def measure(path):
    bpy.ops.wm.open_mainfile(filepath=str(path))
    arm = bpy.data.objects[ARM]
    mesh = bpy.data.objects[MESH]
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

    worst_len = 0.0
    worst_aspect = 0.0
    long_faces = 0
    for poly in me.polygons:
        vs = list(poly.vertices)
        if max(rest[i].co.x for i in vs) < RX_MIN:
            continue
        coords = [pv[i].co for i in vs]
        edges = [(coords[a] - coords[b]).length
                 for a in range(len(vs)) for b in range(a + 1, len(vs))]
        longest = max(edges)
        shortest = min(e for e in edges if e > 1e-9) if any(e > 1e-9 for e in edges) else 1e-9
        aspect = longest / shortest
        worst_len = max(worst_len, longest)
        if longest > 0.09:
            worst_aspect = max(worst_aspect, aspect)
            if aspect > 6.0:
                long_faces += 1
    em.to_mesh_clear()
    return {"worst_edge_len": round(worst_len, 4),
            "worst_aspect_for_long_faces": round(worst_aspect, 2),
            "long_thin_faces": long_faces}


def main():
    after = measure(BLEND)
    before = measure(ORIG) if ORIG.exists() else None
    report = {"right_side_region_x_min": RX_MIN,
              "before_fix": before, "after_fix": after}
    OUT.write_text(json.dumps(report, indent=2))
    print("BEFORE", before)
    print("AFTER", after)


main()
