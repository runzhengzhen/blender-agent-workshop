
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import shutil
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))

import add_left_arm_lower_control as left_arm_control


SOURCE_BLEND = Path(_bw_path('inputs/models/model53_rigify_human_metarig.blend'))
OUTPUT_BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUTPUT_GLB_PATHS = [
    Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb')),
    Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb')),
]
OUTPUT_MAPPING_PATHS = [
    Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig_map.json')),
    Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig_map.json')),
    Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig_map.json')),
]
TEMPLATE_MAPPING_PATHS = [
    Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig_map.json')),
    Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig_map.json')),
    Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig_map.json')),
]


def rounded(values):
    return [round(value, 6) for value in values]


def load_template_mapping():
    for path in TEMPLATE_MAPPING_PATHS:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    raise SystemExit(f"Could not find mapping template in: {[str(path) for path in TEMPLATE_MAPPING_PATHS]}")


def ensure_parent_dirs(paths):
    for path in paths:
        path.parent.mkdir(parents=True, exist_ok=True)


def build_pose_layout(armature, template_layout, retarget_order):
    data_bones = armature.data.bones
    pose_bones = armature.pose.bones
    names = retarget_order or list(template_layout.keys())
    layout = {}

    for bone_name in names:
        data_bone = data_bones.get(bone_name)
        pose_bone = pose_bones.get(bone_name)
        if not data_bone or not pose_bone:
            if bone_name in template_layout:
                layout[bone_name] = template_layout[bone_name]
            continue

        layout[bone_name] = {
            "head": rounded(pose_bone.head),
            "tail": rounded(pose_bone.tail),
            "parent": data_bone.parent.name if data_bone.parent else None,
            "use_deform": bool(data_bone.use_deform),
        }

    return layout


def update_driver_layout(template_driver_layout, deformation_layout, bbox_size):
    bbox = Vector(bbox_size)
    default_offset = Vector((0.0, 0.0, max(bbox.z * 0.025, 0.01)))
    anchors = {
        "MP_11_LeftShoulder": Vector(deformation_layout["upper_arm.L"]["head"]),
        "MP_12_RightShoulder": Vector(deformation_layout["upper_arm.R"]["head"]),
        "MP_13_LeftElbow": Vector(deformation_layout["upper_arm.L"]["tail"]),
        "MP_14_RightElbow": Vector(deformation_layout["upper_arm.R"]["tail"]),
        "MP_15_LeftWrist": Vector(deformation_layout["forearm.L"]["tail"]),
        "MP_16_RightWrist": Vector(deformation_layout["forearm.R"]["tail"]),
        "MP_23_LeftHip": Vector(deformation_layout["thigh.L"]["head"]),
        "MP_24_RightHip": Vector(deformation_layout["thigh.R"]["head"]),
        "MP_25_LeftKnee": Vector(deformation_layout["thigh.L"]["tail"]),
        "MP_26_RightKnee": Vector(deformation_layout["thigh.R"]["tail"]),
        "MP_27_LeftAnkle": Vector(deformation_layout["shin.L"]["tail"]),
        "MP_28_RightAnkle": Vector(deformation_layout["shin.R"]["tail"]),
        "MP_29_LeftHeel": Vector(deformation_layout["foot.L"]["head"]),
        "MP_30_RightHeel": Vector(deformation_layout["foot.R"]["head"]),
        "MP_31_LeftFootIndex": Vector(deformation_layout["foot.L"]["tail"]),
        "MP_32_RightFootIndex": Vector(deformation_layout["foot.R"]["tail"]),
    }
    updated = {}

    for driver_name, item in template_driver_layout.items():
        head = anchors.get(driver_name, Vector(item["head"]))
        old_head = Vector(item["head"])
        old_tail = Vector(item["tail"])
        offset = old_tail - old_head
        if offset.length == 0:
            offset = default_offset

        updated[driver_name] = {
            **item,
            "head": rounded(head),
            "tail": rounded(head + offset),
        }

    return updated


