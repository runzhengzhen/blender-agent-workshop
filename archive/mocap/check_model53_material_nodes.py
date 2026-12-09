
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUT = Path(_bw_path('mocap/output/blender/model53_material_node_check.json'))


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    materials = []
    for material in bpy.data.materials:
        if not material.use_nodes or not material.node_tree:
            continue

        image_nodes = []
        for node in material.node_tree.nodes:
            if node.bl_idname != "ShaderNodeTexImage":
                continue
            links = []
            for output in node.outputs:
                for link in output.links:
                    links.append(
                        {
                            "from_socket": output.name,
                            "to_node": link.to_node.name,
                            "to_socket": link.to_socket.name,
                        }
                    )
            image_nodes.append(
                {
                    "node": node.name,
                    "label": node.label,
                    "image": node.image.name if node.image else None,
                    "links": links,
                }
            )

        if image_nodes:
            materials.append(
                {
                    "material": material.name,
                    "image_texture_node_count": len(image_nodes),
                    "image_texture_nodes": image_nodes,
                }
            )

    OUT.write_text(json.dumps(materials, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(materials, ensure_ascii=False, indent=2))


main()
