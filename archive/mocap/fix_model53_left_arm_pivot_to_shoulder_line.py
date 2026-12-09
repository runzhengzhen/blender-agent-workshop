
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import shutil
from pathlib import Path

import bpy
from mathutils import Vector


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_arm_pivot_line_fix.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_arm_pivot_line_fix_report.json'))

ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
MESH_NAME = "Model53_Mesh"


def get_or_create_group(obj, name):
    return obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)


def set_bucketed_weights(obj, assignments):
    buckets = {}
    for vertex_index, weights in assignments.items():
        total = sum(max(0.0, value) for value in weights.values())
        if total <= 0:
            continue
        for name, value in weights.items():
            normalized = max(0.0, value) / total
            if normalized <= 0.004:
                continue
            rounded = max(0.01, min(1.0, round(normalized / 0.02) * 0.02))
            buckets.setdefault((name, rounded), []).append(vertex_index)
    for (name, weight), vertices in buckets.items():
        get_or_create_group(obj, name).add(vertices, weight, "REPLACE")
    return len(buckets)


def replace_shoulder_line_weights(mesh_obj):
    replace_names = {
        "spine.001",
        "spine.002",
        "spine.003",
        "shoulder.L",
        "upper_arm.L",
        "forearm.L",
        "hand.L",
    }
    for name in replace_names:
        get_or_create_group(mesh_obj, name)

    assignments = {}
    for vertex in mesh_obj.data.vertices:
        co = vertex.co
        # The red-line region in the screenshot: inner left shoulder/upper-arm
        # root. These vertices should bridge from chest to shoulder, not start
        # rotating from the lower armpit sheet.
        if not (-0.105 <= co.x <= -0.052 and 0.555 <= co.y <= 0.765 and 0.035 <= co.z <= 0.205):
            continue

        # Remove old arm/chest weights only in this narrow shoulder line strip.
        for name in replace_names:
            group = mesh_obj.vertex_groups.get(name)
            if group:
                try:
                    group.remove([vertex.index])
                except RuntimeError:
                    pass

        height_blend = max(0.0, min(1.0, (co.y - 0.59) / 0.16))
        upper_blend = max(0.0, min(1.0, (co.x + 0.092) / 0.037))
        assignments[vertex.index] = {
            "spine.002": 0.16 * (1.0 - height_blend),
            "spine.003": 0.42 - 0.10 * upper_blend,
            "shoulder.L": 0.34 + 0.10 * height_blend,
            "upper_arm.L": 0.08 + 0.12 * upper_blend,
        }

    bucket_count = set_bucketed_weights(mesh_obj, assignments)
    bpy.context.view_layer.objects.active = mesh_obj
    mesh_obj.select_set(True)
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    mesh_obj.select_set(False)
    return {"affected_vertices": len(assignments), "weight_bucket_count": bucket_count}


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    if not BACKUP.exists():
        shutil.copy2(BLEND, BACKUP)

    armature = bpy.data.objects[ARMATURE_NAME]
    mesh_obj = bpy.data.objects[MESH_NAME]

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    bones = armature.data.edit_bones
    shoulder = bones["shoulder.L"]
    upper = bones["upper_arm.L"]
    forearm = bones["forearm.L"]

    before = {
        "shoulder.L": {"head": list(shoulder.head), "tail": list(shoulder.tail)},
        "upper_arm.L": {"head": list(upper.head), "tail": list(upper.tail)},
    }

    # Bone-local axes: x is left/right, z is model height, y is front/back.
    # Move the arm lift pivot from the outer armpit to the visible shoulder line
    # marked by the user, while keeping the elbow/hand structure intact.
    target_head = Vector((-0.071, -0.112, 0.706))
    old_upper_tail = upper.tail.copy()
    shoulder.tail = target_head
    upper.head = target_head
    upper.tail = old_upper_tail
    upper.use_connect = False
    upper.parent = shoulder
    forearm.parent = upper
    forearm.use_connect = False

    after = {
        "shoulder.L": {"head": list(shoulder.head), "tail": list(shoulder.tail)},
        "upper_arm.L": {"head": list(upper.head), "tail": list(upper.tail)},
    }
    bpy.ops.object.mode_set(mode="OBJECT")

    weight_report = replace_shoulder_line_weights(mesh_obj)
    report = {
        "backup": str(BACKUP),
        "target_upper_arm_head": [round(value, 6) for value in target_head],
        "bones_before": before,
        "bones_after": after,
        "weights": weight_report,
        "note": "Moved left upper-arm lift pivot inward to the visible shoulder line and repainted only the narrow shoulder-line transition strip.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
