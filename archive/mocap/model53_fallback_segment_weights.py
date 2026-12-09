
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import sys
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))

from step2_cleanup_weights import audit_weights, pose_motion_check


INPUT_BLEND = Path(_bw_path('mocap/output/blender/model53_mediapipe_33_weighted.blend'))
OUTPUT_BLEND = Path(_bw_path('mocap/output/blender/model53_mediapipe_33_weighted.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_mediapipe_33_weighted.glb'))
OUTPUT_MAPPING = Path(_bw_path('mocap/output/blender/model53_mediapipe33_map.json'))


def segment_distance(point, start, end):
    ax, ay, az = start
    bx, by, bz = end
    px, py, pz = point
    abx, aby, abz = bx - ax, by - ay, bz - az
    apx, apy, apz = px - ax, py - ay, pz - az
    length_sq = abx * abx + aby * aby + abz * abz
    if length_sq <= 1e-12:
        dx, dy, dz = px - ax, py - ay, pz - az
        return (dx * dx + dy * dy + dz * dz) ** 0.5
    t = max(0.0, min(1.0, (apx * abx + apy * aby + apz * abz) / length_sq))
    cx, cy, cz = ax + abx * t, ay + aby * t, az + abz * t
    dx, dy, dz = px - cx, py - cy, pz - cz
    return (dx * dx + dy * dy + dz * dz) ** 0.5


def create_segment_weights(mesh, armature):
    deform_bones = [bone for bone in armature.data.bones if not bone.name.startswith("MP_")]

    while mesh.vertex_groups:
        mesh.vertex_groups.remove(mesh.vertex_groups[0])

    groups = {bone.name: mesh.vertex_groups.new(name=bone.name) for bone in deform_bones}
    segments = []
    for bone in deform_bones:
        segments.append(
            (
                bone.name,
                tuple(bone.head_local),
                tuple(bone.tail_local),
            )
        )

    bone_by_name = {bone.name: bone for bone in deform_bones}
    hips = bone_by_name["Hips"].head_local
    spine = bone_by_name["Spine"].head_local
    chest = bone_by_name["Chest"].head_local
    neck = bone_by_name["Neck"].head_local
    body_x = hips.x

    xs = [vertex.co.x for vertex in mesh.data.vertices]
    ys = [vertex.co.y for vertex in mesh.data.vertices]
    zs = [vertex.co.z for vertex in mesh.data.vertices]
    width = max(xs) - min(xs)
    depth = max(ys) - min(ys)
    height = max(zs) - min(zs)

    torso_candidates = ["Hips", "Spine", "Chest", "Neck", "Head"]
    left_arm_candidates = ["LeftUpperArm", "LeftLowerArm", "LeftHand", "Chest"]
    right_arm_candidates = ["RightUpperArm", "RightLowerArm", "RightHand", "Chest"]
    left_leg_candidates = ["LeftUpperLeg", "LeftLowerLeg", "LeftFoot", "Hips"]
    right_leg_candidates = ["RightUpperLeg", "RightLowerLeg", "RightFoot", "Hips"]
    tail_candidates = ["Tail_01", "Tail_02", "Tail_03", "Hips"]

    def candidates_for(point):
        x, y, z = point
        side_threshold = width * 0.34
        shoulder_guard = width * 0.23
        front_depth = depth * 0.16
        low_body = z < hips.z + height * 0.08
        upper_body = z > hips.z + height * 0.05
        far_left = x < body_x - side_threshold
        far_right = x > body_x + side_threshold
        near_torso_side = abs(x - body_x) < shoulder_guard
        near_front = y < chest.y - front_depth

        if far_left and z < spine.z:
            return tail_candidates
        if near_torso_side and z > spine.z:
            return ["Chest", "Spine", "Neck", "Hips"]
        if far_left and upper_body:
            if not near_front:
                return ["Chest", "Spine", "Hips"]
            if z > chest.z:
                return ["LeftUpperArm", "LeftLowerArm", "Chest"]
            return left_arm_candidates
        if far_right and upper_body:
            if not near_front:
                return ["Chest", "Spine", "Hips"]
            if z > chest.z:
                return ["RightUpperArm", "RightLowerArm", "Chest"]
            return right_arm_candidates
        if low_body and x < body_x:
            return left_leg_candidates
        if low_body and x >= body_x:
            return right_leg_candidates
        if z > neck.z:
            return ["Head", "Neck", "Chest"]
        if z > chest.z:
            return ["Chest", "Neck", "Spine"]
        return torso_candidates

    arm_inv = armature.matrix_world.inverted()
    mesh_world = mesh.matrix_world
    assignments = defaultdict(lambda: defaultdict(list))

    for vertex in mesh.data.vertices:
        point = arm_inv @ (mesh_world @ vertex.co)
        p = (point.x, point.y, point.z)
        allowed = set(candidates_for(p))
        distances = []
        for bone_name, start, end in segments:
            if bone_name not in allowed:
                continue
            dist = segment_distance(p, start, end)
            distances.append((dist, bone_name))
        distances.sort(key=lambda item: item[0])

        nearest = distances[:3]
        raw_weights = []
        for dist, bone_name in nearest:
            # A small epsilon avoids singularities and gives nearby bones stable influence.
            raw_weights.append((bone_name, 1.0 / ((dist + 0.035) ** 2)))
        total = sum(weight for _, weight in raw_weights)

        for bone_name, weight in raw_weights:
            normalized = max(0.01, weight / total)
            key = int(round(normalized * 100))
            key = max(1, min(100, key))
            assignments[bone_name][key].append(vertex.index)

    for bone_name, by_weight in assignments.items():
        group = groups[bone_name]
        for weight_key, indices in by_weight.items():
            group.add(indices, weight_key / 100.0, "REPLACE")


