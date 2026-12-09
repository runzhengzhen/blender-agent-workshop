"""Continuous-profile portrait sculpture, inferred from a frontal photograph.

Run with Blender 5.1+: blender --background --factory-startup --python
create_sculpture.py -- --preview
Omit --preview for the 2560 x 3840 final PNG and editable .blend.

The radial profile is deliberately an artistic inference, not a 3D scan.
Every surface ring has exactly the same radius at every azimuth.
"""

# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[3]))
from blender_workshop.paths import workspace_path as _bw_path


import argparse
import json
import math
import os
import sys
import bpy
from mathutils import Vector

ROOT = _bw_path('sculpture/initial')
REFERENCE = _bw_path('inputs/reference/front.jpg')
args = argparse.ArgumentParser()
args.add_argument('--preview', action='store_true')
opts = args.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene

# (height, radius), from neck to crown. The facial distances are inferred from
# the supplied frontal photo: moderate nose, soft lips/chin, full young crown.
CONTROL = [
    (.31, .435), (.43, .422), (.65, .410), (.87, .421),
    (1.035, .464), (1.155, .551), (1.255, .667),
    (1.335, .729), (1.415, .754), (1.475, .746),
    (1.535, .705), (1.585, .687),
    (1.635, .720), (1.685, .762), (1.727, .782),
    (1.765, .763), (1.790, .747),
    (1.823, .786), (1.850, .774), (1.890, .736),
    (1.935, .720), (1.975, .809),
    (2.020, .898), (2.065, .916), (2.110, .888),
    (2.200, .807), (2.300, .721), (2.390, .662),
    (2.435, .659), (2.485, .691), (2.530, .698),
    (2.585, .682), (2.680, .686), (2.790, .700),
    (2.905, .691), (3.020, .659), (3.140, .596),
    (3.245, .511), (3.335, .407), (3.405, .294),
    (3.450, .186), (3.475, .088), (3.482, .0),
]
# Compress only the neck; retain all face and crown distances.
CONTROL = [(z if z <= .43 else .43 + (z-.43)*.60 if z < 1.035 else z-.242, r)
           for z, r in CONTROL]

def pchip(points, steps=14):
    """Shape-preserving interpolation, so small lip notches do not overshoot."""
    x, y = [p[0] for p in points], [p[1] for p in points]
    h = [x[i+1] - x[i] for i in range(len(x)-1)]
    d = [(y[i+1]-y[i])/h[i] for i in range(len(h))]
    m = [d[0]] + [0.0] * (len(x)-2) + [d[-1]]
    for i in range(1, len(x)-1):
        if d[i-1]*d[i] > 0:
            w1, w2 = 2*h[i]+h[i-1], h[i]+2*h[i-1]
            m[i] = (w1+w2)/(w1/d[i-1]+w2/d[i])
    result = []
    for i in range(len(h)):
        for k in range(steps):
            t = k/steps
            r = ((2*t**3-3*t*t+1)*y[i]
                 +(t**3-2*t*t+t)*h[i]*m[i]
                 +(-2*t**3+3*t*t)*y[i+1]
                 +(t**3-t*t)*h[i]*m[i+1])
            result.append((x[i]+t*h[i], max(r, 0.0)))
    result.append(points[-1])
    return result

profile = pchip(CONTROL)
segments = 384
verts, faces = [], []
for z, r in profile[:-1]:
    for j in range(segments):
        a = math.tau*j/segments
        verts.append((r*math.cos(a), r*math.sin(a), z))
ring_count = len(profile)-1
for i in range(ring_count-1):
    for j in range(segments):
        a, b = i*segments+j, i*segments+(j+1)%segments
        faces.append((a, b, b+segments, a+segments))
bottom_pole = len(verts)
verts.append((0, 0, profile[0][0]))
top_pole = len(verts)
verts.append((0, 0, profile[-1][0]))
for j in range(segments):
    faces.append((bottom_pole, (j+1)%segments, j))
    a, b = (ring_count-1)*segments+j, (ring_count-1)*segments+(j+1)%segments
    faces.append((a, b, top_pole))
