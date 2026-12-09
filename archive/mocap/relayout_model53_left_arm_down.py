
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import shutil
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Euler, Vector


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_arm_relayout.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_arm_relayout_report.json'))
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
MESH_NAME = "Model53_Mesh"

LEFT_ARM_GROUPS = {"shoulder.L", "upper_arm.L", "forearm.L", "hand.L"}
TRANSITION_GROUPS = {"spine.002", "spine.003", "shoulder.L", "upper_arm.L"}
REWEIGHT_GROUPS = LEFT_ARM_GROUPS | TRANSITION_GROUPS


def clear_pose(armature):
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="POSE")
    for pose_bone in armature.pose.bones:
        pose_bone.rotation_mode = "XYZ"
        pose_bone.rotation_euler = Euler((0, 0, 0), "XYZ")
        pose_bone.location = (0, 0, 0)
        pose_bone.scale = (1, 1, 1)
    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode="OBJECT")


def apply_left_arm_down_pose(armature):
    clear_pose(armature)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="POSE")
    rotations = {
        "upper_arm.L": (0.0, 0.0, 0.9),
        "forearm.L": (0.0, 0.0, 0.8),
        "hand.L": (0.0, 0.0, 0.0),
    }
    for name, rotation in rotations.items():
        pose_bone = armature.pose.bones.get(name)
        if not pose_bone:
            continue
        pose_bone.rotation_mode = "XYZ"
        pose_bone.rotation_euler = Euler(rotation, "XYZ")
    bpy.context.view_layer.update()
    posed_chain = {}
    for name in ("upper_arm.L", "forearm.L", "hand.L"):
        pose_bone = armature.pose.bones[name]
        posed_chain[name] = {
            "head": pose_bone.head.copy(),
            "tail": pose_bone.tail.copy(),
        }
    return rotations, posed_chain


def bake_current_deformation_to_mesh(mesh_obj):
    bpy.ops.object.mode_set(mode="OBJECT")
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = mesh_obj.evaluated_get(depsgraph)
    old_mesh = mesh_obj.data
    baked_mesh = bpy.data.meshes.new_from_object(eval_obj, preserve_all_data_layers=True, depsgraph=depsgraph)
    baked_mesh.name = old_mesh.name
    for material in old_mesh.materials:
        if material.name not in {item.name for item in baked_mesh.materials if item}:
            baked_mesh.materials.append(material)
    mesh_obj.data = baked_mesh
    if old_mesh.users == 0:
        bpy.data.meshes.remove(old_mesh)
    return {
        "vertices": len(baked_mesh.vertices),
        "faces": len(baked_mesh.polygons),
        "materials": [material.name for material in baked_mesh.materials if material],
    }


def move_edit_bone(edit_bones, name, head, tail, parent=None):
    bone = edit_bones.get(name)
    if not bone:
        return False
    bone.head = head
    bone.tail = tail
    if parent and edit_bones.get(parent):
        bone.parent = edit_bones[parent]
    bone.use_connect = False
    bone.use_deform = True
    return True


def set_left_arm_rest_chain(armature, posed_chain):
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    bones = armature.data.edit_bones
    changed = {}
    changed["upper_arm.L"] = move_edit_bone(bones, "upper_arm.L", posed_chain["upper_arm.L"]["head"], posed_chain["upper_arm.L"]["tail"], "shoulder.L")
    changed["forearm.L"] = move_edit_bone(bones, "forearm.L", posed_chain["forearm.L"]["head"], posed_chain["forearm.L"]["tail"], "upper_arm.L")
    changed["hand.L"] = move_edit_bone(bones, "hand.L", posed_chain["hand.L"]["head"], posed_chain["hand.L"]["tail"], "forearm.L")
    if bones.get("shoulder.L"):
        bones["shoulder.L"].tail = posed_chain["upper_arm.L"]["head"]
        bones["shoulder.L"].use_connect = False
        bones["shoulder.L"].use_deform = True
    result = {
        name: {
            "changed": ok,
            "head": [round(value, 6) for value in bones[name].head],
            "tail": [round(value, 6) for value in bones[name].tail],
        }
        for name, ok in changed.items()
        if name in bones
    }
    bpy.ops.object.mode_set(mode="OBJECT")
    return result


def vertex_weight_names(mesh_obj, vertex):
    by_index = {group.index: group.name for group in mesh_obj.vertex_groups}
    return {by_index[item.group]: item.weight for item in vertex.groups if item.group in by_index}


def distance_to_segment(point, head, tail):
    segment = tail - head
    length_sq = segment.length_squared
    if length_sq <= 1e-10:
        return (point - head).length
    t = max(0.0, min(1.0, (point - head).dot(segment) / length_sq))
    closest = head + segment * t
    return (point - closest).length


def get_or_create_group(mesh_obj, name):
    return mesh_obj.vertex_groups.get(name) or mesh_obj.vertex_groups.new(name=name)


