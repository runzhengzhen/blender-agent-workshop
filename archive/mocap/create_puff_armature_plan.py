
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy
from mathutils import Vector


SOURCE_FBX = Path(_bw_path('inputs/models/puff.fbx'))
OUTPUT_BLEND = Path(_bw_path('mocap/output/blender/puff_step1_armature_plan.blend'))
OUTPUT_JSON = Path(_bw_path('mocap/output/blender/puff_step1_bone_layout.json'))


def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()


def import_source_model() -> list[bpy.types.Object]:
    bpy.ops.import_scene.fbx(filepath=str(SOURCE_FBX))
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No mesh objects imported from {SOURCE_FBX}")

    # Keep real model meshes and discard tiny/default helpers if they appear.
    meshes.sort(key=lambda obj: len(obj.data.vertices), reverse=True)
    main_mesh = meshes[0]
    main_mesh.name = "Puff_Mesh"
    main_mesh.data.name = "Puff_Mesh_Data"

    for obj in meshes[1:]:
        if len(obj.data.vertices) < 100:
            bpy.data.objects.remove(obj, do_unlink=True)

    return [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]


def world_bbox(objects: list[bpy.types.Object]) -> tuple[Vector, Vector, Vector]:
    points: list[Vector] = []
    for obj in objects:
        points.extend(obj.matrix_world @ Vector(corner) for corner in obj.bound_box)

    bbox_min = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    bbox_max = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    bbox_size = bbox_max - bbox_min
    return bbox_min, bbox_max, bbox_size


def p(min_value: float, size: float, ratio: float) -> float:
    return min_value + size * ratio


def create_bone(
    armature: bpy.types.Armature,
    name: str,
    head: tuple[float, float, float],
    tail: tuple[float, float, float],
    parent: bpy.types.EditBone | None = None,
) -> bpy.types.EditBone:
    bone = armature.edit_bones.new(name)
    bone.head = head
    bone.tail = tail
    bone.roll = 0.0
    if parent:
        bone.parent = parent
        bone.use_connect = False
    return bone


