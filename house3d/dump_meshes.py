"""Dump every IFC-tagged object as triangulated mesh (local coords) + metadata.
blender -b house_model.blend -P dump_meshes.py -- <out_dir> [max_tris_per_object]
"""
import sys, os, json
import bpy, bmesh
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
OUT = argv[0]
MAXT = int(argv[1]) if len(argv) > 1 else 14000
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()

meta, arrays = [], {}
mats = {}
for o in bpy.data.objects:
    if o.type != 'MESH' or not o.get('ifc_class'):
        continue
    me = o.data.copy()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    ntri = len(bm.faces)
    decimated = False
    if ntri > MAXT:
        bm.to_mesh(me)
        bm.free()
        tmp = bpy.data.objects.new('_tmp', me)
        bpy.context.scene.collection.objects.link(tmp)
        md = tmp.modifiers.new('dec', 'DECIMATE')
        md.ratio = max(0.2, MAXT / ntri)
        md.use_collapse_triangulate = True
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        me2 = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
        bpy.data.objects.remove(tmp)
        bm = bmesh.new()
        bm.from_mesh(me2)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bpy.data.meshes.remove(me2)
        decimated = True
    v = np.array([vv.co[:] for vv in bm.verts], dtype=np.float64)
    bm.verts.index_update()
    f = np.array([[vv.index for vv in fc.verts] for fc in bm.faces], dtype=np.int32).reshape(-1, 3)
    mi = np.array([fc.material_index for fc in bm.faces], dtype=np.int32)
    bm.free()
    bpy.data.meshes.remove(me)
    slots = []
    for m in o.data.materials:
        if m is None:
            slots.append(None)
            continue
        slots.append(m.name)
        if m.name not in mats:
            c = list(m.diffuse_color)
            mats[m.name] = dict(name=m.get('ifc_name', m.name), color=c[:3], alpha=float(m.get('ifc_alpha', c[3])),
                                rough=float(m.roughness), metal=float(m.metallic))
    key = f"o{len(meta)}"
    arrays[key + "_v"] = v.astype(np.float32)
    arrays[key + "_f"] = f
    arrays[key + "_m"] = mi
    meta.append(dict(key=key, name=o.name, ifc_class=o['ifc_class'], storey=o['storey'], ptype=o.get('ptype'),
                     desc=o.get('desc'), props=json.loads(o.get('props', '{}')), loc=list(o.location),
                     rot=float(o.rotation_euler.z), slots=slots, tris=int(len(f)), orig_tris=int(ntri),
                     decimated=decimated, collection=o.users_collection[0].name))
np.savez_compressed(os.path.join(OUT, 'meshes.npz'), **arrays)
with open(os.path.join(OUT, 'meshes.json'), 'w') as fh:
    json.dump(dict(objects=meta, materials=mats), fh, ensure_ascii=False, indent=1)
print("DUMPED", len(meta), "objects", sum(m['tris'] for m in meta), "tris")
