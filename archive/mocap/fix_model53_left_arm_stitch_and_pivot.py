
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


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_arm_stitch_and_pivot.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_arm_stitch_and_pivot_report.json'))

ARMATURE_NAME = "Model53_Rigify_Human_Metarig"
MESH_NAME = "Model53_Mesh"
STITCH_MATERIAL = "Model53_Left_Shoulder_Stitch_Fur"

LEFT_ARM_GROUPS = {"shoulder.L", "upper_arm.L", "forearm.L", "hand.L"}
TORSO_GROUPS = {"spine.001", "spine.002", "spine.003"}


def face_center(face):
    center = face.verts[0].co * 0.0
    for vert in face.verts:
        center += vert.co
    return center / len(face.verts)


def group_indices(obj, names):
    return {group.index for group in obj.vertex_groups if group.name in names}


def get_group_index(obj, name):
    group = obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
    return group.index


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


def component_summary(component, deform, arm_indices, torso_indices):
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
        "min": Vector((min(v.co.x for v in verts), min(v.co.y for v in verts), min(v.co.z for v in verts))),
        "max": Vector((max(v.co.x for v in verts), max(v.co.y for v in verts), max(v.co.z for v in verts))),
        "avg_arm_weight": arm,
        "avg_torso_weight": torso,
        "max_longest_edge": longest,
        "max_aspect": aspect,
    }


def should_remove_old_tear(summary):
    center = summary["center"]
    min_co = summary["min"]
    max_co = summary["max"]
    if not (-0.155 <= center.x <= -0.088 and 0.565 <= center.y <= 0.735 and 0.04 <= center.z <= 0.145):
        return ""
    if min_co.y < 0.555 or max_co.y > 0.745 or max_co.z > 0.168:
        return ""
    if summary["face_count"] >= 700 and summary["avg_arm_weight"] >= 0.50 and summary["max_aspect"] >= 20.0:
        return "left_shoulder_raised_tear_sheet"
    return ""


def create_stitch_material(obj):
    mat = bpy.data.materials.get(STITCH_MATERIAL)
    if mat is None:
        mat = bpy.data.materials.new(STITCH_MATERIAL)
    mat.diffuse_color = (0.54, 0.47, 0.40, 1.0)
    mat.use_nodes = True
    mat.use_backface_culling = False
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.54, 0.47, 0.40, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.92
        bsdf.inputs["Alpha"].default_value = 1.0
    obj.data.materials.append(mat)
    return len(obj.data.materials) - 1


def assign_weights(vert, deform, indices, t, height_t):
    weights = vert[deform]
    weights.clear()
    shoulder_w = 0.38 * (1.0 - t) + 0.12
    upper_w = 0.08 + 0.78 * t
    spine3_w = 0.38 * (1.0 - t) * (0.75 + height_t * 0.25)
    spine2_w = 0.18 * (1.0 - t) * (1.0 - height_t * 0.35)
    total = shoulder_w + upper_w + spine3_w + spine2_w
    weights[indices["spine.002"]] = spine2_w / total
    weights[indices["spine.003"]] = spine3_w / total
    weights[indices["shoulder.L"]] = shoulder_w / total
    weights[indices["upper_arm.L"]] = upper_w / total


def nearest_existing_vertex(bm, target, x_band, max_distance):
    best = None
    best_distance = max_distance
    for vert in bm.verts:
        if not x_band[0] <= vert.co.x <= x_band[1]:
            continue
        if not 0.535 <= vert.co.y <= 0.765 or not 0.015 <= vert.co.z <= 0.18:
            continue
        distance = (vert.co - target).length
        if distance < best_distance:
            best = vert
            best_distance = distance
    return best


def remove_old_stitch_and_tear_faces(obj, bm, deform):
    arm_indices = group_indices(obj, LEFT_ARM_GROUPS)
    torso_indices = group_indices(obj, TORSO_GROUPS)
    stitch_indices = {
        index
        for index, mat in enumerate(obj.data.materials)
        if mat and mat.name.startswith(STITCH_MATERIAL)
    }

    selected = []
    removed_components = []
    old_stitch_faces = [face for face in bm.faces if face.material_index in stitch_indices]
    selected.extend(old_stitch_faces)

    candidates = []
    for face in bm.faces:
        if face.material_index in stitch_indices:
            continue
        center = face_center(face)
        if not (-0.205 <= center.x <= -0.074 and 0.555 <= center.y <= 0.745 and -0.005 <= center.z <= 0.17):
            continue
        if face_group_average(face, deform, arm_indices) < 0.18:
            continue
        longest, aspect = edge_stats(face)
        if longest >= 0.0035 or aspect >= 4.5 or face.calc_area() < 0.0000012:
            candidates.append(face)

    for component in connected_components(candidates):
        summary = component_summary(component, deform, arm_indices, torso_indices)
        reason = should_remove_old_tear(summary)
        if not reason:
            continue
        selected.extend(component)
        removed_components.append(
            {
                "reason": reason,
                "face_count": summary["face_count"],
                "center": [round(summary["center"].x, 6), round(summary["center"].y, 6), round(summary["center"].z, 6)],
                "avg_arm_weight": round(summary["avg_arm_weight"], 4),
                "avg_torso_weight": round(summary["avg_torso_weight"], 4),
                "max_aspect": round(summary["max_aspect"], 3),
            }
        )

    bmesh.ops.delete(bm, geom=list(set(selected)), context="FACES")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    return {"old_stitch_faces": len(old_stitch_faces), "deleted_faces": len(set(selected)), "removed_components": removed_components}


