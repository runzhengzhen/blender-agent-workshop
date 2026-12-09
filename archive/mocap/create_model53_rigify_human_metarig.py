
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import sys
from pathlib import Path

import addon_utils
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))

from create_model53_mediapipe_33_weighted import SOURCE_GLB, import_source_model
from create_puff_armature_plan import add_camera_and_light, clear_scene, world_bbox
from create_puff_mediapipe_33_skinned_rig import LANDMARK_ORDER, MEDIAPIPE_LANDMARKS, driver_name


OUTPUT_BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
OUTPUT_MAPPING = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig_map.json'))


PRIMARY_RIGIFY_BONES = [
    "spine",
    "spine.001",
    "spine.002",
    "spine.003",
    "spine.004",
    "spine.005",
    "spine.006",
    "shoulder.L",
    "upper_arm.L",
    "forearm.L",
    "hand.L",
    "shoulder.R",
    "upper_arm.R",
    "forearm.R",
    "hand.R",
    "pelvis.L",
    "thigh.L",
    "shin.L",
    "foot.L",
    "toe.L",
    "pelvis.R",
    "thigh.R",
    "shin.R",
    "foot.R",
    "toe.R",
    "ear.L",
    "ear.R",
]


def add_rigify_human_metarig() -> bpy.types.Object:
    try:
        addon_utils.enable("rigify", default_set=True, persistent=True)
    except Exception as exc:
        print(f"Rigify enable warning: {exc}")
    bpy.ops.object.armature_human_metarig_add()
    armature = bpy.context.object
    armature.name = "Model53_Rigify_Human_Metarig"
    armature.data.name = "Model53_Rigify_Human_Metarig_Data"
    armature.show_in_front = True
    return armature


def set_bone(edit_bones, name, head, tail, parent=None):
    bone = edit_bones.get(name)
    if not bone:
        return
    bone.head = head
    bone.tail = tail
    bone.roll = 0
    if parent and edit_bones.get(parent):
        bone.parent = edit_bones[parent]
        bone.use_connect = False


