
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[3]))
from blender_workshop.paths import workspace_path as _bw_path

import bpy, json
from pathlib import Path

ROOT=Path(_bw_path("landscape"))
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'YuanqiMa_Morning_Valley_v2.blend'))
scene=bpy.context.scene
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='METAL';prefs.get_devices()
for device in prefs.devices:device.use=device.type=='METAL'
assert any(d.use and d.type=='METAL' for d in prefs.devices)
scene.cycles.device='GPU'
scene.cycles.samples=96
scene.cycles.adaptive_threshold=.025
scene.camera=bpy.data.objects['01 / rider eye • 2.25 m']
scene.render.resolution_x=3840;scene.render.resolution_y=2160
scene.render.resolution_percentage=100
scene.render.filepath=str(ROOT/'renders/07_rider_v2_4k.png')
missing=[im.name for im in bpy.data.images if im.source=='FILE' and not im.packed_file and not Path(bpy.path.abspath(im.filepath)).exists()]
assert not missing,missing
report={
    'file':'YuanqiMa_Morning_Valley_v2.blend',
    'stage':'Environment art work in progress; not industry-leading or mobile-ready',
    'objects':len(scene.objects),
    'unique_mesh_vertices':sum(len(m.vertices) for m in bpy.data.meshes),
    'packed_images':sum(bool(im.packed_file) for im in bpy.data.images),
    'missing_images':missing,
    'resolution':[3840,2160],
    'render_device':'Metal GPU',
    'render_completed':False,
    'remaining':['Vegetation variety and density art direction','Geological forms and transitions','Wind and animation','Mobile LOD, texture baking, runtime integration and device testing','Horse modeling and rigging are not included in this environment']
}
(ROOT/'v2_asset_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print('V2_AUDIT',report,flush=True)
bpy.ops.render.render(write_still=True)
report['render_completed']=True
(ROOT/'v2_asset_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print('V2_4K_DONE',flush=True)
