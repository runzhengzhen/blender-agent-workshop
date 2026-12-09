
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
OUT = ROOT / "output/blender/diag_right_hand_mix.json"
ARM = "Model53_Rigify_Human_Metarig"
MESH = "Model53_Mesh"

HAND_BONES = {"hand.R", "forearm.R", "upper_arm.R"}
TORSO_BONES = {"spine", "spine.001", "spine.002", "spine.003", "spine.004",
               "spine.005", "spine.006", "chest", "torso", "shoulder.R",
               "breast.R", "pelvis.R", "hips"}

# strong raise, like the web extreme
DEMO = {"upper_arm.R": (0.0, 0.0, -1.45), "forearm.R": (0.0, 0.0, -0.6)}


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    arm = bpy.data.objects[ARM]
    mesh = bpy.data.objects[MESH]
    gname = {g.index: g.name for g in mesh.vertex_groups}

    # mixed-weight verts: arm AND torso both significant
    mixed = []
    for v in mesh.data.vertices:
        w = {gname[g.group]: g.weight for g in v.groups}
        arm_w = sum(val for k, val in w.items() if k in HAND_BONES)
        torso_w = sum(val for k, val in w.items() if k in TORSO_BONES)
        if arm_w > 0.05 and torso_w > 0.05:
            mixed.append((v.index, arm_w, torso_w, w))

    # pose & measure displacement
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bpy.ops.pose.select_all(action="DESELECT")
    for bn, rot in DEMO.items():
        b = arm.pose.bones.get(bn)
        if b:
            b.rotation_mode = "XYZ"
            b.rotation_euler = Euler(rot, "XYZ")
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    em = mesh.evaluated_get(deps)
    me = em.to_mesh()
    rest = mesh.data.vertices

    details = []
    for idx, aw, tw, w in mixed:
        disp = (me.vertices[idx].co - rest[idx].co).length
        details.append({"v": idx, "arm_w": round(aw, 3), "torso_w": round(tw, 3),
                         "disp": round(disp, 3),
                         "w": {k: round(val, 3) for k, val in w.items()}})
    em.to_mesh_clear()
    details.sort(key=lambda d: -d["disp"])

    big = [d for d in details if d["disp"] > 0.15]
    report = {"mixed_count": len(mixed), "stretched_count": len(big),
              "stretched_top": details[:50],
              "torso_groups_present": sorted(
                  {k for _, _, _, w in mixed for k in w if k in TORSO_BONES})}
    OUT.write_text(json.dumps(report, indent=2))
    print("MIXED", len(mixed), "STRETCHED", len(big))


main()
