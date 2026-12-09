"""Trace the photo-conditioned lateral inference and calibrate it to the ID photo.

The original frontal photo supplies measured vertical proportions. Unknown
side-view depth comes from the image-generated lateral inference, not a scan.
No generic hand-authored facial radius list is used.
"""

# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[3]))
from blender_workshop.paths import workspace_path as _bw_path

from pathlib import Path
import csv
import base64
import hashlib
import json
import shutil
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.interpolate import UnivariateSpline

ROOT = Path(_bw_path('sculpture/photo'))
PROCESS = ROOT / '过程文件'
ORIGINAL = Path(_bw_path('inputs/reference/front.jpg'))
GENERATED = Path(_bw_path('inputs/reference/side.png'))
SIDE = PROCESS / '据原照片推测的纯侧面.png'
if not SIDE.exists():
    shutil.copy2(GENERATED, SIDE)

landmarks = json.loads((PROCESS/'原照片面部测点.json').read_text())
def ys(key):
    return np.array(landmarks[key])[:,1]

# Measure the original crown from the principal dark-hair component.
original = np.array(Image.open(ORIGINAL).convert('RGB'))
hair = (original[:,:,0] < 85) & (original[:,:,1] < 85) & (original[:,:,2] < 100)
hair[:200] = False
hair[1100:] = False
labels, _ = ndimage.label(hair)
sizes = np.bincount(labels.ravel()); sizes[0] = 0
hair_y = np.where(labels == sizes.argmax())[0]
crown_y = float(np.percentile(hair_y,.1))

# Flat white generated background makes the connected silhouette traceable.
side = np.array(Image.open(SIDE).convert('RGB'))
mask = ndimage.binary_opening(side.mean(2) < 244, iterations=2)
labels, _ = ndimage.label(mask)
sizes = np.bincount(labels.ravel()); sizes[0] = 0
mask = labels == sizes.argmax()
rows = np.where(mask.any(1))[0]
front = np.full(mask.shape[0], np.nan)
back = front.copy()
for y in rows:
    xx = np.where(mask[y])[0]
    front[y], back[y] = xx.min(), xx.max()
raw_front = front.copy()
front[rows] = ndimage.gaussian_filter1d(ndimage.median_filter(front[rows], size=7), 2.0)
# Abstract individual hair strands into their measured overall hair volume.
# Smoothing is confined to contour detail, without inventing facial radii.
hair_rows = np.arange(129,576)
hair_curve = UnivariateSpline(hair_rows, front[hair_rows], s=len(hair_rows)*14**2)
hair_smooth = hair_curve(hair_rows)
blend = np.clip((575-hair_rows)/55,0,1)
blend = blend*blend*(3-2*blend)
front[hair_rows] = blend*hair_smooth + (1-blend)*front[hair_rows]
face_rows = np.arange(535,1176)
face_curve = UnivariateSpline(face_rows,front[face_rows],s=len(face_rows)*1.4**2)
front[face_rows] = face_curve(face_rows)

# These row correspondences identify visible anatomy in the lateral inference.
# Their target heights are measured in the ORIGINAL image by Apple Vision.
anchors = [
    ('crown', 129., crown_y),
    ('brow', 575., float(np.mean(np.r_[ys('left_eyebrow'),ys('right_eyebrow')]))),
    ('nose_tip', 760., float(landmarks['median_line'][3][1])),
    ('nose_base', 803., float(landmarks['median_line'][4][1])),
    ('upper_lip', 850., float(ys('outer_lips').min())),
    ('lip_closure', 875., float(np.mean(ys('inner_lips')[1:2]))),
    ('lower_lip', 900., float(ys('outer_lips').max())),
    ('chin', 1038., float(ys('face_contour').max())),
    ('neck_cut_artistic', 1175., 1950.),
]
source_y = np.array([p[1] for p in anchors])
target_y = np.array([p[2] for p in anchors])
head_height_px = anchors[-2][2] - crown_y
units_per_original_pixel = 2.45 / head_height_px
units_per_side_pixel_x = 2.45 / (anchors[-2][1] - anchors[0][1])

# The rotation axis is a sculptural choice, derived from this side portrait's
# head width around the brow/eye region. It is not a measured anatomical axis.
axis_x = float(np.median((front[550:650] + back[550:650])/2))
sample_rows = np.r_[np.arange(129,1176,2),1175]
sample_rows = np.unique(sample_rows)
mapped_y = np.interp(sample_rows, source_y, target_y)
radius = (axis_x-front[sample_rows]) * units_per_side_pixel_x
height = .31 + (target_y[-1]-mapped_y)*units_per_original_pixel

# Close the tiny central crown cap at the exact traced crown height.
# All remaining radii come directly from the smoothed traced image contour.
control = [[float(z),float(r)] for z,r in zip(height[::-1],radius[::-1])]
control.append([float(height[0]+.018),0.0])
report = {
    'original_photo':str(ORIGINAL),
    'original_photo_sha256':hashlib.sha256(ORIGINAL.read_bytes()).hexdigest(),
    'side_inference':str(SIDE),
    'side_inference_sha256':hashlib.sha256(SIDE.read_bytes()).hexdigest(),
    'method':'Original-photo landmark heights + traced image-generated lateral silhouette, then a true 360-degree surface of revolution.',
    'unknown_depth':'Artistically inferred from the single frontal reference, not directly measured.',
    'axis_x_px':axis_x,
    'contour_abstraction':'Hair-outline spline RMS allowance 14 px; facial-outline spline RMS allowance 1.4 px. Overall photo-derived proportions retained.',
    'height_calibration_anchors':[
        {'feature':name,'inferred_side_y_px':sy,'original_photo_y_px':ty,
         'status':'artistic crop' if name.startswith('neck') else 'original-photo measurement'}
        for name,sy,ty in anchors
    ],
    'height_radius':control,
}
(ROOT/'轮廓数据.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
with (PROCESS/'逐行轮廓测量.csv').open('w') as f:
    writer=csv.writer(f)
    writer.writerow(['side_row_px','side_front_x_px','mapped_original_row_px','height','radius'])
    writer.writerows(zip(sample_rows,front[sample_rows],mapped_y,height,radius))
image64=base64.b64encode(SIDE.read_bytes()).decode('ascii')
line=' '.join(f'{front[y]:.3f},{y}' for y in sample_rows)
svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="1199" height="1312" viewBox="0 0 1199 1312">
<rect width="1199" height="1312" fill="white"/>
<image href="data:image/png;base64,{image64}" width="1199" height="1312" opacity="0.7"/>
<polyline points="{line}" fill="none" stroke="#d57525" stroke-width="4"/>
<line x1="{axis_x}" y1="129" x2="{axis_x}" y2="1175" stroke="#174f76" stroke-width="2" stroke-dasharray="12 10"/>
</svg>'''
(PROCESS/'轮廓提取对照.svg').write_text(svg)
print(json.dumps({k:v for k,v in report.items() if k!='height_radius'},ensure_ascii=False,indent=2))
print('PROFILE_SAMPLES',len(control),'HEIGHT',float(height.max()),'MAX_RADIUS',float(radius.max()))
