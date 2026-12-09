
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
OUT = Path(_bw_path('mocap/output/blender/model53_left_shoulder_boundary_report.json'))
ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
MESH_NAME = "Model53_Mesh"


def edge_center(edge):
    return (edge.verts[0].co + edge.verts[1].co) * 0.5


def distance_to_segment(point, head, tail):
    segment = tail - head
    length_sq = segment.length_squared
    if length_sq <= 1e-10:
        return (point - head).length
    t = max(0.0, min(1.0, (point - head).dot(segment) / length_sq))
    return (point - (head + segment * t)).length


def component_edges(seed, candidate_edges):
    remaining = set(candidate_edges)
    queue = deque([seed])
    component = set()
    remaining.discard(seed)
    while queue:
        edge = queue.popleft()
        component.add(edge)
        for vert in edge.verts:
            for linked in vert.link_edges:
                if linked in remaining:
                    remaining.discard(linked)
                    queue.append(linked)
    return component, remaining


def summarize_component(edges):
    verts = {vert for edge in edges for vert in edge.verts}
    centers = [edge_center(edge) for edge in edges]
    center = sum(centers, centers[0] * 0.0) / max(len(centers), 1)
    min_co = verts.pop().co.copy()
    max_co = min_co.copy()
    verts.add(next(iter({vert for edge in edges for vert in edge.verts})))
    for edge in edges:
        for vert in edge.verts:
            min_co.x = min(min_co.x, vert.co.x)
            min_co.y = min(min_co.y, vert.co.y)
            min_co.z = min(min_co.z, vert.co.z)
            max_co.x = max(max_co.x, vert.co.x)
            max_co.y = max(max_co.y, vert.co.y)
            max_co.z = max(max_co.z, vert.co.z)
    return {
        "edge_count": len(edges),
        "vertex_count": len({vert for edge in edges for vert in edge.verts}),
        "center": [round(v, 6) for v in center],
        "min": [round(v, 6) for v in min_co],
        "max": [round(v, 6) for v in max_co],
    }


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    armature = bpy.data.objects[ARMATURE_NAME]
    mesh_obj = bpy.data.objects[MESH_NAME]
    shoulder = armature.data.bones["shoulder.L"]
    upper = armature.data.bones["upper_arm.L"]
    to_mesh = mesh_obj.matrix_world.inverted()
    shoulder_head = to_mesh @ (armature.matrix_world @ shoulder.head_local)
    upper_head = to_mesh @ (armature.matrix_world @ upper.head_local)
    upper_tail = to_mesh @ (armature.matrix_world @ upper.tail_local)

    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    candidate_edges = []
    all_boundary_count = 0
    for edge in bm.edges:
        if len(edge.link_faces) != 1:
            continue
        all_boundary_count += 1
        center = edge_center(edge)
        if center.x > 0.03:
            continue
        if not (0.55 <= center.y <= 0.82):
            continue
        if not (-0.16 <= center.z <= 0.22):
            continue
        if (center - shoulder_head).length <= 0.18 or distance_to_segment(center, upper_head, upper_tail) <= 0.12:
            candidate_edges.append(edge)

    remaining = set(candidate_edges)
    components = []
    while remaining:
        seed = next(iter(remaining))
        component, remaining = component_edges(seed, remaining)
        components.append(summarize_component(component))
    components.sort(key=lambda item: item["edge_count"], reverse=True)

    report = {
        "all_boundary_edges": all_boundary_count,
        "candidate_edges": len(candidate_edges),
        "component_count": len(components),
        "components": components[:40],
        "guide_points": {
            "shoulder_head": [round(v, 6) for v in shoulder_head],
            "upper_head": [round(v, 6) for v in upper_head],
            "upper_tail": [round(v, 6) for v in upper_tail],
        },
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    bm.free()


main()
