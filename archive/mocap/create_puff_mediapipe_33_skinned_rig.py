
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))

from create_puff_armature_plan import (  # noqa: E402
    SOURCE_FBX,
    add_camera_and_light,
    clear_scene,
    create_bone,
    create_planned_armature,
    import_source_model,
    organize_scene,
    world_bbox,
)
from create_puff_mediapipe_cat_rig import MEDIAPIPE_LANDMARKS, create_mediapipe_mapping  # noqa: E402


OUTPUT_BLEND = Path(_bw_path('mocap/output/blender/puff_mediapipe_33_skinned.blend'))
OUTPUT_GLTF_MAPPING = Path(_bw_path('mocap/output/blender/mediapipe33_to_puff_skinned_map.json'))


LANDMARK_ORDER = [
    "NOSE",
    "LEFT_EYE_INNER",
    "LEFT_EYE",
    "LEFT_EYE_OUTER",
    "RIGHT_EYE_INNER",
    "RIGHT_EYE",
    "RIGHT_EYE_OUTER",
    "LEFT_EAR",
    "RIGHT_EAR",
    "MOUTH_LEFT",
    "MOUTH_RIGHT",
    "LEFT_SHOULDER",
    "RIGHT_SHOULDER",
    "LEFT_ELBOW",
    "RIGHT_ELBOW",
    "LEFT_WRIST",
    "RIGHT_WRIST",
    "LEFT_PINKY",
    "RIGHT_PINKY",
    "LEFT_INDEX",
    "RIGHT_INDEX",
    "LEFT_THUMB",
    "RIGHT_THUMB",
    "LEFT_HIP",
    "RIGHT_HIP",
    "LEFT_KNEE",
    "RIGHT_KNEE",
    "LEFT_ANKLE",
    "RIGHT_ANKLE",
    "LEFT_HEEL",
    "RIGHT_HEEL",
    "LEFT_FOOT_INDEX",
    "RIGHT_FOOT_INDEX",
]


def vec(layout: dict, bone: str, endpoint: str) -> Vector:
    return Vector(layout[bone][endpoint])


def midpoint(*points: Vector) -> Vector:
    result = Vector((0, 0, 0))
    for point in points:
        result += point
    return result / len(points)


def driver_name(landmark_name: str) -> str:
    return f"MP_{MEDIAPIPE_LANDMARKS[landmark_name]:02d}_{landmark_name.title().replace('_', '')}"


