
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
from mathutils.kdtree import KDTree


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
BACKUP = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.before_left_socket_right_ring_rebuild.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
FRONTEND_GLB = Path(_bw_path('mocap/cat-mocap-real-model/public/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_left_socket_right_ring_rebuild_report.json'))

MESH_NAME = "Model53_Mesh"
SOURCE_MATERIAL = "Material.001"
RIGHT_GROUPS = {"shoulder.R", "upper_arm.R", "forearm.R", "hand.R"}
LEFT_GROUPS = {"shoulder.L", "upper_arm.L", "forearm.L", "hand.L"}
TORSO_GROUPS = {"spine.001", "spine.002", "spine.003"}
GROUP_MIRROR = {
    "shoulder.R": "shoulder.L",
    "upper_arm.R": "upper_arm.L",
    "forearm.R": "forearm.L",
    "hand.R": "hand.L",
}


def face_center(face):
    center = face.verts[0].co * 0.0
    for vert in face.verts:
        center += vert.co
    return center / len(face.verts)


def group_indices(obj, names):
    return {group.index for group in obj.vertex_groups if group.name in names}


def material_index(obj, name):
    for index, material in enumerate(obj.data.materials):
        if material and material.name == name:
            return index
    raise RuntimeError(f"Missing material: {name}")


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


def collect_right_ring_faces(obj, bm, deform):
    right_indices = group_indices(obj, RIGHT_GROUPS)
    torso_indices = group_indices(obj, TORSO_GROUPS)
    faces = []
    for face in bm.faces:
        center = face_center(face)
        if not (0.062 <= center.x <= 0.185 and 0.548 <= center.y <= 0.748 and 0.035 <= center.z <= 0.205):
            continue
        longest, aspect = edge_stats(face)
        if longest > 0.008 or aspect > 7.5 or face.calc_area() < 0.0000007:
            continue
        right = face_group_average(face, deform, right_indices)
        torso = face_group_average(face, deform, torso_indices)
        # Shoulder socket ring: include mixed right-arm/torso transition and the
        # upper-arm root, but skip far forearm/hand shells.
        if right >= 0.16 or (right >= 0.04 and torso >= 0.08):
            faces.append(face)
    return faces


def collect_left_bad_patch_faces(bm):
    selected = []
    for face in bm.faces:
        center = face_center(face)
        if not (-0.185 <= center.x <= -0.058 and 0.545 <= center.y <= 0.755 and 0.025 <= center.z <= 0.225):
            continue
        longest, aspect = edge_stats(face)
        area = face.calc_area()
        # Current failed stitch planes are large, sparse triangles/quads. The
        # original fur mesh in this region is dense and has much smaller faces.
        if area >= 0.00008 or longest >= 0.026 or aspect >= 22.0:
            selected.append(face)
    return selected


def mirror_weights_to_left(obj, bm, verts):
    deform = bm.verts.layers.deform.verify()
    index_to_group = {group.index: group.name for group in obj.vertex_groups}
    group_to_index = {group.name: group.index for group in obj.vertex_groups}
    for vert in verts:
        original = dict(vert[deform])
        vert[deform].clear()
        for group_index, weight in original.items():
            name = index_to_group.get(group_index)
            if not name:
                continue
            target_name = GROUP_MIRROR.get(name, name)
            target_index = group_to_index.get(target_name)
            if target_index is not None:
                vert[deform][target_index] = weight


def build_left_uv_sampler(mesh, material_index_value, uv_layer):
    samples = []
    for poly in mesh.polygons:
        if poly.material_index != material_index_value:
            continue
        center = poly.center
        if not (-0.24 <= center.x <= -0.045 and 0.52 <= center.y <= 0.78 and -0.02 <= center.z <= 0.26):
            continue
        for loop_index in poly.loop_indices:
            loop = mesh.loops[loop_index]
            co = mesh.vertices[loop.vertex_index].co
            samples.append((co.copy(), uv_layer.data[loop_index].uv.copy()))
    kd = KDTree(len(samples))
    for index, (co, _uv) in enumerate(samples):
        kd.insert(co, index)
    kd.balance()
    return samples, kd


def transfer_uvs(mesh, face_indices, samples, kd, uv_layer):
    max_distance = 0.0
    loops = 0
    for face_index in face_indices:
        poly = mesh.polygons[face_index]
        for loop_index in poly.loop_indices:
            loop = mesh.loops[loop_index]
            co = mesh.vertices[loop.vertex_index].co
            _co, sample_index, distance = kd.find(co)
            uv_layer.data[loop_index].uv = samples[sample_index][1]
            max_distance = max(max_distance, distance)
            loops += 1
    return {"patched_loops": loops, "max_uv_sample_distance": round(max_distance, 6)}


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    if not BACKUP.exists():
        shutil.copy2(BLEND, BACKUP)

    obj = bpy.data.objects[MESH_NAME]
    material = material_index(obj, SOURCE_MATERIAL)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    deform = bm.verts.layers.deform.verify()

    right_faces = collect_right_ring_faces(obj, bm, deform)
    bad_left_faces = collect_left_bad_patch_faces(bm)
    source_geom = set()
    for face in right_faces:
        source_geom.add(face)
        source_geom.update(face.verts)
        source_geom.update(face.edges)

    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    duplicate = bmesh.ops.duplicate(bm, geom=list(source_geom))
    duplicate_verts = [item for item in duplicate["geom"] if isinstance(item, bmesh.types.BMVert)]
    duplicate_faces = [item for item in duplicate["geom"] if isinstance(item, bmesh.types.BMFace)]

    for vert in duplicate_verts:
        vert.co.x = -vert.co.x
        # Pull the mirrored ring slightly toward the red shoulder line and
        # forward so it covers the old broken pocket without shortening the arm.
        if vert.co.x < -0.055:
            vert.co.x -= 0.004
            vert.co.z += 0.004
    for face in duplicate_faces:
        face.normal_flip()
        face.smooth = True
        face.material_index = material
    mirror_weights_to_left(obj, bm, duplicate_verts)

    bmesh.ops.delete(bm, geom=bad_left_faces, context="FACES")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    # Newly duplicated faces are appended before the deletion result is written
    # back; after deletion they are still at the end minus the deleted old faces.
    added_count = len(duplicate_faces)
    added_face_indices = range(max(0, len(obj.data.polygons) - added_count), len(obj.data.polygons))
    uv_layer = obj.data.uv_layers.active
    samples, kd = build_left_uv_sampler(obj.data, material, uv_layer)
    uv_report = transfer_uvs(obj.data, added_face_indices, samples, kd, uv_layer)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)

    report = {
        "backup": str(BACKUP),
        "right_ring_source_faces": len(right_faces),
        "mirrored_faces_added": len(duplicate_faces),
        "mirrored_vertices_added": len(duplicate_verts),
        "bad_left_patch_faces_removed": len(bad_left_faces),
        "uv": uv_report,
        "faces_before": before_faces,
        "faces_after": len(obj.data.polygons),
        "vertices_before": before_verts,
        "vertices_after": len(obj.data.vertices),
        "note": "Rebuilt the left shoulder socket using a narrow mirrored right shoulder/upper-arm ring, with left-side fur UV transfer and mirrored left-arm weights.",
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    shutil.copy2(OUTPUT_GLB, FRONTEND_GLB)
    print(json.dumps(report, indent=2))


main()