def ensure_armature_modifier(mesh, armature):
    modifier = next((item for item in mesh.modifiers if item.type == "ARMATURE"), None)
    if modifier is None:
        modifier = mesh.modifiers.new("Model53_MediaPipe33_Armature", "ARMATURE")
    modifier.object = armature


def main():
    bpy.ops.wm.open_mainfile(filepath=str(INPUT_BLEND))
    mesh = bpy.data.objects["Model53_Mesh"]
    armature = bpy.data.objects["Model53_MediaPipe33_Armature"]

    for bone in armature.data.bones:
        bone.use_deform = not bone.name.startswith("MP_")

    ensure_armature_modifier(mesh, armature)
    create_segment_weights(mesh, armature)
    before_export = audit_weights(mesh, armature)
    motion = pose_motion_check(mesh, armature)

    mapping = json.loads(OUTPUT_MAPPING.read_text(encoding="utf-8"))
    mapping["weight_audit"] = before_export
    mapping["pose_motion_check"] = motion
    mapping["status"] = {
        "armature_modifier_present": any(
            item["type"] == "ARMATURE" for item in before_export["armature_modifiers"]
        ),
        "no_driver_vertex_groups": len(before_export["driver_vertex_groups"]) == 0,
        "all_vertices_weighted": before_export["zero_weight_vertices"] == 0,
        "glTF_influence_limit_ok": before_export["over_four_influence_vertices"] == 0
        and before_export["max_influences"] <= 4,
        "model_moves": motion["moves"],
        "weight_method": "segment_distance_fallback",
    }
    OUTPUT_MAPPING.write_text(json.dumps(mapping, indent=2), encoding="utf-8")

    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT_BLEND))
    bpy.ops.export_scene.gltf(
        filepath=str(OUTPUT_GLB),
        export_format="GLB",
        export_skins=True,
        export_animations=False,
        use_selection=False,
    )

    print(json.dumps(mapping["status"], indent=2))
    print(f"Saved {OUTPUT_BLEND}")
    print(f"Saved {OUTPUT_GLB}")
    print(f"Saved {OUTPUT_MAPPING}")


if __name__ == "__main__":
    main()
