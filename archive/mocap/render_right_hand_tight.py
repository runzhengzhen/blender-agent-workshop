
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import math
from pathlib import Path
import bpy
from mathutils import Euler, Vector

ROOT = Path(_bw_path('mocap'))
BLEND = ROOT / "output/blender/model53_rigify_human_metarig.blend"
OUTDIR = ROOT / "output/blender/lasi_renders"
ARM = "Model53_Rigify_Human_Metarig"
MESH = "Model53_Mesh"


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def web_right_arm_pose(raise_=1.18, reach=1.0, forearm_reach=1.0, elbow=0.24):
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


def pose_arm(arm):
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bpy.ops.pose.select_all(action="DESELECT")
    for bn, rot in web_right_arm_pose().items():
        b = arm.pose.bones.get(bn)
        if b:
            b.rotation_mode = "XYZ"
            b.rotation_euler = Euler(rot, "XYZ")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    arm = bpy.data.objects[ARM]
    mesh = bpy.data.objects[MESH]
    pose_arm(arm)

    # world bbox of posed hand+forearm verts to aim & frame tightly
    deps = bpy.context.evaluated_depsgraph_get()
    em = mesh.evaluated_get(deps)
    me = em.to_mesh()
    hand_i = mesh.vertex_groups["hand.R"].index
    fore_i = mesh.vertex_groups["forearm.R"].index
    mw = mesh.matrix_world
    pts = []
    for v in mesh.data.vertices:
        if any(g.group in (hand_i, fore_i) and g.weight > 0.4 for g in v.groups):
            pts.append(mw @ me.vertices[v.index].co)
    em.to_mesh_clear()
    ctr = sum(pts, Vector()) / len(pts)

    cam_data = bpy.data.cameras.new("C")
    cam = bpy.data.objects.new("C", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = ctr + Vector((0.9, -0.9, 0.15))
    cam.rotation_euler = (ctr - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam_data.lens = 95
    bpy.context.scene.camera = cam
    ld = bpy.data.lights.new("S", "SUN"); ld.energy = 5
    lt = bpy.data.objects.new("S", ld)
    lt.rotation_euler = Euler((math.radians(50), math.radians(25), 0))
    bpy.context.scene.collection.objects.link(lt)

    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = 900
    sc.render.resolution_y = 900
    sc.render.filepath = str(OUTDIR / "right_hand_tight.png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED right_hand_tight.png ctr", tuple(round(c, 3) for c in ctr))


main()
