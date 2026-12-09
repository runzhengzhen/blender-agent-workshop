"""50 metre forest trail study. Original terrain, leaf litter, roots and placement.
Botanical and scanned surface sources are documented in download_manifest.json.
Run in Blender 5.1; all outputs remain inside the formal project.
"""

# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[3]))
from blender_workshop.paths import workspace_path as _bw_path

import bpy, math, random, json, sys
from pathlib import Path
from mathutils import Vector, noise

ROOT=Path(_bw_path("landscape"))
random.seed(7421)
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'YuanqiMa_Morning_Valley_v2.blend'))
scene=bpy.context.scene
for c in list(scene.collection.children): c.hide_render=True; c.hide_viewport=True
def collection(name):
    c=bpy.data.collections.new(name);scene.collection.children.link(c);return c
terrain_col=collection('F01 · sculpted trail / 50 m')
tree_col=collection('F02 · canopy and roots')
ground_col=collection('F03 · forest ecology')
light_col=collection('F04 · cameras and daylight')
source_col=collection('F90 · reusable source meshes')

def mesh(name,vs,fs,col,mats=()):
    m=bpy.data.meshes.new(name);m.from_pydata(vs,[],fs);m.update()
    o=bpy.data.objects.new(name,m);col.objects.link(o)
    for mat in mats:m.materials.append(mat)
    for p in m.polygons:p.use_smooth=True
    return o
def simple_mat(name,color,rough=.8):
    m=bpy.data.materials.new(name);m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*color,1)
    bs.inputs['Roughness'].default_value=rough;return m

def center(y):return 1.7*math.sin(y*.075)+.45*math.sin(y*.19)
def halfwidth(y):return 1.23+.18*math.sin(y*.28)
def surface(x,y):
    d=abs(x-center(y));edge=max(0,d-halfwidth(y))
    hill=.018*y+.15*math.sin(y*.13)
    banks=.13*edge+.35*(1-math.exp(-edge*.7))
    undulation=.15*noise.fractal(Vector((x*.17,y*.17,4)),1,2,3)
    micro=.012*noise.noise(Vector((x*5,y*5,5)))
    hollow=-.035*math.exp(-((d-.65)/.25)**2)
    return hill+banks+undulation+micro+hollow

# The source floor carries individual stones, twigs and decomposed leaves at metre scale.
def tex(nodes,path,noncolor=False):
    n=nodes.new('ShaderNodeTexImage');n.image=bpy.data.images.load(str(path),check_existing=True)
    if noncolor:n.image.colorspace_settings.name='Non-Color'
    return n
floor=simple_mat('Forest · leaf litter / exposed earth blend',(.13,.08,.035))
n=floor.node_tree.nodes;l=floor.node_tree.links;bs=n.get('Principled BSDF')
uv=n.new('ShaderNodeTexCoord');trail=n.new('ShaderNodeVertexColor');trail.layer_name='Trail'
maps={}
for asset in ['forest_floor','dirt']:
    maps[asset]={}
    for key,suffix in [('color','diff'),('rough','rough'),('normal','nor_gl'),('height','disp')]:
        t=tex(n,ROOT/'assets'/asset/(asset+'_'+suffix+'_4k.jpg'),key!='color')
        l.new(uv.outputs['UV'],t.inputs['Vector']);maps[asset][key]=t.outputs['Color']
def blend(a,b):
    nd=n.new('ShaderNodeMixRGB');l.new(trail.outputs['Color'],nd.inputs[0]);l.new(a,nd.inputs[1]);l.new(b,nd.inputs[2]);return nd.outputs[0]
l.new(blend(maps['forest_floor']['color'],maps['dirt']['color']),bs.inputs['Base Color'])
l.new(blend(maps['forest_floor']['rough'],maps['dirt']['rough']),bs.inputs['Roughness'])
nm=n.new('ShaderNodeNormalMap');nm.inputs['Strength'].default_value=.65;l.new(blend(maps['forest_floor']['normal'],maps['dirt']['normal']),nm.inputs['Color'])
bump=n.new('ShaderNodeBump');bump.inputs['Distance'].default_value=.045;bump.inputs['Strength'].default_value=.38
l.new(blend(maps['forest_floor']['height'],maps['dirt']['height']),bump.inputs['Height']);l.new(nm.outputs['Normal'],bump.inputs['Normal']);l.new(bump.outputs[0],bs.inputs['Normal'])
vs=[];fs=[];nx=220;ny=340
for j in range(ny+1):
    y=-20+j*.27
    for i in range(nx+1):
        x=-29.7+i*.27;vs.append((x,y,surface(x,y)))