def fit_metarig_to_model(armature, bbox_min, bbox_max, bbox_size):
    cx = (bbox_min.x + bbox_max.x) / 2
    cy = (bbox_min.y + bbox_max.y) / 2
    z0 = bbox_min.z
    h = bbox_size.z
    w = bbox_size.x
    d = bbox_size.y

    body_x = cx + w * 0.06
    torso_y = cy + d * 0.08
    front_y = cy - d * 0.18

    z_ankle = z0 + h * 0.06
    z_knee = z0 + h * 0.26
    z_hip = z0 + h * 0.37
    z_spine = z0 + h * 0.50
    z_chest = z0 + h * 0.66
    z_neck = z0 + h * 0.78
    z_head = z0 + h * 0.91
    z_head_top = z0 + h * 1.0

    # This model has one raised front paw and one lowered front paw. Fit the
    # metarig to that rest pose so the joints don't start from impossible places.
    left_shoulder = Vector((body_x - w * 0.21, front_y, z0 + h * 0.63))
    left_elbow = Vector((body_x - w * 0.29, front_y, z0 + h * 0.77))
    left_wrist = Vector((body_x - w * 0.28, front_y, z0 + h * 0.90))
    left_hand = Vector((body_x - w * 0.25, front_y - d * 0.045, z0 + h * 0.965))

    right_shoulder = Vector((body_x + w * 0.23, front_y, z0 + h * 0.60))
    right_elbow = Vector((body_x + w * 0.28, front_y, z0 + h * 0.47))
    right_wrist = Vector((body_x + w * 0.285, front_y, z0 + h * 0.34))
    right_hand = Vector((body_x + w * 0.265, front_y - d * 0.045, z0 + h * 0.265))

    left_hip = Vector((body_x - w * 0.09, torso_y, z_hip))
    left_knee = Vector((body_x - w * 0.09, torso_y, z_knee))
    left_ankle = Vector((body_x - w * 0.09, torso_y, z_ankle))
    left_toe = Vector((body_x - w * 0.12, front_y, z_ankle))

    right_hip = Vector((body_x + w * 0.09, torso_y, z_hip))
    right_knee = Vector((body_x + w * 0.09, torso_y, z_knee))
    right_ankle = Vector((body_x + w * 0.09, torso_y, z_ankle))
    right_toe = Vector((body_x + w * 0.12, front_y, z_ankle))

    bpy.context.view_layer.objects.active = armature
    armature.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bones = armature.data.edit_bones

    set_bone(bones, "spine", (body_x, torso_y, z_hip), (body_x, torso_y, z_spine))
    set_bone(bones, "spine.001", (body_x, torso_y, z_spine), (body_x, torso_y, z_chest))
    set_bone(bones, "spine.002", (body_x, torso_y, z_chest), (body_x, torso_y, z_neck))
    set_bone(bones, "spine.003", (body_x, torso_y, z_neck), (body_x, torso_y, z_head))
    set_bone(bones, "spine.004", (body_x, torso_y, z_head), (body_x, torso_y, z_head_top))
    set_bone(bones, "spine.005", (body_x, torso_y, z_head_top), (body_x, torso_y, z_head_top + h * 0.04))
    set_bone(bones, "spine.006", (body_x, torso_y, z_head_top + h * 0.04), (body_x, torso_y, z_head_top + h * 0.08))

    set_bone(bones, "shoulder.L", (body_x, front_y, z0 + h * 0.62), left_shoulder, "spine.002")
    set_bone(bones, "upper_arm.L", left_shoulder, left_elbow, "shoulder.L")
    set_bone(bones, "forearm.L", left_elbow, left_wrist, "upper_arm.L")
    set_bone(bones, "hand.L", left_wrist, left_hand, "forearm.L")

    set_bone(bones, "shoulder.R", (body_x, front_y, z0 + h * 0.61), right_shoulder, "spine.002")
    set_bone(bones, "upper_arm.R", right_shoulder, right_elbow, "shoulder.R")
    set_bone(bones, "forearm.R", right_elbow, right_wrist, "upper_arm.R")
    set_bone(bones, "hand.R", right_wrist, right_hand, "forearm.R")

    set_bone(bones, "pelvis.L", (body_x, torso_y, z_hip), left_hip, "spine")
    set_bone(bones, "thigh.L", left_hip, left_knee, "pelvis.L")
    set_bone(bones, "shin.L", left_knee, left_ankle, "thigh.L")
    set_bone(bones, "foot.L", left_ankle, left_toe, "shin.L")
    set_bone(bones, "toe.L", left_toe, left_toe + Vector((0, -d * 0.08, 0)), "foot.L")

    set_bone(bones, "pelvis.R", (body_x, torso_y, z_hip), right_hip, "spine")
    set_bone(bones, "thigh.R", right_hip, right_knee, "pelvis.R")
    set_bone(bones, "shin.R", right_knee, right_ankle, "thigh.R")
    set_bone(bones, "foot.R", right_ankle, right_toe, "shin.R")
    set_bone(bones, "toe.R", right_toe, right_toe + Vector((0, -d * 0.08, 0)), "foot.R")

    set_bone(bones, "ear.L", (body_x - w * 0.12, torso_y, z_head_top - h * 0.02), (body_x - w * 0.22, torso_y, z_head_top + h * 0.07), "spine.004")
    set_bone(bones, "ear.R", (body_x + w * 0.12, torso_y, z_head_top - h * 0.02), (body_x + w * 0.22, torso_y, z_head_top + h * 0.07), "spine.004")

    # Collapse finger bones near the visible paw targets. They are kept for
    # Rigify compatibility but should not drive the mesh before manual fitting.
    for side, wrist, hand in [("L", left_wrist, left_hand), ("R", right_wrist, right_hand)]:
        for bone in bones:
            if bone.name.endswith(f".{side}") and (
                bone.name.startswith("palm")
                or bone.name.startswith("f_")
                or bone.name.startswith("thumb")
            ):
                bone.head = wrist
                bone.tail = hand
                bone.use_deform = False

    for bone in bones:
        if bone.name not in PRIMARY_RIGIFY_BONES:
            bone.use_deform = False

    layout = {
        name: {
            "head": [round(v, 6) for v in bones[name].head],
            "tail": [round(v, 6) for v in bones[name].tail],
            "parent": bones[name].parent.name if bones[name].parent else None,
            "use_deform": bones[name].use_deform,
        }
        for name in PRIMARY_RIGIFY_BONES
        if name in bones
    }

    bpy.ops.object.mode_set(mode="OBJECT")
    return layout


