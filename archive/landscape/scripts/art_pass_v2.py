"""Refine real scene geometry, material scale and lighting; preserve v1 deliverables."""

# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[3]))
from blender_workshop.paths import workspace_path as _bw_path

import bpy, math, random, json
from pathlib import Path
from mathutils import Vector, noise

ROOT=Path(_bw_path("landscape"))
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'YuanqiMa_Morning_Valley.blend'))
scene=bpy.context.scene
random.seed(2412)
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='METAL';prefs.get_devices()
for d in prefs.devices:d.use=d.type=='METAL'
assert any(d.use and d.type=='METAL' for d in prefs.devices)
scene.cycles.device='GPU'

# Full source canopy: do not decimate transparent leaf cards into triangles.
old_tree=bpy.data.objects['tree_small_02_LOD0']
old_mesh=old_tree.data
before=set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=str(ROOT/'assets/tree_small_02/tree_small_02.gltf'))
imported=[o for o in bpy.data.objects if o not in before]
full=next(o for o in imported if o.type=='MESH')
bpy.ops.object.select_all(action='DESELECT');full.select_set(True)
bpy.context.view_layer.objects.active=full
full.parent=None;full.location=(0,0,0)
bpy.ops.object.transform_apply(location=False,rotation=True,scale=True)
cx=sum(v[0] for v in full.bound_box)/8;cy=sum(v[1] for v in full.bound_box)/8
low=min(v.co.z for v in full.data.vertices)
for v in full.data.vertices:v.co-=Vector((cx,cy,low))
for idx,mat in enumerate(full.data.materials):
    original=bpy.data.materials.get(mat.name.rsplit('.',1)[0])
    if original:full.data.materials[idx]=original
replaced=0
for ob in list(scene.objects):
    if ob is not full and ob.type=='MESH' and ob.data==old_mesh:
        ob.data=full.data;replaced+=1
# Imported staging objects are unused after swapping shared mesh references.
for ob in imported:bpy.data.objects.remove(ob,do_unlink=True)
print('Full canopy restored:',replaced,flush=True)

def scan(nodes,links,asset,coord,normal=True):
    result={}
    for kind,suffix in [('color','diff'),('rough','rough'),('normal','nor_gl'),('height','disp')]:
        path=ROOT/'assets'/asset/(asset+'_'+suffix+'_4k.jpg')
        if not path.exists():continue
        tex=nodes.new('ShaderNodeTexImage');tex.label=asset+' / '+kind
        tex.image=bpy.data.images.load(str(path),check_existing=True)
        if kind!='color':tex.image.colorspace_settings.name='Non-Color'
        tex.projection='BOX';tex.projection_blend=.25
        links.new(coord,tex.inputs['Vector']);result[kind]=tex.outputs['Color']
    return result

def scaled(nodes,links,source,factor):
    v=nodes.new('ShaderNodeVectorMath');v.operation='SCALE';v.inputs['Scale'].default_value=factor
    links.new(source,v.inputs[0]);return v.outputs['Vector']

def mix(nodes,links,a,b,factor):
    m=nodes.new('ShaderNodeMixRGB');links.new(a,m.inputs[1]);links.new(b,m.inputs[2]);links.new(factor,m.inputs[0]);return m.outputs[0]

# One continuous substrate: coherent albedo, normal, roughness and height per biome.
mat=bpy.data.materials.new('V2 / actual soil and meadow / metre scale');mat.use_nodes=True
n=mat.node_tree.nodes;l=mat.node_tree.links;bs=n.get('Principled BSDF')
geom=n.new('ShaderNodeNewGeometry')
uv=scaled(n,l,geom.outputs['Position'],.33)
meadow=scan(n,l,'aerial_grass_rock',scaled(n,l,geom.outputs['Position'],.18))
dirt=scan(n,l,'dirt',uv)
attr=n.new('ShaderNodeVertexColor');attr.layer_name='Trail'
for kind,socket in [('color','Base Color'),('rough','Roughness')]:
    l.new(mix(n,l,meadow[kind],dirt[kind],attr.outputs['Color']),bs.inputs[socket])
