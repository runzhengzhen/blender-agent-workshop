"""Authored, metre-scale riding valley. Run with Blender 5.1 in background mode.
Scanned botanical details: Poly Haven CC0; landforms/placement/path/fence: original.
"""

# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[3]))
from blender_workshop.paths import workspace_path as _bw_path

import bpy, math, random, json, sys, time
from pathlib import Path
from mathutils import Vector, noise

ROOT = Path(_bw_path("landscape"))
ASSETS = ROOT / 'assets'
random.seed(2077)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.render.engine = 'CYCLES'
scene.cycles.samples = 64
scene.cycles.use_denoising = True
scene.cycles.adaptive_threshold = 0.035
scene.cycles.max_bounces = 8
scene.cycles.transparent_max_bounces = 16
scene.cycles.volume_bounces = 1
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for device in prefs.devices: device.use = device.type == 'METAL'
    scene.cycles.device = 'GPU'
except Exception as e:
    print('CPU fallback:', e, flush=True)
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.resolution_percentage = 65
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.view_settings.exposure = 0.2
scene.render.film_transparent = False

def collection(name):
    c = bpy.data.collections.new(name); scene.collection.children.link(c); return c

land = collection('01 • AUTHORED TERRAIN / metres')
details = collection('02 • TRAIL / fence / stones')
vegetation = collection('03 • BOTANICAL INSTANCES')
mountains = collection('04 • DISTANT GEOLOGY')
atmosphere = collection('05 • LIGHT / atmosphere')
masters = collection('90 • CC0 SOURCE MESHES (hidden originals)')
cameras = collection('06 • REVIEW CAMERAS')

def mesh_object(name, vertices, faces, target, materials=()):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces); mesh.update()
    ob = bpy.data.objects.new(name, mesh); target.objects.link(ob)
    for mat in materials: mesh.materials.append(mat)
    for p in mesh.polygons: p.use_smooth = True
    return ob

def material(name, color, roughness=0.8):
    m=bpy.data.materials.new(name);m.use_nodes=True
    b=m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(*color,1)
    b.inputs['Roughness'].default_value=roughness
    return m

def image_node(nodes, filename, non_color=False):
    node=nodes.new('ShaderNodeTexImage');node.image=bpy.data.images.load(str(filename),check_existing=True)
    if non_color:node.image.colorspace_settings.name='Non-Color'
    return node

def path_x(y):return 7.5*math.sin((y+20)*.022)+4*math.sin(y*.058)

def path_width(y):return 2.35 + 0.22*math.sin(y*.12)

def terrain_z(x,y):
    dist=abs(x-path_x(y))
    z=0.72*math.sin(y*.018)+.3*math.sin(x*.042+y*.032)
    z+=.50*noise.fractal(Vector((x*.028,y*.028,2.7)),1,2,4)
    z+=.11*noise.noise(Vector((x*.4,y*.4,1)))
    z+=max(0,abs(x)-22)**1.32*.016
    z-=.13*math.exp(-(dist/path_width(y))**6)
    z+=.017*noise.noise(Vector((x*8,y*8,4)))
    return z

def terrain_material():
    m=material('Meadow • world-scale scan / path blend',(.18,.24,.09));n=m.node_tree.nodes;l=m.node_tree.links
    bs=n.get('Principled BSDF'); uv=n.new('ShaderNodeTexCoord')
    color=image_node(n,ASSETS/'ground/forrest_ground_01_diff_4k.jpg')
    rough=image_node(n,ASSETS/'ground/forrest_ground_01_rough_4k.jpg',True)
    normal=image_node(n,ASSETS/'ground/forrest_ground_01_nor_gl_4k.jpg',True)
    disp=image_node(n,ASSETS/'ground/forrest_ground_01_disp_4k.jpg',True)
    for tex in (color,rough,normal,disp):l.new(uv.outputs['UV'],tex.inputs['Vector'])
    attr=n.new('ShaderNodeVertexColor');attr.layer_name='Trail'
    base=n.new('ShaderNodeMixRGB');base.blend_type='MULTIPLY';base.inputs[0].default_value=.8
    base.inputs[2].default_value=(.23,.34,.08,1);l.new(color.outputs['Color'],base.inputs[1])
    mix=n.new('ShaderNodeMixRGB');l.new(attr.outputs['Color'],mix.inputs[0]);l.new(base.outputs[0],mix.inputs[1]);l.new(color.outputs['Color'],mix.inputs[2])
    l.new(mix.outputs[0],bs.inputs['Base Color']);l.new(rough.outputs['Color'],bs.inputs['Roughness'])
    nm=n.new('ShaderNodeNormalMap');nm.inputs['Strength'].default_value=.65;l.new(normal.outputs['Color'],nm.inputs['Color'])
    bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.27;bump.inputs['Distance'].default_value=.055
    l.new(disp.outputs['Color'],bump.inputs['Height']);l.new(nm.outputs['Normal'],bump.inputs['Normal']);l.new(bump.outputs['Normal'],bs.inputs['Normal'])
    return m