def add_mp_driver_bones(armature, layout, bbox_size):
    # Use the fitted Rigify joints as MediaPipe landmark anchors.
    def v(bone, endpoint):
        return Vector(layout[bone][endpoint])

    h = bbox_size.z
    marker = h * 0.025
    anchors = {
        "NOSE": v("spine.004", "head"),
        "LEFT_EYE_INNER": v("spine.004", "head") + Vector((-0.01, -0.02, 0.01)),
        "LEFT_EYE": v("spine.004", "head") + Vector((-0.025, -0.02, 0.01)),
        "LEFT_EYE_OUTER": v("spine.004", "head") + Vector((-0.04, -0.02, 0.01)),
        "RIGHT_EYE_INNER": v("spine.004", "head") + Vector((0.01, -0.02, 0.01)),
        "RIGHT_EYE": v("spine.004", "head") + Vector((0.025, -0.02, 0.01)),
        "RIGHT_EYE_OUTER": v("spine.004", "head") + Vector((0.04, -0.02, 0.01)),
        "LEFT_EAR": (v("ear.L", "head") + v("ear.L", "tail")) / 2,
        "RIGHT_EAR": (v("ear.R", "head") + v("ear.R", "tail")) / 2,
        "MOUTH_LEFT": v("spine.003", "tail") + Vector((-0.025, -0.02, -0.015)),
        "MOUTH_RIGHT": v("spine.003", "tail") + Vector((0.025, -0.02, -0.015)),
        "LEFT_SHOULDER": v("upper_arm.L", "head"),
        "RIGHT_SHOULDER": v("upper_arm.R", "head"),
        "LEFT_ELBOW": v("upper_arm.L", "tail"),
        "RIGHT_ELBOW": v("upper_arm.R", "tail"),
        "LEFT_WRIST": v("forearm.L", "tail"),
        "RIGHT_WRIST": v("forearm.R", "tail"),
        "LEFT_PINKY": v("hand.L", "tail") + Vector((-0.01, -0.01, 0)),
        "RIGHT_PINKY": v("hand.R", "tail") + Vector((0.01, -0.01, 0)),
        "LEFT_INDEX": v("hand.L", "tail") + Vector((0, -0.02, 0.005)),
        "RIGHT_INDEX": v("hand.R", "tail") + Vector((0, -0.02, 0.005)),
        "LEFT_THUMB": v("hand.L", "tail") + Vector((0.01, -0.005, 0.005)),
        "RIGHT_THUMB": v("hand.R", "tail") + Vector((-0.01, -0.005, 0.005)),
        "LEFT_HIP": v("thigh.L", "head"),
        "RIGHT_HIP": v("thigh.R", "head"),
        "LEFT_KNEE": v("thigh.L", "tail"),
        "RIGHT_KNEE": v("thigh.R", "tail"),
        "LEFT_ANKLE": v("shin.L", "tail"),
        "RIGHT_ANKLE": v("shin.R", "tail"),
        "LEFT_HEEL": v("foot.L", "head"),
        "RIGHT_HEEL": v("foot.R", "head"),
        "LEFT_FOOT_INDEX": v("foot.L", "tail"),
        "RIGHT_FOOT_INDEX": v("foot.R", "tail"),
    }

    bpy.context.view_layer.objects.active = armature
    armature.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bones = armature.data.edit_bones
    driver_layout = {}
    for landmark in LANDMARK_ORDER:
        name = driver_name(landmark)
        pos = anchors[landmark]
        bone = bones.new(name)
        bone.head = pos
        bone.tail = pos + Vector((0, 0, marker))
        bone.use_deform = False
        driver_layout[name] = {
            "landmark": landmark,
            "index": MEDIAPIPE_LANDMARKS[landmark],
            "head": [round(v, 6) for v in bone.head],
            "tail": [round(v, 6) for v in bone.tail],
            "parent": None,
            "use_deform": False,
        }
    bpy.ops.object.mode_set(mode="OBJECT")
    return driver_layout


