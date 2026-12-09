
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_shoulder_texture_faces_report.json'))
MESH_NAME = "Model53_Mesh"


def find_base_image(material):
    if not material or not material.use_nodes or not material.node_tree:
        return None
    for node in material.node_tree.nodes:
        if node.bl_idname == "ShaderNodeTexImage" and node.label == "BASE COLOR":
            return node.image
    for node in material.node_tree.nodes:
        if node.bl_idname == "ShaderNodeTexImage" and node.image:
            return node.image
    return None


def sample_image(image, uv):
    if not image or not image.size[0] or not image.size[1]:
        return None
    width, height = image.size
    x = max(0, min(width - 1, int((uv.x % 1.0) * width)))
    y = max(0, min(height - 1, int((uv.y % 1.0) * height)))
    index = (y * width + x) * 4
    pixels = image.pixels
    return [pixels[index], pixels[index + 1], pixels[index + 2], pixels[index + 3]]


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    obj = bpy.data.objects[MESH_NAME]
    mesh = obj.data
    uv_layer = mesh.uv_layers.active
    material = mesh.materials[0] if mesh.materials else None
    image = find_base_image(material)
    if image and not image.pixels[:]:
        image.pixels[0]

    rows = []
    for poly in mesh.polygons:
        c = poly.center
        if not (-0.18 <= c.x <= -0.055 and 0.60 <= c.y <= 0.78 and 0.08 <= c.z <= 0.20):
            continue
        samples = []
        if uv_layer and image:
            for loop_index in poly.loop_indices:
                samples.append(sample_image(image, uv_layer.data[loop_index].uv))
        samples = [sample for sample in samples if sample]
        if not samples:
            continue
        rgb = [sum(sample[i] for sample in samples) / len(samples) for i in range(3)]
        alpha = sum(sample[3] for sample in samples) / len(samples)
        luminance = rgb[0] * 0.2126 + rgb[1] * 0.7152 + rgb[2] * 0.0722
        if luminance < 0.38 or alpha < 0.78:
            rows.append(
                {
                    "index": poly.index,
                    "center": [c.x, c.y, c.z],
                    "luminance": luminance,
                    "alpha": alpha,
                    "area": poly.area,
                    "vertices": list(poly.vertices),
                }
            )
    rows.sort(key=lambda item: (item["luminance"], item["alpha"]))
    report = {
        "image": image.name if image else None,
        "image_size": list(image.size) if image else None,
        "candidate_count": len(rows),
        "samples": [
            {
                **row,
                "center": [round(v, 6) for v in row["center"]],
                "luminance": round(row["luminance"], 4),
                "alpha": round(row["alpha"], 4),
                "area": round(row["area"], 8),
            }
            for row in rows[:120]
        ],
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


main()