terrain_mat=terrain_material()
verts=[];faces=[]
NX,NY=260,360
for j in range(NY+1):
    y=-80+j*1.15
    for i in range(NX+1):
        x=-150+i*300/NX
        verts.append((x,y,terrain_z(x,y)))
for j in range(NY):
    for i in range(NX):
        a=j*(NX+1)+i;faces.append((a,a+1,a+NX+2,a+NX+1))
ground=mesh_object('Valley floor • continuous sculpted trail',verts,faces,land,[terrain_mat])
uv=ground.data.uv_layers.new(name='World 4 metre repeat')
color=ground.data.color_attributes.new(name='Trail',type='FLOAT_COLOR',domain='POINT')
for i,v in enumerate(ground.data.vertices):
    x,y,z=v.co
    edge=abs(x-path_x(y))-path_width(y)
    blend=max(0,min(1,.5-edge*2.5 + noise.noise(Vector((x*2,y*2,4)))*.25))
    color.data[i].color=(blend,blend,blend,1)
for loop in ground.data.loops:
    v=ground.data.vertices[loop.vertex_index].co;uv.data[loop.index].uv=(v.x/4,v.y/4)

def load_sources(asset):
    before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(ASSETS/asset/(asset+'.gltf')))
    imported=[o for o in bpy.data.objects if o not in before]
    meshes=[o for o in imported if o.type=='MESH']
    for ob in meshes:
        # Preserve vertex-space scale, recenter each botanical source at its ground contact.
        bpy.context.view_layer.objects.active=ob
        bpy.ops.object.select_all(action='DESELECT');ob.select_set(True)
        ob.parent=None
        ob.location=(0,0,0)
        bpy.ops.object.transform_apply(location=False,rotation=True,scale=True)
        min_z=min(v.co.z for v in ob.data.vertices)
        bounds=ob.bound_box
        cx=sum(v[0] for v in bounds)/8;cy=sum(v[1] for v in bounds)/8
        for v in ob.data.vertices:v.co-=Vector((cx,cy,min_z))
        if asset=='tree_small_02':
            mod=ob.modifiers.new('Source LOD • preserve branching','DECIMATE');mod.ratio=.055
            bpy.ops.object.modifier_apply(modifier=mod.name)
        for c in list(ob.users_collection):c.objects.unlink(ob)
        masters.objects.link(ob);ob.location=(0,0,-500)
        ob['source']='https://polyhaven.com/a/'+asset
        ob['license']='CC0 1.0'
    for ob in imported:
        if ob.type!='MESH':bpy.data.objects.remove(ob,do_unlink=True)
    print('LOADED',asset,[(o.name,len(o.data.vertices)) for o in meshes],flush=True)
    return meshes

grass=load_sources('grass_medium_01')
rocks=load_sources('rock_moss_set_01')
ferns=load_sources('fern_02')
flowers=load_sources('flower_heliophila')
trees=load_sources('tree_small_02')

