"""Second lighting/landscape pass and original foreground grass geometry."""

# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[3]))
from blender_workshop.paths import workspace_path as _bw_path

import bpy, math, random, json, sys
from pathlib import Path
from mathutils import Vector, noise

ROOT=Path(_bw_path("landscape"))
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'Morning_Valley_Master.blend'))
scene=bpy.context.scene
random.seed(372)

def path_x(y):return 7.5*math.sin((y+20)*.022)+4*math.sin(y*.058)
def width(y):return 2.35+.22*math.sin(y*.12)
def z_at(x,y):
    dist=abs(x-path_x(y))
    z=.72*math.sin(y*.018)+.3*math.sin(x*.042+y*.032)
    z+=.50*noise.fractal(Vector((x*.028,y*.028,2.7)),1,2,4)
    z+=.11*noise.noise(Vector((x*.4,y*.4,1)))
    z+=max(0,abs(x)-22)**1.32*.016
    z-=.13*math.exp(-(dist/width(y))**6)
    return z+.017*noise.noise(Vector((x*8,y*8,4)))

for ob in bpy.data.collections['04 • DISTANT GEOLOGY'].objects:
    for v in ob.data.vertices:
        v.co.y=v.co.y*1.65+90
        v.co.x*=1.55
        v.co.z*=.61

sun=bpy.data.objects['Morning sun • 9 degrees']
sun.rotation_euler=Vector((-.62,.48,-.59)).to_track_quat('-Z','Y').to_euler()
sun.data.energy=3.3
sun.data.angle=math.radians(1.0)
sun.data.color=(1,.83,.58)
bpy.data.materials['Valley atmosphere • aerial perspective'].node_tree.nodes.get('Principled Volume').inputs['Density'].default_value=.00043
world=scene.world.node_tree
world.nodes.get('Background').inputs['Strength'].default_value=.48
scene.view_settings.exposure=.35

# Brighter, physically structured grass, with warm backlit tips and dark roots.
grass_mats=[]
for i,(lo,hi) in enumerate([
    ((.026,.052,.006),(.20,.31,.045)),
    ((.034,.062,.008),(.30,.39,.08)),
    ((.018,.044,.009),(.12,.25,.04)),
    ((.052,.051,.015),(.37,.38,.11)),
    ((.027,.075,.012),(.23,.40,.06))]):
    mat=bpy.data.materials.new('Live grass / root-tip %02d'%i);mat.use_nodes=True
    n=mat.node_tree.nodes;l=mat.node_tree.links;b=n.get('Principled BSDF')
    tex=n.new('ShaderNodeTexCoord');sep=n.new('ShaderNodeSeparateXYZ');l.new(tex.outputs['UV'],sep.inputs[0])
    ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].color=(*lo,1);ramp.color_ramp.elements[1].color=(*hi,1)
    l.new(sep.outputs['Y'],ramp.inputs[0]);l.new(ramp.outputs[0],b.inputs['Base Color'])
    b.inputs['Roughness'].default_value=.58
    b.inputs['Subsurface Weight'].default_value=.12
    b.inputs['Subsurface Radius'].default_value=(.4,.65,.2)
    trans=n.new('ShaderNodeBsdfTranslucent');l.new(ramp.outputs[0],trans.inputs['Color'])
    mix=n.new('ShaderNodeMixShader');mix.inputs[0].default_value=.27;l.new(b.outputs[0],mix.inputs[1]);l.new(trans.outputs[0],mix.inputs[2]);l.new(mix.outputs[0],n.get('Material Output').inputs['Surface'])
    grass_mats.append(mat)

verts=[];faces=[];face_mats=[];uv_values=[]
# Camera-facing grass corridor, density decreases in the distance.
for _ in range(270000):
    y=random.uniform(-33,100);x=random.uniform(-32,32)
    edge=abs(x-path_x(y))-width(y)
    if edge<.04:continue
    prob=max(.12,min(1,34/max(18,y+35)))
    if random.random()>prob:continue
    clump=.72+.28*noise.noise(Vector((x*.7,y*.7,1)))
    h=random.uniform(.15,.46)*clump
    if edge<.6:h*=.55+.6*edge
    w=random.uniform(.006,.013)
    angle=random.random()*math.tau
    dx,dy=math.cos(angle),math.sin(angle)
    bend=random.uniform(.05,.23)
    z=z_at(x,y)-.025
    idx=len(verts)
    for t,ww in [(0,w),(.42,w*.78),(.78,w*.4),(1,0)]:
        bx=x+dx*bend*t*t;by=y+dy*bend*t*t
        for sign in [-1,1]:
            verts.append((bx-dy*ww*sign,by+dx*ww*sign,z+h*t))
            uv_values.append(((sign+1)/2,t))
    mi=random.choices(range(5),[3,2,3,.5,2])[0]
    for j in range(3):faces.append((idx+j*2,idx+j*2+1,idx+j*2+3,idx+j*2+2));face_mats.append(mi)
mesh=bpy.data.meshes.new('Authored curved grass blades • explicit quads');mesh.from_pydata(verts,[],faces);mesh.update()
ob=bpy.data.objects.new('Foreground living grass • individually curved blades',mesh)
bpy.data.collections['03 • BOTANICAL INSTANCES'].objects.link(ob)
for m in grass_mats:mesh.materials.append(m)
uv=mesh.uv_layers.new(name='Root to tip')
for p,mi in zip(mesh.polygons,face_mats):p.material_index=mi;p.use_smooth=True
for loop in mesh.loops:uv.data[loop.index].uv=uv_values[loop.vertex_index]
print('GRASS_BLADES',len(verts)//8,flush=True)

# Take the green tint off the actual ridden dirt; keep scanned microstructure.
mat=bpy.data.materials['Meadow • world-scale scan / path blend'];n=mat.node_tree.nodes;l=mat.node_tree.links
mix=next(node for node in n if node.bl_idname=='ShaderNodeMixRGB' and node.blend_type=='MIX')
original=mix.inputs[2].links[0].from_socket
dirt=n.new('ShaderNodeMixRGB');dirt.blend_type='MULTIPLY';dirt.inputs[0].default_value=.38;dirt.inputs[2].default_value=(.57,.37,.19,1)
l.new(original,dirt.inputs[1]);l.new(dirt.outputs[0],mix.inputs[2])

# Subtle wheel-free hoof scatter; stones remain irregular and grounded.
rock_source=bpy.data.objects.get('rock_moss_set_01_rock03')
for i in range(1200):
    y=random.uniform(-24,80);x=path_x(y)+random.uniform(-width(y),width(y))
    s=random.uniform(.006,.025)
    stone=bpy.data.objects.new('Trail gravel %04d'%i,rock_source.data)
    bpy.data.collections['02 • TRAIL / fence / stones'].objects.link(stone)
    stone.location=(x,y,z_at(x,y)-.006);stone.scale=(s,s,s*.65);stone.rotation_euler.z=random.random()*math.tau

camera=bpy.data.objects['01 / rider eye • 2.25 m']
camera.rotation_euler=(Vector((path_x(65),65,1.7))-camera.location).to_track_quat('-Z','Y').to_euler()
camera.data.lens=30
scene.camera=camera
scene.render.resolution_percentage=65
scene.render.filepath=str(ROOT/'renders/02_rider_refined.png')
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Morning_Valley_Refined.blend'))
bpy.ops.render.render(write_still=True)
print('REFINED_RENDER',scene.render.filepath,flush=True)
