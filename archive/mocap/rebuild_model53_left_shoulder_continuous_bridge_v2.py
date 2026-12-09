
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
import shutil
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Vector
from mathutils.kdtree import KDTree


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_shoulder_continuous_bridge_v2.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_shoulder_continuous_bridge_v2_report.json'))

ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
MESH_NAME = "Model53_Mesh"
SOURCE_MATERIAL = "Material.001"
POSE = {
    "shoulder.L": (0.018, -0.045, -0.221),
    "upper_arm.L": (0.106, -0.049, -1.20),
    "forearm.L": (0.0, 0.0, 0.303),
    "hand.L": (0.0, 0.0, 0.094),
}
PATCH_PREFIXES = (
    "Model53_Left_Shoulder_Stitch_Fur",
    "Model53_Left_Shoulder_Front_Sleeve_Fur",
    "Model53_Left_Shoulder_Collar_Sleeve_Fur",
    "Model53_Left_Shoulder_Solid_Socket_Fur",
)
ARM_GROUPS = {"shoulder.L", "upper_arm.L", "forearm.L", "hand.L"}
TORSO_GROUPS = {"spine", "spine.001", "spine.002", "spine.003"}
REPLACE_GROUPS = ARM_GROUPS | TORSO_GROUPS


def reset_pose(armature):
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bpy.ops.pose.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def apply_pose(armature):
    reset_pose(armature)
    bpy.ops.object.mode_set(mode="POSE")
    for name, rotation in POSE.items():
        bone = armature.pose.bones.get(name)
        if bone:
            bone.rotation_mode = "XYZ"
            bone.rotation_euler = Euler(rotation, "XYZ")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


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


def face_center(face):
    center = face.verts[0].co * 0.0
    for vert in face.verts:
        center += vert.co
    return center / len(face.verts)


def edge_center(edge):
    return (edge.verts[0].co + edge.verts[1].co) * 0.5


def edge_stats(coords):
    lengths = []
    for index, co in enumerate(coords):
        for other in coords[index + 1 :]:
            lengths.append((co - other).length)
    if not lengths:
        return 0.0, 0.0
    longest = max(lengths)
    shortest = min((value for value in lengths if value > 1e-8), default=longest)
    return longest, longest / max(shortest, 1e-8)


def bm_face_longest(face):
    return edge_stats([vert.co for vert in face.verts])[0]


def face_weight_average(obj, poly, names):
    indices = {group.index for group in obj.vertex_groups if group.name in names}
    total = 0.0
    for vertex_index in poly.vertices:
        for ref in obj.data.vertices[vertex_index].groups:
            if ref.group in indices:
                total += ref.weight
    return total / max(len(poly.vertices), 1)


def collect_old_raised_faces(obj, armature):
    apply_pose(armature)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    mesh = eval_obj.to_mesh()
    selected = set()
    samples = []
    try:
        eval_vertices = [vertex.co.copy() for vertex in mesh.vertices]
        for poly in obj.data.polygons:
            center = poly.center
            if not (-0.245 <= center.x <= -0.145 and 0.535 <= center.y <= 0.770 and -0.030 <= center.z <= 0.138):
                continue
            coords = [eval_vertices[index] for index in poly.vertices]
            longest, aspect = edge_stats(coords)
            if longest < 0.070 or aspect < 14.0 or poly.area > 0.000012:
                continue
            arm = face_weight_average(obj, poly, ARM_GROUPS)
            torso = face_weight_average(obj, poly, TORSO_GROUPS)
            if min(arm, torso) < 0.06:
                continue
            selected.add(poly.index)
            if len(samples) < 80:
                samples.append(
                    {
                        "face": poly.index,
                        "center": [round(value, 6) for value in center],
                        "longest": round(longest, 6),
                        "aspect": round(aspect, 3),
                        "area": round(poly.area, 8),
                        "arm": round(arm, 4),
                        "torso": round(torso, 4),
                    }
                )
    finally:
        eval_obj.to_mesh_clear()
        reset_pose(armature)
    return selected, samples


