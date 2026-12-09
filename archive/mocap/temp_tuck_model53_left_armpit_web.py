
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
OUT = Path(_bw_path('mocap/output/blender/model53_left_armpit_web_temp_tuck_report.json'))
MESH_NAME = "Model53_Mesh"
ARM_GROUPS = {"shoulder.L", "upper_arm.L", "forearm.L", "hand.L"}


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


def component_center(component):
    centers = [face_center(face) for face in component]
    return sum(centers, centers[0] * 0.0) / len(centers)


def is_target_component(component):
    if not (7000 <= len(component) <= 9500):
        return False
    center = component_center(component)
    return -0.17 <= center.x <= -0.145 and 0.655 <= center.y <= 0.695 and 0.058 <= center.z <= 0.09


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

    candidate_faces = []
    for face in bm.faces:
        center = face_center(face)
        if not (-0.205 <= center.x <= -0.075 and 0.56 <= center.y <= 0.735 and 0.0 <= center.z <= 0.17):
            continue
        if face_group_average(face, deform, arm_indices) < 0.18:
            continue
        longest, aspect = edge_stats(face)
        if longest >= 0.0035 or aspect >= 4.5 or face.calc_area() < 0.0000012:
            candidate_faces.append(face)

    selected_faces = []
    for component in connected_components(candidate_faces):
        if is_target_component(component):
            selected_faces.extend(component)

    selected_verts = {vert for face in selected_faces for vert in face.verts}
    for vert in selected_verts:
        # Pull the web inward and slightly toward the torso seam. This keeps the
        # geometry present but removes it from the visible raised-arm surface.
        vert.co.z -= 0.085
        vert.co.x += 0.018
        vert.co.y -= 0.01

    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    report = {
        "tucked_faces": len(selected_faces),
        "tucked_vertices": len(selected_verts),
        "offset": {"x": 0.018, "y": -0.01, "z": -0.085},
        "note": "Temporary tuck export only; source blend is not saved.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