for j in range(ny):
    for i in range(nx):
        a=j*(nx+1)+i;fs.append((a,a+1,a+nx+2,a+nx+1))
land=mesh('Continuous soil / trail depression / raised banks',vs,fs,terrain_col,[floor])
uvlayer=land.data.uv_layers.new(name='World 2.5 m tile')
attr=land.data.color_attributes.new(name='Trail',type='FLOAT_COLOR',domain='POINT')
for i,v in enumerate(land.data.vertices):
    x,y,z=v.co;d=abs(x-center(y))
    f=max(0,min(1,(halfwidth(y)-d)*2.6+.45+noise.noise(Vector((x*4,y*4,3)))*.45))
    attr.data[i].color=(f,f,f,1)
for lp in land.data.loops:
    p=land.data.vertices[lp.vertex_index].co;uvlayer.data[lp.index].uv=(p.x/2.5,p.y/2.5)

def load(asset):
    before=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=str(ROOT/'assets'/asset/(asset+'.gltf')))
    imported=[o for o in bpy.data.objects if o not in before];out=[]
    for ob in imported:
        if ob.type!='MESH':continue
        bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
        ob.parent=None;ob.location=(0,0,0);bpy.ops.object.transform_apply(location=False,rotation=True,scale=True)
        cx=sum(p[0] for p in ob.bound_box)/8;cy=sum(p[1] for p in ob.bound_box)/8;z=min(v.co.z for v in ob.data.vertices)
        for v in ob.data.vertices:v.co-=Vector((cx,cy,z))
        for c in list(ob.users_collection):c.objects.unlink(ob)
        source_col.objects.link(ob);ob.location=(0,0,-300)
        ob['source']='https://polyhaven.com/a/'+asset;ob['license']='CC0 1.0';out.append(ob)
        for mat in ob.data.materials:
            if not mat or not mat.use_nodes:continue
            ns=mat.node_tree.nodes;ls=mat.node_tree.links;b=ns.get('Principled BSDF')
            if not b:continue
            for path in (ROOT/'assets'/asset/'textures').glob('*alpha*.png'):
                t=tex(ns,path,True);ls.new(t.outputs['Color'],b.inputs['Alpha'])
            b.inputs['Roughness'].default_value=.7
    for ob in imported:
        if ob.type!='MESH':bpy.data.objects.remove(ob,do_unlink=True)
    return out

stumps=load('tree_stump_02');logs=load('dead_tree_trunk_02')
nettles=load('nettle_plant');shrubs=load('shrub_01');periwinkle=load('periwinkle_plant')
trees=[bpy.data.objects['tree_small_02_LOD0']]
ferns=[o for o in bpy.data.objects if o.name.startswith('fern_02_') and o.type=='MESH' and o.location.z<-100]
rocks=[o for o in bpy.data.objects if o.name.startswith('rock_moss_set_01_rock') and o.type=='MESH' and o.location.z<-100]
grass=[o for o in bpy.data.objects if 'grass_medium_01' in o.name and 'tall' in o.name and o.type=='MESH']

def put(name,src,x,y,s=1,rz=None,col=ground_col,zoff=0,stretch=None):
    o=bpy.data.objects.new(name,src.data);col.objects.link(o)
    o.location=(x,y,surface(x,y)+zoff);o.rotation_euler.z=random.uniform(0,math.tau) if rz is None else rz
    o.scale=stretch if stretch else (s,s,s);return o

# Distinct near trees / staggered overlapping canopies / no symmetrical avenue.
tree_positions=[(-3.9,-4,2.55),(4.6,1,2.3),(-5.6,7,2.8),(6.7,12,2.4),(-3.4,17,2.4),(5.1,23,2.6),(-6.6,30,2.7),(7.8,36,2.6),(-4.5,43,2.7),(4.7,49,2.7)]
for i,(x,y,s) in enumerate(tree_positions):
    put('Hero canopy %02d'%i,trees[0],x,y,col=tree_col,stretch=(s*random.uniform(.95,1.15),s,s*1.15))
