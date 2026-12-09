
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
    points = []
    for obj in meshes:
        for vertex in obj.data.vertices:
            points.append(obj.matrix_world @ vertex.co)
    return points


def center_y_for_z(points, bbox_size, x_center, z, fallback):
    x_radius = bbox_size.x * 0.32
    z_radius = bbox_size.z * 0.018
    ys = [p.y for p in points if abs(p.z - z) <= z_radius and abs(p.x - x_center) <= x_radius]
    if len(ys) < 30:
        ys = [p.y for p in points if abs(p.z - z) <= z_radius * 2.0 and abs(p.x - x_center) <= x_radius * 1.4]
    if not ys:
        return fallback
    return median(sorted(ys))


def with_y(point, y):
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
    data.setdefault("status", {})["spine_side_aligned_to_mesh"] = True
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

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    armature.show_in_front = True
    armature.data.display_type = "OCTAHEDRAL"

    bpy.ops.object.mode_set(mode="EDIT")
    bones = armature.data.edit_bones
    chain = ["spine", "spine.001", "spine.002", "spine.003", "spine.004", "spine.005", "spine.006"]
    joint_points = [bones["spine"].head.copy()]
    joint_points.extend(bones[name].tail.copy() for name in chain)

    aligned = []
    last_y = None
    for point in joint_points:
        fallback = last_y if last_y is not None else point.y
        y = center_y_for_z(points, bbox_size, x_center, point.z, fallback)
        last_y = y
        aligned.append(with_y(point, y))

    bones["spine"].head = aligned[0]
    for index, name in enumerate(chain):
        bone = bones[name]
        bone.head = aligned[index]
        bone.tail = aligned[index + 1]
        bone.roll = 0
        bone.use_deform = True
        if index > 0:
            bone.parent = bones[chain[index - 1]]
            bone.use_connect = True

    for side in ("L", "R"):
        pelvis = bones.get(f"pelvis.{side}")
        if pelvis:
            pelvis.head = bones["spine"].head
            pelvis.parent = bones["spine"]
            pelvis.use_connect = False
        ear = bones.get(f"ear.{side}")
        if ear:
            ear.head = with_y(ear.head, bones["spine.004"].tail.y)
            ear.tail = with_y(ear.tail, bones["spine.005"].tail.y)
            ear.parent = bones["spine.004"]
            ear.use_connect = False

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
                "aligned_spine_y": [round(point.y, 6) for point in aligned],
                "active": bpy.context.view_layer.objects.active.name,
                "selected": [obj.name for obj in bpy.context.selected_objects],
            },
            indent=2,
        )
    )


main()
