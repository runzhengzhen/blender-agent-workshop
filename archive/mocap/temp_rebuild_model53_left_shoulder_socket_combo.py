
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
from mathutils import Euler
from mathutils.kdtree import KDTree


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_shoulder_socket_combo_temp_report.json'))

ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
MESH_NAME = "Model53_Mesh"
POSE = {
    "shoulder.L": (0.018, -0.045, -0.221),
    "upper_arm.L": (0.106, -0.049, -1.72),
    "forearm.L": (0.0, 0.0, 0.303),
    "hand.L": (0.0, 0.0, 0.094),
}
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


def face_weight_sum(obj, poly, names):
    indices = {group.index for group in obj.vertex_groups if group.name in names}
    total = 0.0
    for vertex_index in poly.vertices:
        for ref in obj.data.vertices[vertex_index].groups:
            if ref.group in indices:
                total += ref.weight
    return total / max(len(poly.vertices), 1)


def collect_lasi_faces(obj, armature):
    apply_pose(armature)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    mesh = eval_obj.to_mesh()
    selected = []
    try:
        eval_vertices = [vertex.co.copy() for vertex in mesh.vertices]
        for poly in obj.data.polygons:
            c = poly.center
            if not (-0.245 <= c.x <= -0.120 and 0.535 <= c.y <= 0.790 and -0.030 <= c.z <= 0.190):
                continue
            coords = [eval_vertices[index] for index in poly.vertices]
            longest, aspect = edge_stats(coords)
            if longest < 0.105 or aspect < 35.0:
                continue
            arm = face_weight_sum(obj, poly, ARM_GROUPS)
            torso = face_weight_sum(obj, poly, TORSO_GROUPS)
            if min(arm, torso) < 0.06:
                continue
            if poly.area > 0.000006 and aspect < 80.0:
                continue
            selected.append(poly.index)
    finally:
        eval_obj.to_mesh_clear()
        reset_pose(armature)
    return set(selected)


def ensure_group(obj, name):
    group = obj.vertex_groups.get(name)
    if not group:
        group = obj.vertex_groups.new(name=name)
    return group.index


def group_indices(obj, names):
    return {group.index for group in obj.vertex_groups if group.name in names}


def smoothstep(edge0, edge1, value):
    if edge0 == edge1:
        return 0.0
    t = max(0.0, min(1.0, (value - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def build_uv_sampler(obj):
    mesh = obj.data
    uv_layer = mesh.uv_layers.active
    samples = []
    if not uv_layer:
        return samples, None
    for poly in mesh.polygons:
        c = poly.center
        if not (-0.26 <= c.x <= -0.035 and 0.50 <= c.y <= 0.82 and 0.02 <= c.z <= 0.25):
            continue
        for loop_index in poly.loop_indices:
            loop = mesh.loops[loop_index]
            co = mesh.vertices[loop.vertex_index].co
            samples.append((co.copy(), uv_layer.data[loop_index].uv.copy()))
    if not samples:
        return samples, None
    kd = KDTree(len(samples))
    for index, (co, _uv) in enumerate(samples):
        kd.insert(co, index)
    kd.balance()
    return samples, kd


def nearest_uv(samples, kd, co):
    if not kd:
        return (0.5, 0.5)
    _co, index, _distance = kd.find(co)
    return samples[index][1]


def assign_socket_weights(obj, deform, vert):
    replace = group_indices(obj, REPLACE_GROUPS)
    weights = vert[deform]
    for index in list(replace):
        if index in weights:
            del weights[index]
    spine2 = ensure_group(obj, "spine.002")
    spine3 = ensure_group(obj, "spine.003")
    shoulder = ensure_group(obj, "shoulder.L")
    upper = ensure_group(obj, "upper_arm.L")
    t = smoothstep(-0.082, -0.178, vert.co.x)
    high = smoothstep(0.57, 0.735, vert.co.y)
    upper_w = 0.08 + 0.70 * t
    shoulder_w = 0.42 - 0.12 * t + 0.06 * high
    spine3_w = 0.38 * (1.0 - t)
    spine2_w = max(0.02, 0.12 * (1.0 - t))
    total = upper_w + shoulder_w + spine3_w + spine2_w
    weights[spine2] = spine2_w / total
    weights[spine3] = spine3_w / total
    weights[shoulder] = shoulder_w / total
    weights[upper] = upper_w / total


def add_socket_surface(obj, bm, samples, kd):
    deform = bm.verts.layers.deform.verify()
    uv_layer = bm.loops.layers.uv.active
    material_index = 0
    rows = 8
    cols = 8
    grid = []
    for row in range(rows):
        v = row / (rows - 1)
        y = 0.555 + 0.190 * v
        body_x = -0.060 - 0.010 * v
        arm_x = -0.155 - 0.020 * (1.0 - abs(v - 0.48) * 2.0)
        body_z = 0.128 + 0.034 * smoothstep(0.0, 1.0, v)
        arm_z = 0.100 + 0.035 * v
        row_verts = []
        for col in range(cols):
            u = col / (cols - 1)
            eased = u * u * (3.0 - 2.0 * u)
            x = body_x * (1.0 - eased) + arm_x * eased
            z = body_z * (1.0 - eased) + arm_z * eased
            z += 0.018 * (1.0 - abs(u - 0.5) * 2.0)
            co = (x, y, z)
            vert = bm.verts.new(co)
            assign_socket_weights(obj, deform, vert)
            row_verts.append(vert)
        grid.append(row_verts)
    bm.verts.ensure_lookup_table()
    faces = []
    for row in range(rows - 1):
        for col in range(cols - 1):
            face = bm.faces.new((grid[row][col], grid[row + 1][col], grid[row + 1][col + 1], grid[row][col + 1]))
            face.material_index = material_index
            face.smooth = True
            faces.append(face)
            if uv_layer:
                for loop in face.loops:
                    loop[uv_layer].uv = nearest_uv(samples, kd, loop.vert.co)
    return {"created_vertices": rows * cols, "created_faces": len(faces)}


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    obj = bpy.data.objects[MESH_NAME]
    armature = bpy.data.objects[ARMATURE_NAME]
    samples, kd = build_uv_sampler(obj)
    selected = collect_lasi_faces(obj, armature)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    delete = [face for face in bm.faces if face.index in selected]
    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    bmesh.ops.delete(bm, geom=delete, context="FACES")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    socket_report = add_socket_surface(obj, bm, samples, kd)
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
        "deleted_lasi_faces": len(delete),
        "socket": socket_report,
        "faces_before": before_faces,
        "faces_after": len(obj.data.polygons),
        "vertices_before": before_verts,
        "vertices_after": len(obj.data.vertices),
        "uv_samples": len(samples),
        "note": "Temporary GLB preview only. Deletes visible left-shoulder lasi faces and adds a skinned shoulder socket surface with smooth spine/shoulder/upper-arm weights.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
