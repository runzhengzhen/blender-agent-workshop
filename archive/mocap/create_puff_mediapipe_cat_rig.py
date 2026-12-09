
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).parent))

from create_puff_armature_plan import (  # noqa: E402
    SOURCE_FBX,
    add_camera_and_light,
    clear_scene,
    create_planned_armature,
    import_source_model,
    organize_scene,
    world_bbox,
)


OUTPUT_BLEND = Path(_bw_path('mocap/output/blender/puff_mediapipe_cat_rig.blend'))
OUTPUT_MAPPING = Path(_bw_path('mocap/output/blender/mediapipe_to_puff_bone_map.json'))


MEDIAPIPE_LANDMARKS = {
    "NOSE": 0,
    "LEFT_EYE_INNER": 1,
    "LEFT_EYE": 2,
    "LEFT_EYE_OUTER": 3,
    "RIGHT_EYE_INNER": 4,
    "RIGHT_EYE": 5,
    "RIGHT_EYE_OUTER": 6,
    "LEFT_EAR": 7,
    "RIGHT_EAR": 8,
    "MOUTH_LEFT": 9,
    "MOUTH_RIGHT": 10,
    "LEFT_SHOULDER": 11,
    "RIGHT_SHOULDER": 12,
    "LEFT_ELBOW": 13,
    "RIGHT_ELBOW": 14,
    "LEFT_WRIST": 15,
    "RIGHT_WRIST": 16,
    "LEFT_PINKY": 17,
    "RIGHT_PINKY": 18,
    "LEFT_INDEX": 19,
    "RIGHT_INDEX": 20,
    "LEFT_THUMB": 21,
    "RIGHT_THUMB": 22,
    "LEFT_HIP": 23,
    "RIGHT_HIP": 24,
    "LEFT_KNEE": 25,
    "RIGHT_KNEE": 26,
    "LEFT_ANKLE": 27,
    "RIGHT_ANKLE": 28,
    "LEFT_HEEL": 29,
    "RIGHT_HEEL": 30,
    "LEFT_FOOT_INDEX": 31,
    "RIGHT_FOOT_INDEX": 32,
}


def midpoint(*names: str) -> dict:
    return {
        "type": "midpoint",
        "landmarks": [{"name": name, "index": MEDIAPIPE_LANDMARKS[name]} for name in names],
    }


def landmark(name: str) -> dict:
    return {"type": "landmark", "name": name, "index": MEDIAPIPE_LANDMARKS[name]}