def create_planned_armature(bbox_min: Vector, bbox_max: Vector, bbox_size: Vector) -> tuple[bpy.types.Object, dict]:
    cx = (bbox_min.x + bbox_max.x) / 2.0
    cy = (bbox_min.y + bbox_max.y) / 2.0
    z0 = bbox_min.z
    h = bbox_size.z
    w = bbox_size.x
    d = bbox_size.y

    # The model is upright in Blender after FBX import: Z is height.
    # These coordinates intentionally form a first-pass humanoid cat rig.
    body_x = cx + w * 0.07
    torso_y = cy + d * 0.08
    x_inner = w * 0.13
    x_mid = w * 0.22
    x_outer = w * 0.33
    y_front = cy - d * 0.18
    y_back = cy + d * 0.13
    tail_x = body_x - w * 0.22
    y_tail_1 = cy + d * 0.38
    y_tail_2 = cy + d * 0.62

    z_foot = z0 + h * 0.03
    z_knee = z0 + h * 0.22
    z_hips = z0 + h * 0.39
    z_spine = z0 + h * 0.55
    z_chest = z0 + h * 0.68
    z_neck = z0 + h * 0.80
    z_head = z0 + h * 0.91
    z_head_top = z0 + h * 0.99
    z_shoulder = z0 + h * 0.66
    z_elbow = z0 + h * 0.49
    z_hand = z0 + h * 0.31

    armature_data = bpy.data.armatures.new("Puff_Humanoid_Armature_Data")
    armature_obj = bpy.data.objects.new("Puff_Humanoid_Armature", armature_data)
    bpy.context.collection.objects.link(armature_obj)
    bpy.context.view_layer.objects.active = armature_obj
    armature_obj.select_set(True)

    bpy.ops.object.mode_set(mode="EDIT")
    bones = armature_data.edit_bones
    for bone in list(bones):
        bones.remove(bone)

    hips = create_bone(armature_data, "Hips", (body_x, torso_y, z_hips), (body_x, torso_y, z_spine))
    spine = create_bone(armature_data, "Spine", (body_x, torso_y, z_spine), (body_x, torso_y, z_chest), hips)
    chest = create_bone(armature_data, "Chest", (body_x, torso_y, z_chest), (body_x, torso_y, z_neck), spine)
    neck = create_bone(armature_data, "Neck", (body_x, torso_y, z_neck), (body_x, torso_y, z_head), chest)
    head = create_bone(armature_data, "Head", (body_x, torso_y, z_head), (body_x, torso_y, z_head_top), neck)

    left_upper_arm = create_bone(
        armature_data,
        "LeftUpperArm",
        (body_x - x_mid, y_front, z_shoulder),
        (body_x - x_outer, y_front, z_elbow),
        chest,
    )
    left_lower_arm = create_bone(
        armature_data,
        "LeftLowerArm",
        (body_x - x_outer, y_front, z_elbow),
        (body_x - x_outer * 0.92, y_front, z_hand),
        left_upper_arm,
    )
    create_bone(
        armature_data,
        "LeftHand",
        (body_x - x_outer * 0.92, y_front, z_hand),
        (body_x - x_outer * 0.82, y_front - d * 0.04, z_hand - h * 0.05),
        left_lower_arm,
    )

    right_upper_arm = create_bone(
        armature_data,
        "RightUpperArm",
        (body_x + x_mid, y_front, z_shoulder),
        (body_x + x_outer, y_front, z_elbow),
        chest,
    )
    right_lower_arm = create_bone(
        armature_data,
        "RightLowerArm",
        (body_x + x_outer, y_front, z_elbow),
        (body_x + x_outer * 0.92, y_front, z_hand),
        right_upper_arm,
    )
    create_bone(
        armature_data,
        "RightHand",
        (body_x + x_outer * 0.92, y_front, z_hand),
        (body_x + x_outer * 0.82, y_front - d * 0.04, z_hand - h * 0.05),
        right_lower_arm,
    )

    left_upper_leg = create_bone(
        armature_data,
        "LeftUpperLeg",
        (body_x - x_inner, y_back, z_hips),
        (body_x - x_inner, y_back, z_knee),
        hips,
    )
    left_lower_leg = create_bone(
        armature_data,
        "LeftLowerLeg",
        (body_x - x_inner, y_back, z_knee),
        (body_x - x_inner, y_back, z_foot),
        left_upper_leg,
    )
    create_bone(
        armature_data,
        "LeftFoot",
        (body_x - x_inner, y_back, z_foot),
        (body_x - x_inner, y_front, z_foot),
        left_lower_leg,
    )

    right_upper_leg = create_bone(
        armature_data,
        "RightUpperLeg",
        (body_x + x_inner, y_back, z_hips),
        (body_x + x_inner, y_back, z_knee),
        hips,
    )
    right_lower_leg = create_bone(
        armature_data,
        "RightLowerLeg",
        (body_x + x_inner, y_back, z_knee),
        (body_x + x_inner, y_back, z_foot),
        right_upper_leg,
    )
    create_bone(
        armature_data,
        "RightFoot",
        (body_x + x_inner, y_back, z_foot),
        (body_x + x_inner, y_front, z_foot),
        right_lower_leg,
    )

    tail_1 = create_bone(
        armature_data,
        "Tail_01",
        (tail_x, y_back, z_hips - h * 0.12),
        (tail_x - w * 0.12, y_tail_1, z_hips - h * 0.16),
        hips,
    )
    tail_2 = create_bone(
        armature_data,
        "Tail_02",
        (tail_x - w * 0.12, y_tail_1, z_hips - h * 0.16),
        (tail_x - w * 0.22, y_tail_2, z_hips - h * 0.08),
        tail_1,
    )
    create_bone(
        armature_data,
        "Tail_03",
        (tail_x - w * 0.22, y_tail_2, z_hips - h * 0.08),
        (tail_x - w * 0.34, y_tail_2 + d * 0.2, z_hips + h * 0.02),
        tail_2,
    )

    create_bone(
        armature_data,
        "LeftEar",
        (body_x - x_inner, torso_y, z_head_top - h * 0.02),
        (body_x - x_mid, torso_y, z_head_top + h * 0.08),
        head,
    )
    create_bone(
        armature_data,
        "RightEar",
        (body_x + x_inner, torso_y, z_head_top - h * 0.02),
        (body_x + x_mid, torso_y, z_head_top + h * 0.08),
        head,
    )

    bone_layout = {
        bone.name: {
            "head": [round(v, 6) for v in bone.head],
            "tail": [round(v, 6) for v in bone.tail],
            "parent": bone.parent.name if bone.parent else None,
        }
        for bone in armature_data.edit_bones
    }

    bpy.ops.object.mode_set(mode="OBJECT")
    armature_data.display_type = "STICK"
    armature_obj.show_in_front = True

    return armature_obj, bone_layout