def build_mapping(template, armature):
    template_layout = template.get("deformation_bone_layout") or template.get("cat_bone_layout") or {}
    retarget_order = template.get("retarget_order") or list(template_layout.keys())
    deformation_layout = build_pose_layout(armature, template_layout, retarget_order)
    driver_layout = update_driver_layout(
        template.get("mediapipe_driver_bone_layout", {}),
        deformation_layout,
        template.get("bbox_size", [0.0, 0.0, 1.0]),
    )
    mapping = dict(template)
    status = dict(template.get("status") or {})
    status.update(
        {
            "left_arm_pose_ctrl_added": True,
            "left_arm_pose_ctrl_default_lowered": True,
            "left_arm_pose_ctrl_excluded_from_retarget": True,
            "source_full_original_blend": str(SOURCE_BLEND),
        }
    )
    note = template.get("note", "")
    note_suffix = (
        " Left arm now keeps the full original model and starts from the natural lowered pose; "
        "the raised-to-lowered blend is driven by left_arm_pose_ctrl.x without adding the control bone to retarget_order."
    )

    mapping.update(
        {
            "source_model": str(SOURCE_BLEND),
            "source_blend": str(SOURCE_BLEND),
            "blend": str(OUTPUT_BLEND),
            "deformation_bone_layout": deformation_layout,
            "mediapipe_driver_bone_layout": driver_layout,
            "cat_bone_layout": {**deformation_layout, **driver_layout},
            "retarget_order": retarget_order,
            "deformation_bone_count": len(deformation_layout),
            "mediapipe_driver_bone_count": len(driver_layout),
            "total_bone_count": len(deformation_layout) + len(driver_layout),
            "status": status,
            "note": f"{note}{note_suffix}".strip(),
        }
    )
    return mapping


def apply_left_arm_control():
    armature = left_arm_control.find_armature()
    if armature.animation_data:
        armature.animation_data.action = None
    left_arm_control.ensure_control_bone(armature)
    left_arm_control.configure_control(armature)
    left_arm_control.configure_constraints(armature)
    bpy.context.scene.frame_set(1)
    armature.data.pose_position = "POSE"
    bpy.context.view_layer.update()
    return armature


def write_mapping(mapping):
    payload = json.dumps(mapping, indent=2, ensure_ascii=False)
    for path in OUTPUT_MAPPING_PATHS:
        path.write_text(payload, encoding="utf-8")


def export_glb():
    primary = OUTPUT_GLB_PATHS[0]
    bpy.ops.export_scene.gltf(
        filepath=str(primary),
        export_format="GLB",
        export_skins=True,
        export_animations=False,
    )
    for extra_path in OUTPUT_GLB_PATHS[1:]:
        shutil.copyfile(primary, extra_path)


def main():
    if not SOURCE_BLEND.exists():
        raise SystemExit(f"Missing source blend: {SOURCE_BLEND}")

    ensure_parent_dirs([OUTPUT_BLEND, *OUTPUT_GLB_PATHS, *OUTPUT_MAPPING_PATHS])
    template = load_template_mapping()
    armature = apply_left_arm_control()
    mapping = build_mapping(template, armature)
    write_mapping(mapping)

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT_BLEND))
    export_glb()

    left_arm_snapshot = {
        bone_name: mapping["deformation_bone_layout"][bone_name]
        for bone_name in ("shoulder.L", "upper_arm.L", "forearm.L", "hand.L")
    }
    print(f"Saved {OUTPUT_BLEND}")
    for path in OUTPUT_GLB_PATHS:
        print(f"Saved {path}")
    for path in OUTPUT_MAPPING_PATHS:
        print(f"Saved {path}")
    print(json.dumps(mapping["status"], ensure_ascii=False, indent=2))
    print(json.dumps(left_arm_snapshot, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
