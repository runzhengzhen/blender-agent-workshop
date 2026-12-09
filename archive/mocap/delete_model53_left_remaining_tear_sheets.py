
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
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_remaining_tear_sheets.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_remaining_tear_sheets_report.json'))

MESH_NAME = "Model53_Mesh"
STITCH_MATERIAL = "Model53_Left_Shoulder_Stitch_Fur"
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
    for i, vert in enumerate(verts):
        for other in verts[i + 1 :]:
            lengths.append((vert.co - other.co).length)
    if not lengths:
        return 0.0, 0.0
    longest = max(lengths)
    shortest = min((length for length in lengths if length > 1e-8), default=longest)
    return longest, longest / max(shortest, 1e-8)


def summarize(component, deform, arm_indices, torso_indices):
    verts = {vert for face in component for vert in face.verts}
    centers = [face_center(face) for face in component]
    center = sum(centers, centers[0] * 0.0) / len(centers)
    arm = sum(face_group_average(face, deform, arm_indices) for face in component) / len(component)
    torso = sum(face_group_average(face, deform, torso_indices) for face in component) / len(component)
    longest = max(edge_stats(face)[0] for face in component)
    aspect = max(edge_stats(face)[1] for face in component)
    return {
        "face_count": len(component),
        "center": center,
        "min": [min(v.co.x for v in verts), min(v.co.y for v in verts), min(v.co.z for v in verts)],
        "max": [max(v.co.x for v in verts), max(v.co.y for v in verts), max(v.co.z for v in verts)],
        "avg_arm_weight": arm,
        "avg_torso_weight": torso,
        "max_longest_edge": longest,
        "max_aspect": aspect,
    }


def classify_remaining_tear(summary):
    count = summary["face_count"]
    center = summary["center"]
    arm = summary["avg_arm_weight"]
    aspect = summary["max_aspect"]
    min_x, min_y, min_z = summary["min"]
    max_x, max_y, max_z = summary["max"]

    # Keep the real outer upper-arm body. It is the big x<-0.168 component
    # with moderate aspect; deleting it would shorten the arm.
    if center.x < -0.16:
        return ""

    if not (-0.145 <= center.x <= -0.090 and 0.555 <= center.y <= 0.748 and -0.005 <= center.z <= 0.116):
        return ""

    if 4600 <= count <= 5000 and -0.13 <= center.x <= -0.10 and 0.575 <= center.y <= 0.595 and arm >= 0.95:
        return "remaining_black_vertical_socket_sheet"
    if 2350 <= count <= 2650 and -0.11 <= center.x <= -0.095 and 0.555 <= center.y <= 0.57 and arm >= 0.95:
        return "remaining_lower_black_strand_mass"
    if 1650 <= count <= 1800 and -0.108 <= center.x <= -0.095 and 0.56 <= center.y <= 0.575 and arm >= 0.95:
        return "remaining_inner_black_strands"
    if 1500 <= count <= 1650 and -0.132 <= center.x <= -0.116 and 0.555 <= center.y <= 0.575 and arm >= 0.95:
        return "remaining_arm_root_lamella"
    if 1600 <= count <= 1800 and -0.138 <= center.x <= -0.122 and 0.725 <= center.y <= 0.746 and arm >= 0.65:
        return "remaining_top_socket_flap"

    if min_y < 0.545 or max_y > 0.748 or max_z > 0.13:
        return ""

    if 4600 <= count <= 5000 and arm >= 0.95 and aspect >= 80:
        return "remaining_black_vertical_socket_sheet"
    if 2350 <= count <= 2650 and arm >= 0.95 and aspect >= 18 and center.y <= 0.575:
        return "remaining_lower_black_strand_mass"
    if 1650 <= count <= 1800 and arm >= 0.95 and aspect >= 24 and center.y <= 0.58:
        return "remaining_inner_black_strands"
    if 2150 <= count <= 2350 and arm >= 0.50 and aspect >= 30 and center.y >= 0.67:
        return "remaining_upper_socket_flap"
    if 3600 <= count <= 4200 and arm >= 0.90 and aspect >= 80:
        return "remaining_black_vertical_socket_sheet"
    if 1800 <= count <= 2100 and arm >= 0.48 and aspect >= 30:
        return "remaining_upper_socket_flap"
    if 1200 <= count <= 1350 and arm >= 0.95 and aspect >= 24:
        return "remaining_lower_black_strands"
    if 1000 <= count <= 1150 and arm >= 0.95 and aspect >= 10:
        return "remaining_inner_black_strands"
    if 950 <= count <= 1100 and -0.13 <= center.x <= -0.11 and arm >= 0.95:
        return "remaining_arm_root_lamella"
    return ""


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    if not BACKUP.exists():
        shutil.copy2(BLEND, BACKUP)

    obj = bpy.data.objects[MESH_NAME]
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    deform = bm.verts.layers.deform.verify()
    arm_indices = group_indices(obj, ARM_GROUPS)
    torso_indices = group_indices(obj, TORSO_GROUPS)
    stitch_indices = {
        index
        for index, material in enumerate(obj.data.materials)
        if material and material.name.startswith(STITCH_MATERIAL)
    }

    candidates = []
    for face in bm.faces:
        if face.material_index in stitch_indices:
            continue
        center = face_center(face)
        if not (-0.205 <= center.x <= -0.074 and 0.545 <= center.y <= 0.746 and -0.01 <= center.z <= 0.13):
            continue
        if face_group_average(face, deform, arm_indices) < 0.18:
            continue
        longest, aspect = edge_stats(face)
        if longest >= 0.0035 or aspect >= 4.5 or face.calc_area() < 0.0000012:
            candidates.append(face)

    selected = []
    removed = []
    kept_large = []
    for component in connected_components(candidates):
        summary = summarize(component, deform, arm_indices, torso_indices)
        reason = classify_remaining_tear(summary)
        if reason:
            selected.extend(component)
            removed.append(
                {
                    "reason": reason,
                    "face_count": summary["face_count"],
                    "center": [round(summary["center"].x, 6), round(summary["center"].y, 6), round(summary["center"].z, 6)],
                    "avg_arm_weight": round(summary["avg_arm_weight"], 4),
                    "avg_torso_weight": round(summary["avg_torso_weight"], 4),
                    "max_aspect": round(summary["max_aspect"], 3),
                }
            )
        elif summary["face_count"] >= 900:
            kept_large.append(
                {
                    "face_count": summary["face_count"],
                    "center": [round(summary["center"].x, 6), round(summary["center"].y, 6), round(summary["center"].z, 6)],
                    "avg_arm_weight": round(summary["avg_arm_weight"], 4),
                    "max_aspect": round(summary["max_aspect"], 3),
                }
            )

    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    bmesh.ops.delete(bm, geom=list(set(selected)), context="FACES")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    report = {
        "backup": str(BACKUP),
        "deleted_faces": len(set(selected)),
        "faces_before": before_faces,
        "faces_after": len(obj.data.polygons),
        "vertices_before": before_verts,
        "vertices_after": len(obj.data.vertices),
        "removed_components": removed,
        "kept_large_components": kept_large[:12],
        "note": "Deleted only the remaining left-shoulder tear sheets/black strand lamellae while keeping the real outer upper-arm component.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
