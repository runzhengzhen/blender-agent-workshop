"""Write a scene summary for a user-supplied workspace copy of a .blend file."""

import json
from pathlib import Path
import sys
import bpy
import bmesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from blender_workshop.paths import workspace_path

objects = []
for obj in bpy.data.objects:
    item = {"name": obj.name, "type": obj.type}
    if obj.type == "MESH":
        mesh = obj.data
        bm = bmesh.new()
        bm.from_mesh(mesh)
        item.update(vertices=len(mesh.vertices), faces=len(mesh.polygons),
                    nonmanifold_edges=sum(not e.is_manifold for e in bm.edges),
                    materials=[m.name for m in mesh.materials if m])
        bm.free()
    if obj.type == "ARMATURE":
        item["bones"] = [bone.name for bone in obj.data.bones]
    objects.append(item)
output = Path(workspace_path("scene-report.json"))
output.write_text(json.dumps({"blender_version": bpy.app.version_string, "objects": objects},
                             ensure_ascii=False, indent=2) + "\n")
print("SCENE_REPORT " + str(output))
