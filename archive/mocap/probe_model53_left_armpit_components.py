
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from collections import deque
from pathlib import Path

import bmesh
import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_armpit_components_report.json'))
MESH_NAME = "Model53_Mesh"
ARM_GROUPS = {"shoulder.L", "upper_arm.L", "forearm.L", "hand.L"}
TORSO_GROUPS = {"spine", "spine.001", "spine.002", "spine.003"}


def face_center(face):
    center = face.verts[0].co * 0.0
    for vert in face.verts:
        center += vert.co
    return center / len(face.verts)


def connected_components(faces):
    remaining = set(faces)
    components = []
    while remaining:
        seed = next(iter(remaining))
        queue = deque([seed])
        remaining.remove(seed)
        component = set()
        while queue:
            face = queue.popleft()
            component.add(face)
            for edge in face.edges:
                for linked in edge.link_faces:
                    if linked in remaining:
                        remaining.remove(linked)
                        queue.append(linked)
        components.append(component)
    return components


def group_indices(obj, names):
    return {group.index for group in obj.vertex_groups if group.name in names}


def bm_face_group_average(face, deform, indices):
    total = 0.0
    count = 0
    for vert in face.verts:
        weights = vert[deform]
        for index in indices:
            total += weights.get(index, 0.0)
        count += 1
    return total / max(count, 1)


def edge_stats(face):
    lengths = []
    verts = list(face.verts)
    for i, vert in enumerate(verts):
        for other in verts[i + 1 :]:
            lengths.append((vert.co - other.co).length)
    if not lengths:
        return 0.0, 0.0
    longest = max(lengths)
    shortest = min((length for length in lengths if length > 1e-8), default=longest)
    return longest, longest / max(shortest, 1e-8)


def summarize_component(component, deform, arm_indices, torso_indices):
    verts = {vert for face in component for vert in face.verts}
    centers = [face_center(face) for face in component]
    center = sum(centers, centers[0] * 0.0) / len(centers)
    arm = sum(bm_face_group_average(face, deform, arm_indices) for face in component) / len(component)
    torso = sum(bm_face_group_average(face, deform, torso_indices) for face in component) / len(component)
    longest = max(edge_stats(face)[0] for face in component)
    aspect = max(edge_stats(face)[1] for face in component)
    materials = {}
    for face in component:
        materials[str(face.material_index)] = materials.get(str(face.material_index), 0) + 1
    boundary_edges = sum(1 for face in component for edge in face.edges if len(edge.link_faces) == 1)
    return {
        "face_count": len(component),
        "vertex_count": len(verts),
        "center": [center.x, center.y, center.z],
        "min": [min(vert.co.x for vert in verts), min(vert.co.y for vert in verts), min(vert.co.z for vert in verts)],
        "max": [max(vert.co.x for vert in verts), max(vert.co.y for vert in verts), max(vert.co.z for vert in verts)],
        "avg_arm_weight": arm,
        "avg_torso_weight": torso,
        "max_longest_edge": longest,
        "max_aspect": aspect,
        "boundary_edges": boundary_edges,
        "materials": materials,
        "sample_faces": [face.index for face in list(component)[:20]],
    }


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    obj = bpy.data.objects[MESH_NAME]
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    deform = bm.verts.layers.deform.verify()
    arm_indices = group_indices(obj, ARM_GROUPS)
    torso_indices = group_indices(obj, TORSO_GROUPS)

    candidate_faces = []
    for face in bm.faces:
        center = face_center(face)
        if not (-0.205 <= center.x <= -0.075 and 0.56 <= center.y <= 0.735 and 0.0 <= center.z <= 0.17):
            continue
        arm = bm_face_group_average(face, deform, arm_indices)
        if arm < 0.18:
            continue
        longest, aspect = edge_stats(face)
        if longest >= 0.0035 or aspect >= 4.5 or face.calc_area() < 0.0000012:
            candidate_faces.append(face)

    summaries = [
        summarize_component(component, deform, arm_indices, torso_indices)
        for component in connected_components(candidate_faces)
    ]
    summaries.sort(
        key=lambda item: (
            item["face_count"],
            item["avg_arm_weight"],
            item["max_aspect"],
            item["max_longest_edge"],
        ),
        reverse=True,
    )
    report = {
        "candidate_faces": len(candidate_faces),
        "component_count": len(summaries),
        "components": [
            {
                **item,
                "center": [round(v, 6) for v in item["center"]],
                "min": [round(v, 6) for v in item["min"]],
                "max": [round(v, 6) for v in item["max"]],
                "avg_arm_weight": round(item["avg_arm_weight"], 4),
                "avg_torso_weight": round(item["avg_torso_weight"], 4),
                "max_longest_edge": round(item["max_longest_edge"], 6),
                "max_aspect": round(item["max_aspect"], 3),
            }
            for item in summaries[:120]
        ],
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    bm.free()


main()
