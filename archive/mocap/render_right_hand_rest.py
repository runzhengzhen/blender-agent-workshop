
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


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    arm = bpy.data.objects[ARM]
    mesh = bpy.data.objects[MESH]

    # REST pose - clear all rotation
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bpy.ops.pose.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()

    # frame right hand from posed-hand vertex group center in rest
    hand_i = mesh.vertex_groups["hand.R"].index
    fore_i = mesh.vertex_groups["forearm.R"].index
    mw = mesh.matrix_world
    pts = [mw @ v.co for v in mesh.data.vertices
           if any(g.group in (hand_i, fore_i) and g.weight > 0.4 for g in v.groups)]
    ctr = sum(pts, Vector()) / len(pts)

    cam_data = bpy.data.cameras.new("C")
    cam = bpy.data.objects.new("C", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = ctr + Vector((0.7, -0.7, 0.1))
    cam.rotation_euler = (ctr - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam_data.lens = 90
    bpy.context.scene.camera = cam
    ld = bpy.data.lights.new("S", "SUN"); ld.energy = 5
    lt = bpy.data.objects.new("S", ld)
    lt.rotation_euler = Euler((math.radians(50), math.radians(25), 0))
    bpy.context.scene.collection.objects.link(lt)

    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = 900
    sc.render.resolution_y = 900
    sc.render.filepath = str(OUTDIR / "right_hand_REST.png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED right_hand_REST.png ctr", tuple(round(c, 3) for c in ctr))


main()