mesh = bpy.data.meshes.new('True 360 degree lathe mesh')
mesh.from_pydata(verts, [], faces)
mesh.update()
sculpture = bpy.data.objects.new('连续侧影 · 360°旋转曲面', mesh)
bpy.context.collection.objects.link(sculpture)
for poly in mesh.polygons:
    poly.use_smooth = True
sculpture['construction'] = 'x = r(z) cos(theta); y = r(z) sin(theta); theta = 0..2pi'
sculpture['profile_control_points_height_radius'] = json.dumps(CONTROL)
sculpture['portrait_note'] = 'Side profile artistically inferred from a frontal photograph, not measured.'

# Also keep the editable meridian as a curve, hidden only from the final render.
curve = bpy.data.curves.new('Editable meridian · height and radius', 'CURVE')
curve.dimensions = '3D'
spline = curve.splines.new('POLY')
spline.points.add(len(profile)-1)
for point, (z, r) in zip(spline.points, profile):
    point.co = (r, 0, z, 1)
curve_ob = bpy.data.objects.new('Profile guide · hidden in render', curve)
bpy.context.collection.objects.link(curve_ob)
curve_ob.hide_render = True
curve_ob.hide_set(True)

bronze = bpy.data.materials.new('Polished dark bronze · restrained patina')
bronze.use_nodes = True
nodes, links = bronze.node_tree.nodes, bronze.node_tree.links
bs = nodes.get('Principled BSDF')
bs.inputs['Metallic'].default_value = .94
bs.inputs['Roughness'].default_value = .33
noise = nodes.new('ShaderNodeTexNoise')
noise.inputs['Scale'].default_value = 5.0
noise.inputs['Detail'].default_value = 3.0
ramp = nodes.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].position = .20
ramp.color_ramp.elements[0].color = (.020, .018, .015, 1)
ramp.color_ramp.elements[1].position = .85
ramp.color_ramp.elements[1].color = (.070, .049, .030, 1)
links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
links.new(ramp.outputs['Color'], bs.inputs['Base Color'])
fine = nodes.new('ShaderNodeTexNoise')
fine.inputs['Scale'].default_value = 260
fine.inputs['Detail'].default_value = 2
bump = nodes.new('ShaderNodeBump')
bump.inputs['Strength'].default_value = .085
bump.inputs['Distance'].default_value = .0018
links.new(fine.outputs['Fac'], bump.inputs['Height'])
links.new(bump.outputs['Normal'], bs.inputs['Normal'])
sculpture.data.materials.append(bronze)

def bevel_mesh(obj, width, segments=4):
    mod = obj.modifiers.new('Soft manufactured edge', 'BEVEL')
    mod.width, mod.segments = width, segments
    obj.modifiers.new('Weighted surface normals', 'WEIGHTED_NORMAL')

bpy.ops.mesh.primitive_cylinder_add(vertices=192, radius=.62, depth=.105, location=(0,0,.2725))
foot = bpy.context.object
foot.name = 'Low bronze foot'
foot.data.materials.append(bronze)
bevel_mesh(foot, .017)
for poly in foot.data.polygons:
    poly.use_smooth = True

stone = bpy.data.materials.new('Charcoal stone pedestal')
stone.use_nodes = True
bs = stone.node_tree.nodes.get('Principled BSDF')
bs.inputs['Base Color'].default_value = (.087,.091,.095,1)
bs.inputs['Roughness'].default_value = .62
bpy.ops.mesh.primitive_cube_add(size=1, location=(0,0,.105))
plinth = bpy.context.object
plinth.name = 'Simple charcoal museum pedestal'
plinth.dimensions = (2.0,1.65,.21)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
plinth.data.materials.append(stone)
bevel_mesh(plinth, .011, 4)

floor_mat = bpy.data.materials.new('Seamless neutral gray gallery')
floor_mat.use_nodes = True
bs = floor_mat.node_tree.nodes.get('Principled BSDF')
bs.inputs['Base Color'].default_value = (.205,.211,.218,1)
bs.inputs['Roughness'].default_value = .85
bpy.ops.mesh.primitive_plane_add(size=200, location=(0,0,-.012))
floor = bpy.context.object
floor.name = 'Gray seamless floor and background'
floor.data.materials.append(floor_mat)