def scatter(name,source,points,scales,rotations):
    ob=mesh_object(name,points,[],vegetation)
    for attr_name,values in [('plant_scale',scales),('plant_rotation',rotations)]:
        attr=ob.data.attributes.new(attr_name,'FLOAT_VECTOR','POINT')
        for entry,value in zip(attr.data,values):entry.vector=value
    ng=bpy.data.node_groups.new(name+' • instancing','GeometryNodeTree')
    ng.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    n=ng.nodes;l=ng.links;i=n.new('NodeGroupInput');o=n.new('NodeGroupOutput')
    info=n.new('GeometryNodeObjectInfo');info.inputs['Object'].default_value=source;info.transform_space='ORIGINAL'
    inst=n.new('GeometryNodeInstanceOnPoints');l.new(i.outputs['Geometry'],inst.inputs['Points']);l.new(info.outputs['Geometry'],inst.inputs['Instance'])
    for a,socket in [('plant_scale','Scale'),('plant_rotation','Rotation')]:
        node=n.new('GeometryNodeInputNamedAttribute');node.data_type='FLOAT_VECTOR';node.inputs['Name'].default_value=a;l.new(node.outputs['Attribute'],inst.inputs[socket])
    l.new(inst.outputs['Instances'],o.inputs['Geometry'])
    mod=ob.modifiers.new('Shared mesh • no realization','NODES');mod.node_group=ng
    return ob

def sample_grass():
    # Dense foreground, progressively wider spacing behind the riding route.
    prototypes=[o for o in grass if any(t in o.name for t in ['tall','mid_b','small_a','mid_c'])]
    buckets={o.name:([],[],[]) for o in prototypes}
    for _ in range(190000):
        y=random.uniform(-32,170);x=random.uniform(-58,58)
        dist=abs(x-path_x(y));edge=dist-path_width(y)
        if edge<.05:continue
        if random.random()>max(.05,min(1,30/max(12,y+38))):continue
        if dist>32 and random.random()>.25:continue
        source=random.choice(prototypes);p,s,r=buckets[source.name]
        height=random.uniform(.65,1.55)
        if edge<.7:height*=.55
        p.append((x,y,terrain_z(x,y)-.014));s.append((height,height,height));r.append((random.uniform(-.1,.1),random.uniform(-.1,.1),random.uniform(0,math.tau)))
    for src in prototypes:
        p,s,r=buckets[src.name];scatter('Meadow grass • '+src.name,src,p,s,r)
        print('GRASS',src.name,len(p),flush=True)

sample_grass()

def instance(name,src,x,y,scale,rotation=0,zoffset=0,target=vegetation):
    ob=bpy.data.objects.new(name,src.data);target.objects.link(ob)
    ob.location=(x,y,terrain_z(x,y)+zoffset);ob.rotation_euler.z=rotation
    ob.scale=(scale,scale,scale);return ob

for i in range(125):
    y=random.uniform(-30,215)
    side=-1 if i%2 else 1
    x=path_x(y)+side*random.uniform(20,63)
    instance('Birch woodland • %03d'%i,trees[0],x,y,random.uniform(1.15,2.35),random.random()*math.tau)
# A few deliberately placed framing trees, kept clear of the trail.
for x,y,s in [(-11,-4,2.25),(-17,10,2.05),(18,18,2.05),(25,39,2.1),(-27,68,2.4),(-15,112,2.1)]:
    instance('Hero birch • silver canopy',trees[0],x,y,s,random.random()*math.tau)

for i in range(210):
    y=random.uniform(-24,115);side=random.choice([-1,1]);x=path_x(y)+side*random.uniform(3.1,18)
    src=random.choice(rocks);scale=random.uniform(.08,.32)
    if i%35==0:scale=.55
    instance('Mossy glacial stone • %03d'%i,src,x,y,scale,random.random()*math.tau,-.025)
for family,count in [(ferns,140),(flowers,320)]:
    for i in range(count):
        y=random.uniform(-24,85);x=path_x(y)+random.choice([-1,1])*random.uniform(3.1,15)
        if family is ferns and abs(x-path_x(y))<8:continue
        src=random.choice(family)
        instance(('Fern' if family is ferns else 'Blue wildflower')+' • %03d'%i,src,x,y,random.uniform(.38,.9),random.random()*math.tau)

