
# Portable paths added for the open-source edition.
import sys as _bw_sys
from pathlib import Path as _BWPath
_bw_sys.path.insert(0, str(_BWPath(__file__).resolve().parents[3]))
from blender_workshop.paths import workspace_path as _bw_path

import bpy, math, json, sys
from pathlib import Path
from mathutils import Vector

ROOT=Path(_bw_path("landscape"))
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'Morning_Valley_Refined.blend'))
scene=bpy.context.scene

for name,asset,filename in [
    ('grass_medium_01','grass_medium_01','grass_medium_01_alpha_2k.png'),
    ('tree_small_02_leaves','tree_small_02','tree_small_02_leaves_alpha_2k.png'),
    ('fern_02','fern_02','fern_02_alpha_2k.png'),
    ('flower_heliophila','flower_heliophila','flower_heliophila_alpha_2k.png')]:
    mat=bpy.data.materials.get(name)
    if not mat:continue
    nodes=mat.node_tree.nodes;links=mat.node_tree.links
    bs=nodes.get('Principled BSDF')
    alpha=nodes.new('ShaderNodeTexImage');alpha.label='Correct separate CC0 alpha mask'
    alpha.image=bpy.data.images.load(str(ROOT/'assets'/asset/'textures'/filename),check_existing=True)
    alpha.image.colorspace_settings.name='Non-Color'
    links.new(alpha.outputs['Color'],bs.inputs['Alpha'])
    bs.inputs['Subsurface Weight'].default_value=.06
    bs.inputs['Roughness'].default_value=.63

# Scanned mineral soil replaces the original forest-floor image inside the trail.
mat=bpy.data.materials['Meadow • world-scale scan / path blend']
n=mat.node_tree.nodes;l=mat.node_tree.links
trail=n.new('ShaderNodeTexImage');trail.image=bpy.data.images.load(str(ROOT/'assets/trail/rocky_terrain_diff_4k.jpg'))
coord=next(x for x in n if x.bl_idname=='ShaderNodeTexCoord')
l.new(coord.outputs['UV'],trail.inputs['Vector'])
mix=next(x for x in n if x.bl_idname=='ShaderNodeMixRGB' and x.blend_type=='MIX')
l.new(trail.outputs['Color'],mix.inputs[2])

# Lift the low grass across the meadow without changing its irregular placements.
for mat in bpy.data.materials:
    if mat.name.startswith('Live grass /'):
        ramp=mat.node_tree.nodes.get('Color Ramp')
        for e in ramp.color_ramp.elements:
            e.color=tuple(min(.7,c*1.2) for c in e.color[:3])+(1,)

# Three saved cameras; the first stays at the rider's eye level.
hero=bpy.data.objects['01 / rider eye • 2.25 m']
detail=bpy.data.objects['02 / ground detail']
detail.location=(-6,-17,.65)
detail.rotation_euler=(Vector((-7,-8,.35))-detail.location).to_track_quat('-Z','Y').to_euler()
detail.data.lens=44
detail.data.dof.use_dof=True
detail.data.dof.focus_distance=6
detail.data.dof.aperture_fstop=8
scene.camera=hero
scene.render.resolution_x=3840;scene.render.resolution_y=2160
scene.render.resolution_percentage=100
scene.cycles.samples=128
scene.cycles.adaptive_threshold=.018
scene.cycles.transparent_max_bounces=24

# Embed every texture so the deliverable is independent of this computer's paths.
bpy.ops.file.pack_all()
scene.render.filepath=str(ROOT/'renders/03_rider_4k.png')
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'YuanqiMa_Morning_Valley.blend'))
report={
 'stage':'Environment art candidate; not approved as industry-leading or mobile-ready',
 'blend':'YuanqiMa_Morning_Valley.blend',
 'objects':len(scene.objects),
 'unique_mesh_vertices':sum(len(m.vertices) for m in bpy.data.meshes),
 'packed_images':sum(bool(im.packed_file) for im in bpy.data.images),
 'unpacked_file_images':[im.name for im in bpy.data.images if im.source=='FILE' and not im.packed_file],
 'renders':['03_rider_4k.png','04_ground_detail.png','05_valley_overview.png'],
 'known_remaining':['Runtime LOD/texture baking and device performance validation','Animation and wind','Horse asset and rig remain separate work','Artist review of vegetation variety and geological realism']
}
(ROOT/'final_asset_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print('PACKED_SCENE',report,flush=True)
bpy.ops.render.render(write_still=True)
scene.render.resolution_x=1920;scene.render.resolution_y=1080
scene.cycles.samples=96
for camera,filename in [(detail,'04_ground_detail.png'),(bpy.data.objects['03 / valley overview'],'05_valley_overview.png')]:
    scene.camera=camera;scene.render.filepath=str(ROOT/'renders'/filename)
    bpy.ops.render.render(write_still=True)
print('FINISHED_RENDER_SET',flush=True)
