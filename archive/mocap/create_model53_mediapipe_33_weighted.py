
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

from create_puff_armature_plan import (
    add_camera_and_light,
    clear_scene,
    create_planned_armature,
    organize_scene,
    world_bbox,
)
from create_puff_mediapipe_33_skinned_rig import (
    LANDMARK_ORDER,
    MEDIAPIPE_LANDMARKS,
    add_mediapipe_driver_bones,
    bind_mesh_with_automatic_weights,
    create_mediapipe_mapping,
    driver_name,
    layout_from_armature,
)
from step2_cleanup_weights import (
    audit_weights,
    cleanup_weights,
    pose_motion_check,
    remove_driver_vertex_groups,
)


SOURCE_GLB = Path(_bw_path('inputs/models/model53.glb'))
OUTPUT_BLEND = Path(_bw_path('mocap/output/blender/model53_mediapipe_33_weighted.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_mediapipe_33_weighted.glb'))
OUTPUT_MAPPING = Path(_bw_path('mocap/output/blender/model53_mediapipe33_map.json'))


def import_source_model() -> list[bpy.types.Object]:
    bpy.ops.import_scene.gltf(filepath=str(SOURCE_GLB))
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No mesh objects imported from {SOURCE_GLB}")

    meshes.sort(key=lambda obj: len(obj.data.vertices), reverse=True)
    main_mesh = meshes[0]
    main_mesh.name = "Model53_Mesh"
    main_mesh.data.name = "Model53_Mesh_Data"

    for obj in meshes[1:]:
        if len(obj.data.vertices) < 100:
            bpy.data.objects.remove(obj, do_unlink=True)

    return [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]


def ensure_deform_flags(armature: bpy.types.Object) -> None:
    for bone in armature.data.bones:
        bone.use_deform = not bone.name.startswith("MP_")


def swap_anatomical_left_right_names(armature: bpy.types.Object) -> None:
    # The model faces the camera. Screen-left geometry is anatomical right, while
    # MediaPipe LEFT/RIGHT are from the performer's own body perspective.
    pairs = [
        ("LeftEar", "RightEar"),
        ("LeftUpperArm", "RightUpperArm"),
        ("LeftLowerArm", "RightLowerArm"),
        ("LeftHand", "RightHand"),
        ("LeftUpperLeg", "RightUpperLeg"),
        ("LeftLowerLeg", "RightLowerLeg"),
        ("LeftFoot", "RightFoot"),
    ]
    for left, right in pairs:
        left_bone = armature.data.bones.get(left)
        right_bone = armature.data.bones.get(right)
        if not left_bone or not right_bone:
            continue
        temp = f"__tmp_{left}"
        left_bone.name = temp
        right_bone.name = left
        armature.data.bones[temp].name = right


def adjust_model53_arm_pose(
    armature: bpy.types.Object,
    bbox_min: Vector,
    bbox_size: Vector,
) -> None:
    bpy.context.view_layer.objects.active = armature
    armature.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")

    bones = armature.data.edit_bones
    body_x = bones["Hips"].head.x
    y_front = bones["LeftUpperArm"].head.y
    h = bbox_size.z
    w = bbox_size.x
    d = bbox_size.y
    z0 = bbox_min.z

    # This model's screen-left/front paw is already raised. Align the left arm
    # chain to the mesh pose instead of forcing a generic hanging A-pose.
    left_shoulder = (body_x - w * 0.18, y_front, z0 + h * 0.62)
    left_elbow = (body_x - w * 0.27, y_front, z0 + h * 0.76)
    left_wrist = (body_x - w * 0.31, y_front, z0 + h * 0.89)
    left_hand = (body_x - w * 0.30, y_front - d * 0.04, z0 + h * 0.96)

    bones["LeftUpperArm"].head = left_shoulder
    bones["LeftUpperArm"].tail = left_elbow
    bones["LeftLowerArm"].head = left_elbow
    bones["LeftLowerArm"].tail = left_wrist
    bones["LeftHand"].head = left_wrist
    bones["LeftHand"].tail = left_hand

    # The screen-right/front paw hangs lower, so keep this chain lower and
    # closer to the visible forearm.
    right_shoulder = (body_x + w * 0.19, y_front, z0 + h * 0.61)
    right_elbow = (body_x + w * 0.29, y_front, z0 + h * 0.45)
    right_wrist = (body_x + w * 0.30, y_front, z0 + h * 0.31)
    right_hand = (body_x + w * 0.28, y_front - d * 0.04, z0 + h * 0.24)

    bones["RightUpperArm"].head = right_shoulder
    bones["RightUpperArm"].tail = right_elbow
    bones["RightLowerArm"].head = right_elbow
    bones["RightLowerArm"].tail = right_wrist
    bones["RightHand"].head = right_wrist
    bones["RightHand"].tail = right_hand

    bpy.ops.object.mode_set(mode="OBJECT")


def main() -> None:
    if not SOURCE_GLB.exists():
        raise FileNotFoundError(SOURCE_GLB)

    clear_scene()
    meshes = import_source_model()
    bbox_min, bbox_max, bbox_size = world_bbox(meshes)
    armature_obj, deformation_layout = create_planned_armature(bbox_min, bbox_max, bbox_size)
    armature_obj.name = "Model53_MediaPipe33_Armature"
    armature_obj.data.name = "Model53_MediaPipe33_Armature_Data"
    adjust_model53_arm_pose(armature_obj, bbox_min, bbox_size)
    deformation_layout = layout_from_armature(armature_obj)

    driver_layout = add_mediapipe_driver_bones(armature_obj, deformation_layout, bbox_size)
    ensure_deform_flags(armature_obj)
    organize_scene(meshes, armature_obj)
    add_camera_and_light(bbox_min, bbox_max, bbox_size)

    bind_result = bind_mesh_with_automatic_weights(meshes, armature_obj)
    removed_driver_groups = remove_driver_vertex_groups(meshes[0])
    cleanup_weights(meshes[0])
    before_export = audit_weights(meshes[0], armature_obj)
    motion = pose_motion_check(meshes[0], armature_obj)
    full_layout = layout_from_armature(armature_obj)

    mapping = create_mediapipe_mapping()
    mapping["schema"] = "model53_mediapipe_33_driver_weighted_v1"
    mapping["source_model"] = str(SOURCE_GLB)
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
    mapping["removed_driver_vertex_groups"] = removed_driver_groups
    mapping["weight_audit"] = before_export
    mapping["pose_motion_check"] = motion
    mapping["status"] = {
        "armature_modifier_present": any(
            item["type"] == "ARMATURE" for item in before_export["armature_modifiers"]
        ),
        "no_driver_vertex_groups": len(before_export["driver_vertex_groups"]) == 0,
        "all_vertices_weighted": before_export["zero_weight_vertices"] == 0,
        "glTF_influence_limit_ok": before_export["over_four_influence_vertices"] == 0
        and before_export["max_influences"] <= 4,
        "model_moves": motion["moves"],
    }

    OUTPUT_BLEND.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_GLB.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_MAPPING.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_MAPPING.write_text(json.dumps(mapping, indent=2), encoding="utf-8")

    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT_BLEND))
    bpy.ops.export_scene.gltf(
        filepath=str(OUTPUT_GLB),
        export_format="GLB",
        export_skins=True,
        export_animations=False,
        use_selection=False,
    )

    print(json.dumps(mapping["status"], indent=2))
    print(f"Saved {OUTPUT_BLEND}")
    print(f"Saved {OUTPUT_GLB}")
    print(f"Saved {OUTPUT_MAPPING}")


if __name__ == "__main__":
    main()