def build_uv_sampler(obj, material):
    mesh = obj.data
    uv_layer = mesh.uv_layers.active
    if uv_layer is None:
        return [], None
    samples = []
    for poly in mesh.polygons:
        if poly.material_index != material:
            continue
        center = poly.center
        if not (-0.30 <= center.x <= -0.015 and 0.50 <= center.y <= 0.84 and -0.08 <= center.z <= 0.25):
            continue
        for loop_index in poly.loop_indices:
            loop = mesh.loops[loop_index]
            samples.append((mesh.vertices[loop.vertex_index].co.copy(), uv_layer.data[loop_index].uv.copy()))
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


def cleanup_faces(obj, bm, old_raised_indices):
    patch_indices = patch_material_indices(obj)
    selected = []
    counts = {"old_raised_faces": 0, "patch_material_faces": 0, "large_bridge_faces": 0}
    for face in bm.faces:
        center = face_center(face)
        in_socket = -0.245 <= center.x <= -0.035 and 0.535 <= center.y <= 0.785 and -0.075 <= center.z <= 0.225
        if face.index in old_raised_indices:
            selected.append(face)
            counts["old_raised_faces"] += 1
            continue
        if in_socket and face.material_index in patch_indices:
            selected.append(face)
            counts["patch_material_faces"] += 1
            continue
        if not in_socket:
            continue
        longest = bm_face_longest(face)
        if face.calc_area() >= 0.000045 or longest >= 0.026:
            selected.append(face)
            counts["large_bridge_faces"] += 1

    selected = list(set(selected))
    bmesh.ops.delete(bm, geom=selected, context="FACES")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    counts["deleted_faces"] = len(selected)
    return counts


def boundary_vertices(bm):
    body = set()
    arm = set()
    for edge in bm.edges:
        if len(edge.link_faces) != 1:
            continue
        center = edge_center(edge)
        if not (-0.25 <= center.x <= -0.02 and 0.535 <= center.y <= 0.79 and -0.08 <= center.z <= 0.225):
            continue
        for vert in edge.verts:
            co = vert.co
            if -0.135 <= co.x <= -0.035 and 0.535 <= co.y <= 0.79 and 0.090 <= co.z <= 0.215:
                body.add(vert)
            if -0.235 <= co.x <= -0.125 and 0.535 <= co.y <= 0.79 and 0.040 <= co.z <= 0.185:
                arm.add(vert)
    if not body or not arm:
        raise RuntimeError(f"Missing boundary vertices: body={len(body)}, arm={len(arm)}")
    return body, arm


def target_body(row_t):
    y = 0.555 + 0.190 * row_t
    z = 0.118 + 0.052 * (1.0 - abs(row_t - 0.52) * 1.15)
    z += 0.018 * row_t
    x = -0.066 - 0.035 * row_t
    return Vector((x, y, z))


def target_arm(row_t):
    y = 0.555 + 0.190 * row_t
    z = 0.066 + 0.080 * row_t + 0.012 * (1.0 - abs(row_t - 0.50) * 2.0)
    x = -0.178 + 0.028 * row_t
    return Vector((x, y, z))


def pick_vertex(verts, target):
    best = None
    best_score = 1e9
    for vert in verts:
        co = vert.co
        score = abs(co.y - target.y) * 4.2 + abs(co.z - target.z) * 2.3 + abs(co.x - target.x) * 0.9
        if score < best_score:
            best = vert
            best_score = score
    return best


def ensure_group(obj, name):
    group = obj.vertex_groups.get(name)
    if group is None:
        group = obj.vertex_groups.new(name=name)
    return group.index


def group_indices(obj, names):
    return {group.index for group in obj.vertex_groups if group.name in names}


def assign_weights(obj, deform, vert, t, row_t):
    weights = vert[deform]
    for index in list(group_indices(obj, REPLACE_GROUPS)):
        if index in weights:
            del weights[index]
    spine2 = ensure_group(obj, "spine.002")
    spine3 = ensure_group(obj, "spine.003")
    shoulder = ensure_group(obj, "shoulder.L")
    upper = ensure_group(obj, "upper_arm.L")
    upper_w = 0.05 + 0.78 * t
    shoulder_w = 0.52 - 0.22 * t + 0.08 * row_t
    spine3_w = 0.42 * (1.0 - t)
    spine2_w = 0.12 * (1.0 - t)
    total = upper_w + shoulder_w + spine3_w + spine2_w
    weights[spine2] = spine2_w / total
    weights[spine3] = spine3_w / total
    weights[shoulder] = shoulder_w / total
    weights[upper] = upper_w / total