def add_bucketed_weights(mesh_obj, assignments):
    buckets = defaultdict(list)
    for vertex_index, weights in assignments.items():
        total = sum(max(0.0, weight) for weight in weights.values())
        if total <= 0:
            continue
        for name, weight in weights.items():
            normalized = max(0.0, weight) / total
            if normalized <= 0.006:
                continue
            rounded = max(0.01, min(1.0, round(normalized / 0.02) * 0.02))
            buckets[(name, rounded)].append(vertex_index)
    for (name, weight), indices in buckets.items():
        get_or_create_group(mesh_obj, name).add(indices, weight, "REPLACE")
    return len(buckets)


def reweight_left_shoulder_to_hand(mesh_obj, armature):
    bones = armature.data.bones
    capsules = []
    for name, radius in (
        ("spine.002", 0.085),
        ("spine.003", 0.075),
        ("shoulder.L", 0.075),
        ("upper_arm.L", 0.095),
        ("forearm.L", 0.095),
        ("hand.L", 0.105),
    ):
        bone = bones.get(name)
        if not bone:
            continue
        capsules.append(
            {
                "name": name,
                "head": armature.matrix_world @ bone.head_local,
                "tail": armature.matrix_world @ bone.tail_local,
                "radius": radius,
            }
        )

    assignments = {}
    affected = []
    for vertex in mesh_obj.data.vertices:
        current = vertex_weight_names(mesh_obj, vertex)
        left_weight = sum(current.get(name, 0.0) for name in LEFT_ARM_GROUPS)
        transition_weight = sum(current.get(name, 0.0) for name in TRANSITION_GROUPS)
        point = mesh_obj.matrix_world @ vertex.co
        candidates = []
        for capsule in capsules:
            distance = distance_to_segment(point, capsule["head"], capsule["tail"])
            normalized = distance / capsule["radius"]
            if normalized > 1.0:
                continue
            candidates.append((capsule["name"], (1.0 - normalized) ** 2.6))
        if left_weight <= 0.04 and transition_weight <= 0.2 and not candidates:
            continue
        if not candidates:
            continue
        candidates.sort(key=lambda item: item[1], reverse=True)
        candidates = candidates[:4]
        weights = {name: weight for name, weight in candidates}

        shoulder_head = armature.matrix_world @ bones["upper_arm.L"].head_local
        if (point - shoulder_head).length <= 0.105:
            weights["spine.002"] = max(weights.get("spine.002", 0.0), 0.32)
            weights["shoulder.L"] = max(weights.get("shoulder.L", 0.0), 0.34)
            weights["upper_arm.L"] = max(weights.get("upper_arm.L", 0.0), 0.34)

        assignments[vertex.index] = weights
        affected.append(vertex.index)

    for name in REWEIGHT_GROUPS:
        group = mesh_obj.vertex_groups.get(name)
        if not group:
            continue
        try:
            group.remove(affected)
        except RuntimeError:
            pass
    bucket_count = add_bucketed_weights(mesh_obj, assignments)

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = mesh_obj
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    return {
        "affected_vertices": len(affected),
        "weight_bucket_count": bucket_count,
        "groups": sorted(REWEIGHT_GROUPS),
    }


def export_outputs():
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    FRONTEND_GLB.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)


def main():
    if not BACKUP.exists():
        shutil.copy2(BLEND, BACKUP)
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    armature = bpy.data.objects.get(ARMATURE_NAME)
    mesh_obj = bpy.data.objects.get(MESH_NAME)
    if armature is None:
        raise RuntimeError(f"Armature not found: {ARMATURE_NAME}")
    if mesh_obj is None:
        meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
        mesh_obj = max(meshes, key=lambda obj: len(obj.data.vertices))

    pose_rotations, posed_chain = apply_left_arm_down_pose(armature)
    baked_mesh_report = bake_current_deformation_to_mesh(mesh_obj)
    rest_chain_report = set_left_arm_rest_chain(armature, posed_chain)
    clear_pose(armature)
    reweight_report = reweight_left_shoulder_to_hand(mesh_obj, armature)

    report = {
        "backup": str(BACKUP),
        "blend": str(BLEND),
        "mesh": mesh_obj.name,
        "armature": armature.name,
        "pose_rotations_radians": pose_rotations,
        "baked_mesh": baked_mesh_report,
        "rest_chain": rest_chain_report,
        "reweight": reweight_report,
        "outputs": {
            "glb": str(OUTPUT_GLB),
            "frontend_glb": str(FRONTEND_GLB),
        },
        "note": "Baked a moderate left-arm-down deformation into the mesh, moved upper_arm.L/forearm.L/hand.L to that posed chain, and repainted the left shoulder-to-hand transition weights.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    export_outputs()
    print(json.dumps(report, indent=2))


main()
