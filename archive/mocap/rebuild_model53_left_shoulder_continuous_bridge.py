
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
from mathutils import Vector
from mathutils.kdtree import KDTree


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_shoulder_continuous_bridge.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_shoulder_continuous_bridge_report.json'))

MESH_NAME = "Model53_Mesh"
SOURCE_MATERIAL = "Material.001"
PATCH_PREFIXES = (
    "Model53_Left_Shoulder_Stitch_Fur",
    "Model53_Left_Shoulder_Front_Sleeve_Fur",
    "Model53_Left_Shoulder_Collar_Sleeve_Fur",
    "Model53_Left_Shoulder_Solid_Socket_Fur",
)
WEIGHT_GROUPS_TO_REPLACE = {
    "spine",
    "spine.001",
    "spine.002",
    "spine.003",
    "shoulder.L",
    "upper_arm.L",
    "forearm.L",
    "hand.L",
}


def face_center(face):
    center = face.verts[0].co * 0.0
    for vert in face.verts:
        center += vert.co
    return center / len(face.verts)


def edge_center(edge):
    return (edge.verts[0].co + edge.verts[1].co) * 0.5


def edge_longest(face):
    longest = 0.0
    verts = list(face.verts)
    for index, vert in enumerate(verts):
        for other in verts[index + 1 :]:
            longest = max(longest, (vert.co - other.co).length)
    return longest


def material_index(obj, name):
    for index, material in enumerate(obj.data.materials):
        if material and material.name == name:
            return index
    raise RuntimeError(f"Missing material: {name}")


def patch_material_indices(obj):
    return {
        index
        for index, material in enumerate(obj.data.materials)
        if material and any(material.name.startswith(prefix) for prefix in PATCH_PREFIXES)
    }


def ensure_group(obj, name):
    group = obj.vertex_groups.get(name)
    if group is None:
        group = obj.vertex_groups.new(name=name)
    return group.index


def group_indices(obj, names):
    return {group.index for group in obj.vertex_groups if group.name in names}


def build_uv_sampler(obj, source_index):
    mesh = obj.data
    uv_layer = mesh.uv_layers.active
    if uv_layer is None:
        return [], None

    samples = []
    for poly in mesh.polygons:
        if poly.material_index != source_index:
            continue
        center = poly.center
        if not (-0.29 <= center.x <= -0.015 and 0.50 <= center.y <= 0.83 and -0.08 <= center.z <= 0.25):
            continue
        for loop_index in poly.loop_indices:
            loop = mesh.loops[loop_index]
            co = mesh.vertices[loop.vertex_index].co
            samples.append((co.copy(), uv_layer.data[loop_index].uv.copy()))

    if not samples:
        return [], None

    kd = KDTree(len(samples))
    for index, (co, _uv) in enumerate(samples):
        kd.insert(co, index)
    kd.balance()
    return samples, kd


def nearest_uv(samples, kd, co):
    if kd is None:
        return (0.5, 0.5)
    _co, index, _distance = kd.find(co)
    return samples[index][1]


def remove_failed_patch_faces(obj, bm):
    patch_indices = patch_material_indices(obj)
    delete = []
    patch_faces = 0
    sparse_faces = 0
    for face in bm.faces:
        center = face_center(face)
        in_socket = -0.205 <= center.x <= -0.045 and 0.535 <= center.y <= 0.775 and -0.065 <= center.z <= 0.225
        if face.material_index in patch_indices and in_socket:
            delete.append(face)
            patch_faces += 1
            continue
        if not in_socket:
            continue
        longest = edge_longest(face)
        # Keep the dense fur mesh. Remove only the sparse bridge/sheet geometry
        # that causes the visible grey triangular shoulder break.
        if face.calc_area() >= 0.000055 or longest >= 0.028:
            delete.append(face)
            sparse_faces += 1

    delete = list(set(delete))
    bmesh.ops.delete(bm, geom=delete, context="FACES")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    return {"deleted_faces": len(delete), "patch_material_faces": patch_faces, "sparse_bridge_faces": sparse_faces}


