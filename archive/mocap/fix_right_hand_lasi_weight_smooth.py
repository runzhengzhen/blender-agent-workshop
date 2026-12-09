
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[2]))
from blender_workshop.paths import workspace_path as _bw_path

import json
from pathlib import Path
import bpy

ROOT = Path(_bw_path('mocap'))
BLEND = ROOT / "output/blender/model53_rigify_human_metarig.blend"
BACKUP = ROOT / "output/blender/model53_rigify_human_metarig.before_lasi_weight_smooth.blend"
OUT = ROOT / "output/blender/lasi_weight_smooth_report.json"
ARM = "Model53_Rigify_Human_Metarig"
MESH = "Model53_Mesh"

# right shoulder/armpit -> forearm transition band, rest (object) space.
# arm bones live at x~0.15-0.28, y~0.47-0.71; spine intrudes to x~0.30,y~0.70.
BAND = {"xmin": 0.10, "xmax": 0.34, "ymin": 0.33, "ymax": 0.75,
        "zmin": -0.12, "zmax": 0.25}
SMOOTH_GROUPS = ["spine", "spine.002", "spine.003", "shoulder.R",
                 "upper_arm.R", "forearm.R", "hand.R"]
SMOOTH_FACTOR = 0.5
SMOOTH_REPEAT = 14


def in_band(co):
    return (BAND["xmin"] <= co.x <= BAND["xmax"]
            and BAND["ymin"] <= co.y <= BAND["ymax"]
            and BAND["zmin"] <= co.z <= BAND["zmax"])


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    bpy.ops.wm.save_as_mainfile(filepath=str(BACKUP), copy=True)

    mesh = bpy.data.objects[MESH]
    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = mesh

    # select band verts in object mode
    bpy.ops.object.mode_set(mode="OBJECT")
    sel = 0
    for v in mesh.data.vertices:
        hit = in_band(v.co)
        v.select = hit
        if hit:
            sel += 1

    # ensure auto-normalize so weights stay summed to 1
    mesh.data.use_paint_mask_vertex = True

    # smooth each group's weights across selected band verts
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="VERT")
    bpy.ops.object.mode_set(mode="OBJECT")  # keep edit selection synced

    done = []
    for gname in SMOOTH_GROUPS:
        vg = mesh.vertex_groups.get(gname)
        if not vg:
            continue
        mesh.vertex_groups.active_index = vg.index
        bpy.ops.object.mode_set(mode="EDIT")
        try:
            bpy.ops.object.vertex_group_smooth(
                group_select_mode="ACTIVE",
                factor=SMOOTH_FACTOR,
                repeat=SMOOTH_REPEAT,
                expand=0.0,
            )
            done.append(gname)
        except Exception as exc:  # noqa
            done.append(f"{gname}:ERR:{exc}")
        bpy.ops.object.mode_set(mode="OBJECT")

    # normalize all deform weights on the selected verts
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL",
                                                   lock_active=False)
    except Exception as exc:  # noqa
        done.append(f"normalize:ERR:{exc}")
    bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.wm.save_mainfile()

    report = {"band": BAND, "selected_verts": sel,
              "smoothed_groups": done, "factor": SMOOTH_FACTOR,
              "repeat": SMOOTH_REPEAT, "backup": str(BACKUP)}
    OUT.write_text(json.dumps(report, indent=2))
    print("SELECTED", sel, "GROUPS", done)


main()