for i in range(90):
    y=random.uniform(-12,69);x=center(y)+random.choice([-1,1])*random.uniform(7,28)
    s=random.uniform(1.7,3.0);put('Layered woodland %03d'%i,trees[0],x,y,col=tree_col,stretch=(s,s*random.uniform(.85,1.1),s*random.uniform(1.0,1.3)))

# Root flare: original tapered, irregular tubes conforming to the bank.
bark=bpy.data.materials['tree_small_02_trunk']
def root_tube(name,points,radii):
    vs=[];fs=[];sides=8
    for idx,(point,radius) in enumerate(zip(points,radii)):
        tangent=Vector(points[min(idx+1,len(points)-1)])-Vector(points[max(0,idx-1)])
        q=tangent.to_track_quat('Z','Y')
        for j in range(sides):
            a=j*math.tau/sides;vs.append(Vector(point)+q@Vector((math.cos(a)*radius,math.sin(a)*radius,0)))
    for i in range(len(points)-1):
        for j in range(sides):a=i*sides+j;fs.append((a,i*sides+(j+1)%sides,(i+1)*sides+(j+1)%sides,a+sides))
    ob=mesh(name,vs,fs,tree_col,[bark]);uv=ob.data.uv_layers.new(name='root bark')
    for lp in ob.data.loops:
        k=lp.vertex_index;uv.data[lp.index].uv=((k%sides)/sides,k//sides*.3)
    return ob
for ti,(x,y,s) in enumerate(tree_positions):
    for ri in range(6):
        a=random.uniform(0,math.tau);length=random.uniform(.8,2)
        points=[]
        for j in range(7):
            t=j/6;xx=x+math.cos(a)*length*t;yy=y+math.sin(a)*length*t
            points.append((xx,yy,surface(xx,yy)+.025+.24*(1-t)**2))
        root_tube('Root flare %02d.%02d'%(ti,ri),points,[.16*(1-j/7)**1.5+.012 for j in range(7)])

put('Decayed stump / fern bed',stumps[0],-2.65,3,.9,zoff=-.035)
put('Fallen branch / left bank',logs[0],-5.5,10,1,rz=.9,zoff=-.09)
put('Fallen branch / distant bank',logs[0],6.9,29,.7,rz=-.25,zoff=-.07)
put('Broken stump / right bank',stumps[0],4.3,18,.62)

# Ground plants follow pockets of shade, leaving the hoof path clear.
for family,num,min_edge,max_edge,scale,name in [
    (ferns,850,1.45,12,(.55,1.5),'Fern colony'),
    (nettles,700,1.5,9,(1.1,2.8),'Nettle patch'),
    (periwinkle,800,1.45,10,(.8,1.9),'Low broadleaf'),
    (shrubs,95,4,20,(.5,1.2),'Understory')]:
    for i in range(num):
        y=random.uniform(-11,63);x=center(y)+random.choice([-1,1])*random.uniform(min_edge,max_edge)
        density=noise.noise(Vector((x*.3,y*.24,6)))
        if density<-.12:continue
        put(name+' %04d'%i,random.choice(family),x,y,random.uniform(*scale),zoff=-.015)

for i in range(380):
    y=random.uniform(-10,59);x=center(y)+random.choice([-1,1])*random.uniform(1.5,10)
    put('Moss rock %03d'%i,random.choice(rocks),x,y,random.uniform(.035,.23),zoff=-.025)

# Fallen leaves: curled, irregular silhouette and vein geometry; grouped into one mesh.
leafmats=[simple_mat('Litter / '+str(i),c,.9) for i,c in enumerate([(.16,.075,.018),(.095,.044,.012),(.23,.13,.036),(.085,.095,.018),(.29,.19,.066)])]
vs=[];fs=[];mi=[]
for i in range(12500):
    y=random.uniform(-10,60);x=center(y)+random.uniform(-8,8);d=abs(x-center(y))
    if d<.8 and random.random()<.8:continue
    length=random.uniform(.045,.12);width=length*random.uniform(.28,.5);angle=random.random()*math.tau
    z=surface(x,y)+.012;start=len(vs)
    for t in [-1,-.55,0,.55,1]:
        w=width*math.sin((t+1)*math.pi/2)**.8
        for side in [-1,0,1]:
            xx=t*length;yy=side*w;zz=.018*(t*t)+(.005 if side==0 else 0)
            vs.append((x+xx*math.cos(angle)-yy*math.sin(angle),y+xx*math.sin(angle)+yy*math.cos(angle),z+zz))
    idx=random.randrange(len(leafmats))
    for j in range(4):
        for k in range(2):a=start+j*3+k;fs.append((a,a+1,a+4,a+3));mi.append(idx)
leaves=mesh('Curled leaf litter / irregular drifts',vs,fs,ground_col,leafmats)
for p,idx in zip(leaves.data.polygons,mi):p.material_index=idx

# Twig geometry: tapered lengths half-buried in decomposing litter.
twigmat=simple_mat('Broken twigs',(.065,.034,.014),.96)
for i in range(160):
    y=random.uniform(-8,53);x=center(y)+random.choice([-1,1])*random.uniform(1.3,6)
    a=random.random()*math.tau;length=random.uniform(.18,.8)
    points=[(x+math.cos(a)*length*t,y+math.sin(a)*length*t,surface(x+math.cos(a)*length*t,y+math.sin(a)*length*t)+.013) for t in [0,.5,1]]
    o=root_tube('Forest twig %03d'%i,points,[.012,.008,.002]);o.data.materials.clear();o.data.materials.append(twigmat)

# Forest skylight with a coherent warm sun; no giant mountain backdrop.
scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.65
sun_data=bpy.data.lights.new('Forest morning sun','SUN');sun=bpy.data.objects.new('Forest morning sun',sun_data);light_col.objects.link(sun)
sun.rotation_euler=Vector((-.65,-.45,-.65)).to_track_quat('-Z','Y').to_euler();sun_data.energy=2.8;sun_data.angle=.025;sun_data.color=(1,.85,.65)
fog=simple_mat('Woodland atmosphere',(.5,.5,.5));n=fog.node_tree.nodes;n.clear()
out=n.new('ShaderNodeOutputMaterial');v=n.new('ShaderNodeVolumePrincipled');v.inputs['Density'].default_value=.0022;v.inputs['Color'].default_value=(.66,.75,.81,1);v.inputs['Anisotropy'].default_value=.35;fog.node_tree.links.new(v.outputs[0],out.inputs['Volume'])
cube=mesh('Air / depth separation',[(-40,-22,-5),(40,-22,-5),(40,95,-5),(-40,95,-5),(-40,-22,25),(40,-22,25),(40,95,25),(-40,95,25)],[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],light_col,[fog])
def camera(name,pos,target,lens):
    data=bpy.data.cameras.new(name);o=bpy.data.objects.new(name,data);light_col.objects.link(o)
    o.location=pos;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();data.lens=lens;data.clip_end=250;return o
hero=camera('Forest rider / 2.25 metres',(center(-6),-6,surface(center(-6),-6)+2.25),(center(22),22,surface(center(22),22)+1.8),32)
camera('Forest near ground / bark and fern',(-1.2,-2,1.0),(-2.8,4,.65),42)
camera('Forest reverse / midday study',(center(25),25,surface(center(25),25)+2.25),(center(0),0,1.8),32)
scene.camera=hero
scene.view_settings.exposure=.15
scene.render.engine='CYCLES';scene.cycles.samples=48;scene.cycles.use_denoising=True;scene.cycles.adaptive_threshold=.035
prefs=bpy.context.preferences.addons['cycles'].preferences;prefs.compute_device_type='METAL';prefs.get_devices()
for d in prefs.devices:d.use=d.type=='METAL'
assert any(d.type=='METAL' and d.use for d in prefs.devices)
scene.cycles.device='GPU';scene.cycles.transparent_max_bounces=24;scene.cycles.max_bounces=8
scene.render.resolution_x=1920;scene.render.resolution_y=1080;scene.render.resolution_percentage=100
scene.render.filepath=str(ROOT/'renders/08_forest_slice_review.png')
scene['active_scene']='50 metre woodland trail, development study, no visible text'
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'YuanqiMa_Forest_Slice_v3.blend'))
print('FOREST_SAVED',flush=True)
bpy.ops.render.render(write_still=True)
print('FOREST_PREVIEW_DONE',flush=True)
