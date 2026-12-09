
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


SOURCE = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_arm_pivot_line_fix.blend'))
BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_arm_pivot_only_report.json'))

ARMATURE_NAME = "Model53_Rigify_Human_Metarig"


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    armature = bpy.data.objects[ARMATURE_NAME]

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

    target_head = Vector((-0.071, -0.112, 0.706))
    upper_tail = upper.tail.copy()
    shoulder.tail = target_head
    upper.head = target_head
    upper.tail = upper_tail
    upper.parent = shoulder
    upper.use_connect = False
    forearm.parent = upper
    forearm.use_connect = False

    after = {
        "shoulder.L": {"head": list(shoulder.head), "tail": list(shoulder.tail)},
        "upper_arm.L": {"head": list(upper.head), "tail": list(upper.tail)},
    }
    bpy.ops.object.mode_set(mode="OBJECT")

    report = {
        "source": str(SOURCE),
        "target": str(BLEND),
        "target_upper_arm_head": [round(value, 6) for value in target_head],
        "bones_before": before,
        "bones_after": after,
        "note": "Restored the pre-weight-paint version and applied only the left arm pivot move to the user's shoulder line.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
