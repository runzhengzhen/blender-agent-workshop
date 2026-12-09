
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[3]))
from blender_workshop.paths import workspace_path as _bw_path

import bpy
import bmesh
import hashlib
import json
import math
from pathlib import Path

root=Path(_bw_path('sculpture/photo'))
source=json.loads((root/'轮廓数据.json').read_text())
obj=bpy.data.objects['连续侧影 · 360°旋转曲面']
control=source['height_radius']
segments=384
maximum_error=0.0
for i,(z,r) in enumerate(control[:-1]):
    v=obj.data.vertices[i*segments].co
    maximum_error=max(maximum_error,abs(float(v.z)-z),abs(math.hypot(v.x,v.y)-r))
bm=bmesh.new();bm.from_mesh(obj.data)
bad=sum(not edge.is_manifold for edge in bm.edges)
bm.free()
original=Path(source['original_photo'])
actual_hash=hashlib.sha256(original.read_bytes()).hexdigest()
report={
    'mesh_matches_photo_extracted_radius_data':maximum_error<1e-6,
    'max_coordinate_error':maximum_error,
    'control_points':len(control),
    'nonmanifold_edges':bad,
    'original_photo_sha256_matches':actual_hash==source['original_photo_sha256'],
    'original_photo_packed':bool(bpy.data.images['Source portrait · reference only'].packed_file),
    'side_inference_packed':bool(bpy.data.images['Photo-conditioned lateral inference · contour source'].packed_file),
    'render_resolution':[bpy.context.scene.render.resolution_x,bpy.context.scene.render.resolution_y],
}
assert report['mesh_matches_photo_extracted_radius_data']
assert report['original_photo_sha256_matches']
assert bad==0
(root/'过程文件'/'几何来源核查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print('PHOTO_GEOMETRY_QA',json.dumps(report,ensure_ascii=False),flush=True)