def organize_scene(meshes: list[bpy.types.Object], armature_obj: bpy.types.Object) -> None:
    model_collection = bpy.data.collections.new("01_Cleaned_Model")
    rig_collection = bpy.data.collections.new("02_Planned_Rig")
    bpy.context.scene.collection.children.link(model_collection)
    bpy.context.scene.collection.children.link(rig_collection)

    for mesh in meshes:
        for collection in list(mesh.users_collection):
            collection.objects.unlink(mesh)
        model_collection.objects.link(mesh)

    for collection in list(armature_obj.users_collection):
        collection.objects.unlink(armature_obj)
    rig_collection.objects.link(armature_obj)


def add_camera_and_light(bbox_min: Vector, bbox_max: Vector, bbox_size: Vector) -> None:
    center = (bbox_min + bbox_max) / 2.0

    light_data = bpy.data.lights.new("Key_Light", type="AREA")
    light_data.energy = 350
    light_data.size = 3
    light = bpy.data.objects.new("Key_Light", light_data)
    light.location = (center.x - bbox_size.x * 2.0, center.y - bbox_size.y * 3.0, bbox_max.z + bbox_size.z * 1.2)
    bpy.context.collection.objects.link(light)

    camera_data = bpy.data.cameras.new("Camera")
    camera = bpy.data.objects.new("Camera", camera_data)
    camera.location = (center.x, bbox_min.y - bbox_size.y * 3.5, bbox_min.z + bbox_size.z * 0.58)
    camera.rotation_euler = (1.5708, 0.0, 0.0)
    camera.data.lens = 55
    bpy.context.collection.objects.link(camera)
    bpy.context.scene.camera = camera


def main() -> None:
    if not SOURCE_FBX.exists():
        raise FileNotFoundError(SOURCE_FBX)

    clear_scene()
    meshes = import_source_model()
    bbox_min, bbox_max, bbox_size = world_bbox(meshes)
    armature_obj, bone_layout = create_planned_armature(bbox_min, bbox_max, bbox_size)
    organize_scene(meshes, armature_obj)
    add_camera_and_light(bbox_min, bbox_max, bbox_size)

    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.render.engine = "BLENDER_EEVEE"

    OUTPUT_BLEND.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)

    metadata = {
        "source": str(SOURCE_FBX),
        "blend": str(OUTPUT_BLEND),
        "bbox_min": [round(v, 6) for v in bbox_min],
        "bbox_max": [round(v, 6) for v in bbox_max],
        "bbox_size": [round(v, 6) for v in bbox_size],
        "bone_count": len(bone_layout),
        "bones": bone_layout,
        "note": "Step 1 output: cleaned model with planned humanoid cat armature. Weight binding is Step 2.",
    }
    OUTPUT_JSON.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT_BLEND))

    print(f"Saved {OUTPUT_BLEND}")
    print(f"Saved {OUTPUT_JSON}")
    print(f"Bone count: {len(bone_layout)}")


if __name__ == "__main__":
    main()