def create_mediapipe_mapping() -> dict:
    return {
        "schema": "puff_cat_mediapipe_pose_33_v1",
        "source_model": str(SOURCE_FBX),
        "cat_armature": "Puff_MediaPipe_Cat_Armature",
        "landmark_schema": {
            "name": "MediaPipe Pose Landmarker",
            "landmark_count": 33,
            "landmarks": MEDIAPIPE_LANDMARKS,
        },
        "frontend_bone_map": {
            "hips": "Hips",
            "spine": "Spine",
            "chest": "Chest",
            "neck": "Neck",
            "head": "Head",
            "leftUpperArm": "LeftUpperArm",
            "leftLowerArm": "LeftLowerArm",
            "leftHand": "LeftHand",
            "rightUpperArm": "RightUpperArm",
            "rightLowerArm": "RightLowerArm",
            "rightHand": "RightHand",
            "leftUpperLeg": "LeftUpperLeg",
            "leftLowerLeg": "LeftLowerLeg",
            "leftFoot": "LeftFoot",
            "rightUpperLeg": "RightUpperLeg",
            "rightLowerLeg": "RightLowerLeg",
            "rightFoot": "RightFoot",
            "tail": ["Tail_01", "Tail_02", "Tail_03"],
            "ears": ["LeftEar", "RightEar"],
        },
        "mediapipe_to_cat_bones": {
            "Hips": {
                "from": midpoint("LEFT_HIP", "RIGHT_HIP"),
                "to": midpoint("LEFT_SHOULDER", "RIGHT_SHOULDER"),
                "rotation_hint": "derive pelvis orientation from hip line and shoulder midpoint",
                "drives": ["Hips"],
            },
            "Spine": {
                "from": midpoint("LEFT_HIP", "RIGHT_HIP"),
                "to": midpoint("LEFT_SHOULDER", "RIGHT_SHOULDER"),
                "rotation_hint": "derive torso forward/up from hip midpoint to shoulder midpoint",
                "drives": ["Spine", "Chest"],
            },
            "Chest": {
                "from": midpoint("LEFT_SHOULDER", "RIGHT_SHOULDER"),
                "to": landmark("NOSE"),
                "rotation_hint": "derive upper torso pitch/yaw from shoulder line and nose direction",
                "drives": ["Chest"],
            },
            "Neck": {
                "from": midpoint("LEFT_SHOULDER", "RIGHT_SHOULDER"),
                "to": landmark("NOSE"),
                "rotation_hint": "derive neck direction from shoulders midpoint to nose",
                "drives": ["Neck"],
            },
            "Head": {
                "from": midpoint("LEFT_EAR", "RIGHT_EAR"),
                "to": landmark("NOSE"),
                "rotation_hint": "derive head yaw from ears and pitch from nose vs ears",
                "drives": ["Head"],
            },
            "LeftUpperArm": {
                "from": landmark("LEFT_SHOULDER"),
                "to": landmark("LEFT_ELBOW"),
                "rotation_hint": "vector LEFT_SHOULDER -> LEFT_ELBOW",
                "drives": ["LeftUpperArm"],
            },
            "LeftLowerArm": {
                "from": landmark("LEFT_ELBOW"),
                "to": landmark("LEFT_WRIST"),
                "rotation_hint": "vector LEFT_ELBOW -> LEFT_WRIST",
                "drives": ["LeftLowerArm"],
            },
            "LeftHand": {
                "from": landmark("LEFT_WRIST"),
                "to": midpoint("LEFT_INDEX", "LEFT_PINKY", "LEFT_THUMB"),
                "rotation_hint": "wrist to average finger landmarks; optional for MVP",
                "drives": ["LeftHand"],
            },
            "RightUpperArm": {
                "from": landmark("RIGHT_SHOULDER"),
                "to": landmark("RIGHT_ELBOW"),
                "rotation_hint": "vector RIGHT_SHOULDER -> RIGHT_ELBOW",
                "drives": ["RightUpperArm"],
            },
            "RightLowerArm": {
                "from": landmark("RIGHT_ELBOW"),
                "to": landmark("RIGHT_WRIST"),
                "rotation_hint": "vector RIGHT_ELBOW -> RIGHT_WRIST",
                "drives": ["RightLowerArm"],
            },
            "RightHand": {
                "from": landmark("RIGHT_WRIST"),
                "to": midpoint("RIGHT_INDEX", "RIGHT_PINKY", "RIGHT_THUMB"),
                "rotation_hint": "wrist to average finger landmarks; optional for MVP",
                "drives": ["RightHand"],
            },
            "LeftUpperLeg": {
                "from": landmark("LEFT_HIP"),
                "to": landmark("LEFT_KNEE"),
                "rotation_hint": "vector LEFT_HIP -> LEFT_KNEE",
                "drives": ["LeftUpperLeg"],
            },
            "LeftLowerLeg": {
                "from": landmark("LEFT_KNEE"),
                "to": landmark("LEFT_ANKLE"),
                "rotation_hint": "vector LEFT_KNEE -> LEFT_ANKLE",
                "drives": ["LeftLowerLeg"],
            },
            "LeftFoot": {
                "from": landmark("LEFT_ANKLE"),
                "to": landmark("LEFT_FOOT_INDEX"),
                "secondary": landmark("LEFT_HEEL"),
                "rotation_hint": "ankle to toe controls foot pitch; heel stabilizes roll",
                "drives": ["LeftFoot"],
            },
            "RightUpperLeg": {
                "from": landmark("RIGHT_HIP"),
                "to": landmark("RIGHT_KNEE"),
                "rotation_hint": "vector RIGHT_HIP -> RIGHT_KNEE",
                "drives": ["RightUpperLeg"],
            },
            "RightLowerLeg": {
                "from": landmark("RIGHT_KNEE"),
                "to": landmark("RIGHT_ANKLE"),
                "rotation_hint": "vector RIGHT_KNEE -> RIGHT_ANKLE",
                "drives": ["RightLowerLeg"],
            },
            "RightFoot": {
                "from": landmark("RIGHT_ANKLE"),
                "to": landmark("RIGHT_FOOT_INDEX"),
                "secondary": landmark("RIGHT_HEEL"),
                "rotation_hint": "ankle to toe controls foot pitch; heel stabilizes roll",
                "drives": ["RightFoot"],
            },
            "Tail_01": {
                "from": midpoint("LEFT_HIP", "RIGHT_HIP"),
                "to": midpoint("LEFT_SHOULDER", "RIGHT_SHOULDER"),
                "rotation_hint": "procedural; use torso velocity/hip sway, not direct landmark bone",
                "drives": ["Tail_01"],
            },
            "Tail_02": {
                "from": midpoint("LEFT_HIP", "RIGHT_HIP"),
                "to": midpoint("LEFT_SHOULDER", "RIGHT_SHOULDER"),
                "rotation_hint": "procedural follow-through from Tail_01 with phase delay",
                "drives": ["Tail_02"],
            },
            "Tail_03": {
                "from": midpoint("LEFT_HIP", "RIGHT_HIP"),
                "to": midpoint("LEFT_SHOULDER", "RIGHT_SHOULDER"),
                "rotation_hint": "procedural follow-through from Tail_02 with larger phase delay",
                "drives": ["Tail_03"],
            },
            "LeftEar": {
                "from": landmark("LEFT_EAR"),
                "to": landmark("NOSE"),
                "rotation_hint": "procedural; optional head-follow secondary motion",
                "drives": ["LeftEar"],
            },
            "RightEar": {
                "from": landmark("RIGHT_EAR"),
                "to": landmark("NOSE"),
                "rotation_hint": "procedural; optional head-follow secondary motion",
                "drives": ["RightEar"],
            },
        },
        "retarget_order": [
            "Hips",
            "Spine",
            "Chest",
            "Neck",
            "Head",
            "LeftUpperArm",
            "LeftLowerArm",
            "LeftHand",
            "RightUpperArm",
            "RightLowerArm",
            "RightHand",
            "LeftUpperLeg",
            "LeftLowerLeg",
            "LeftFoot",
            "RightUpperLeg",
            "RightLowerLeg",
            "RightFoot",
            "Tail_01",
            "Tail_02",
            "Tail_03",
            "LeftEar",
            "RightEar",
        ],
        "axis_correction_defaults": {
            "coordinate_space": "Blender Z-up model, MediaPipe camera/world landmarks converted in runtime",
            "mirror_camera_input": True,
            "smoothing": 0.45,
            "rotation_intensity": {
                "hips": 0.7,
                "spine": 0.6,
                "head": 0.8,
                "arms": 1.0,
                "legs": 0.8,
                "tail": 0.35,
                "ears": 0.25,
            },
        },
    }


