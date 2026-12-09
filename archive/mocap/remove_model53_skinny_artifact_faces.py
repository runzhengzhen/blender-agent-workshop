
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path

import bpy
import bmesh


BLEND = Path(_bw_path('mocap/output/blender/model53_rigify_human_metarig.blend'))
OUTPUT_GLB = Path(_bw_path('mocap/output/frontend/models/model53_rigify_human_metarig.glb'))
OUT = Path(_bw_path('mocap/output/blender/model53_skinny_artifact_cleanup_report.json'))
MESH_NAME = "Model53_Mesh"


def face_metrics(face):
    verts = face.verts
    lengths = []
    for index, vert in enumerate(verts):
        other = verts[(index + 1) % len(verts)]
        lengths.append((vert.co - other.co).length)
    longest = max(lengths) if lengths else 0.0
    shortest = min(lengths) if lengths else 0.0
    aspect = longest / max(shortest, 1e-8)
    return longest, shortest, aspect, face.calc_area()


def main():
    if Path(bpy.data.filepath) != BLEND:
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))

    mesh_obj = bpy.data.objects[MESH_NAME]
    mesh = mesh_obj.data

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()

    delete_faces = []
    candidate_samples = []
    for face in bm.faces:
        longest, shortest, aspect, area = face_metrics(face)
        # Remove long, very skinny surface strips. Thresholds are in model-local units.
        if longest > 0.055 and aspect > 10.0 and area < 0.00115:
            delete_faces.append(face)
            if len(candidate_samples) < 20:
                center = face.calc_center_median()
                candidate_samples.append(
                    {
                        "longest_edge": longest,
                        "shortest_edge": shortest,
                        "aspect": aspect,
                        "area": area,
                        "center": [center.x, center.y, center.z],
                    }
                )

    before_faces = len(bm.faces)
    before_verts = len(bm.verts)
    bmesh.ops.delete(bm, geom=delete_faces, context="FACES_ONLY")
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if not vert.link_faces], context="VERTS")
    after_faces = len(bm.faces)
    after_verts = len(bm.verts)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    report = {
        "mesh": mesh_obj.name,
        "faces_before": before_faces,
        "faces_after": after_faces,
        "faces_removed": before_faces - after_faces,
        "vertices_before": before_verts,
        "vertices_after": after_verts,
        "vertices_removed": before_verts - after_verts,
        "candidate_samples": candidate_samples,
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.export_scene.gltf(filepath=str(OUTPUT_GLB), export_format="GLB", export_skins=True, export_animations=True)
    print(json.dumps(report, indent=2))


main()
