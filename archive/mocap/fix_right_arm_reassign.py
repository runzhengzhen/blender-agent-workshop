
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path
import bpy
from mathutils import Vector, Euler

ROOT = Path(_bw_path('mocap'))
BLEND = ROOT / "output/blender/model53_rigify_human_metarig.blend"
BACKUP = ROOT / "output/blender/model53_rigify_human_metarig.before_arm_reassign.blend"
OUT = ROOT / "output/blender/arm_reassign_report.json"
ARM = "Model53_Rigify_Human_Metarig"
MESH = "Model53_Mesh"

# right-arm bone segments in mesh-local (vertex co) space, from diag_coord_align
SEGMENTS = {
    "upper_arm.R": (Vector((0.173, 0.71, 0.11)), Vector((0.211, 0.568, 0.02))),
    "forearm.R": (Vector((0.211, 0.568, 0.02)), Vector((0.275, 0.471, 0.045))),
    "hand.R": (Vector((0.275, 0.471, 0.045)), Vector((0.254, 0.376, 0.086))),
}
RADIUS = 0.06
TORSO = {"spine", "spine.001", "spine.002", "spine.003", "spine.004",
         "spine.005", "spine.006", "chest", "torso", "breast.R", "breast.L",
         "pelvis.R", "pelvis.L", "shoulder.R"}


def pt_seg_dist(p, a, b):
    ab = b - a
    t = 0.0 if ab.length_squared < 1e-12 else max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (p - (a + ab * t)).length


def nearest_arm(co):
    best, bd = None, 1e9
    for name, (a, b) in SEGMENTS.items():
        d = pt_seg_dist(co, a, b)
        if d < bd:
            bd, best = d, name
    return best, bd


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    bpy.ops.wm.save_as_mainfile(filepath=str(BACKUP), copy=True)
    mesh = bpy.data.objects[MESH]
    gname = {g.index: g.name for g in mesh.vertex_groups}
    gidx = {g.name: g.index for g in mesh.vertex_groups}

    reassigned = 0
    examined = 0
    for v in mesh.data.vertices:
        arm_name, d = nearest_arm(v.co)
        if d > RADIUS:
            continue
        examined += 1
        # current weights
        w = {gname[g.group]: g.weight for g in v.groups}
        torso_w = sum(val for k, val in w.items() if k in TORSO)
        if torso_w <= 0.001:
            continue
        # strip torso weight, give it to nearest arm bone
        for tname in list(w.keys()):
            if tname in TORSO:
                vg = mesh.vertex_groups[gidx[tname]]
                vg.remove([v.index])
        target = mesh.vertex_groups[gidx[arm_name]]
        existing = w.get(arm_name, 0.0)
        target.add([v.index], min(1.0, existing + torso_w), 'REPLACE')
        reassigned += 1

    # normalize all on whole mesh to keep weights summing to 1
    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = mesh
    bpy.ops.object.mode_set(mode="OBJECT")
    for v in mesh.data.vertices:
        v.select = True
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL",
                                               lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.wm.save_mainfile()
    report = {"radius": RADIUS, "verts_near_arm": examined,
              "verts_reassigned": reassigned, "backup": str(BACKUP)}
    OUT.write_text(json.dumps(report, indent=2))
    print("EXAMINED", examined, "REASSIGNED", reassigned)


main()
