
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Vector


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
OUTPUT_MAPPING = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig_map.json'))
FRONTEND_MAPPING = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig_map.json'))
OUT = Path(_bw_path('mocap/output/blender/model53_weight_paint_refine_report.json'))
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"


BODY_GROUPS = ("spine", "spine.001", "spine.002", "spine.003", "spine.004", "spine.005", "spine.006")
INFLUENCE_BONES = {
    "shoulder.L": 0.055,
    "upper_arm.L": 0.078,
    "forearm.L": 0.078,
    "hand.L": 0.090,
    "shoulder.R": 0.055,
    "upper_arm.R": 0.078,
    "forearm.R": 0.078,
    "hand.R": 0.090,
    "pelvis.L": 0.060,
    "thigh.L": 0.085,
    "shin.L": 0.080,
    "foot.L": 0.085,
    "toe.L": 0.070,
    "pelvis.R": 0.060,
    "thigh.R": 0.085,
    "shin.R": 0.080,
    "foot.R": 0.085,
    "toe.R": 0.070,
    "tail.001": 0.095,
    "tail.002": 0.110,
    "tail.003": 0.110,
    "tail.004": 0.110,
    "ear.L": 0.065,
    "ear.R": 0.065,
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


def closest_distance_to_segment(point, head, tail):
    segment = tail - head
    length_sq = segment.length_squared
    if length_sq <= 1e-10:
        return (point - head).length
    t = max(0.0, min(1.0, (point - head).dot(segment) / length_sq))
    closest = head + segment * t
    return (point - closest).length


def get_or_create_group(mesh, name):
    return mesh.vertex_groups.get(name) or mesh.vertex_groups.new(name=name)


def remove_group_weights(group, indices):
    if not indices:
        return
    try:
        group.remove(indices)
    except RuntimeError:
        pass


def round_weight(weight):
    return max(0.01, min(1.0, round(weight / 0.02) * 0.02))


def update_mapping_status(report):
    if not OUTPUT_MAPPING.exists():
        return
    data = json.loads(OUTPUT_MAPPING.read_text(encoding="utf-8"))
    data.setdefault("status", {})["weight_paint_refined"] = True
    data["status"]["weight_paint_refine_report"] = str(OUT)
    OUTPUT_MAPPING.write_text(json.dumps(data, indent=2), encoding="utf-8")
    FRONTEND_MAPPING.write_text(json.dumps(data, indent=2), encoding="utf-8")


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    armature = bpy.data.objects.get(ARMATURE_NAME)
    if armature is None:
        raise RuntimeError(f"Armature not found: {ARMATURE_NAME}")

    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    mesh = max(meshes, key=lambda obj: len(obj.data.vertices))
    _, _, bbox_size = world_bbox(meshes)
    scale = max(bbox_size.x, bbox_size.y)

    bpy.ops.object.mode_set(mode="OBJECT")
    capsules = []
    for name, radius_factor in INFLUENCE_BONES.items():
        bone = armature.data.bones.get(name)
        if not bone:
            continue
        capsules.append(
            {
                "name": name,
                "head": armature.matrix_world @ bone.head_local,
                "tail": armature.matrix_world @ bone.tail_local,
                "radius": max(scale * radius_factor, 0.024),
            }
        )

    all_cleanup_groups = set(INFLUENCE_BONES) | set(BODY_GROUPS)
    groups = {name: get_or_create_group(mesh, name) for name in all_cleanup_groups}
    assigned_indices = []
    bucketed_adds = defaultdict(list)
    influence_counts = defaultdict(int)

    for vertex in mesh.data.vertices:
        point = mesh.matrix_world @ vertex.co
        candidates = []
        for capsule in capsules:
            distance = closest_distance_to_segment(point, capsule["head"], capsule["tail"])
            normalized = distance / capsule["radius"]
            if normalized > 1.0:
                continue
            # Cubic falloff keeps centers stable and gives soft joint blending.
            influence = (1.0 - normalized) ** 3
            if influence > 0.0001:
                candidates.append((capsule["name"], influence))

        if not candidates:
            continue

        candidates.sort(key=lambda item: item[1], reverse=True)
        candidates = candidates[:3]
        total = sum(weight for _, weight in candidates)
        if total <= 0:
            continue

        assigned_indices.append(vertex.index)
        normalized_weights = [(name, weight / total) for name, weight in candidates]
        for name, weight in normalized_weights:
            rounded = round_weight(weight)
            bucketed_adds[(name, rounded)].append(vertex.index)
            influence_counts[name] += 1

    assigned_indices = sorted(set(assigned_indices))
    for name in all_cleanup_groups:
        group = mesh.vertex_groups.get(name)
        if group:
            remove_group_weights(group, assigned_indices)

    for (name, weight), indices in bucketed_adds.items():
        groups[name].add(indices, weight, "REPLACE")

    for obj in meshes:
        modifier = obj.modifiers.get(ARMATURE_NAME) or obj.modifiers.new(ARMATURE_NAME, "ARMATURE")
        modifier.object = armature

    report = {
        "mesh": mesh.name,
        "armature": armature.name,
        "assigned_vertices": len(assigned_indices),
        "influence_counts": dict(sorted(influence_counts.items())),
        "weight_bucket_count": len(bucketed_adds),
        "note": "Refined limb/tail/ear weights with normalized multi-bone falloff. Existing bone positions were not moved.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    update_mapping_status(report)

    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=False)
    print(json.dumps(report, indent=2))


main()
