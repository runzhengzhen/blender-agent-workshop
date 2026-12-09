
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy
from mathutils import Vector


ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
OUTPUT_BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
OUTPUT_MAPPING = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig_map.json'))


def world_bbox(meshes):
    bbox_min = Vector((float("inf"), float("inf"), float("inf")))
    bbox_max = Vector((float("-inf"), float("-inf"), float("-inf")))
    for obj in meshes:
        for corner in obj.bound_box:
            v = obj.matrix_world @ Vector(corner)
            bbox_min.x = min(bbox_min.x, v.x)
            bbox_min.y = min(bbox_min.y, v.y)
            bbox_min.z = min(bbox_min.z, v.z)
            bbox_max.x = max(bbox_max.x, v.x)
            bbox_max.y = max(bbox_max.y, v.y)
            bbox_max.z = max(bbox_max.z, v.z)
    return bbox_min, bbox_max, bbox_max - bbox_min


def set_bone(edit_bones, name, head, tail, parent=None, connect=False, width=0.02):
    bone = edit_bones.get(name)
    if not bone:
        return
    bone.head = head
    bone.tail = tail
    bone.roll = 0
    bone.bbone_x = width
    bone.bbone_z = width
    bone.envelope_distance = width * 2.6
    bone.envelope_weight = 1.0
    bone.use_deform = True
    if parent and edit_bones.get(parent):
        bone.parent = edit_bones[parent]
        bone.use_connect = connect


def weight_neck_vertices(meshes, armature, bbox_min, bbox_size, neck_base_z, head_base_z, head_top_z):
    assigned = 0
    for mesh in meshes:
        if not any(mod.type == "ARMATURE" and mod.object == armature for mod in mesh.modifiers):
            continue

        groups = {
            name: mesh.vertex_groups.get(name) or mesh.vertex_groups.new(name=name)
            for name in ("spine", "spine.002", "spine.003", "spine.004")
        }

        for vertex in mesh.data.vertices:
            world_z = (mesh.matrix_world @ vertex.co).z
            if world_z < neck_base_z - bbox_size.z * 0.025:
                continue

            idx = vertex.index
            for group in groups.values():
                try:
                    group.remove([idx])
                except RuntimeError:
                    pass

            if world_z < neck_base_z:
                groups["spine.002"].add([idx], 0.65, "REPLACE")
                groups["spine"].add([idx], 0.35, "REPLACE")
            elif world_z < head_base_z:
                t = (world_z - neck_base_z) / max(head_base_z - neck_base_z, 0.0001)
                groups["spine.003"].add([idx], 0.75 + 0.2 * (1.0 - abs(t - 0.5) * 2.0), "REPLACE")
                groups["spine.002"].add([idx], 0.25 * (1.0 - t), "REPLACE")
                groups["spine.004"].add([idx], 0.25 * t, "REPLACE")
            else:
                groups["spine.004"].add([idx], 0.88, "REPLACE")
                groups["spine.003"].add([idx], 0.12, "REPLACE")
            assigned += 1
    return assigned


def update_mapping(armature):
    if not OUTPUT_MAPPING.exists():
        return
    data = json.loads(OUTPUT_MAPPING.read_text(encoding="utf-8"))
    bones = armature.data.bones
    layout = {
        bone.name: {
            "head": [round(v, 6) for v in bone.head_local],
            "tail": [round(v, 6) for v in bone.tail_local],
            "parent": bone.parent.name if bone.parent else None,
            "use_deform": bone.use_deform,
        }
        for bone in bones
    }
    for key in ("deformation_bone_layout", "mediapipe_driver_bone_layout", "cat_bone_layout"):
        if key in data:
            for name in list(data[key]):
                if name in layout:
                    data[key][name].update(layout[name])
    data.setdefault("status", {})["neck_nodes_strengthened"] = True
    data["note"] = (
        "Simplified metarig with strengthened neck: spine.003/spine.004 were "
        "repositioned, displayed as wider B-Bones, and given neck/head vertex weights."
    )
    OUTPUT_MAPPING.write_text(json.dumps(data, indent=2), encoding="utf-8")


def main():
    if Path(bpy.data.filepath) != OUTPUT_BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(OUTPUT_BLEND))

    armature = bpy.data.objects.get(ARMATURE_NAME)
    if armature is None:
        raise RuntimeError(f"Armature not found: {ARMATURE_NAME}")

    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    bbox_min, bbox_max, bbox_size = world_bbox(meshes)
    cx = (bbox_min.x + bbox_max.x) / 2
    cy = (bbox_min.y + bbox_max.y) / 2
    body_x = cx + bbox_size.x * 0.06
    torso_y = cy + bbox_size.y * 0.08
    z0 = bbox_min.z
    h = bbox_size.z

    neck_root = Vector((body_x, torso_y, z0 + h * 0.705))
    neck_base = Vector((body_x, torso_y, z0 + h * 0.765))
    head_base = Vector((body_x, torso_y, z0 + h * 0.905))
    head_top = Vector((body_x, torso_y, z0 + h * 0.995))
    crown_1 = Vector((body_x, torso_y, z0 + h * 1.045))
    crown_2 = Vector((body_x, torso_y, z0 + h * 1.09))
    neck_width = max(bbox_size.x, bbox_size.y) * 0.055
    head_width = max(bbox_size.x, bbox_size.y) * 0.047

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    armature.show_in_front = True
    armature.data.display_type = "BBONE"

    bpy.ops.object.mode_set(mode="EDIT")
    bones = armature.data.edit_bones
    if bones.get("spine.002"):
        bones["spine.002"].tail = neck_root
        bones["spine.002"].bbone_x = neck_width * 0.85
        bones["spine.002"].bbone_z = neck_width * 0.85
    set_bone(bones, "spine.003", neck_root, head_base, "spine.002", True, neck_width)
    set_bone(bones, "spine.004", head_base, head_top, "spine.003", True, head_width)
    set_bone(bones, "spine.005", head_top, crown_1, "spine.004", True, head_width * 0.72)
    set_bone(bones, "spine.006", crown_1, crown_2, "spine.005", True, head_width * 0.62)

    for side, x_sign in (("L", -1), ("R", 1)):
        ear = bones.get(f"ear.{side}")
        if ear:
            ear.head = head_top + Vector((x_sign * bbox_size.x * 0.12, 0, -h * 0.02))
            ear.tail = head_top + Vector((x_sign * bbox_size.x * 0.22, 0, h * 0.07))
            ear.parent = bones.get("spine.004")
            ear.use_connect = False
            ear.bbone_x = head_width * 0.55
            ear.bbone_z = head_width * 0.55

    bpy.ops.object.mode_set(mode="OBJECT")
    weighted = weight_neck_vertices(meshes, armature, bbox_min, bbox_size, neck_root.z, head_base.z, head_top.z)
    update_mapping(armature)

    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature

    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT_BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=False)
    print(
        json.dumps(
            {
                "armature": ARMATURE_NAME,
                "display_type": armature.data.display_type,
                "neck_bones": {
                    name: {
                        "head": [round(v, 6) for v in armature.data.bones[name].head_local],
                        "tail": [round(v, 6) for v in armature.data.bones[name].tail_local],
                    }
                    for name in ("spine.002", "spine.003", "spine.004", "spine.005", "spine.006")
                    if name in armature.data.bones
                },
                "weighted_vertices": weighted,
            },
            indent=2,
        )
    )


main()
