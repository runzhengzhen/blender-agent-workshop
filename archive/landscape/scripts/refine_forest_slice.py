"""Close the forest horizon, establish clustered understory and render review angles."""

# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[3]))
from blender_workshop.paths import workspace_path as _bw_path

import bpy, math, random, json
from pathlib import Path
from mathutils import Vector, noise

ROOT=Path(_bw_path("landscape"))
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'YuanqiMa_Forest_Slice_v3.blend'))
scene=bpy.context.scene
random.seed(90721)
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='METAL';prefs.get_devices()
for d in prefs.devices:d.use=d.type=='METAL'
assert any(d.use and d.type=='METAL' for d in prefs.devices)
scene.cycles.device='GPU'

def center(y):return 1.7*math.sin(y*.075)+.45*math.sin(y*.19)
def halfwidth(y):return 1.23+.18*math.sin(y*.28)
def surface(x,y):
    d=abs(x-center(y));edge=max(0,d-halfwidth(y))
    hill=.018*y+.15*math.sin(y*.13)
    banks=.13*edge+.35*(1-math.exp(-edge*.7))
    undulation=.15*noise.fractal(Vector((x*.17,y*.17,4)),1,2,3)
    micro=.012*noise.noise(Vector((x*5,y*5,5)))
    hollow=-.035*math.exp(-((d-.65)/.25)**2)
    # A gently rising back slope prevents an artificial exposed world edge.
    rise=max(0,y-55)*.06
    return hill+banks+undulation+micro+hollow+rise

col=bpy.data.collections['F01 · sculpted trail / 50 m']
old=bpy.data.objects['Continuous soil / trail depression / raised banks']
old.hide_render=True;old.hide_viewport=True
vs=[];fs=[];nx=250;ny=260
for j in range(ny+1):
    y=-25+j*1.05
    for i in range(nx+1):
        x=-85+i*.68;vs.append((x,y,surface(x,y)))
for j in range(ny):
    for i in range(nx):
        a=j*(nx+1)+i;fs.append((a,a+1,a+nx+2,a+nx+1))
m=bpy.data.meshes.new('Continuous extended forest floor');m.from_pydata(vs,[],fs);m.update()
o=bpy.data.objects.new('Extended forest floor / no exposed horizon',m);col.objects.link(o)
m.materials.append(old.data.materials[0])
uv=m.uv_layers.new(name='World 2.5 metre repeat')
attr=m.color_attributes.new(name='Trail',type='FLOAT_COLOR',domain='POINT')
for idx,v in enumerate(m.vertices):
    x,y,z=v.co;d=abs(x-center(y))
    f=max(0,min(1,(halfwidth(y)-d)*2.6+.45+noise.noise(Vector((x*4,y*4,3)))*.45))
    attr.data[idx].color=(f,f,f,1)
for p in m.polygons:p.use_smooth=True
for lp in m.loops:
    v=m.vertices[lp.vertex_index].co;uv.data[lp.index].uv=(v.x/2.5,v.y/2.5)
# Original high-detail foreground patch preserves depressions under roots/plants.
old.hide_render=False;old.hide_viewport=False
for v in m.vertices:
    if -29.8<v.co.x<29.8 and -20.1<v.co.y<72:
        v.co.z-=.035

trees=bpy.data.collections['F02 · canopy and roots']
ground=bpy.data.collections['F03 · forest ecology']
source=bpy.data.objects['tree_small_02_LOD0']
def put(name,src,x,y,s=1,col=ground):
    ob=bpy.data.objects.new(name,src.data);col.objects.link(ob)
    ob.location=(x,y,surface(x,y)-.012)
    ob.rotation_euler=(random.uniform(-.025,.025),random.uniform(-.025,.025),random.uniform(0,math.tau))
    ob.scale=(s,s*random.uniform(.85,1.1),s*random.uniform(.95,1.15))
    return ob
for i in range(175):
    y=random.uniform(55,205)
    x=center(y)+random.choice([-1,1])*random.uniform(3,64)
    put('Distant woodland layer %03d'%i,source,x,y,random.uniform(1.6,2.8),trees)
for i in range(55):
    y=random.uniform(-12,63);x=random.choice([-1,1])*random.uniform(25,60)
    put('Lateral woodland %03d'%i,source,x,y,random.uniform(1.9,3),trees)
# Staggered young trees break the shared silhouette without obscuring riding clearance.
for x,y,s in [(3.8,31,1.25),(-3.9,37,1.45),(4.6,47,1.15),(-5.8,57,1.35),(3.8,68,1.6)]:
    put('Young tree / edge succession',source,x,y,s,trees)

ferns=[ob for ob in ground.objects if ob.name.startswith('Fern colony')]
nettle=[ob for ob in ground.objects if ob.name.startswith('Nettle patch')]
low=[ob for ob in ground.objects if ob.name.startswith('Low broadleaf')]
clusters=[(-3.4,-1),(4.2,4),(-4.3,10),(3.1,17),(-3.5,25),(5.4,32),(-5.1,40),(3.8,47)]
for ci,(cx,cy) in enumerate(clusters):
    for i in range(100):
        x=random.gauss(cx,.85);y=random.gauss(cy,2.2)
        if abs(x-center(y))<halfwidth(y)+.15:continue
        family=ferns if random.random()<.60 else low
        ob=put('Understory cluster %02d.%03d'%(ci,i),random.choice(family),x,y,random.uniform(.6,1.05))
for i in range(240):
    y=random.uniform(65,170);x=center(y)+random.choice([-1,1])*random.uniform(2,14)
    put('Far fern ground cover %03d'%i,random.choice(ferns),x,y,random.uniform(.7,1.2))

# Subdue the confetti-like orange leaf palette; damp decomposed litter has broad tonal variation.
palette=[(.105,.065,.026),(.063,.043,.020),(.145,.095,.035),(.075,.087,.026),(.18,.13,.059)]
for i,c in enumerate(palette):
    mat=bpy.data.materials.get('Litter / '+str(i))
    if mat:mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(*c,1)

sun=bpy.data.objects['Forest morning sun'];sun.data.energy=3.1
sun.data.color=(1,.90,.76);sun.data.angle=.035
scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.8
scene.view_settings.exposure=.35
scene.view_settings.look='AgX - Medium High Contrast'
fog=bpy.data.materials['Woodland atmosphere'].node_tree.nodes.get('Principled Volume')
fog.inputs['Density'].default_value=.0015

scene.camera=bpy.data.objects['Forest rider / 2.25 metres']
scene.render.resolution_x=1920;scene.render.resolution_y=1080;scene.render.resolution_percentage=100
scene.cycles.samples=64;scene.cycles.adaptive_threshold=.03
scene.render.filepath=str(ROOT/'renders/09_forest_refined_review.png')
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'YuanqiMa_Forest_Slice_v4.blend'))
print('REFINED_FOREST_SAVED',flush=True)
bpy.ops.render.render(write_still=True)
print('REFINED_FOREST_RENDERED',flush=True)
