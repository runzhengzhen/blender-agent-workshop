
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
OUTPUT_NODE_MAP = Path(_bw_path('mocap/output/blender/model53_small_triangle_node_map.json'))


MP_TO_PRIMARY_ENDPOINT = {
    "MP_11_LeftShoulder": ("upper_arm.L", "head", "left shoulder"),
    "MP_12_RightShoulder": ("upper_arm.R", "head", "right shoulder"),
    "MP_13_LeftElbow": ("upper_arm.L", "tail", "left elbow"),
    "MP_14_RightElbow": ("upper_arm.R", "tail", "right elbow"),
    "MP_15_LeftWrist": ("forearm.L", "tail", "left wrist"),
    "MP_16_RightWrist": ("forearm.R", "tail", "right wrist"),
    "MP_23_LeftHip": ("thigh.L", "head", "left hip"),
    "MP_24_RightHip": ("thigh.R", "head", "right hip"),
    "MP_25_LeftKnee": ("thigh.L", "tail", "left knee"),
    "MP_26_RightKnee": ("thigh.R", "tail", "right knee"),
    "MP_27_LeftAnkle": ("shin.L", "tail", "left ankle"),
    "MP_28_RightAnkle": ("shin.R", "tail", "right ankle"),
    "MP_29_LeftHeel": ("foot.L", "head", "left heel"),
    "MP_30_RightHeel": ("foot.R", "head", "right heel"),
    "MP_31_LeftFootIndex": ("foot.L", "tail", "left foot tip"),
    "MP_32_RightFootIndex": ("foot.R", "tail", "right foot tip"),
}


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


def endpoint(edit_bones, bone_name, endpoint_name):
    bone = edit_bones.get(bone_name)
    if not bone:
        return None
    return bone.head.copy() if endpoint_name == "head" else bone.tail.copy()


def sync_mapping(armature, moved_layout):
    if not OUTPUT_MAPPING.exists():
        return
    data = json.loads(OUTPUT_MAPPING.read_text(encoding="utf-8"))
    for key in ("mediapipe_driver_bone_layout", "cat_bone_layout"):
        if key not in data:
            continue
        for name, layout in moved_layout.items():
            if name in data[key]:
                data[key][name].update(layout)
    data.setdefault("status", {})["mp_triangles_aligned_to_primary_bones"] = True
    OUTPUT_MAPPING.write_text(json.dumps(data, indent=2), encoding="utf-8")


def main():
    if Path(bpy.data.filepath) != OUTPUT_BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(OUTPUT_BLEND))

    armature = bpy.data.objects.get(ARMATURE_NAME)
    if armature is None:
        raise RuntimeError(f"Armature not found: {ARMATURE_NAME}")

    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    _, _, bbox_size = world_bbox(meshes)
    marker_len = max(bbox_size.z * 0.025, 0.018)

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")

    bones = armature.data.edit_bones
    moved_layout = {}
    node_map = {}
    for mp_name, (primary_name, endpoint_name, label) in MP_TO_PRIMARY_ENDPOINT.items():
        target = endpoint(bones, primary_name, endpoint_name)
        mp_bone = bones.get(mp_name)
        if target is None or mp_bone is None:
            node_map[mp_name] = {
                "label": label,
                "target": f"{primary_name}.{endpoint_name}",
                "status": "missing target or marker",
            }
            continue

        mp_bone.head = target
        mp_bone.tail = target + Vector((0, 0, marker_len))
        mp_bone.roll = 0
        mp_bone.parent = None
        mp_bone.use_connect = False
        mp_bone.use_deform = False
        moved_layout[mp_name] = {
            "head": [round(v, 6) for v in mp_bone.head],
            "tail": [round(v, 6) for v in mp_bone.tail],
            "parent": None,
            "use_deform": False,
        }
        node_map[mp_name] = {
            "label": label,
            "target_bone": primary_name,
            "target_endpoint": endpoint_name,
            "target": f"{primary_name}.{endpoint_name}",
            "head": moved_layout[mp_name]["head"],
        }

    bpy.ops.object.mode_set(mode="OBJECT")
    sync_mapping(armature, moved_layout)
    OUTPUT_NODE_MAP.write_text(json.dumps(node_map, indent=2), encoding="utf-8")

    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT_BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=False)
    print(
        json.dumps(
            {
                "aligned_marker_count": len(moved_layout),
                "node_map": str(OUTPUT_NODE_MAP),
                "moved_only_mp_markers": True,
            },
            indent=2,
        )
    )


main()
