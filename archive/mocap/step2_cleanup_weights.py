
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy


INPUT_BLEND = Path(_bw_path('mocap/output/blender/puff_mediapipe_33_skinned.blend'))
OUTPUT_BLEND = Path(_bw_path('mocap/output/blender/puff_mediapipe_33_weighted.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/puff_mediapipe_33_weighted.glb'))
OUTPUT_AUDIT = Path(_bw_path('mocap/output/blender/puff_step2_weight_audit.json'))


def get_objects() -> tuple[bpy.types.Object, bpy.types.Object]:
    mesh = bpy.data.objects.get("Puff_Mesh")
    armature = bpy.data.objects.get("Puff_MediaPipe33_Cat_Armature")
    if mesh is None or mesh.type != "MESH":
        raise RuntimeError("Puff_Mesh not found")
    if armature is None or armature.type != "ARMATURE":
        raise RuntimeError("Puff_MediaPipe33_Cat_Armature not found")
    return mesh, armature


def audit_weights(mesh: bpy.types.Object, armature: bpy.types.Object) -> dict:
    deform_bone_names = {
        bone.name for bone in armature.data.bones if not bone.name.startswith("MP_")
    }
    driver_bone_names = {
        bone.name for bone in armature.data.bones if bone.name.startswith("MP_")
    }
    group_names = {group.name for group in mesh.vertex_groups}
    deform_groups = group_names & deform_bone_names
    driver_groups = group_names & driver_bone_names

    zero_weight_vertices = 0
    over_four_influences = 0
    max_influences = 0
    max_weight_sum = 0.0
    min_weight_sum = 10.0
    total_weight_sum = 0.0
    weighted_vertices = 0
    group_usage = {name: 0 for name in group_names}

    for vertex in mesh.data.vertices:
        weights = []
        for item in vertex.groups:
            group = mesh.vertex_groups[item.group]
            if group.name not in deform_groups:
                continue
            if item.weight <= 0:
                continue
            weights.append(item.weight)
            group_usage[group.name] = group_usage.get(group.name, 0) + 1

        influence_count = len(weights)
        max_influences = max(max_influences, influence_count)
        if influence_count == 0:
            zero_weight_vertices += 1
            continue
        if influence_count > 4:
            over_four_influences += 1

        weight_sum = sum(weights)
        max_weight_sum = max(max_weight_sum, weight_sum)
        min_weight_sum = min(min_weight_sum, weight_sum)
        total_weight_sum += weight_sum
        weighted_vertices += 1

    top_usage = sorted(group_usage.items(), key=lambda item: item[1], reverse=True)[:12]
    armature_modifiers = [
        {"name": modifier.name, "type": modifier.type, "object": modifier.object.name if modifier.type == "ARMATURE" and modifier.object else None}
        for modifier in mesh.modifiers
    ]

    return {
        "vertex_count": len(mesh.data.vertices),
        "polygon_count": len(mesh.data.polygons),
        "armature": armature.name,
        "deform_bone_count": len(deform_bone_names),
        "driver_bone_count": len(driver_bone_names),
        "vertex_group_count": len(mesh.vertex_groups),
        "deform_vertex_group_count": len(deform_groups),
        "driver_vertex_groups": sorted(driver_groups),
        "zero_weight_vertices": zero_weight_vertices,
        "weighted_vertices": weighted_vertices,
        "over_four_influence_vertices": over_four_influences,
        "max_influences": max_influences,
        "min_weight_sum": 0 if weighted_vertices == 0 else min_weight_sum,
        "max_weight_sum": max_weight_sum,
        "avg_weight_sum": 0 if weighted_vertices == 0 else total_weight_sum / weighted_vertices,
        "top_group_usage": top_usage,
        "armature_modifiers": armature_modifiers,
    }


def ensure_bone_deform_flags(armature: bpy.types.Object) -> None:
    for bone in armature.data.bones:
        bone.use_deform = not bone.name.startswith("MP_")