def add_weighted_bridge(obj, bm, deform, material_index):
    indices = {name: get_group_index(obj, name) for name in ("spine.002", "spine.003", "shoulder.L", "upper_arm.L")}
    rows = [
        {"body": Vector((-0.071, 0.552, 0.090)), "arm": Vector((-0.170, 0.555, 0.058))},
        {"body": Vector((-0.071, 0.582, 0.112)), "arm": Vector((-0.168, 0.582, 0.074))},
        {"body": Vector((-0.071, 0.614, 0.134)), "arm": Vector((-0.161, 0.614, 0.092))},
        {"body": Vector((-0.070, 0.646, 0.154)), "arm": Vector((-0.154, 0.648, 0.111))},
        {"body": Vector((-0.070, 0.682, 0.164)), "arm": Vector((-0.151, 0.686, 0.126))},
        {"body": Vector((-0.069, 0.718, 0.154)), "arm": Vector((-0.150, 0.724, 0.114))},
        {"body": Vector((-0.068, 0.748, 0.132)), "arm": Vector((-0.144, 0.750, 0.094))},
    ]
    columns = 7
    grid = []
    created_verts = 0
    reused_verts = 0

    for row_index, row in enumerate(rows):
        height_t = row_index / (len(rows) - 1)
        row_verts = []
        for col in range(columns):
            t = col / (columns - 1)
            eased = t * t * (3.0 - 2.0 * t)
            target = row["body"].lerp(row["arm"], eased)
            target.y = row["body"].y * (1.0 - t) + row["arm"].y * t
            target.z += 0.01 * (1.0 - abs(0.5 - t) * 2.0)
            if col == 0:
                vert = nearest_existing_vertex(bm, target, (-0.084, -0.054), 0.022)
            elif col == columns - 1:
                vert = nearest_existing_vertex(bm, target, (-0.182, -0.132), 0.026)
            else:
                vert = None
            if vert is None:
                vert = bm.verts.new(target)
                created_verts += 1
            else:
                reused_verts += 1
            assign_weights(vert, deform, indices, t, height_t)
            row_verts.append(vert)
        grid.append(row_verts)

    faces = []
    for row in range(len(grid) - 1):
        for col in range(columns - 1):
            verts = (grid[row][col], grid[row][col + 1], grid[row + 1][col + 1], grid[row + 1][col])
            try:
                face = bm.faces.new(verts)
            except ValueError:
                continue
            face.material_index = material_index
            face.smooth = True
            faces.append(face)

    return {
        "created_vertices": created_verts,
        "reused_boundary_vertices": reused_verts,
        "created_faces": len(faces),
        "rows": len(rows),
        "columns": columns,
    }


def set_left_arm_pivot(armature):
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")
    bones = armature.data.edit_bones
    shoulder = bones["shoulder.L"]
    upper = bones["upper_arm.L"]
    forearm = bones["forearm.L"]
    target_head = Vector((-0.071, -0.112, 0.706))
    before = {
        "shoulder.L": {"head": list(shoulder.head), "tail": list(shoulder.tail)},
        "upper_arm.L": {"head": list(upper.head), "tail": list(upper.tail)},
    }
    upper_tail = upper.tail.copy()
    shoulder.tail = target_head
    upper.head = target_head
    upper.tail = upper_tail
    upper.parent = shoulder
    upper.use_connect = False
    forearm.parent = upper
    forearm.use_connect = False
    after = {
        "shoulder.L": {"head": list(shoulder.head), "tail": list(shoulder.tail)},
        "upper_arm.L": {"head": list(upper.head), "tail": list(upper.tail)},
    }
    bpy.ops.object.mode_set(mode="OBJECT")
    return {"target_upper_arm_head": [round(v, 6) for v in target_head], "before": before, "after": after}


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    if not BACKUP.exists():
        shutil.copy2(BLEND, BACKUP)

    armature = bpy.data.objects[ARMATURE_NAME]
    obj = bpy.data.objects[MESH_NAME]
    pivot_report = set_left_arm_pivot(armature)
    material_index = create_stitch_material(obj)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    deform = bm.verts.layers.deform.verify()

    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    cleanup_report = remove_old_stitch_and_tear_faces(obj, bm, deform)
    bridge_report = add_weighted_bridge(obj, bm, deform, material_index)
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
        "pivot": pivot_report,
        "cleanup": cleanup_report,
        "bridge": bridge_report,
        "faces_before": before_faces,
        "faces_after": len(obj.data.polygons),
        "vertices_before": before_verts,
        "vertices_after": len(obj.data.vertices),
        "note": "Removed the old overlapping left-shoulder tear sheets, rebuilt a wider skinned stitch from the red shoulder pivot line to the upper-arm root, and kept upper_arm.L starting at the red-line pivot.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
