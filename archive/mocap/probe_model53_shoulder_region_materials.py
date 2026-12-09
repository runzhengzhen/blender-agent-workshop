
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from collections import Counter, defaultdict
from pathlib import Path

import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUT = Path(_bw_path('mocap/output/blender/model53_shoulder_region_materials.json'))
MESH_NAME = "Model53_Mesh"

BOXES = {
    "right_shoulder": {"x": [0.08, 0.29], "y": [0.48, 0.82], "z": [-0.08, 0.22]},
    "left_shoulder": {"x": [-0.29, -0.02], "y": [0.48, 0.86], "z": [0.00, 0.34]},
    "right_back_panel": {"x": [0.08, 0.25], "y": [0.50, 0.78], "z": [-0.08, 0.04]},
    "left_back_panel": {"x": [-0.22, -0.02], "y": [0.54, 0.82], "z": [0.12, 0.34]},
}


def in_box(co, box):
  return (
      box["x"][0] <= co.x <= box["x"][1]
      and box["y"][0] <= co.y <= box["y"][1]
      and box["z"][0] <= co.z <= box["z"][1]
  )


def material_info(obj, material_index):
  material = obj.data.materials[material_index] if material_index < len(obj.data.materials) else None
  if not material:
    return {"name": "<missing>", "base_color": None}

  base_color = list(material.diffuse_color)
  if material.use_nodes and material.node_tree:
    principled = next((node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
    if principled:
      socket = principled.inputs.get("Base Color")
      if socket and hasattr(socket, "default_value"):
        base_color = list(socket.default_value)

  return {"name": material.name, "base_color": base_color}


def main():
  if Path(bpy.data.filepath) != BLEND:
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))

  obj = bpy.data.objects[MESH_NAME]
  mesh = obj.data
  result = {}

  for label, box in BOXES.items():
    counts = Counter()
    samples = defaultdict(list)
    for poly in mesh.polygons:
      if not in_box(poly.center, box):
        continue
      counts[poly.material_index] += 1
      if len(samples[poly.material_index]) < 12:
        samples[poly.material_index].append(
            {
                "face": poly.index,
                "center": [poly.center.x, poly.center.y, poly.center.z],
                "normal": [poly.normal.x, poly.normal.y, poly.normal.z],
                "area": poly.area,
            }
        )

    result[label] = {
        "box": box,
        "face_count": sum(counts.values()),
        "materials": [
            {
                **material_info(obj, material_index),
                "material_index": material_index,
                "face_count": count,
                "samples": samples[material_index],
            }
            for material_index, count in counts.most_common(20)
        ],
    }

  OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
  print(json.dumps(result, indent=2))


main()
