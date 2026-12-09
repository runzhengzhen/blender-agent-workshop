
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_material_gltf_fix_report.json'))


def node_has_no_output_links(node):
    return all(not socket.links for socket in node.outputs)


def fix_material(material):
    if not material.use_nodes or not material.node_tree:
        return None

    tree = material.node_tree
    bsdf = next((node for node in tree.nodes if node.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    if bsdf is None:
        return None

    removed_links = []
    for socket_name, default_value in (("Metallic", 0.0), ("Roughness", 0.5)):
        socket = bsdf.inputs.get(socket_name)
        if socket is None:
            continue
        for link in list(socket.links):
            removed_links.append(
                {
                    "from_node": link.from_node.name,
                    "from_socket": link.from_socket.name,
                    "to_socket": socket_name,
                }
            )
            tree.links.remove(link)
        socket.default_value = default_value

    removed_nodes = []
    removable_types = {"ShaderNodeTexImage", "ShaderNodeSeparateColor", "ShaderNodeSeparateRGB"}
    changed = True
    while changed:
        changed = False
        for node in list(tree.nodes):
            if node.bl_idname in removable_types and node_has_no_output_links(node):
                removed_nodes.append(node.name)
                tree.nodes.remove(node)
                changed = True

    image_nodes_after = [
        {
            "node": node.name,
            "label": node.label,
            "image": node.image.name if node.image else None,
        }
        for node in tree.nodes
        if node.bl_idname == "ShaderNodeTexImage"
    ]

    return {
        "material": material.name,
        "removed_links": removed_links,
        "removed_nodes": removed_nodes,
        "metallic": bsdf.inputs["Metallic"].default_value if "Metallic" in bsdf.inputs else None,
        "roughness": bsdf.inputs["Roughness"].default_value if "Roughness" in bsdf.inputs else None,
        "image_texture_nodes_after": image_nodes_after,
    }


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    reports = []
    for material in bpy.data.materials:
        report = fix_material(material)
        if report and (report["removed_links"] or report["removed_nodes"]):
            reports.append(report)

    OUT.write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    print(json.dumps(reports, ensure_ascii=False, indent=2))


main()
