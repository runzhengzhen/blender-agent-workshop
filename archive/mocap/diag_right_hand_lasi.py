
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
OUT = ROOT / "output/blender/diag_right_hand_lasi.json"
ARM = "Model53_Rigify_Human_Metarig"
MESH = "Model53_Mesh"

# Demo pose: raise right arm so lasi (spikes) become visible
DEMO = {
    "upper_arm.R": (0.0, 0.0, -0.95),
    "forearm.R": (0.0, 0.0, -0.35325),
    "hand.R": (0.0, 0.0, 0.0),
}


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    arm = bpy.data.objects[ARM]
    mesh = bpy.data.objects[MESH]

    groups = {g.index: g.name for g in mesh.vertex_groups}
    vg_names = sorted(g.name for g in mesh.vertex_groups)

    # pose the arm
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
    eval_mesh = mesh.evaluated_get(deps)
    me = eval_mesh.to_mesh()

    # rest hand bounds (object space) to define the right-hand region
    hand_idx = mesh.vertex_groups["hand.R"].index
    fore_idx = mesh.vertex_groups["forearm.R"].index
    hand_co = [v.co for v in mesh.data.vertices
               if any(g.group == hand_idx and g.weight > 0.5 for g in v.groups)]
    cx = sum(c.x for c in hand_co)/len(hand_co)
    cy = sum(c.y for c in hand_co)/len(hand_co)
    cz = sum(c.z for c in hand_co)/len(hand_co)

    # For posed verts in/near the hand, find ones with large displacement (spikes)
    rest = mesh.data.vertices
    posed = me.vertices
    spikes = []
    for i in range(len(rest)):
        # only consider verts whose rest pos is near right hand
        rc = rest[i].co
        if not (cx-0.25 <= rc.x <= cx+0.25 and cy-0.25 <= rc.y <= cy+0.25):
            continue
        disp = (posed[i].co - rc).length
        w = {groups[g.group]: round(g.weight, 3) for g in rest[i].groups}
        hand_w = w.get("hand.R", 0) + w.get("forearm.R", 0)
        torso_w = sum(v for k, v in w.items() if k in
                      ("spine", "spine.001", "spine.002", "spine.003", "chest", "torso"))
        if disp > 0.30 and hand_w < 0.6:
            spikes.append({"v": i, "disp": round(disp, 3),
                           "hand_w": round(hand_w, 3), "torso_w": round(torso_w, 3),
                           "weights": w})
    spikes.sort(key=lambda s: -s["disp"])
    eval_mesh.to_mesh_clear()

    report = {
        "vertex_groups": vg_names,
        "hand_center": [round(cx, 3), round(cy, 3), round(cz, 3)],
        "spike_count": len(spikes),
        "spikes_top": spikes[:60],
    }
    OUT.write_text(json.dumps(report, indent=2))
    print("SPIKE_COUNT", len(spikes))


main()
