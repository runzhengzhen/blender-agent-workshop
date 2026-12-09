
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[3]))
from blender_workshop.paths import workspace_path as _bw_path

import bpy, math, os, json
from mathutils import Vector

ROOT = _bw_path('sculpture/prototype')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# A stylized profile inferred from the supplied frontal portrait, not a 3D scan.
# Ordered height/radius: short neck, soft chin, closed lips, modest nose,
# a gently rounded forehead and a full hair/crown silhouette.
control = [
    (0.24,.44),(.32,.435),(.58,.415),(.85,.42),(1.06,.46),
    (1.18,.56),(1.28,.68),(1.37,.735),(1.46,.75),(1.53,.715),
    (1.60,.684),(1.67,.735),(1.715,.779),(1.755,.774),
    (1.786,.75),(1.82,.785),(1.86,.748),(1.92,.713),
    (1.967,.804),(2.015,.901),(2.064,.922),(2.12,.875),
    (2.22,.769),(2.32,.676),(2.40,.626),(2.455,.657),
    (2.50,.681),(2.565,.655),(2.67,.635),(2.84,.642),
    (3.01,.615),(3.17,.552),(3.30,.443),(3.405,.29),
    (3.465,.125),(3.48,0.0)]

def pchip(points, steps=12):
    x=[p[0] for p in points]; y=[p[1] for p in points]
    h=[x[i+1]-x[i] for i in range(len(x)-1)]
    d=[(y[i+1]-y[i])/h[i] for i in range(len(h))]
    m=[d[0]]+[0.]*(len(x)-2)+[d[-1]]
    for i in range(1,len(x)-1):
        if d[i-1]*d[i]>0:
            w1=2*h[i]+h[i-1]; w2=h[i]+2*h[i-1]
            m[i]=(w1+w2)/(w1/d[i-1]+w2/d[i])
    out=[]
    for i in range(len(h)):
        for k in range(steps):
            t=k/steps
            r=(2*t**3-3*t*t+1)*y[i]+(t**3-2*t*t+t)*h[i]*m[i]+(-2*t**3+3*t*t)*y[i+1]+(t**3-t*t)*h[i]*m[i+1]
            out.append((x[i]+t*h[i],max(0,r)))
    out.append(points[-1]); return out

profile=pchip(control)
n=384; verts=[]; faces=[]
for z,r in profile:
    for j in range(n):
        a=2*math.pi*j/n
        verts.append((r*math.cos(a),r*math.sin(a),z))
for i in range(len(profile)-1):
    for j in range(n):
        a=i*n+j; b=i*n+(j+1)%n
        faces.append((a,b,b+n,a+n))
faces.append(tuple(reversed(range(n))))
mesh=bpy.data.meshes.new('Continuous profile — surface of revolution')
mesh.from_pydata(verts,[],faces); mesh.update()
sculpture=bpy.data.objects.new('Continuous profile • portrait study',mesh)
bpy.context.collection.objects.link(sculpture)
for p in mesh.polygons: p.use_smooth=True

metal=bpy.data.materials.new('Dark patinated bronze'); metal.use_nodes=True
nodes=metal.node_tree.nodes; links=metal.node_tree.links
bs=nodes.get('Principled BSDF')
bs.inputs['Base Color'].default_value=(.047,.036,.026,1)
bs.inputs['Metallic'].default_value=.83
bs.inputs['Roughness'].default_value=.29
tex=nodes.new('ShaderNodeTexNoise'); tex.inputs['Scale'].default_value=165
tex.inputs['Detail'].default_value=2
bump=nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value=.115; bump.inputs['Distance'].default_value=.006
links.new(tex.outputs['Fac'],bump.inputs['Height']); links.new(bump.outputs['Normal'],bs.inputs['Normal'])
sculpture.data.materials.append(metal)

# Restrained circular bronze foot, in the same material as the artwork.
bpy.ops.mesh.primitive_cylinder_add(vertices=192,radius=.72,depth=.18,location=(0,0,.15))
foot=bpy.context.object; foot.name='Turned bronze foot'; foot.data.materials.append(metal)
bevel=foot.modifiers.new('Soft machined edges','BEVEL'); bevel.width=.028; bevel.segments=5
for p in foot.data.polygons: p.use_smooth=True
foot.modifiers.new('Weighted normals','WEIGHTED_NORMAL')

stone=bpy.data.materials.new('Warm museum limestone'); stone.diffuse_color=(.38,.355,.31,1); stone.use_nodes=True
pbs=stone.node_tree.nodes.get('Principled BSDF'); pbs.inputs['Base Color'].default_value=(.38,.355,.31,1); pbs.inputs['Roughness'].default_value=.78
bpy.ops.mesh.primitive_cylinder_add(vertices=192,radius=1.14,depth=.30,location=(0,0,-.10))
plinth=bpy.context.object; plinth.name='Low limestone plinth'; plinth.data.materials.append(stone)
bevel=plinth.modifiers.new('Stone edge','BEVEL'); bevel.width=.012; bevel.segments=3
plinth.modifiers.new('Weighted normals','WEIGHTED_NORMAL')

floor=bpy.data.materials.new('Gallery backdrop'); floor.use_nodes=True
fbs=floor.node_tree.nodes.get('Principled BSDF'); fbs.inputs['Base Color'].default_value=(.27,.285,.29,1); fbs.inputs['Roughness'].default_value=.91
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.258))
bpy.context.object.data.materials.append(floor)

def area(name,loc,power,color,size,target,size_y=None):
    data=bpy.data.lights.new(name,'AREA'); data.energy=power; data.color=color
    if size_y is None: data.shape='DISK'; data.size=size
    else: data.shape='RECTANGLE'; data.size=size; data.size_y=size_y
    ob=bpy.data.objects.new(name,data); bpy.context.collection.objects.link(ob); ob.location=loc
    ob.rotation_euler=(Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler()
    return ob
area('Large softbox left',(-3.8,-4.8,5.8),680,(1.0,.87,.72),3.8,(0,0,1.8),5)
area('Cool rim right',(3.6,1.8,4.5),900,(.76,.84,1),2.6,(0,0,1.9),4)
area('Tall front reflection',(-1.0,-5,2.5),180,(1,.97,.91),.8,(0,0,1.9),3.6)
area('Backdrop wash',(0,3,6.0),460,(1,.94,.84),5,(0,0,0))

camd=bpy.data.cameras.new('Portrait camera'); cam=bpy.data.objects.new('Portrait camera',camd)
bpy.context.collection.objects.link(cam)
cam.location=(5.1,-8.5,4.25)
cam.rotation_euler=(Vector((0,0,1.68))-cam.location).to_track_quat('-Z','Y').to_euler()
camd.type='ORTHO'; camd.ortho_scale=4.7; camd.lens=65
scene=bpy.context.scene; scene.camera=cam
scene.render.engine='CYCLES'; scene.cycles.samples=64
scene.cycles.use_denoising=True
scene.render.resolution_x=1440; scene.render.resolution_y=1800; scene.render.resolution_percentage=65
scene.world.color=(.19,.19,.19)
scene.view_settings.view_transform='AgX'
scene.render.image_settings.file_format='PNG'
scene.render.filepath=os.path.join(ROOT,'continuous-profile-preview.png')
scene['artwork_note']='Original mathematical surface-of-revolution portrait study, with side-view anatomy artistically inferred from a single frontal photograph. Not a scan.'
scene['source_reference']=_bw_path('inputs/reference/front.jpg')
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT,'continuous-profile.blend'))
bpy.ops.render.render(write_still=True)
