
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


SOURCE = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_shoulder_socket_replace.blend'))
BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_socket_tuck_to_body.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_socket_tuck_to_body_report.json'))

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
        "faces": len(component),
        "center": center,
        "min": [min(vert.co.x for vert in verts), min(vert.co.y for vert in verts), min(vert.co.z for vert in verts)],
        "max": [max(vert.co.x for vert in verts), max(vert.co.y for vert in verts), max(vert.co.z for vert in verts)],
        "left": left,
        "torso": torso,
    }


def should_tuck(summary):
    c = summary["center"]
    if not (-0.19 <= c.x <= -0.09 and 0.57 <= c.y <= 0.72 and 0.045 <= c.z <= 0.125):
        return False
    if summary["left"] < 0.55:
        return False
    return 250 <= summary["faces"] <= 9500


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    if not BACKUP.exists():
        shutil.copy2(SOURCE, BACKUP)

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
    for face in bm.faces:
        center = face_center(face)
        if not (-0.205 <= center.x <= -0.075 and 0.55 <= center.y <= 0.735 and 0.02 <= center.z <= 0.145):
            continue
        if face_group_average(face, deform, left_indices) < 0.18:
            continue
        longest, aspect = edge_stats(face)
        if longest >= 0.0035 or aspect >= 4.0 or face.calc_area() < 0.0000012:
            candidates.append(face)

    tucked_components = []
    moved_verts = set()
    for component in connected_components(candidates):
        summary = component_summary(component, deform, left_indices, torso_indices)
        if not should_tuck(summary):
            continue
        verts = {vert for face in component for vert in face.verts}
        for vert in verts:
            # Blend each disconnected socket fragment toward the body-side
            # shoulder line. Preserve material/UV by moving existing geometry.
            y_factor = max(0.0, min(1.0, (vert.co.y - 0.56) / 0.17))
            target_x = -0.078 - 0.016 * (1.0 - y_factor)
            blend = 0.72 if vert.co.x < -0.12 else 0.48
            vert.co.x = vert.co.x * (1.0 - blend) + target_x * blend
            vert.co.z += 0.012
            moved_verts.add(vert)
        tucked_components.append(
            {
                "face_count": summary["faces"],
                "center_before": [round(summary["center"].x, 6), round(summary["center"].y, 6), round(summary["center"].z, 6)],
                "avg_left_weight": round(summary["left"], 4),
                "avg_torso_weight": round(summary["torso"], 4),
            }
        )

    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    report = {
        "source": str(SOURCE),
        "target": str(BLEND),
        "moved_vertices": len(moved_verts),
        "tucked_components": tucked_components,
        "note": "Restored the pre-socket-replace model, then moved existing left shoulder socket fragments toward the body-side shoulder line without copying right-side dark texture patches.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
