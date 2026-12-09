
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


def point_with_y(point, y):
    return Vector((point.x, y, point.z))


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
            for name in list(data[key]):
                if name in layout:
                    data[key][name].update(layout[name])
    data.setdefault("status", {})["neck_side_position_adjusted"] = True
    OUTPUT_MAPPING.write_text(json.dumps(data, indent=2), encoding="utf-8")


def main():
    if Path(bpy.data.filepath) != OUTPUT_BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(OUTPUT_BLEND))

    armature = bpy.data.objects.get(ARMATURE_NAME)
    if armature is None:
        raise RuntimeError(f"Armature not found: {ARMATURE_NAME}")

    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    bbox_min, bbox_max, bbox_size = world_bbox(meshes)
    cy = (bbox_min.y + bbox_max.y) / 2
    d = bbox_size.y

    # Negative Y is the model's front. Keep the chest anchor close to the body,
    # then lean neck/head nodes toward the face in side view.
    neck_root_y = cy - d * 0.005
    head_base_y = cy - d * 0.070
    head_top_y = cy - d * 0.105
    crown_y = cy - d * 0.115

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    armature.show_in_front = True
    armature.data.display_type = "OCTAHEDRAL"

    bpy.ops.object.mode_set(mode="EDIT")
    bones = armature.data.edit_bones
    spine_002 = bones.get("spine.002")
    spine_003 = bones.get("spine.003")
    spine_004 = bones.get("spine.004")
    spine_005 = bones.get("spine.005")
    spine_006 = bones.get("spine.006")

    if spine_002 and spine_003:
        spine_002.tail = point_with_y(spine_002.tail, neck_root_y)
        spine_003.head = spine_002.tail
        spine_003.tail = point_with_y(spine_003.tail, head_base_y)
        spine_003.parent = spine_002
        spine_003.use_connect = True
    if spine_003 and spine_004:
        spine_004.head = spine_003.tail
        spine_004.tail = point_with_y(spine_004.tail, head_top_y)
        spine_004.parent = spine_003
        spine_004.use_connect = True
    if spine_004 and spine_005:
        spine_005.head = spine_004.tail
        spine_005.tail = point_with_y(spine_005.tail, crown_y)
        spine_005.parent = spine_004
        spine_005.use_connect = True
    if spine_005 and spine_006:
        spine_006.head = spine_005.tail
        spine_006.tail = point_with_y(spine_006.tail, crown_y)
        spine_006.parent = spine_005
        spine_006.use_connect = True

    for side, x_sign in (("L", -1), ("R", 1)):
        ear = bones.get(f"ear.{side}")
        if ear and spine_004:
            ear.head = point_with_y(ear.head, head_top_y)
            ear.tail = point_with_y(ear.tail, crown_y)
            ear.parent = spine_004
            ear.use_connect = False

    for bone in bones:
        bone.roll = 0

    bpy.ops.object.mode_set(mode="OBJECT")
    sync_mapping(armature)

    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature

    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT_BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=False)
    print(
        json.dumps(
            {
                "neck_side_y": {
                    "neck_root_y": round(neck_root_y, 6),
                    "head_base_y": round(head_base_y, 6),
                    "head_top_y": round(head_top_y, 6),
                    "crown_y": round(crown_y, 6),
                },
                "active": bpy.context.view_layer.objects.active.name,
                "selected": [obj.name for obj in bpy.context.selected_objects],
            },
            indent=2,
        )
    )


main()
