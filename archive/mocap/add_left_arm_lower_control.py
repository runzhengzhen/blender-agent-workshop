
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import bpy
import sys
from mathutils import Vector


ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
CONTROL_BONE = "left_arm_pose_ctrl"
ROTATION_CONSTRAINT_NAME = "LEFT_ARM_LOWER_COPY_ROT"
LOCATION_CONSTRAINT_NAME = "LEFT_ARM_LOWER_COPY_LOC"
LEGACY_ROTATION_CONSTRAINT_NAME = "LEFT_ARM_LOWER_ROT_MAP"
LEGACY_LOCATION_CONSTRAINT_NAME = "LEFT_ARM_LOWER_LOC_MAP"
CONTROL_MIN_X = 0.0
CONTROL_MAX_X = 1.0
POSE = {
    "shoulder.L": {
        "rotation": (0.242129, -0.011628, 0.095506),
    },
    "upper_arm.L": {
        "rotation": (0.005965, -0.00604, 1.583254),
    },
    "forearm.L": {
        "rotation": (0.658868, -0.084673, 0.246551),
    },
    "hand.L": {
        "rotation": (0.556851, 0.202817, -0.683986),
    },
}


def get_output_path() -> str:
    argv = sys.argv
    if "--" not in argv:
        raise SystemExit("Usage: blender --background <input.blend> --python add_left_arm_lower_control.py -- <output.blend>")
    args = argv[argv.index("--") + 1 :]
    if not args:
        raise SystemExit("Missing output .blend path")
    return args[0]


def find_armature() -> bpy.types.Object:
    obj = bpy.data.objects.get(ARMATURE_NAME)
    if obj and obj.type == "ARMATURE":
        return obj
    armatures = [item for item in bpy.data.objects if item.type == "ARMATURE"]
    if len(armatures) == 1:
        return armatures[0]
    raise SystemExit(f"Could not resolve armature: found {[item.name for item in armatures]}")


def set_active_object(obj: bpy.types.Object) -> None:
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def ensure_control_bone(obj: bpy.types.Object) -> None:
    set_active_object(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    edit_bones = obj.data.edit_bones

    if CONTROL_BONE not in edit_bones:
        shoulder = edit_bones["shoulder.L"]
        spine = edit_bones["spine.002"]
        head = shoulder.head.copy() + Vector((-0.04, -0.10, 0.14))
        tail = head + Vector((0.0, 0.0, 0.10))
        ctrl = edit_bones.new(CONTROL_BONE)
        ctrl.head = head
        ctrl.tail = tail
        ctrl.parent = spine
        ctrl.use_connect = False

    bpy.ops.object.mode_set(mode="POSE")


def remove_transform_drivers(obj: bpy.types.Object, bone_name: str) -> None:
    paths = [
        f'pose.bones["{bone_name}"].rotation_euler',
        f'pose.bones["{bone_name}"].location',
    ]
    if not obj.animation_data or not obj.animation_data.drivers:
        return
    for fcurve in list(obj.animation_data.drivers):
        if fcurve.data_path in paths:
            obj.driver_remove(fcurve.data_path, fcurve.array_index)


def remove_existing_constraint(pb: bpy.types.PoseBone) -> None:
    for constraint in list(pb.constraints):
        if constraint.name in {
            ROTATION_CONSTRAINT_NAME,
            LOCATION_CONSTRAINT_NAME,
            LEGACY_ROTATION_CONSTRAINT_NAME,
            LEGACY_LOCATION_CONSTRAINT_NAME,
        }:
            pb.constraints.remove(constraint)


def remove_existing_bone_drivers(obj: bpy.types.Object, bone_name: str) -> None:
    paths = [
        f'pose.bones["{bone_name}"].rotation_euler',
        f'pose.bones["{bone_name}"].location',
    ]
    if not obj.animation_data or not obj.animation_data.drivers:
        return

    for fcurve in list(obj.animation_data.drivers):
        if fcurve.data_path not in paths:
            continue
        driver = fcurve.driver
        if any(variable.name == "ctrl_x" for variable in driver.variables):
            obj.driver_remove(fcurve.data_path, fcurve.array_index)


def clear_pose_bone(pb: bpy.types.PoseBone) -> None:
    pb.rotation_mode = "XYZ"
    pb.location = (0.0, 0.0, 0.0)
    pb.rotation_euler = (0.0, 0.0, 0.0)
    pb.scale = (1.0, 1.0, 1.0)


def configure_control(obj: bpy.types.Object) -> None:
    pb = obj.pose.bones[CONTROL_BONE]
    pb.rotation_mode = "XYZ"
    pb.location = (CONTROL_MAX_X, 0.0, 0.0)
    pb.lock_location = (False, True, True)
    pb.lock_rotation = (True, True, True)
    pb.lock_scale = (True, True, True)


def add_transform_driver(
    obj: bpy.types.Object,
    bone_name: str,
    property_name: str,
    array_index: int,
    value: float,
) -> None:
    path = f'pose.bones["{bone_name}"].{property_name}'
    fcurve = obj.driver_add(path, array_index)
    driver = fcurve.driver
    driver.type = "SCRIPTED"
    driver.expression = f"ctrl_x * ({value:.9f})"
    while driver.variables:
        driver.variables.remove(driver.variables[0])
    variable = driver.variables.new()
    variable.name = "ctrl_x"
    variable.type = "SINGLE_PROP"
    target = variable.targets[0]
    target.id = obj
    target.data_path = f'pose.bones["{CONTROL_BONE}"].location.x'


def configure_constraints(obj: bpy.types.Object) -> None:
    for bone_name, pose_values in POSE.items():
        pb = obj.pose.bones[bone_name]
        pb.rotation_mode = "XYZ"
        remove_transform_drivers(obj, bone_name)
        remove_existing_bone_drivers(obj, bone_name)
        remove_existing_constraint(pb)
        clear_pose_bone(pb)

        for index, value in enumerate(pose_values.get("location", (0.0, 0.0, 0.0))):
            if abs(value) > 1e-9:
                add_transform_driver(obj, bone_name, "location", index, value)

        for index, value in enumerate(pose_values.get("rotation", (0.0, 0.0, 0.0))):
            if abs(value) > 1e-9:
                add_transform_driver(obj, bone_name, "rotation_euler", index, value)


def main() -> None:
    output_path = get_output_path()
    obj = find_armature()
    ensure_control_bone(obj)
    configure_control(obj)
    configure_constraints(obj)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.wm.save_as_mainfile(filepath=output_path)
    print(f"Saved {output_path}")
    print(f"Control bone: {CONTROL_BONE}")
    print(f"Control X: {CONTROL_MIN_X} = original raised pose, {CONTROL_MAX_X} = natural lowered pose")


if __name__ == "__main__":
    main()