world = scene.world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (.28,.31,.35,1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value = .28

def area(name, loc, target, power, color, width, height):
    data = bpy.data.lights.new(name, 'AREA')
    data.energy, data.color = power, color
    data.shape = 'RECTANGLE'
    data.size, data.size_y = width, height
    ob = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler()
    return ob

area('Large soft key · upper left', (-3.8,-4.8,6.1), (0,0,1.9), 950, (1,.93,.83), 3.1, 4.6)
area('Tall cool edge reflection', (3.2,1.6,4.6), (0,0,1.8), 1000, (.82,.89,1), 1.8, 4.5)
area('Gentle frontal strip reflection', (-.8,-5.0,2.8), (0,0,1.7), 210, (1,.98,.95), .7, 3.8)
area('Broad overhead fill', (0,1.8,6.3), (0,0,1.0), 400, (1,.97,.91), 4.0, 3.0)

cam_data = bpy.data.cameras.new('Museum portrait camera')
cam = bpy.data.objects.new('Museum portrait camera', cam_data)
bpy.context.collection.objects.link(cam)
cam.location = (3.8,-9.2,4.20)
target = Vector((0,0,1.60))
cam.rotation_euler = (target-cam.location).to_track_quat('-Z','Y').to_euler()
cam_data.type = 'ORTHO'
cam_data.ortho_scale = 4.30
cam_data.lens = 80
scene.camera = cam

scene.render.engine = 'CYCLES'
scene.cycles.samples = 32 if opts.preview else 64
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = .035 if opts.preview else .018
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 7
scene.render.threads_mode = 'AUTO'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    gpu_found = False
    for device in prefs.devices:
        device.use = device.type == 'METAL'
        gpu_found |= device.use
        print('RENDER_DEVICE', device.name, device.type, device.use, flush=True)
    # CPU is reliable in headless mode on this machine; Metal's initial shader
    # compilation can stall. Devices remain discoverable for interactive edits.
    scene.cycles.device = 'CPU'
except Exception as exc:
    print('CPU_RENDER_FALLBACK', str(exc), flush=True)
    scene.cycles.device = 'CPU'

scene.render.resolution_x = 1000 if opts.preview else 2560
scene.render.resolution_y = 1500 if opts.preview else 3840
scene.render.resolution_percentage = 100
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.render.image_settings.color_depth = '16'
scene.render.image_settings.compression = 20
scene.render.film_transparent = False
scene.render.filepath = os.path.join(ROOT, 'preview.png' if opts.preview else '连续侧影_最终高清.png')
scene['artwork_note'] = 'True 360 degree lathe portrait study. Profile artistically inferred from the supplied frontal photograph; not a scan.'
scene['source_reference'] = REFERENCE
scene['dimensions_px'] = f'{scene.render.resolution_x} x {scene.render.resolution_y}'

# The original photo is read and packed as an internal reference; never changed.
ref = bpy.data.images.load(REFERENCE, check_existing=True)
ref.name = 'Source portrait · reference only'
ref.use_fake_user = True
ref.pack()
notes = bpy.data.texts.new('ABOUT · 制作说明')
notes.write('连续侧影：由单条高度—半径曲线绕竖直中轴旋转360°构成。\n'
            '人物来源为用户正面照片。侧面鼻部投影、额头、唇部与下巴均为艺术化推测，并非扫描还原。\n'
            '构造参考 Renato Bertelli 1933 年 Profilo continuo 的旋转曲面方法。\n'
            '场景包含连续闭合网格、隐藏的可编辑轮廓导线、材质、相机、灯光、打包参考照片。\n')

bpy.context.view_layer.objects.active = sculpture
bpy.ops.object.select_all(action='DESELECT')
sculpture.select_set(True)
for screen in bpy.data.screens:
    for area_ui in screen.areas:
        if area_ui.type == 'VIEW_3D':
            area_ui.spaces.active.region_3d.view_perspective = 'CAMERA'

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, '连续侧影.blend' if not opts.preview else 'preview.blend'))
print('BEGIN_RENDER', scene.render.filepath, flush=True)
bpy.ops.render.render(write_still=True)
print('COMPLETED_RENDER', scene.render.filepath, flush=True)