def main() -> None:
    clear_scene()
    meshes = import_source_model()
    bbox_min, bbox_max, bbox_size = world_bbox(meshes)
    armature_obj, bone_layout = create_planned_armature(bbox_min, bbox_max, bbox_size)
    armature_obj.name = "Puff_MediaPipe_Cat_Armature"
    armature_obj.data.name = "Puff_MediaPipe_Cat_Armature_Data"

    organize_scene(meshes, armature_obj)
    add_camera_and_light(bbox_min, bbox_max, bbox_size)

    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.render.engine = "BLENDER_EEVEE"

    mapping = create_mediapipe_mapping()
    mapping["blend"] = str(OUTPUT_BLEND)
    mapping["bbox_min"] = [round(v, 6) for v in bbox_min]
    mapping["bbox_max"] = [round(v, 6) for v in bbox_max]
    mapping["bbox_size"] = [round(v, 6) for v in bbox_size]
    mapping["bone_count"] = len(bone_layout)
    mapping["cat_bone_layout"] = bone_layout
    mapping["note"] = "MediaPipe-compatible cat armature plan. Mesh is not skinned yet; run Automatic Weights in Step 2."

    OUTPUT_BLEND.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_MAPPING.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_MAPPING.write_text(json.dumps(mapping, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT_BLEND))

    print(f"Saved {OUTPUT_BLEND}")
    print(f"Saved {OUTPUT_MAPPING}")
    print(f"Bone count: {len(bone_layout)}")


if __name__ == "__main__":
    main()
