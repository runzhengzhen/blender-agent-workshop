
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path
from statistics import median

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


def mesh_points(meshes):
    return [obj.matrix_world @ vertex.co for obj in meshes for vertex in obj.data.vertices]


def center_y_for_z(points, bbox_size, x_center, z, fallback):
    x_radius = bbox_size.x * 0.30
    z_radius = bbox_size.z * 0.020
    ys = [p.y for p in points if abs(p.z - z) <= z_radius and abs(p.x - x_center) <= x_radius]
    if len(ys) < 30:
        ys = [p.y for p in points if abs(p.z - z) <= z_radius * 2.0 and abs(p.x - x_center) <= x_radius * 1.5]
    return median(sorted(ys)) if ys else fallback


def sync_mapping(armature):
    if not OUTPUT_MAPPING.exists():
        return
    data = json.loads(OUTPUT_MAPPING.read_text(encoding="utf-8"))
    layout = {
        bone.name: {
            "head": [round(v, 6) for v in bone.head_local],
            "tail": [round(v, 6) for v in bone.tail_local],
            "parent": bone.parent.name if bone.parent else None,
            "use_deform": bone.use_deform,
        }
        for bone in armature.data.bones
    }
    for key in ("deformation_bone_layout", "mediapipe_driver_bone_layout", "cat_bone_layout"):
        if key in data:
            data[key] = {name: value for name, value in data[key].items() if name in layout}
            for name in list(data[key]):
                data[key][name].update(layout[name])
    data["total_bone_count"] = len(layout)
    data["deformation_bone_count"] = len([bone for bone in armature.data.bones if bone.use_deform])
    data.setdefault("status", {})["single_neck_control"] = True
    data.setdefault("status", {})["neck_key_removed"] = True
    OUTPUT_MAPPING.write_text(json.dumps(data, indent=2), encoding="utf-8")


def main():
    if Path(bpy.data.filepath) != OUTPUT_BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(OUTPUT_BLEND))

    armature = bpy.data.objects.get(ARMATURE_NAME)
    if armature is None:
        raise RuntimeError(f"Armature not found: {ARMATURE_NAME}")

    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    bbox_min, bbox_max, bbox_size = world_bbox(meshes)
    points = mesh_points(meshes)
    x_center = (bbox_min.x + bbox_max.x) / 2 + bbox_size.x * 0.06
    z0 = bbox_min.z
    h = bbox_size.z

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    armature.show_in_front = True
    armature.data.display_type = "OCTAHEDRAL"

    bpy.ops.object.mode_set(mode="EDIT")
    bones = armature.data.edit_bones
    marker = bones.get("neck_key")
    if marker:
        bones.remove(marker)

    neck_base_z = z0 + h * 0.790
    neck_tip_z = z0 + h * 0.855
    head_base_z = z0 + h * 0.915
    head_top_z = z0 + h * 0.995

    neck_base = Vector(
        (
            bones["spine.002"].tail.x,
            center_y_for_z(points, bbox_size, x_center, neck_base_z, bones["spine.002"].tail.y),
            neck_base_z,
        )
    )
    neck_tip = Vector(
        (
            bones["spine.003"].tail.x,
            center_y_for_z(points, bbox_size, x_center, neck_tip_z, bones["spine.003"].tail.y),
            neck_tip_z,
        )
    )
    head_base = Vector(
        (
            bones["spine.004"].head.x,
            center_y_for_z(points, bbox_size, x_center, head_base_z, bones["spine.004"].head.y),
            head_base_z,
        )
    )
    head_top = Vector(
        (
            bones["spine.004"].tail.x,
            center_y_for_z(points, bbox_size, x_center, head_top_z, bones["spine.004"].tail.y),
            head_top_z,
        )
    )

    bones["spine.002"].tail = neck_base
    bones["spine.003"].head = neck_base
    bones["spine.003"].tail = neck_tip
    bones["spine.003"].parent = bones["spine.002"]
    bones["spine.003"].use_connect = True
    bones["spine.003"].use_deform = True

    # A short transition bone keeps Rigify's spine chain valid without making
    # the neck look like two controls. Only spine.003 is the neck control.
    bones["spine.004"].head = neck_tip
    bones["spine.004"].tail = head_top
    bones["spine.004"].parent = bones["spine.003"]
    bones["spine.004"].use_connect = True
    bones["spine.004"].use_deform = True

    bones["spine.005"].head = bones["spine.004"].tail
    bones["spine.005"].tail = Vector((bones["spine.005"].tail.x, head_top.y, z0 + h * 1.045))
    bones["spine.005"].parent = bones["spine.004"]
    bones["spine.005"].use_connect = True

    bones["spine.006"].head = bones["spine.005"].tail
    bones["spine.006"].tail = Vector((bones["spine.006"].tail.x, head_top.y, z0 + h * 1.085))
    bones["spine.006"].parent = bones["spine.005"]
    bones["spine.006"].use_connect = True

    for side in ("L", "R"):
        ear = bones.get(f"ear.{side}")
        if ear:
            ear.head = Vector((ear.head.x, head_top.y, ear.head.z))
            ear.tail = Vector((ear.tail.x, head_top.y, ear.tail.z))
            ear.parent = bones["spine.004"]
            ear.use_connect = False

    for bone in bones:
        bone.roll = 0

    bpy.ops.object.mode_set(mode="OBJECT")
    for name in ("spine.003", "spine.004"):
        bone = armature.data.bones.get(name)
        if bone and hasattr(bone, "color"):
            try:
                bone.color.palette = "THEME09" if name == "spine.003" else "DEFAULT"
            except Exception:
                pass

    sync_mapping(armature)
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT_BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=False)
    print(
        json.dumps(
            {
                "neck_control": "spine.003",
                "neck_key_removed": armature.data.bones.get("neck_key") is None,
                "spine_003": {
                    "head": [round(v, 6) for v in armature.data.bones["spine.003"].head_local],
                    "tail": [round(v, 6) for v in armature.data.bones["spine.003"].tail_local],
                },
                "bone_count": len(armature.data.bones),
            },
            indent=2,
        )
    )


main()
