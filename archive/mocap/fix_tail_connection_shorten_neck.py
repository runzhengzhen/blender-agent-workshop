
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
    return [obj.matrix_world @ vertex.co for obj in meshes for vertex in obj.data.vertices]


def center_y_for_z(points, bbox_size, x_center, z, fallback):
    x_radius = bbox_size.x * 0.32
    z_radius = bbox_size.z * 0.018
    ys = [p.y for p in points if abs(p.z - z) <= z_radius and abs(p.x - x_center) <= x_radius]
    if len(ys) < 30:
        ys = [p.y for p in points if abs(p.z - z) <= z_radius * 2.0 and abs(p.x - x_center) <= x_radius * 1.4]
    return median(sorted(ys)) if ys else fallback


def with_yz(point, y, z):
    return Vector((point.x, y, z))


def make_tail_points(points, bbox_min, bbox_max, bbox_size, body_anchor):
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
    tail_root = Vector((body_anchor.x - bbox_size.x * 0.02, cy + bbox_size.y * 0.12, z0 + bbox_size.z * 0.34))
    if len(candidates) < 200:
        return [
            body_anchor,
            tail_root,
            Vector((cx - bbox_size.x * 0.10, cy + bbox_size.y * 0.25, z0 + bbox_size.z * 0.29)),
            Vector((cx - bbox_size.x * 0.17, cy + bbox_size.y * 0.34, z0 + bbox_size.z * 0.22)),
            Vector((cx - bbox_size.x * 0.25, cy + bbox_size.y * 0.43, z0 + bbox_size.z * 0.15)),
        ]
    candidates.sort(key=lambda p: p.y)
    sampled = []
    for i in range(4):
        start = int(len(candidates) * i / 4)
        end = int(len(candidates) * (i + 1) / 4)
        chunk = candidates[start:end] or candidates
        sampled.append(
            Vector(
                (
                    median(sorted(p.x for p in chunk)),
                    median(sorted(p.y for p in chunk)),
                    median(sorted(p.z for p in chunk)),
                )
            )
        )
    return [body_anchor, tail_root] + sampled[1:]


def set_chain(edit_bones, names, points, parent_name=None):
    parent = edit_bones.get(parent_name) if parent_name else None
    for index, name in enumerate(names):
        bone = edit_bones.get(name) or edit_bones.new(name)
        bone.head = points[index]
        bone.tail = points[index + 1]
        bone.roll = 0
        bone.use_deform = True
        if index == 0 and parent:
            bone.parent = parent
            bone.use_connect = False
        elif index > 0:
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
    data["retarget_order"] = [name for name in data.get("retarget_order", []) if not name.startswith("tail.")]
    data["retarget_order"].extend(["tail.001", "tail.002", "tail.003", "tail.004"])
    data["total_bone_count"] = len(layout)
    data["deformation_bone_count"] = len([bone for bone in armature.data.bones if bone.use_deform])
    data.setdefault("status", {})["tail_connected_neck_shortened"] = True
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
    z0 = bbox_min.z
    h = bbox_size.z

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

    neck_root_z = z0 + h * 0.785
    neck_tip_z = z0 + h * 0.905
    head_top_z = z0 + h * 0.995
    crown_z = z0 + h * 1.045

    neck_root_y = center_y_for_z(points, bbox_size, x_center, neck_root_z, bones["spine.002"].tail.y)
    neck_tip_y = center_y_for_z(points, bbox_size, x_center, neck_tip_z, bones["spine.003"].tail.y)
    head_top_y = center_y_for_z(points, bbox_size, x_center, head_top_z, bones["spine.004"].tail.y)

    bones["spine.002"].tail = with_yz(bones["spine.002"].tail, neck_root_y, neck_root_z)
    bones["spine.003"].head = bones["spine.002"].tail
    bones["spine.003"].tail = with_yz(bones["spine.003"].tail, neck_tip_y, neck_tip_z)
    bones["spine.003"].parent = bones["spine.002"]
    bones["spine.003"].use_connect = True
    bones["spine.004"].head = bones["spine.003"].tail
    bones["spine.004"].tail = with_yz(bones["spine.004"].tail, head_top_y, head_top_z)
    bones["spine.004"].parent = bones["spine.003"]
    bones["spine.004"].use_connect = True
    bones["spine.005"].head = bones["spine.004"].tail
    bones["spine.005"].tail = with_yz(bones["spine.005"].tail, head_top_y, crown_z)
    bones["spine.005"].parent = bones["spine.004"]
    bones["spine.005"].use_connect = True
    bones["spine.006"].head = bones["spine.005"].tail
    bones["spine.006"].tail = with_yz(bones["spine.006"].tail, head_top_y, z0 + h * 1.085)
    bones["spine.006"].parent = bones["spine.005"]
    bones["spine.006"].use_connect = True

    mid = (bones["spine.003"].head + bones["spine.003"].tail) / 2
    marker = bones.new("neck_key")
    marker.head = mid + Vector((0, -bbox_size.y * 0.040, 0))
    marker.tail = mid + Vector((0, bbox_size.y * 0.040, 0))
    marker.parent = bones["spine.003"]
    marker.use_connect = False
    marker.use_deform = False
    marker.roll = 0

    body_anchor = bones["spine"].head.copy()
    tail_points = make_tail_points(points, bbox_min, bbox_max, bbox_size, body_anchor)
    set_chain(bones, ["tail.001", "tail.002", "tail.003", "tail.004"], tail_points, "spine")

    for side in ("L", "R"):
        pelvis = bones.get(f"pelvis.{side}")
        if pelvis:
            pelvis.head = bones["spine"].head
            pelvis.parent = bones["spine"]
            pelvis.use_connect = False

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
                "neck": {
                    "root": [round(v, 6) for v in armature.data.bones["spine.003"].head_local],
                    "tip": [round(v, 6) for v in armature.data.bones["spine.003"].tail_local],
                },
                "tail_points": [[round(v, 6) for v in point] for point in tail_points],
                "bone_count": len(armature.data.bones),
            },
            indent=2,
        )
    )


main()
