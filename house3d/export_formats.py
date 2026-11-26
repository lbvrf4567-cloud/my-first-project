"""Export interchange formats. blender -b house_model.blend -P export_formats.py -- <out_dir>"""
import sys, os
import bpy
import addon_utils

OUT = sys.argv[sys.argv.index('--') + 1]
os.makedirs(OUT, exist_ok=True)
bpy.context.view_layer.update()
# drop render-only helpers (grass emitter, leaf instance) and particle systems
for o in list(bpy.data.objects):
    if o.users_collection and o.users_collection[0].name == '_render_only':
        bpy.data.objects.remove(o)
    elif o.type == 'MESH':
        for md in list(o.modifiers):
            if md.type == 'PARTICLE_SYSTEM':
                o.modifiers.remove(md)

# procedural node materials -> flat PBR values that every exchange format understands
for m in bpy.data.materials:
    if not m.use_nodes:
        continue
    nt = m.node_tree
    col = tuple(m.diffuse_color)
    is_glass = 'Glass' in m.name or 'Szk' in m.get('ifc_name', '')
    is_emit = m.name.startswith('Emission')
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    p = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(p.outputs[0], out.inputs[0])
    p.inputs['Base Color'].default_value = (col[0], col[1], col[2], 1)
    p.inputs['Roughness'].default_value = m.roughness
    p.inputs['Metallic'].default_value = m.metallic
    if is_glass:
        p.inputs['Alpha'].default_value = max(0.15, col[3])
        p.inputs['Roughness'].default_value = 0.0
        m.blend_method = 'BLEND'
    if is_emit:
        p.inputs['Emission Color'].default_value = (col[0], col[1], col[2], 1)
        p.inputs['Emission Strength'].default_value = 3.0

base = os.path.join(OUT, 'house')
bpy.ops.export_scene.gltf(filepath=base + '.glb', export_format='GLB', export_apply=True, export_yup=True,
                          export_extras=True)
print("EXPORTED glb")
bpy.ops.export_scene.fbx(filepath=base + '.fbx', use_custom_props=True, apply_scale_options='FBX_SCALE_ALL',
                         axis_forward='-Z', axis_up='Y', mesh_smooth_type='FACE', path_mode='AUTO')
print("EXPORTED fbx")
bpy.ops.wm.obj_export(filepath=base + '.obj', export_materials=True, forward_axis='Y', up_axis='Z',
                      export_object_groups=False, apply_modifiers=True)
print("EXPORTED obj")
try:
    addon_utils.enable('io_scene_3ds', default_set=True)
    bpy.ops.export_scene.max3ds(filepath=base + '.3ds', axis_forward='Y', axis_up='Z')
    print("EXPORTED 3ds")
except Exception as e:
    print("3DS failed", e)