def compute_driver_positions(layout: dict, bbox_size: Vector) -> dict[str, Vector]:
    head_head = vec(layout, "Head", "head")
    head_tail = vec(layout, "Head", "tail")
    neck_head = vec(layout, "Neck", "head")
    left_ear_head = vec(layout, "LeftEar", "head")
    left_ear_tail = vec(layout, "LeftEar", "tail")
    right_ear_head = vec(layout, "RightEar", "head")
    right_ear_tail = vec(layout, "RightEar", "tail")
    left_shoulder = vec(layout, "LeftUpperArm", "head")
    right_shoulder = vec(layout, "RightUpperArm", "head")

    face_y = min(left_shoulder.y, right_shoulder.y) - bbox_size.y * 0.05
    eye_z = head_head.z + bbox_size.z * 0.02
    mouth_z = neck_head.z + bbox_size.z * 0.05
    eye_dx = bbox_size.x * 0.045
    mouth_dx = bbox_size.x * 0.035

    left_hand = vec(layout, "LeftHand", "tail")
    right_hand = vec(layout, "RightHand", "tail")
    left_foot_head = vec(layout, "LeftFoot", "head")
    left_foot_tail = vec(layout, "LeftFoot", "tail")
    right_foot_head = vec(layout, "RightFoot", "head")
    right_foot_tail = vec(layout, "RightFoot", "tail")

    positions = {
        "NOSE": Vector((head_head.x, face_y, head_head.z)),
        "LEFT_EYE_INNER": Vector((head_head.x - eye_dx * 0.5, face_y, eye_z)),
        "LEFT_EYE": Vector((head_head.x - eye_dx, face_y, eye_z)),
        "LEFT_EYE_OUTER": Vector((head_head.x - eye_dx * 1.5, face_y, eye_z)),
        "RIGHT_EYE_INNER": Vector((head_head.x + eye_dx * 0.5, face_y, eye_z)),
        "RIGHT_EYE": Vector((head_head.x + eye_dx, face_y, eye_z)),
        "RIGHT_EYE_OUTER": Vector((head_head.x + eye_dx * 1.5, face_y, eye_z)),
        "LEFT_EAR": midpoint(left_ear_head, left_ear_tail),
        "RIGHT_EAR": midpoint(right_ear_head, right_ear_tail),
        "MOUTH_LEFT": Vector((head_head.x - mouth_dx, face_y, mouth_z)),
        "MOUTH_RIGHT": Vector((head_head.x + mouth_dx, face_y, mouth_z)),
        "LEFT_SHOULDER": left_shoulder,
        "RIGHT_SHOULDER": right_shoulder,
        "LEFT_ELBOW": vec(layout, "LeftUpperArm", "tail"),
        "RIGHT_ELBOW": vec(layout, "RightUpperArm", "tail"),
        "LEFT_WRIST": vec(layout, "LeftLowerArm", "tail"),
        "RIGHT_WRIST": vec(layout, "RightLowerArm", "tail"),
        "LEFT_PINKY": left_hand + Vector((-bbox_size.x * 0.015, -bbox_size.y * 0.015, 0)),
        "RIGHT_PINKY": right_hand + Vector((bbox_size.x * 0.015, -bbox_size.y * 0.015, 0)),
        "LEFT_INDEX": left_hand + Vector((0, -bbox_size.y * 0.03, bbox_size.z * 0.005)),
        "RIGHT_INDEX": right_hand + Vector((0, -bbox_size.y * 0.03, bbox_size.z * 0.005)),
        "LEFT_THUMB": left_hand + Vector((bbox_size.x * 0.015, -bbox_size.y * 0.01, bbox_size.z * 0.01)),
        "RIGHT_THUMB": right_hand + Vector((-bbox_size.x * 0.015, -bbox_size.y * 0.01, bbox_size.z * 0.01)),
        "LEFT_HIP": vec(layout, "LeftUpperLeg", "head"),
        "RIGHT_HIP": vec(layout, "RightUpperLeg", "head"),
        "LEFT_KNEE": vec(layout, "LeftUpperLeg", "tail"),
        "RIGHT_KNEE": vec(layout, "RightUpperLeg", "tail"),
        "LEFT_ANKLE": vec(layout, "LeftLowerLeg", "tail"),
        "RIGHT_ANKLE": vec(layout, "RightLowerLeg", "tail"),
        "LEFT_HEEL": left_foot_head,
        "RIGHT_HEEL": right_foot_head,
        "LEFT_FOOT_INDEX": left_foot_tail,
        "RIGHT_FOOT_INDEX": right_foot_tail,
    }
    return positions


def add_mediapipe_driver_bones(
    armature_obj: bpy.types.Object,
    deformation_layout: dict,
    bbox_size: Vector,
) -> dict:
    bpy.context.view_layer.objects.active = armature_obj
    armature_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")

    positions = compute_driver_positions(deformation_layout, bbox_size)
    driver_layout = {}
    marker_len = bbox_size.z * 0.025

    for landmark_name in LANDMARK_ORDER:
        name = driver_name(landmark_name)
        pos = positions[landmark_name]
        bone = create_bone(
            armature_obj.data,
            name,
            (pos.x, pos.y, pos.z),
            (pos.x, pos.y, pos.z + marker_len),
        )
        bone.use_deform = False
        driver_layout[name] = {
            "landmark": landmark_name,
            "index": MEDIAPIPE_LANDMARKS[landmark_name],
            "head": [round(v, 6) for v in bone.head],
            "tail": [round(v, 6) for v in bone.tail],
            "parent": None,
            "use_deform": False,
        }

    for bone in armature_obj.data.edit_bones:
        if not bone.name.startswith("MP_"):
            bone.use_deform = True

    bpy.ops.object.mode_set(mode="OBJECT")
    return driver_layout


