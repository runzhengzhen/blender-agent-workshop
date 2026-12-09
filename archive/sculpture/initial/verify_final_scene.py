
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[3]))
from blender_workshop.paths import workspace_path as _bw_path

import bpy
import bmesh
import json
import math
from pathlib import Path

root = Path(_bw_path('sculpture/initial'))
obj = bpy.data.objects['连续侧影 · 360°旋转曲面']
bm = bmesh.new()
bm.from_mesh(obj.data)
nonmanifold = sum(not edge.is_manifold for edge in bm.edges)
bm.free()
rings = {}
for vertex in obj.data.vertices:
    x, y, z = vertex.co
    radius = math.hypot(x, y)
    if radius > 1e-6:
        values = rings.setdefault(round(z, 6), [])
        values.append(radius)
max_radial_error = max(max(r)-min(r) for r in rings.values())
scene = bpy.context.scene
reference = bpy.data.images.get('Source portrait · reference only')
if reference is None:
    reference = bpy.data.images.load(scene['source_reference'])
    reference.name = 'Source portrait · reference only'
reference.use_fake_user = True
reference.pack()
report = {
    'mesh_object': obj.name,
    'nonmanifold_edges': nonmanifold,
    'continuous_360_degree_rings': len(rings),
    'max_same_height_radius_difference': max_radial_error,
    'resolution': [scene.render.resolution_x, scene.render.resolution_y],
    'png_bits_per_channel': scene.render.image_settings.color_depth,
    'reference_photo_packed': bool(reference.packed_file),
    'side_profile': 'Artistically inferred from one frontal photo, not measured or scanned.',
}
assert nonmanifold == 0, report
assert max_radial_error < 1e-6, report
assert report['resolution'] == [2560,3840], report
out = root / '过程文件'
out.mkdir(exist_ok=True)
(out / '模型检查.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(root / '连续侧影.blend'))
print('GEOMETRY_QA', json.dumps(report, ensure_ascii=False), flush=True)