def smoothstep(value):
    value = max(0.0, min(1.0, value))
    return value * value * (3.0 - 2.0 * value)


def add_bridge(obj, bm, body_boundary, arm_boundary, material, samples, kd):
    deform = bm.verts.layers.deform.verify()
    uv_layer = bm.loops.layers.uv.active
    rows = 18
    cols = 12
    grid = []
    endpoint_pairs = []
    created = 0
    reused = 0
    for row in range(rows):
        row_t = row / (rows - 1)
        body = pick_vertex(body_boundary, target_body(row_t))
        arm = pick_vertex(arm_boundary, target_arm(row_t))
        if body is None or arm is None:
            continue
        endpoint_pairs.append((body.index, arm.index))
        row_verts = []
        for col in range(cols):
            t = col / (cols - 1)
            if col == 0:
                vert = body
                reused += 1
            elif col == cols - 1:
                vert = arm
                reused += 1
            else:
                eased = smoothstep(t)
                co = body.co.lerp(arm.co, eased)
                co.z += 0.010 * (1.0 - abs(t - 0.5) * 2.0) * (0.85 + row_t * 0.15)
                co.x += 0.004 * (1.0 - abs(row_t - 0.52) * 1.6) * (1.0 - abs(t - 0.5) * 2.0)
                vert = bm.verts.new(co)
                assign_weights(obj, deform, vert, t, row_t)
                created += 1
            row_verts.append(vert)
        grid.append(row_verts)

    bm.verts.ensure_lookup_table()
    created_faces = 0
    skipped_faces = 0
    for row in range(len(grid) - 1):
        for col in range(cols - 1):
            verts = (grid[row][col], grid[row][col + 1], grid[row + 1][col + 1], grid[row + 1][col])
            if len(set(verts)) < 4:
                skipped_faces += 1
                continue
            try:
                face = bm.faces.new(verts)
            except ValueError:
                skipped_faces += 1
                continue
            face.material_index = material
            face.smooth = True
            created_faces += 1
            if uv_layer:
                for loop in face.loops:
                    loop[uv_layer].uv = nearest_uv(samples, kd, loop.vert.co)

    return {
        "rows": len(grid),
        "columns": cols,
        "created_vertices": created,
        "reused_boundary_vertices": reused,
        "created_faces": created_faces,
        "skipped_faces": skipped_faces,
        "body_boundary_vertices": len(body_boundary),
        "arm_boundary_vertices": len(arm_boundary),
        "endpoint_pairs": len(endpoint_pairs),
    }


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    if not BACKUP.exists():
        shutil.copy2(BLEND, BACKUP)

    obj = bpy.data.objects[MESH_NAME]
    armature = bpy.data.objects[ARMATURE_NAME]
    material = material_index(obj, SOURCE_MATERIAL)
    samples, kd = build_uv_sampler(obj, material)
    old_raised_indices, raised_samples = collect_old_raised_faces(obj, armature)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    cleanup = cleanup_faces(obj, bm, old_raised_indices)
    body, arm = boundary_vertices(bm)
    bridge = add_bridge(obj, bm, body, arm, material, samples, kd)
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
        "old_raised_candidate_faces": len(old_raised_indices),
        "old_raised_samples": raised_samples,
        "bridge": bridge,
        "uv_samples": len(samples),
        "source_material": SOURCE_MATERIAL,
        "faces_before": before_faces,
        "faces_after": len(obj.data.polygons),
        "vertices_before": before_verts,
        "vertices_after": len(obj.data.vertices),
        "note": "Second pass: removed old raised left-shoulder stretched fragments plus the oversized first bridge faces, then rebuilt a finer continuous shoulder-to-upper-arm quad surface from high chest/shoulder boundary vertices.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