def boundary_components(bm):
    candidates = []
    for edge in bm.edges:
        if len(edge.link_faces) != 1:
            continue
        center = edge_center(edge)
        if not (-0.245 <= center.x <= -0.025 and 0.535 <= center.y <= 0.785 and -0.065 <= center.z <= 0.225):
            continue
        candidates.append(edge)

    remaining = set(candidates)
    components = []
    while remaining:
        seed = next(iter(remaining))
        remaining.remove(seed)
        queue = deque([seed])
        component = set()
        while queue:
            edge = queue.popleft()
            component.add(edge)
            for vert in edge.verts:
                for linked in vert.link_edges:
                    if linked in remaining:
                        remaining.remove(linked)
                        queue.append(linked)
        components.append(component)
    return components


def component_summary(edges):
    verts = {vert for edge in edges for vert in edge.verts}
    center = sum((edge_center(edge) for edge in edges), Vector()) / max(len(edges), 1)
    return {
        "edges": edges,
        "verts": verts,
        "edge_count": len(edges),
        "vertex_count": len(verts),
        "center": center,
        "min": Vector((min(v.co.x for v in verts), min(v.co.y for v in verts), min(v.co.z for v in verts))),
        "max": Vector((max(v.co.x for v in verts), max(v.co.y for v in verts), max(v.co.z for v in verts))),
    }


def select_boundary_pairs(bm):
    summaries = [component_summary(component) for component in boundary_components(bm)]
    arm_candidates = [
        item
        for item in summaries
        if item["center"].x < -0.13 and item["edge_count"] >= 80 and 0.54 <= item["center"].y <= 0.75
    ]
    body_candidates = [
        item
        for item in summaries
        if -0.095 <= item["center"].x <= -0.035 and item["edge_count"] >= 80 and 0.55 <= item["center"].y <= 0.77
    ]
    if not arm_candidates or not body_candidates:
        raise RuntimeError("Could not find left shoulder body/arm boundary loops")
    arm = max(arm_candidates, key=lambda item: item["edge_count"])
    body = max(body_candidates, key=lambda item: item["edge_count"])
    return body, arm, summaries


def target_body(row_t):
    y = 0.552 + 0.202 * row_t
    z = 0.092 + 0.058 * (1.0 - abs(row_t - 0.56) * 1.2)
    z += 0.018 * row_t
    return Vector((-0.070, y, z))


def target_arm(row_t):
    y = 0.552 + 0.202 * row_t
    z = 0.052 + 0.074 * row_t + 0.012 * (1.0 - abs(row_t - 0.50) * 2.0)
    x = -0.176 + 0.030 * row_t
    return Vector((x, y, z))


def pick_vertex(component, target):
    best = None
    best_score = 1e9
    for vert in component["verts"]:
        dy = abs(vert.co.y - target.y)
        dz = abs(vert.co.z - target.z)
        dx = abs(vert.co.x - target.x)
        score = dy * 3.5 + dz * 1.6 + dx * 0.55
        if score < best_score:
            best = vert
            best_score = score
    return best


def smoothstep(value):
    value = max(0.0, min(1.0, value))
    return value * value * (3.0 - 2.0 * value)


def assign_internal_weights(obj, deform, vert, t, row_t):
    replace = group_indices(obj, WEIGHT_GROUPS_TO_REPLACE)
    weights = vert[deform]
    for index in list(replace):
        if index in weights:
            del weights[index]

    spine2 = ensure_group(obj, "spine.002")
    spine3 = ensure_group(obj, "spine.003")
    shoulder = ensure_group(obj, "shoulder.L")
    upper = ensure_group(obj, "upper_arm.L")
    upper_w = 0.06 + 0.76 * t
    shoulder_w = 0.46 - 0.18 * t + 0.08 * row_t
    spine3_w = 0.40 * (1.0 - t)
    spine2_w = 0.15 * (1.0 - t) * (1.0 - row_t * 0.25)
    total = upper_w + shoulder_w + spine3_w + spine2_w
    weights[spine2] = spine2_w / total
    weights[spine3] = spine3_w / total
    weights[shoulder] = shoulder_w / total
    weights[upper] = upper_w / total