# Original split-rail fence with grain and weathering, no signage.
wood=material('Weathered chestnut • grain',(.20,.135,.067),.86)
n=wood.node_tree.nodes;l=wood.node_tree.links;b=n.get('Principled BSDF')
tex=n.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=5;tex.inputs['Detail'].default_value=4
coord=n.new('ShaderNodeTexCoord');mapping=n.new('ShaderNodeVectorMath');mapping.operation='MULTIPLY';mapping.inputs[1].default_value=(16,16,.8)
l.new(coord.outputs['Generated'],mapping.inputs[0]);l.new(mapping.outputs['Vector'],tex.inputs['Vector'])
ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].color=(.055,.034,.017,1);ramp.color_ramp.elements[1].color=(.29,.21,.12,1)
l.new(tex.outputs['Fac'],ramp.inputs[0]);l.new(ramp.outputs['Color'],b.inputs['Base Color'])
bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.28;bump.inputs['Distance'].default_value=.04
l.new(tex.outputs['Fac'],bump.inputs['Height']);l.new(bump.outputs['Normal'],b.inputs['Normal'])

def beam(name,a,b,r1,r2,mat,target=details,sides=7):
    direction=Vector(b)-Vector(a);length=direction.length
    vs=[];fs=[]
    for z,r in [(0,r1),(length,r2)]:
        for j in range(sides):
            theta=j*math.tau/sides;vs.append((math.cos(theta)*r,math.sin(theta)*r,z))
    for j in range(sides):fs.append((j,(j+1)%sides,(j+1)%sides+sides,j+sides))
    fs += [tuple(reversed(range(sides))),tuple(range(sides,2*sides))]
    ob=mesh_object(name,vs,fs,target,[mat]);ob.location=a
    ob.rotation_euler=direction.to_track_quat('Z','Y').to_euler();return ob

post_positions=[]
for i in range(21):
    y=-21+i*3.2;x=path_x(y)-5.9-.2*math.sin(i)
    z=terrain_z(x,y);post_positions.append(Vector((x,y,z)))
    beam('Fence / hand split post %02d'%i,(x,y,z-.2),(x+.04,y+.06,z+1.25),.085,.065,wood)
for i,(a,b) in enumerate(zip(post_positions,post_positions[1:])):
    for h in [.45,.97]:beam('Fence / rail %02d'%i,a+Vector((0,0,h)),b+Vector((0,0,h)),.054,.048,wood)

# Authored erosion ridges: independent mesh landforms, not backdrop images.
rockmat=material('Alpine geology • strata / lichen',(.24,.27,.25),.9)
n=rockmat.node_tree.nodes;l=rockmat.node_tree.links;b=n.get('Principled BSDF')
geom=n.new('ShaderNodeNewGeometry');tex=n.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=.085;tex.inputs['Detail'].default_value=6;tex.inputs['Roughness'].default_value=.75
l.new(geom.outputs['Position'],tex.inputs['Vector'])
ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].position=.23;ramp.color_ramp.elements[0].color=(.085,.11,.10,1)
ramp.color_ramp.elements[1].position=.77;ramp.color_ramp.elements[1].color=(.46,.46,.40,1)
l.new(tex.outputs['Fac'],ramp.inputs[0]);l.new(ramp.outputs['Color'],b.inputs['Base Color'])
bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.5;bump.inputs['Distance'].default_value=1.2;l.new(tex.outputs['Fac'],bump.inputs['Height']);l.new(bump.outputs['Normal'],b.inputs['Normal'])

for idx,(cx,cy,rx,ry,height) in enumerate([(-200,340,240,210,170),(140,470,240,250,255),(-90,570,230,230,280),(370,535,260,280,215),(-400,500,240,280,240)]):
    vs=[];fs=[];res=110
    for j in range(res+1):
        v=-1+2*j/res
        for i in range(res+1):
            u=-1+2*i/res;x=cx+u*rx;y=cy+v*ry
            r=(u*u+v*v)**.5
            base=max(0,1-r)**1.2
            ridges=noise.ridged_multi_fractal(Vector((x*.012,y*.012,idx+3)),1.1,2.2,5,1,2)
            z=base*height*(.56+.33*ridges)-13
            vs.append((x,y,z))
    for j in range(res):
        for i in range(res):
            a=j*(res+1)+i;fs.append((a,a+1,a+res+2,a+res+1))
    mesh_object('Ridge %02d • erosion mesh'%idx,vs,fs,mountains,[rockmat])