def build_mapping(source, bbox_min, bbox_max, bbox_size, layout, driver_layout):
    mp_to_bone = {
        "spine": "spine",
        "spine1": "spine.001",
        "chest": "spine.002",
        "neck": "spine.003",
        "head": "spine.004",
        "leftUpperArm": "upper_arm.L",
        "leftLowerArm": "forearm.L",
        "leftHand": "hand.L",
        "rightUpperArm": "upper_arm.R",
        "rightLowerArm": "forearm.R",
        "rightHand": "hand.R",
        "leftUpperLeg": "thigh.L",
        "leftLowerLeg": "shin.L",
        "leftFoot": "foot.L",
        "rightUpperLeg": "thigh.R",
        "rightLowerLeg": "shin.R",
        "rightFoot": "foot.R",
    }
    def endpoint(kind, *names):
        if kind == "landmark":
            return {"type": "landmark", "name": names[0], "index": MEDIAPIPE_LANDMARKS[names[0]]}
        return {"type": "midpoint", "landmarks": [{"name": n, "index": MEDIAPIPE_LANDMARKS[n]} for n in names]}

    bone_map = {
        "upper_arm.L": {"from": endpoint("landmark", "LEFT_SHOULDER"), "to": endpoint("landmark", "LEFT_ELBOW"), "drives": ["upper_arm.L"]},
        "forearm.L": {"from": endpoint("landmark", "LEFT_ELBOW"), "to": endpoint("landmark", "LEFT_WRIST"), "drives": ["forearm.L"]},
        "hand.L": {"from": endpoint("landmark", "LEFT_WRIST"), "to": endpoint("midpoint", "LEFT_INDEX", "LEFT_PINKY", "LEFT_THUMB"), "drives": ["hand.L"]},
        "upper_arm.R": {"from": endpoint("landmark", "RIGHT_SHOULDER"), "to": endpoint("landmark", "RIGHT_ELBOW"), "drives": ["upper_arm.R"]},
        "forearm.R": {"from": endpoint("landmark", "RIGHT_ELBOW"), "to": endpoint("landmark", "RIGHT_WRIST"), "drives": ["forearm.R"]},
        "hand.R": {"from": endpoint("landmark", "RIGHT_WRIST"), "to": endpoint("midpoint", "RIGHT_INDEX", "RIGHT_PINKY", "RIGHT_THUMB"), "drives": ["hand.R"]},
        "thigh.L": {"from": endpoint("landmark", "LEFT_HIP"), "to": endpoint("landmark", "LEFT_KNEE"), "drives": ["thigh.L"]},
        "shin.L": {"from": endpoint("landmark", "LEFT_KNEE"), "to": endpoint("landmark", "LEFT_ANKLE"), "drives": ["shin.L"]},
        "foot.L": {"from": endpoint("landmark", "LEFT_ANKLE"), "to": endpoint("landmark", "LEFT_FOOT_INDEX"), "drives": ["foot.L"]},
        "thigh.R": {"from": endpoint("landmark", "RIGHT_HIP"), "to": endpoint("landmark", "RIGHT_KNEE"), "drives": ["thigh.R"]},
        "shin.R": {"from": endpoint("landmark", "RIGHT_KNEE"), "to": endpoint("landmark", "RIGHT_ANKLE"), "drives": ["shin.R"]},
        "foot.R": {"from": endpoint("landmark", "RIGHT_ANKLE"), "to": endpoint("landmark", "RIGHT_FOOT_INDEX"), "drives": ["foot.R"]},
        "spine": {"from": endpoint("midpoint", "LEFT_HIP", "RIGHT_HIP"), "to": endpoint("midpoint", "LEFT_SHOULDER", "RIGHT_SHOULDER"), "drives": ["spine", "spine.001", "spine.002"]},
        "spine.003": {"from": endpoint("midpoint", "LEFT_SHOULDER", "RIGHT_SHOULDER"), "to": endpoint("landmark", "NOSE"), "drives": ["spine.003"]},
        "spine.004": {"from": endpoint("midpoint", "LEFT_EAR", "RIGHT_EAR"), "to": endpoint("landmark", "NOSE"), "drives": ["spine.004"]},
    }
    return {
        "schema": "model53_rigify_human_metarig_v1",
        "source_model": str(source),
        "cat_armature": "Model53_Rigify_Human_Metarig",
        "blend": str(OUTPUT_BLEND),
        "bbox_min": [round(v, 6) for v in bbox_min],
        "bbox_max": [round(v, 6) for v in bbox_max],
        "bbox_size": [round(v, 6) for v in bbox_size],
        "total_bone_count": len(layout) + len(driver_layout),
        "deformation_bone_count": len(layout),
        "mediapipe_driver_bone_count": len(driver_layout),
        "deformation_bone_layout": layout,
        "mediapipe_driver_bone_layout": driver_layout,
        "cat_bone_layout": {**layout, **driver_layout},
        "mediapipe_to_cat_bones": bone_map,
        "retarget_order": list(layout.keys()),
        "frontend_bone_map": mp_to_bone,
        "status": {"uses_rigify_human_metarig": True, "skinned": True, "temporary_spine_skin_for_export": True},
        "note": "This is a Rigify Human Meta-Rig alignment pass. The mesh is temporarily weighted to spine only so glTF exports the armature; final skin/weight paint should be done after these joints are accepted.",
    }