def bind_mesh_with_automatic_weights(meshes: list[bpy.types.Object], armature_obj: bpy.types.Object) -> dict:
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")

    mesh = max(meshes, key=lambda obj: len(obj.data.vertices))
    mesh.select_set(True)
    armature_obj.select_set(True)
    bpy.context.view_layer.objects.active = armature_obj

    result = {"attempted": True, "ok": False, "error": None}
    try:
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        result["ok"] = True
    except Exception as exc:  # Blender operator errors are not always typed.
        result["error"] = str(exc)
        modifier = mesh.modifiers.new("Puff_MediaPipe_Cat_Armature", "ARMATURE")
        modifier.object = armature_obj

    result["mesh"] = mesh.name
    result["armature"] = armature_obj.name
    result["modifiers"] = [(modifier.name, modifier.type) for modifier in mesh.modifiers]
    result["vertex_group_count"] = len(mesh.vertex_groups)
    result["skinned_for_export"] = any(modifier.type == "ARMATURE" for modifier in mesh.modifiers)
    return result


def layout_from_armature(armature_obj: bpy.types.Object) -> dict:
    bpy.context.view_layer.objects.active = armature_obj
    armature_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    layout = {
        bone.name: {
            "head": [round(v, 6) for v in bone.head],
            "tail": [round(v, 6) for v in bone.tail],
            "parent": bone.parent.name if bone.parent else None,
            "use_deform": bone.use_deform,
        }
        for bone in armature_obj.data.edit_bones
    }
    bpy.ops.object.mode_set(mode="OBJECT")
    return layout


def main() -> None:
    clear_scene()
    meshes = import_source_model()
    bbox_min, bbox_max, bbox_size = world_bbox(meshes)
    armature_obj, deformation_layout = create_planned_armature(bbox_min, bbox_max, bbox_size)
    armature_obj.name = "Puff_MediaPipe33_Cat_Armature"
    armature_obj.data.name = "Puff_MediaPipe33_Cat_Armature_Data"

    driver_layout = add_mediapipe_driver_bones(armature_obj, deformation_layout, bbox_size)
    organize_scene(meshes, armature_obj)
    add_camera_and_light(bbox_min, bbox_max, bbox_size)
    bind_result = bind_mesh_with_automatic_weights(meshes, armature_obj)
    full_layout = layout_from_armature(armature_obj)

    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.render.engine = "BLENDER_EEVEE"

    mapping = create_mediapipe_mapping()
    mapping["schema"] = "puff_cat_mediapipe_33_driver_skinned_v1"
    mapping["cat_armature"] = armature_obj.name
    mapping["blend"] = str(OUTPUT_BLEND)
    mapping["bbox_min"] = [round(v, 6) for v in bbox_min]
    mapping["bbox_max"] = [round(v, 6) for v in bbox_max]
    mapping["bbox_size"] = [round(v, 6) for v in bbox_size]
    mapping["deformation_bone_count"] = len(deformation_layout)
    mapping["mediapipe_driver_bone_count"] = len(driver_layout)
    mapping["total_bone_count"] = len(full_layout)
    mapping["deformation_bone_layout"] = {
        name: full_layout[name] for name in deformation_layout.keys()
    }
    mapping["mediapipe_driver_bone_layout"] = driver_layout
    mapping["cat_bone_layout"] = full_layout
    mapping["mediapipe_landmark_to_driver_bone"] = {
        str(MEDIAPIPE_LANDMARKS[name]): {
            "landmark": name,
            "driver_bone": driver_name(name),
        }
        for name in LANDMARK_ORDER
    }
    mapping["bind_result"] = bind_result
    mapping["note"] = (
        "Contains 33 non-deforming MediaPipe driver bones and 22 deforming cat bones. "
        "Automatic weights have been attempted so the exported GLB can deform."
    )

    OUTPUT_BLEND.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_GLTF_MAPPING.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_GLTF_MAPPING.write_text(json.dumps(mapping, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT_BLEND))

    print(f"Saved {OUTPUT_BLEND}")
    print(f"Saved {OUTPUT_GLTF_MAPPING}")
    print(f"Deformation bones: {len(deformation_layout)}")
    print(f"MediaPipe driver bones: {len(driver_layout)}")
    print(f"Total bones: {len(full_layout)}")
    print(f"Bind result: {bind_result}")


if __name__ == "__main__":
    main()
