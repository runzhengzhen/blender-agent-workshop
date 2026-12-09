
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


def local_center_y(points, point, bbox_size, fallback):
    x_radius = bbox_size.x * 0.075
    z_radius = bbox_size.z * 0.030
    ys = [p.y for p in points if abs(p.x - point.x) <= x_radius and abs(p.z - point.z) <= z_radius]
    if len(ys) < 25:
        ys = [p.y for p in points if abs(p.x - point.x) <= x_radius * 1.6 and abs(p.z - point.z) <= z_radius * 1.8]
    if not ys:
        return fallback
    return median(sorted(ys))


def with_y(point, y):
    return Vector((point.x, y, point.z))


def make_tail_points(points, bbox_min, bbox_max, bbox_size):
    cx = (bbox_min.x + bbox_max.x) / 2
    cy = (bbox_min.y + bbox_max.y) / 2
    z0 = bbox_min.z
    candidates = [
        p
        for p in points
        if p.y > cy + bbox_size.y * 0.14
        and z0 + bbox_size.z * 0.06 < p.z < z0 + bbox_size.z * 0.55
        and p.x < cx + bbox_size.x * 0.12
    ]
    if len(candidates) < 200:
        root = Vector((cx + bbox_size.x * 0.04, cy + bbox_size.y * 0.075, z0 + bbox_size.z * 0.355))
        return [
            root,
            Vector((cx - bbox_size.x * 0.05, cy + bbox_size.y * 0.16, z0 + bbox_size.z * 0.35)),
            Vector((cx - bbox_size.x * 0.10, cy + bbox_size.y * 0.25, z0 + bbox_size.z * 0.29)),
            Vector((cx - bbox_size.x * 0.17, cy + bbox_size.y * 0.34, z0 + bbox_size.z * 0.22)),
            Vector((cx - bbox_size.x * 0.25, cy + bbox_size.y * 0.43, z0 + bbox_size.z * 0.15)),
        ]

    candidates.sort(key=lambda p: p.y)
    points_out = []
    for i in range(4):
        start = int(len(candidates) * i / 4)
        end = int(len(candidates) * (i + 1) / 4)
        chunk = candidates[start:end] or candidates
        points_out.append(
            Vector(
                (
                    median(sorted(p.x for p in chunk)),
                    median(sorted(p.y for p in chunk)),
                    median(sorted(p.z for p in chunk)),
                )
            )
        )
    root = Vector((cx + bbox_size.x * 0.04, cy + bbox_size.y * 0.075, z0 + bbox_size.z * 0.355))
    return [root] + points_out


def set_chain(edit_bones, names, points, parent_name=None, connect_parent=False, deform=True):
    parent = edit_bones.get(parent_name) if parent_name else None
    for index, name in enumerate(names):
        bone = edit_bones.get(name) or edit_bones.new(name)
        bone.head = points[index]
        bone.tail = points[index + 1]
        bone.roll = 0
        bone.use_deform = deform
        if index == 0:
            if parent:
                bone.parent = parent
                bone.use_connect = connect_parent
        else:
            bone.parent = edit_bones[names[index - 1]]
            bone.use_connect = True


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
    data.setdefault("deformation_bone_layout", {})
    data.setdefault("cat_bone_layout", {})
    for name, value in layout.items():
        if name.startswith("tail."):
            data["deformation_bone_layout"][name] = value
            data["cat_bone_layout"][name] = value
        elif name in data["deformation_bone_layout"]:
            data["deformation_bone_layout"][name].update(value)
            data["cat_bone_layout"][name].update(value)
    order = data.setdefault("retarget_order", [])
    for name in ("tail.001", "tail.002", "tail.003", "tail.004"):
        if name not in order:
            order.append(name)
    data["total_bone_count"] = len(layout)
    data["deformation_bone_count"] = len([bone for bone in armature.data.bones if bone.use_deform])
    data.setdefault("status", {})["tail_added_arms_side_aligned_neck_marked"] = True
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

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    armature.show_in_front = True
    armature.data.display_type = "OCTAHEDRAL"

    bpy.ops.object.mode_set(mode="EDIT")
    bones = armature.data.edit_bones

    for name in [bone.name for bone in bones if bone.name.startswith("tail.") or bone.name == "neck_key"]:
        bones.remove(bones[name])

    for side in ("L", "R"):
        names = [f"shoulder.{side}", f"upper_arm.{side}", f"forearm.{side}", f"hand.{side}"]
        if not all(bones.get(name) for name in names):
            continue
        joints = [bones[names[0]].head.copy()]
        joints.extend(bones[name].tail.copy() for name in names)
        aligned = [with_y(point, local_center_y(points, point, bbox_size, point.y)) for point in joints]
        parent = bones[names[0]].parent
        set_chain(bones, names, aligned, parent.name if parent else None, False, True)

    tail_points = make_tail_points(points, bbox_min, bbox_max, bbox_size)
    tail_root_parent = "spine" if bones.get("spine") else None
    set_chain(bones, ["tail.001", "tail.002", "tail.003", "tail.004"], tail_points, tail_root_parent, False, True)

    neck = bones.get("spine.003")
    if neck:
        mid = (neck.head + neck.tail) / 2
        marker = bones.new("neck_key")
        marker.head = mid + Vector((0, -bbox_size.y * 0.045, 0))
        marker.tail = mid + Vector((0, bbox_size.y * 0.045, 0))
        marker.parent = neck
        marker.use_connect = False
        marker.use_deform = False
        marker.roll = 0

    bpy.ops.object.mode_set(mode="OBJECT")
    for name in ("neck_key", "spine.003", "spine.004"):
        bone = armature.data.bones.get(name)
        if bone and hasattr(bone, "color"):
            try:
                bone.color.palette = "THEME09" if name == "neck_key" else "THEME11"
            except Exception:
                pass

    sync_mapping(armature)
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature

    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT_BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=False)
    print(
        json.dumps(
            {
                "tail_points": [[round(v, 6) for v in point] for point in tail_points],
                "bone_count": len(armature.data.bones),
                "active": bpy.context.view_layer.objects.active.name,
            },
            indent=2,
        )
    )


main()