def add_temporary_spine_skin(meshes, armature):
    mesh = max(meshes, key=lambda obj: len(obj.data.vertices))
    group = mesh.vertex_groups.get("spine") or mesh.vertex_groups.new(name="spine")
    group.add([v.index for v in mesh.data.vertices], 1.0, "REPLACE")
    modifier = mesh.modifiers.get("Model53_Rigify_Human_Metarig") or mesh.modifiers.new("Model53_Rigify_Human_Metarig", "ARMATURE")
    modifier.object = armature


def main():
    clear_scene()
    meshes = import_source_model()
    bbox_min, bbox_max, bbox_size = world_bbox(meshes)
    armature = add_rigify_human_metarig()
    layout = fit_metarig_to_model(armature, bbox_min, bbox_max, bbox_size)
    driver_layout = add_mp_driver_bones(armature, layout, bbox_size)
    add_temporary_spine_skin(meshes, armature)
    add_camera_and_light(bbox_min, bbox_max, bbox_size)

    mapping = build_mapping(SOURCE_GLB, bbox_min, bbox_max, bbox_size, layout, driver_layout)
    OUTPUT_BLEND.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_GLB.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_MAPPING.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_MAPPING.write_text(json.dumps(mapping, indent=2), encoding="utf-8")

    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT_BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=False)
    print(f"Saved {OUTPUT_BLEND}")
    print(f"Saved {OUTPUT_GLB}")
    print(f"Saved {OUTPUT_MAPPING}")
    print(json.dumps(mapping["status"], indent=2))


if __name__ == "__main__":
    main()