# Atmosphere: high dynamic range real sky plus a broad low morning sun.
world=bpy.data.worlds.new('Morning sky • Poly Haven CC0');world.use_nodes=True;scene.world=world
n=world.node_tree.nodes;l=world.node_tree.links;n.clear()
out=n.new('ShaderNodeOutputWorld');bg=n.new('ShaderNodeBackground');bg.inputs['Strength'].default_value=.55
env=n.new('ShaderNodeTexEnvironment');env.image=bpy.data.images.load(str(ASSETS/'kloppenheim_06_puresky_4k.hdr'))
coords=n.new('ShaderNodeTexCoord');mapping=n.new('ShaderNodeMapping');mapping.inputs['Rotation'].default_value[2]=.7
l.new(coords.outputs['Generated'],mapping.inputs['Vector']);l.new(mapping.outputs['Vector'],env.inputs['Vector']);l.new(env.outputs['Color'],bg.inputs['Color']);l.new(bg.outputs[0],out.inputs[0])
sun_data=bpy.data.lights.new('Morning sun • 9 degrees','SUN');sun=bpy.data.objects.new(sun_data.name,sun_data);atmosphere.objects.link(sun)
sun.rotation_euler=(math.radians(69),math.radians(-18),math.radians(-125));sun_data.energy=2.5;sun_data.angle=math.radians(2.5);sun_data.color=(1,.86,.65)

fog=material('Valley atmosphere • aerial perspective',(.5,.5,.5))
n=fog.node_tree.nodes;n.clear();out=n.new('ShaderNodeOutputMaterial');vol=n.new('ShaderNodeVolumePrincipled');vol.inputs['Density'].default_value=.0012;vol.inputs['Color'].default_value=(.70,.78,.85,1);vol.inputs['Anisotropy'].default_value=.25;fog.node_tree.links.new(vol.outputs['Volume'],out.inputs['Volume'])
bpy.ops.mesh.primitive_cube_add(size=2,location=(0,310,110));ob=bpy.context.object;ob.name='Atmosphere / valley haze';ob.scale=(600,650,180)
for c in list(ob.users_collection):c.objects.unlink(ob)
atmosphere.objects.link(ob);ob.data.materials.append(fog)

def camera(name,position,target,lens):
    data=bpy.data.cameras.new(name);ob=bpy.data.objects.new(name,data);cameras.objects.link(ob)
    ob.location=position;ob.rotation_euler=(Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler()
    data.lens=lens;data.clip_end=2500;data.clip_start=.05;data.dof.use_dof=False
    return ob

scene.camera=camera('01 / rider eye • 2.25 m',(path_x(-18),-18,terrain_z(path_x(-18),-18)+2.25),(path_x(45),65,8),28)
camera('02 / ground detail',(-1,-14,terrain_z(-1,-14)+.65),(-4,-5,1.0),48)
camera('03 / valley overview',(32,-40,23),(0,70,9),32)
scene['project']='元气马骑马士 / Morning Valley'
scene['stage']='Blender environment look development, not device-validated runtime content'
scene['units']='metres'
scene['asset_license']='Poly Haven sources: CC0. See assets/download_manifest.json'
scene['zero_text']='No signs, written UI or watermarks in environment renders.'

# Leave a useful solid-mode camera view and never auto-start playback on opening.
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_perspective='CAMERA'
            area.spaces.active.clip_end=2500
scene.render.filepath=str(ROOT/'renders/01_rider_preview.png')
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Morning_Valley_Master.blend'))
report={'mesh_objects':sum(o.type=='MESH' for o in scene.objects),'source_mesh_vertices':sum(len(m.vertices) for m in bpy.data.meshes),'file':'Morning_Valley_Master.blend','camera_height_m':2.25,'render_engine':'Cycles / Metal','sources':sorted(set(e['asset'] for e in json.loads((ASSETS/'download_manifest.json').read_text())))}
(ROOT/'build_report.json').write_text(json.dumps(report,indent=2))
print('SCENE_SAVED',report,flush=True)
if '--no-render' not in sys.argv:
    bpy.ops.render.render(write_still=True)
    print('RENDER_SAVED',scene.render.filepath,flush=True)
