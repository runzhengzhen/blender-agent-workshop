"""Finish the forest study; render explicit camera views and audit the packed scene."""

# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[3]))
from blender_workshop.paths import workspace_path as _bw_path

import bpy, math, random, json
from pathlib import Path
from mathutils import Vector, noise
ROOT=Path(_bw_path("landscape"))
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'YuanqiMa_Forest_Slice_v4.blend'))
scene=bpy.context.scene
random.seed(482)
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='METAL';prefs.get_devices()
for d in prefs.devices:d.use=d.type=='METAL'
assert any(d.use and d.type=='METAL' for d in prefs.devices)
scene.cycles.device='GPU'

def center(y):return 1.7*math.sin(y*.075)+.45*math.sin(y*.19)
def halfwidth(y):return 1.23+.18*math.sin(y*.28)
def surface(x,y):
    d=abs(x-center(y));edge=max(0,d-halfwidth(y))
    return (.018*y+.15*math.sin(y*.13)+.13*edge+.35*(1-math.exp(-edge*.7))
        +.15*noise.fractal(Vector((x*.17,y*.17,4)),1,2,3)
        +.012*noise.noise(Vector((x*5,y*5,5)))-.035*math.exp(-((d-.65)/.25)**2)
        +max(0,y-55)*.06)
col=bpy.data.collections['F03 · forest ecology']
ferns=[o for o in col.objects if o.name.startswith('Fern colony')]
low=[o for o in col.objects if o.name.startswith('Low broadleaf')]
for i in range(2600):
    y=random.uniform(-8,170);x=random.uniform(-48,48)
    if abs(x-center(y))<halfwidth(y)+.3:continue
    if noise.noise(Vector((x*.17,y*.14,8)))<-.2:continue
    source=random.choice(ferns if random.random()<.7 else low)
    ob=bpy.data.objects.new('Forest slope cover %04d'%i,source.data);col.objects.link(ob)
    ob.location=(x,y,surface(x,y)-.025);s=random.uniform(.65,1.2)
    ob.scale=(s,s,s);ob.rotation_euler.z=random.random()*math.tau

# Close the distant light gap with staggered trunks while retaining a readable trail.
tree=bpy.data.objects['tree_small_02_LOD0'];tc=bpy.data.collections['F02 · canopy and roots']
for i in range(45):
    y=random.uniform(110,205);x=random.uniform(-40,40)
    if abs(x-center(y))<2.5:continue
    ob=bpy.data.objects.new('Back woodland %03d'%i,tree.data);tc.objects.link(ob)
    ob.location=(x,y,surface(x,y));s=random.uniform(2.2,3)
    ob.scale=(s,s,s*1.1);ob.rotation_euler.z=random.random()*math.tau

# Correct the near-detail camera height from the same terrain function.
detail=bpy.data.objects['Forest near ground / bark and fern']
detail.location=(-1.2,-2,surface(-1.2,-2)+.7)
target=Vector((-2.7,2.7,surface(-2.7,2.7)+.3))
detail.rotation_euler=(target-detail.location).to_track_quat('-Z','Y').to_euler()
detail.data.lens=42;detail.data.dof.use_dof=True
detail.data.dof.focus_distance=(target-detail.location).length;detail.data.dof.aperture_fstop=8
scene.camera=bpy.data.objects['Forest rider / 2.25 metres']
scene.cycles.samples=96;scene.cycles.adaptive_threshold=.025
scene.render.resolution_x=3840;scene.render.resolution_y=2160;scene.render.resolution_percentage=100
scene.render.filepath=str(ROOT/'renders/10_forest_rider_4k.png')
bpy.ops.file.pack_all()
# Save with the hero camera active; no auto-play and no visible text.
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'YuanqiMa_Forest_Slice_v5.blend'))
active=[o for o in scene.objects if any(c.name.startswith('F') and c.name[:3]!='F90' for c in o.users_collection)]
report={
 'file':'YuanqiMa_Forest_Slice_v5.blend',
 'stage':'50 metre forest art study; visual review required, not mobile-ready',
 'authored_features':['continuous trail depression and banks','root flares','curled leaf litter','twig geometry','clustered understory','extended woodland and daylight'],
 'packed_images':sum(bool(im.packed_file) for im in bpy.data.images),
 'unpacked_images':[im.name for im in bpy.data.images if im.source=='FILE' and not im.packed_file],
 'active_objects':len(active),
 'visible_text_objects':[o.name for o in active if o.type=='FONT'],
 'rider_height_m':2.25,
 'renders':[],
 'remaining':['tree species and silhouette diversity','animation and wind','horse and rider assets','mobile asset optimization and runtime integration','device validation'],
 'quality_status':'Improved art study; no claim of industry-leading photorealism'
}
assert not report['unpacked_images'],report['unpacked_images']
assert not report['visible_text_objects']
audit=ROOT/'forest_slice_audit.json'
audit.write_text(json.dumps(report,ensure_ascii=False,indent=2))
print('FOREST_DELIVERY_SAVED',flush=True)
bpy.ops.render.render(write_still=True)
report['renders'].append({'file':'10_forest_rider_4k.png','resolution':[3840,2160],'camera':scene.camera.name})
audit.write_text(json.dumps(report,ensure_ascii=False,indent=2))
scene.camera=detail;scene.render.resolution_x=1920;scene.render.resolution_y=1080
scene.render.filepath=str(ROOT/'renders/11_forest_detail.png')
bpy.ops.render.render(write_still=True)
report['renders'].append({'file':'11_forest_detail.png','resolution':[1920,1080],'camera':scene.camera.name})
audit.write_text(json.dumps(report,ensure_ascii=False,indent=2))
print('FOREST_DELIVERY_RENDERED',flush=True)