def add_continuous_bridge(obj, bm, body_component, arm_component, material, samples, kd):
    deform = bm.verts.layers.deform.verify()
    uv_layer = bm.loops.layers.uv.active
    rows = 13
    cols = 9
    grid = []
    created = 0
    reused = 0
    used_pairs = []

    for row in range(rows):
        row_t = row / (rows - 1)
        body_vert = pick_vertex(body_component, target_body(row_t))
        arm_vert = pick_vertex(arm_component, target_arm(row_t))
        if body_vert is None or arm_vert is None:
            continue
        used_pairs.append((body_vert.index, arm_vert.index))
        row_verts = []
        for col in range(cols):
            t = col / (cols - 1)
            if col == 0:
                vert = body_vert
                reused += 1
            elif col == cols - 1:
                vert = arm_vert
                reused += 1
            else:
                eased = smoothstep(t)
                co = body_vert.co.lerp(arm_vert.co, eased)
                # Rounded shoulder socket rather than a flat diagonal panel.
                co.z += 0.016 * (1.0 - abs(t - 0.5) * 2.0) * (0.78 + 0.22 * row_t)
                co.x += 0.006 * (1.0 - abs(row_t - 0.52) * 1.7) * (1.0 - abs(t - 0.5) * 2.0)
                vert = bm.verts.new(co)
                assign_internal_weights(obj, deform, vert, t, row_t)
                created += 1
            row_verts.append(vert)
        grid.append(row_verts)

    bm.verts.ensure_lookup_table()
    faces = []
    skipped = 0
    for row in range(len(grid) - 1):
        for col in range(cols - 1):
            verts = (grid[row][col], grid[row][col + 1], grid[row + 1][col + 1], grid[row + 1][col])
            if len(set(verts)) < 4:
                skipped += 1
                continue
            try:
                face = bm.faces.new(verts)
            except ValueError:
                skipped += 1
                continue
            face.material_index = material
            face.smooth = True
            faces.append(face)
            if uv_layer:
                for loop in face.loops:
                    loop[uv_layer].uv = nearest_uv(samples, kd, loop.vert.co)

    return {
        "rows": len(grid),
        "columns": cols,
        "created_vertices": created,
        "reused_boundary_vertices": reused,
        "created_faces": len(faces),
        "skipped_faces": skipped,
        "used_boundary_pairs": len(used_pairs),
    }


def summarize_component_for_report(component):
    return {
        "edge_count": component["edge_count"],
        "vertex_count": component["vertex_count"],
        "center": [round(v, 6) for v in component["center"]],
        "min": [round(v, 6) for v in component["min"]],
        "max": [round(v, 6) for v in component["max"]],
    }


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    if not BACKUP.exists():
        shutil.copy2(BLEND, BACKUP)

    obj = bpy.data.objects[MESH_NAME]
    source_material = material_index(obj, SOURCE_MATERIAL)
    samples, kd = build_uv_sampler(obj, source_material)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    before_faces = len(bm.faces)
    before_verts = len(bm.verts)

    cleanup = remove_failed_patch_faces(obj, bm)
    body_component, arm_component, summaries = select_boundary_pairs(bm)
    bridge = add_continuous_bridge(obj, bm, body_component, arm_component, source_material, samples, kd)

    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)

    report = {
        "backup": str(BACKUP),
        "cleanup": cleanup,
        "bridge": bridge,
        "body_boundary": summarize_component_for_report(body_component),
        "arm_boundary": summarize_component_for_report(arm_component),
        "candidate_boundary_components": len(summaries),
        "uv_samples": len(samples),
        "source_material": SOURCE_MATERIAL,
        "faces_before": before_faces,
        "faces_after": len(obj.data.polygons),
        "vertices_before": before_verts,
        "vertices_after": len(obj.data.vertices),
        "note": "Removed old visible left-shoulder patch geometry and rebuilt a continuous quad bridge using existing body and upper-arm boundary vertices, original fur material, nearby UVs, and shoulder/upper-arm transition weights.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
