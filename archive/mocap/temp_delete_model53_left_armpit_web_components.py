
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import shutil
from collections import deque
from pathlib import Path

import bmesh
import bpy


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_armpit_web_components_temp_delete_report.json'))

MESH_NAME = "Model53_Mesh"
ARM_GROUPS = {"shoulder.L", "upper_arm.L", "forearm.L", "hand.L"}
TORSO_GROUPS = {"spine.001", "spine.002", "spine.003"}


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


def face_group_average(face, deform, indices):
    total = 0.0
    for vert in face.verts:
        weights = vert[deform]
        for index in indices:
            total += weights.get(index, 0.0)
    return total / max(len(face.verts), 1)


def edge_stats(face):
    lengths = []
    verts = list(face.verts)
    for index, vert in enumerate(verts):
        for other in verts[index + 1 :]:
            lengths.append((vert.co - other.co).length)
    if not lengths:
        return 0.0, 0.0
    longest = max(lengths)
    shortest = min((value for value in lengths if value > 1e-8), default=longest)
    return longest, longest / max(shortest, 1e-8)


def component_summary(component, deform, arm_indices, torso_indices):
    centers = [face_center(face) for face in component]
    center = sum(centers, centers[0] * 0.0) / len(centers)
    verts = {vert for face in component for vert in face.verts}
    arm = sum(face_group_average(face, deform, arm_indices) for face in component) / len(component)
    torso = sum(face_group_average(face, deform, torso_indices) for face in component) / len(component)
    longest = max(edge_stats(face)[0] for face in component)
    aspect = max(edge_stats(face)[1] for face in component)
    boundary_edges = sum(1 for face in component for edge in face.edges if len(edge.link_faces) == 1)
    return {
        "face_count": len(component),
        "center": center,
        "min": [min(vert.co.x for vert in verts), min(vert.co.y for vert in verts), min(vert.co.z for vert in verts)],
        "max": [max(vert.co.x for vert in verts), max(vert.co.y for vert in verts), max(vert.co.z for vert in verts)],
        "avg_arm_weight": arm,
        "avg_torso_weight": torso,
        "max_longest_edge": longest,
        "max_aspect": aspect,
        "boundary_edges": boundary_edges,
    }


def should_delete(summary):
    c = summary["center"]
    face_count = summary["face_count"]
    arm = summary["avg_arm_weight"]
    torso = summary["avg_torso_weight"]
    min_x, min_y, min_z = summary["min"]
    max_x, max_y, max_z = summary["max"]

    # Large visible web plates below the mirrored raised arm.
    if (
        900 <= face_count <= 3200
        and -0.198 <= c.x <= -0.150
        and 0.565 <= c.y <= 0.625
        and 0.040 <= c.z <= 0.105
        and arm >= 0.98
        and torso <= 0.03
        and max_z <= 0.13
        and min_y >= 0.552
    ):
        return "lower_pure_arm_web"

    # Smaller companion sheets that form the diagonal struts.
    if (
        120 <= face_count <= 750
        and -0.205 <= c.x <= -0.148
        and 0.600 <= c.y <= 0.665
        and 0.090 <= c.z <= 0.128
        and arm >= 0.93
        and torso <= 0.08
        and summary["boundary_edges"] >= 40
    ):
        return "diagonal_web_sheet"

    # The first temp deletion target, included so this preview shows the combined result.
    if (
        450 <= face_count <= 700
        and -0.205 <= c.x <= -0.190
        and 0.575 <= c.y <= 0.590
        and 0.065 <= c.z <= 0.080
        and arm >= 0.98
        and torso <= 0.02
    ):
        return "outer_splinter_cluster"

    # Do not remove the upper shoulder/body transition; keep torso-mixed regions.
    return ""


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
        if not (-0.21 <= center.x <= -0.075 and 0.555 <= center.y <= 0.735 and -0.01 <= center.z <= 0.17):
            continue
        if face_group_average(face, deform, arm_indices) < 0.18:
            continue
        longest, aspect = edge_stats(face)
        if longest >= 0.0035 or aspect >= 4.5 or face.calc_area() < 0.0000012:
            candidate_faces.append(face)

    deleted_faces = []
    selected = []
    for component in connected_components(candidate_faces):
        summary = component_summary(component, deform, arm_indices, torso_indices)
        reason = should_delete(summary)
        if not reason:
            continue
        deleted_faces.extend(component)
        selected.append(
            {
                "reason": reason,
                "face_count": summary["face_count"],
                "center": [round(summary["center"].x, 6), round(summary["center"].y, 6), round(summary["center"].z, 6)],
                "avg_arm_weight": round(summary["avg_arm_weight"], 4),
                "avg_torso_weight": round(summary["avg_torso_weight"], 4),
                "boundary_edges": summary["boundary_edges"],
                "max_aspect": round(summary["max_aspect"], 3),
            }
        )

    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    bmesh.ops.delete(bm, geom=deleted_faces, context="FACES")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    report = {
        "deleted_faces": len(deleted_faces),
        "faces_before": before_faces,
        "faces_after": len(obj.data.polygons),
        "vertices_before": before_verts,
        "vertices_after": len(obj.data.vertices),
        "selected_components": selected,
        "note": "Temporary export only; source blend is not saved.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
