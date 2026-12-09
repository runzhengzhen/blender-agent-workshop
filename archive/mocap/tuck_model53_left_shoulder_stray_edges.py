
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
OUT = Path(_bw_path('mocap/output/blender/model53_left_shoulder_stray_tuck_report.json'))
MESH_NAME = "Model53_Mesh"


def edge_center(edge):
    return (edge.verts[0].co + edge.verts[1].co) * 0.5


def connected_components(edges):
    remaining = set(edges)
    components = []
    while remaining:
        seed = next(iter(remaining))
        queue = deque([seed])
        remaining.discard(seed)
        component = set()
        while queue:
            edge = queue.popleft()
            component.add(edge)
            for vert in edge.verts:
                for linked in vert.link_edges:
                    if linked in remaining:
                        remaining.discard(linked)
                        queue.append(linked)
        components.append(component)
    return components


def component_summary(edges):
    verts = {vert for edge in edges for vert in edge.verts}
    centers = [edge_center(edge) for edge in edges]
    center = sum(centers, centers[0] * 0.0) / max(len(centers), 1)
    min_x = min(v.co.x for v in verts)
    max_x = max(v.co.x for v in verts)
    min_y = min(v.co.y for v in verts)
    max_y = max(v.co.y for v in verts)
    min_z = min(v.co.z for v in verts)
    max_z = max(v.co.z for v in verts)
    return {
        "edge_count": len(edges),
        "vertex_count": len(verts),
        "center": [center.x, center.y, center.z],
        "min": [min_x, min_y, min_z],
        "max": [max_x, max_y, max_z],
    }


def should_tuck(summary):
    cx, cy, cz = summary["center"]
    min_x, min_y, min_z = summary["min"]
    max_x, max_y, max_z = summary["max"]
    if summary["edge_count"] < 8:
        return False
    if not (0.58 <= cy <= 0.765):
        return False
    if max_z < 0.135:
        return False
    if not (-0.145 <= cx <= -0.085):
        return False
    if min_x < -0.17 or max_x > -0.065:
        return False
    if max_y < 0.58 or min_y > 0.76:
        return False
    return True


def tuck_vertex(co):
    # Pull the ragged, front-facing boundary back under the mirrored shoulder
    # shell without changing the arm length or deleting geometry.
    if co.z > 0.118:
        co.z = 0.118 + (co.z - 0.118) * 0.06
    if co.y > 0.735:
        co.y = 0.735 + (co.y - 0.735) * 0.55
    return co


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    mesh_obj = bpy.data.objects[MESH_NAME]
    bm = bmesh.new()
    bm.from_mesh(mesh_obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    boundary_edges = []
    for edge in bm.edges:
        if len(edge.link_faces) != 1:
            continue
        center = edge_center(edge)
        if -0.16 <= center.x <= 0.04 and 0.54 <= center.y <= 0.80 and 0.105 <= center.z <= 0.24:
            boundary_edges.append(edge)

    components = connected_components(boundary_edges)
    selected = []
    selected_verts = set()
    for component in components:
        summary = component_summary(component)
        if not should_tuck(summary):
            continue
        selected.append(summary)
        selected_verts.update({vert for edge in component for vert in edge.verts})

    before = {vert.index: [vert.co.x, vert.co.y, vert.co.z] for vert in selected_verts}
    for vert in selected_verts:
        vert.co = tuck_vertex(vert.co)

    bm.normal_update()
    bm.to_mesh(mesh_obj.data)
    bm.free()
    mesh_obj.data.update()

    report = {
        "candidate_boundary_edges": len(boundary_edges),
        "component_count": len(components),
        "selected_component_count": len(selected),
        "tucked_vertices": len(selected_verts),
        "selected_components": [
            {
                "edge_count": item["edge_count"],
                "vertex_count": item["vertex_count"],
                "center": [round(v, 6) for v in item["center"]],
                "min": [round(v, 6) for v in item["min"]],
                "max": [round(v, 6) for v in item["max"]],
            }
            for item in selected[:25]
        ],
        "note": "Tucked only protruding left-shoulder boundary vertices back under the shoulder shell. No faces were deleted.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    print(json.dumps(report, indent=2))


main()