def cleanup_weights(mesh: bpy.types.Object) -> None:
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = mesh

    # Keep only meaningful influences and make the output glTF-friendly.
    bpy.ops.object.vertex_group_clean(group_select_mode="ALL", limit=0.0005, keep_single=True)
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)


def remove_driver_vertex_groups(mesh: bpy.types.Object) -> list[str]:
    removed = []
    for group in list(mesh.vertex_groups):
        if group.name.startswith("MP_"):
            removed.append(group.name)
            mesh.vertex_groups.remove(group)
    return removed


def pose_motion_check(mesh: bpy.types.Object, armature: bpy.types.Object) -> dict:
    depsgraph = bpy.context.evaluated_depsgraph_get()

    def sample_points():
        obj_eval = mesh.evaluated_get(depsgraph)
        data = obj_eval.to_mesh()
        step = max(1, len(data.vertices) // 2000)
        points = [obj_eval.matrix_world @ data.vertices[i].co for i in range(0, len(data.vertices), step)]
        obj_eval.to_mesh_clear()
        return points

    rest = sample_points()
    armature.pose.bones["RightUpperArm"].rotation_mode = "XYZ"
    armature.pose.bones["RightLowerArm"].rotation_mode = "XYZ"
    armature.pose.bones["RightUpperArm"].rotation_euler[2] = 0.785398
    armature.pose.bones["RightLowerArm"].rotation_euler[2] = -0.610865
    bpy.context.view_layer.update()
    posed = sample_points()

    deltas = [(a - b).length for a, b in zip(posed, rest)]

    armature.pose.bones["RightUpperArm"].rotation_euler = (0, 0, 0)
    armature.pose.bones["RightLowerArm"].rotation_euler = (0, 0, 0)
    bpy.context.view_layer.update()

    return {
        "sample_count": len(deltas),
        "max_delta": max(deltas),
        "avg_delta": sum(deltas) / len(deltas),
        "moving_count": sum(1 for delta in deltas if delta > 0.00001),
        "moves": max(deltas) > 0.00001,
    }


def main() -> None:
    if not INPUT_BLEND.exists():
        raise FileNotFoundError(INPUT_BLEND)

    bpy.ops.wm.open_mainfile(filepath=str(INPUT_BLEND))
    mesh, armature = get_objects()
    ensure_bone_deform_flags(armature)

    before = audit_weights(mesh, armature)
    removed_driver_groups = remove_driver_vertex_groups(mesh)
    cleanup_weights(mesh)
    after = audit_weights(mesh, armature)
    motion = pose_motion_check(mesh, armature)

    OUTPUT_BLEND.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_GLB.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_AUDIT.parent.mkdir(parents=True, exist_ok=True)

    audit = {
        "input_blend": str(INPUT_BLEND),
        "output_blend": str(OUTPUT_BLEND),
        "output_glb": str(OUTPUT_GLB),
        "removed_driver_vertex_groups": removed_driver_groups,
        "before": before,
        "after": after,
        "pose_motion_check": motion,
        "status": {
            "armature_modifier_present": any(item["type"] == "ARMATURE" for item in after["armature_modifiers"]),
            "no_driver_vertex_groups": len(after["driver_vertex_groups"]) == 0,
            "all_vertices_weighted": after["zero_weight_vertices"] == 0,
            "glTF_influence_limit_ok": after["over_four_influence_vertices"] == 0 and after["max_influences"] <= 4,
            "model_moves": motion["moves"],
        },
    }

    OUTPUT_AUDIT.write_text(json.dumps(audit, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT_BLEND))
    bpy.ops.export_scene.gltf(
        filepath=str(OUTPUT_GLB),
        export_format="GLB",
        export_skins=True,
        export_animations=False,
        use_selection=False,
    )

    print(json.dumps(audit["status"], indent=2))
    print(f"Saved {OUTPUT_BLEND}")
    print(f"Saved {OUTPUT_GLB}")
    print(f"Saved {OUTPUT_AUDIT}")


if __name__ == "__main__":
    main()
