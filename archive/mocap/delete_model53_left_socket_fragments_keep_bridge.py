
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
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_socket_fragment_delete_keep_bridge.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_socket_fragment_delete_keep_bridge_report.json'))

MESH_NAME = "Model53_Mesh"
LEFT_ARM_GROUPS = {"shoulder.L", "upper_arm.L", "forearm.L", "hand.L"}
TORSO_GROUPS = {"spine.001", "spine.002", "spine.003"}


def face_center(face):
    center = face.verts[0].co * 0.0
    for vert in face.verts:
        center += vert.co
    return center / len(face.verts)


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


def component_summary(component, deform, left_indices, torso_indices):
    centers = [face_center(face) for face in component]
    center = sum(centers, centers[0] * 0.0) / len(centers)
    verts = {vert for face in component for vert in face.verts}
    left = sum(face_group_average(face, deform, left_indices) for face in component) / len(component)
    torso = sum(face_group_average(face, deform, torso_indices) for face in component) / len(component)
    return {
        "face_count": len(component),
        "center": center,
        "min": [min(vert.co.x for vert in verts), min(vert.co.y for vert in verts), min(vert.co.z for vert in verts)],
        "max": [max(vert.co.x for vert in verts), max(vert.co.y for vert in verts), max(vert.co.z for vert in verts)],
        "avg_left_weight": left,
        "avg_torso_weight": torso,
    }


def removal_reason(summary):
    c = summary["center"]
    count = summary["face_count"]
    left = summary["avg_left_weight"]
    min_x, min_y, min_z = summary["min"]
    max_x, max_y, max_z = summary["max"]
    if not (-0.205 <= c.x <= -0.085 and 0.555 <= c.y <= 0.725 and 0.0 <= c.z <= 0.13):
        return ""
    if min_y < 0.545 or max_y > 0.742 or max_z > 0.145:
        return ""
    if 6500 <= count <= 9500 and left >= 0.55:
        return "main_broken_socket_sheet"
    if 450 <= count <= 5000 and left >= 0.92:
        return "arm_socket_splinter"
    if 250 <= count <= 1300 and left >= 0.70 and min_z >= 0.045:
        return "small_socket_splinter"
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
    left_indices = group_indices(obj, LEFT_ARM_GROUPS)
    torso_indices = group_indices(obj, TORSO_GROUPS)

    candidates = []
    stitch_material_indices = {
        index
        for index, mat in enumerate(obj.data.materials)
        if mat and mat.name.startswith("Model53_Left_Shoulder_Stitch_Fur")
    }
    for face in bm.faces:
        if face.material_index in stitch_material_indices:
            continue
        center = face_center(face)
        if not (-0.215 <= center.x <= -0.075 and 0.545 <= center.y <= 0.735 and -0.01 <= center.z <= 0.15):
            continue
        if face_group_average(face, deform, left_indices) < 0.18:
            continue
        longest, aspect = edge_stats(face)
        if longest >= 0.0035 or aspect >= 4.0 or face.calc_area() < 0.0000012:
            candidates.append(face)

    selected = []
    removed = []
    for component in connected_components(candidates):
        summary = component_summary(component, deform, left_indices, torso_indices)
        reason = removal_reason(summary)
        if not reason:
            continue
        selected.extend(component)
        removed.append(
            {
                "reason": reason,
                "face_count": summary["face_count"],
                "center": [round(summary["center"].x, 6), round(summary["center"].y, 6), round(summary["center"].z, 6)],
                "avg_left_weight": round(summary["avg_left_weight"], 4),
                "avg_torso_weight": round(summary["avg_torso_weight"], 4),
            }
        )

    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    bmesh.ops.delete(bm, geom=selected, context="FACES")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    report = {
        "backup": str(BACKUP),
        "deleted_faces": len(selected),
        "faces_before": before_faces,
        "faces_after": len(obj.data.polygons),
        "vertices_before": before_verts,
        "vertices_after": len(obj.data.vertices),
        "stitch_material_indices": sorted(stitch_material_indices),
        "removed_components": removed,
        "note": "Deleted old disconnected left shoulder/upper-arm socket fragments while preserving the newly added skinned shoulder bridge.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
