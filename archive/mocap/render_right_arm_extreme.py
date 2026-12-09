
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import math
from pathlib import Path
import bpy
from mathutils import Euler

ROOT = Path(_bw_path('mocap'))
BLEND = ROOT / "output/blender/model53_rigify_human_metarig.blend"
OUTDIR = ROOT / "output/blender/lasi_renders"
OUTDIR.mkdir(exist_ok=True)
ARM = "Model53_Rigify_Human_Metarig"
MESH = "Model53_Mesh"


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def web_right_arm_pose(raise_=1.18, side=0.0, reach=0.0, forearm_reach=0.0,
                       elbow=0.24, upper_angle=-0.14):
    # mirror of RealModelCat applyRotation for the right side
    armReachX = clamp(-1 * reach * 0.22 + raise_ * 0.04, -0.3, 0.3)
    armLiftZ = clamp(0.14 + 0.04 - raise_ * 1.68 + (-side) * 0.05, -1.72, 1.42)
    maxFold = 0.12 if raise_ < 0.2 else 0.58
    elbowFold = clamp(0.02 + elbow * 0.34 + raise_ * 0.1, -0.02, maxFold)
    foreReachX = clamp(-1 * forearm_reach * 0.16, -0.22, 0.22)
    return {
        "shoulder.R": (armReachX * 0.38, side * 0.2,
                       raise_ * 0.18 - reach * 0.06 - side * 0.04),
        "upper_arm.R": (armReachX * 1.12 + side * 0.24,
                        side * 0.22 - reach * 0.08,
                        armLiftZ + (upper_angle - (-0.14)) * 0.08),
        "forearm.R": (foreReachX * 1.2, -forearm_reach * 0.1,
                      -elbowFold * 0.82),
        "hand.R": (-forearm_reach * 0.14, 0.0, -raise_ * 0.08 - reach * 0.05),
    }


def setup_camera_light():
    cam_data = bpy.data.cameras.new("LasiCam")
    cam = bpy.data.objects.new("LasiCam", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = (2.6, -2.2, 1.4)
    cam.rotation_euler = Euler((math.radians(78), 0, math.radians(50)), "XYZ")
    bpy.context.scene.camera = cam
    light_data = bpy.data.lights.new("Sun", "SUN")
    light_data.energy = 4.0
    light = bpy.data.objects.new("Sun", light_data)
    light.rotation_euler = Euler((math.radians(45), math.radians(20), 0), "XYZ")
    bpy.context.scene.collection.objects.link(light)


def render(name):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = 720
    sc.render.resolution_y = 900
    sc.render.filepath = str(OUTDIR / name)
    bpy.ops.render.render(write_still=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    arm = bpy.data.objects[ARM]
    setup_camera_light()

    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bpy.ops.pose.select_all(action="DESELECT")
    for bn, rot in web_right_arm_pose(raise_=1.18, reach=1.0, forearm_reach=1.0).items():
        b = arm.pose.bones.get(bn)
        if b:
            b.rotation_mode = "XYZ"
            b.rotation_euler = Euler(rot, "XYZ")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    render("right_arm_extreme.png")
    print("RENDERED", OUTDIR / "right_arm_extreme.png")


main()