nm=n.new('ShaderNodeNormalMap');nm.inputs['Strength'].default_value=.55
l.new(mix(n,l,meadow['normal'],dirt['normal'],attr.outputs['Color']),nm.inputs['Color'])
height=mix(n,l,meadow['height'],dirt['height'],attr.outputs['Color'])
bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.35;bump.inputs['Distance'].default_value=.065
l.new(height,bump.inputs['Height']);l.new(nm.outputs['Normal'],bump.inputs['Normal']);l.new(bump.outputs[0],bs.inputs['Normal'])
ground=bpy.data.objects['Valley floor • continuous sculpted trail']
ground.data.materials.clear();ground.data.materials.append(mat)

# Rock shader uses world-space scan and altitude vegetation rather than grey noise alone.
rock=bpy.data.materials.new('V2 / layered weathered geology');rock.use_nodes=True
n=rock.node_tree.nodes;l=rock.node_tree.links;bs=n.get('Principled BSDF');g=n.new('ShaderNodeNewGeometry')
maps=scan(n,l,'rock_face',scaled(n,l,g.outputs['Position'],.035))
l.new(maps['color'],bs.inputs['Base Color']);l.new(maps['rough'],bs.inputs['Roughness'])
nm=n.new('ShaderNodeNormalMap');nm.inputs['Strength'].default_value=.8;l.new(maps['normal'],nm.inputs['Color'])
b=n.new('ShaderNodeBump');b.inputs['Strength'].default_value=.35;b.inputs['Distance'].default_value=.35
l.new(maps['height'],b.inputs['Height']);l.new(nm.outputs[0],b.inputs['Normal']);l.new(b.outputs[0],bs.inputs['Normal'])
for ob in bpy.data.collections['04 • DISTANT GEOLOGY'].objects:
    ob.data.materials.clear();ob.data.materials.append(rock)
    # Fine erosion breaks the previously smooth, rounded silhouettes.
    for v in ob.data.vertices:
        if v.co.z>8:
            displacement=noise.noise_vector(v.co*.055)
            v.co+=displacement*min(4.5,v.co.z*.045)

# Weathered fence: less glossy, uneven split rails, muted wood colour.
wood=bpy.data.materials['Weathered chestnut • grain']
wood.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value=.94
ramp=wood.node_tree.nodes.get('Color Ramp')
ramp.color_ramp.elements[0].color=(.04,.032,.021,1)
ramp.color_ramp.elements[1].color=(.18,.16,.12,1)
for ob in bpy.data.collections['02 • TRAIL / fence / stones'].objects:
    if ob.name.startswith('Fence /'):
        for v in ob.data.vertices:
            v.co.x+=noise.noise(v.co*6)*.014
            v.co.y+=noise.noise(v.co*8+Vector((7,4,1)))*.012

# Broad soft dawn light; keep the visual direction coherent with the sky.
sun=bpy.data.objects['Morning sun • 9 degrees']
sun.rotation_euler=Vector((-.72,.31,-.41)).to_track_quat('-Z','Y').to_euler()
sun.data.energy=3.0;sun.data.angle=math.radians(1.2);sun.data.color=(1,.80,.56)
scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.38
fog=bpy.data.materials['Valley atmosphere • aerial perspective'].node_tree.nodes.get('Principled Volume')
fog.inputs['Density'].default_value=.00065;fog.inputs['Color'].default_value=(.61,.72,.83,1)
scene.view_settings.exposure=.35

# Opening view stays at horseback eye height. No text/signs added.
scene.camera=bpy.data.objects['01 / rider eye • 2.25 m']
scene.render.resolution_x=1920;scene.render.resolution_y=1080;scene.render.resolution_percentage=100
scene.cycles.samples=48;scene.cycles.adaptive_threshold=.035
scene.cycles.transparent_max_bounces=20
bpy.ops.file.pack_all()
scene.render.filepath=str(ROOT/'renders/06_rider_v2_review.png')
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'YuanqiMa_Morning_Valley_v2.blend'))
bpy.ops.render.render(write_still=True)
print('V2_RENDER_READY',flush=True)
