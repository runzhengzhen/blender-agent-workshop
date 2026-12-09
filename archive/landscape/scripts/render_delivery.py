"""Explicitly select Metal after loading the scene; device preferences are not in .blend."""

# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[3]))
from blender_workshop.paths import workspace_path as _bw_path

import bpy, json
from pathlib import Path
ROOT=Path(_bw_path("landscape"))
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'YuanqiMa_Morning_Valley.blend'))
scene=bpy.context.scene
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='METAL'
prefs.get_devices()
for device in prefs.devices:
    device.use=device.type=='METAL'
    print('DEVICE',device.name,device.type,device.use,flush=True)
if not any(d.use and d.type=='METAL' for d in prefs.devices):
    raise RuntimeError('Metal device unavailable')
scene.cycles.device='GPU'
scene.cycles.samples=64
scene.cycles.adaptive_threshold=.025
scene.camera=bpy.data.objects['01 / rider eye • 2.25 m']
scene.render.resolution_x=3840
scene.render.resolution_y=2160
scene.render.resolution_percentage=100
scene.render.filepath=str(ROOT/'renders/03_rider_4k.png')
bpy.ops.render.render(write_still=True)
report=json.loads((ROOT/'final_asset_audit.json').read_text())
report['render_device']='Metal GPU selected explicitly'
report['renders_present']=[p.name for p in (ROOT/'renders').glob('*.png')]
(ROOT/'final_asset_audit.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
print('DELIVERY_RENDER_COMPLETE',flush=True)
