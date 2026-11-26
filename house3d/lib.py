"""Geometry + material helpers for building the house in Blender (bpy).

All dimensions are metres. World axes: X = east, Y = north, Z = up.
Origin = south-west outer corner of the house at finished ground-floor level (+/-0.00).
"""
import bpy, math, json
from mathutils import Matrix, Vector

# ----------------------------------------------------------------------------
# scene scaffolding
# ----------------------------------------------------------------------------
TMP = None
COLL = {}


def reset_scene():
    global TMP
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    TMP = bpy.data.collections.new("_tmp")
    sc.collection.children.link(TMP)


def coll(name):
    if name not in COLL:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
        COLL[name] = c
    return COLL[name]


# ----------------------------------------------------------------------------
# materials
# ----------------------------------------------------------------------------
MATS = {}


def _n(nt, typ, loc=(0, 0), **props):
    n = nt.nodes.new(typ)
    n.location = loc
    for k, v in props.items():
        setattr(n, k, v)
    return n


def _base(name, color, rough=0.5, metal=0.0, ifc_name=None, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    m.diffuse_color = (*color, alpha)
    m.roughness = rough
    m.metallic = metal
    m["ifc_name"] = ifc_name or name
    m["ifc_alpha"] = alpha
    MATS[name] = m
    return m, nt, p


def M(name):
    return MATS[name]


def planar_vec(nt, scale=(1, 1, 1), coord='Object'):
    """Box-projected 2D vector: XY on horizontal faces, YZ on X-facing, XZ on Y-facing."""
    tc = _n(nt, 'ShaderNodeTexCoord', (-1400, 0))
    geo = _n(nt, 'ShaderNodeNewGeometry', (-1400, -300))
    sp = _n(nt, 'ShaderNodeSeparateXYZ', (-1200, 0))
    nt.links.new(tc.outputs[coord], sp.inputs[0])
    sn = _n(nt, 'ShaderNodeSeparateXYZ', (-1200, -300))
    nt.links.new(geo.outputs['Normal'], sn.inputs[0])

    def comb(a, b):
        c = _n(nt, 'ShaderNodeCombineXYZ', (-1000, 0))
        nt.links.new(a, c.inputs[0]); nt.links.new(b, c.inputs[1])
        return c.outputs[0]

    vXY = comb(sp.outputs[0], sp.outputs[1])
    vYZ = comb(sp.outputs[1], sp.outputs[2])
    vXZ = comb(sp.outputs[0], sp.outputs[2])

    def absgt(s):
        a = _n(nt, 'ShaderNodeMath', (-1000, -300), operation='ABSOLUTE')
        nt.links.new(s, a.inputs[0])
        g = _n(nt, 'ShaderNodeMath', (-850, -300), operation='GREATER_THAN')
        nt.links.new(a.outputs[0], g.inputs[0]); g.inputs[1].default_value = 0.5
        return g.outputs[0]

    fx = absgt(sn.outputs[0]); fz = absgt(sn.outputs[2])

    def mixv(f, a, b):
        mx = _n(nt, 'ShaderNodeMix', (-700, 0), data_type='VECTOR')
        nt.links.new(f, mx.inputs[0]); nt.links.new(a, mx.inputs[4]); nt.links.new(b, mx.inputs[5])
        return mx.outputs[1]

    v = mixv(fz, mixv(fx, vXZ, vYZ), vXY)
    mp = _n(nt, 'ShaderNodeMapping', (-550, 0))
    mp.inputs['Scale'].default_value = scale
    nt.links.new(v, mp.inputs[0])
    return mp.outputs[0]


def _bump(nt, p, height_socket, strength=0.2, dist=0.01):
    b = _n(nt, 'ShaderNodeBump', (-200, -500))
    b.inputs['Strength'].default_value = strength
    b.inputs['Distance'].default_value = dist
    nt.links.new(height_socket, b.inputs['Height'])
    nt.links.new(b.outputs[0], p.inputs['Normal'])
    return b


def _noise(nt, vec=None, scale=5.0, detail=4.0, rough=0.5, dist=0.0, loc=(-600, -400)):
    nz = _n(nt, 'ShaderNodeTexNoise', loc)
    nz.inputs['Scale'].default_value = scale
    nz.inputs['Detail'].default_value = detail
    nz.inputs['Roughness'].default_value = rough
    nz.inputs['Distortion'].default_value = dist
    if vec is not None:
        nt.links.new(vec, nz.inputs['Vector'])
    return nz


def _ramp(nt, fac, c1, c2, p1=0.3, p2=0.7, loc=(-300, 200)):
    r = _n(nt, 'ShaderNodeValToRGB', loc)
    r.color_ramp.elements[0].position = p1
    r.color_ramp.elements[0].color = (*c1, 1)
    r.color_ramp.elements[1].position = p2
    r.color_ramp.elements[1].color = (*c2, 1)
    nt.links.new(fac, r.inputs[0])
    return r


def mat_plain(name, color, rough=0.5, metal=0.0, ifc_name=None, bump=0.0, bump_scale=200.0, coat=0.0, sheen=0.0):
    m, nt, p = _base(name, color, rough, metal, ifc_name)
    if coat:
        p.inputs['Coat Weight'].default_value = coat
        p.inputs['Coat Roughness'].default_value = 0.05
    if sheen:
        p.inputs['Sheen Weight'].default_value = sheen
        p.inputs['Sheen Roughness'].default_value = 0.4
    if bump:
        tc = _n(nt, 'ShaderNodeTexCoord', (-900, -400))
        nz = _noise(nt, tc.outputs['Object'], bump_scale, 8, 0.6)
        _bump(nt, p, nz.outputs['Fac'], bump, 0.002)
    return m


def mat_plaster(name, color, ifc_name, scale=60.0, strength=0.08):
    m, nt, p = _base(name, color, 0.92, 0, ifc_name)
    tc = _n(nt, 'ShaderNodeTexCoord', (-900, -400))
    nz = _noise(nt, tc.outputs['Object'], scale, 10, 0.65)
    _bump(nt, p, nz.outputs['Fac'], strength, 0.003)
    # very subtle colour variation
    nz2 = _noise(nt, tc.outputs['Object'], 1.5, 3, 0.5, loc=(-600, 300))
    r = _ramp(nt, nz2.outputs['Fac'], tuple(c * 0.97 for c in color), color, 0.35, 0.65)
    nt.links.new(r.outputs[0], p.inputs['Base Color'])
    return m


def mat_wood(name, c_dark, c_light, ifc_name, rough=0.45, grain_axis='X', scale=1.0, coat=0.0):
    """Solid wood with stretched grain (procedural)."""
    m, nt, p = _base(name, tuple((a + b) / 2 for a, b in zip(c_dark, c_light)), rough, 0, ifc_name)
    tc = _n(nt, 'ShaderNodeTexCoord', (-1200, 0))
    mp = _n(nt, 'ShaderNodeMapping', (-1000, 0))
    st = {'X': (0.15, 6.0, 6.0), 'Y': (6.0, 0.15, 6.0), 'Z': (6.0, 6.0, 0.15)}[grain_axis]
    mp.inputs['Scale'].default_value = tuple(s * scale for s in st)
    nt.links.new(tc.outputs['Object'], mp.inputs[0])
    nz = _noise(nt, mp.outputs[0], 4.0, 12, 0.62, 2.5, loc=(-800, 0))
    wv = _n(nt, 'ShaderNodeTexWave', (-800, 300))
    wv.wave_type = 'RINGS'
    wv.inputs['Scale'].default_value = 0.35
    wv.inputs['Distortion'].default_value = 14.0
    wv.inputs['Detail'].default_value = 4.0
    nt.links.new(mp.outputs[0], wv.inputs['Vector'])
    mx = _n(nt, 'ShaderNodeMix', (-550, 100), data_type='FLOAT')
    mx.inputs[0].default_value = 0.18
    nt.links.new(nz.outputs['Fac'], mx.inputs[2]); nt.links.new(wv.outputs['Fac'], mx.inputs[3])
    r = _ramp(nt, mx.outputs[0], c_dark, c_light, 0.25, 0.75)
    nt.links.new(r.outputs[0], p.inputs['Base Color'])
    _bump(nt, p, mx.outputs[0], 0.05, 0.002)
    if coat:
        p.inputs['Coat Weight'].default_value = coat
        p.inputs['Coat Roughness'].default_value = 0.15
    return m


def mat_planks(name, c_dark, c_light, ifc_name, width=0.19, length=1.8, gap_color=(0.05, 0.035, 0.02),
               rough=0.42, vertical=False, mortar=0.0015):
    """Plank pattern (floors, decking, cladding) via brick texture with box projection."""
    m, nt, p = _base(name, tuple((a + b) / 2 for a, b in zip(c_dark, c_light)), rough, 0, ifc_name)
    vec = planar_vec(nt)
    br = _n(nt, 'ShaderNodeTexBrick', (-300, 0))
    br.offset = 0.5 if not vertical else 0.37
    br.offset_frequency = 1
    br.inputs['Scale'].default_value = 1.0
    br.inputs['Mortar Size'].default_value = mortar
    br.inputs['Mortar Smooth'].default_value = 0.2
    br.inputs['Bias'].default_value = 0.0
    if vertical:
        br.inputs['Brick Width'].default_value = width
        br.inputs['Row Height'].default_value = length
    else:
        br.inputs['Brick Width'].default_value = length
        br.inputs['Row Height'].default_value = width
    br.inputs['Color1'].default_value = (*c_dark, 1)
    br.inputs['Color2'].default_value = (*c_light, 1)
    br.inputs['Mortar'].default_value = (*gap_color, 1)
    nt.links.new(vec, br.inputs['Vector'])
    # grain
    sc = _n(nt, 'ShaderNodeMapping', (-300, -400))
    sc.inputs['Scale'].default_value = (0.6, 25.0, 1.0) if not vertical else (25.0, 0.6, 1.0)
    nt.links.new(vec, sc.inputs[0])
    nz = _noise(nt, sc.outputs[0], 3.0, 10, 0.6, 1.5, loc=(-100, -400))
    gr = _ramp(nt, nz.outputs['Fac'], (0.78, 0.78, 0.78), (1.1, 1.1, 1.1), 0.3, 0.75, loc=(50, -300))
    mul = _n(nt, 'ShaderNodeMix', (200, 0), data_type='RGBA', blend_type='MULTIPLY')
    mul.inputs[0].default_value = 1.0
    nt.links.new(br.outputs['Color'], mul.inputs[6]); nt.links.new(gr.outputs[0], mul.inputs[7])
    nt.links.new(mul.outputs[2], p.inputs['Base Color'])
    # roughness variation
    rr = _ramp(nt, nz.outputs['Fac'], (rough - 0.08,) * 3, (rough + 0.1,) * 3, 0.2, 0.8, loc=(50, -600))
    nt.links.new(rr.outputs[0], p.inputs['Roughness'])
    # bump: mortar groove + grain
    inv = _n(nt, 'ShaderNodeMath', (100, -800), operation='SUBTRACT')
    inv.inputs[0].default_value = 1.0
    nt.links.new(br.outputs['Fac'], inv.inputs[1])
    add = _n(nt, 'ShaderNodeMath', (250, -800), operation='MULTIPLY_ADD')
    nt.links.new(nz.outputs['Fac'], add.inputs[0]); add.inputs[1].default_value = 0.08
    nt.links.new(inv.outputs[0], add.inputs[2])
    _bump(nt, p, add.outputs[0], 0.35, 0.003)
    return m


def mat_tiles(name, c1, c2, ifc_name, w=0.6, h=0.6, grout=(0.55, 0.55, 0.53), rough=0.25, offset=0.0, gsize=0.003):
    m, nt, p = _base(name, c1, rough, 0, ifc_name)
    vec = planar_vec(nt)
    br = _n(nt, 'ShaderNodeTexBrick', (-300, 0))
    br.offset = offset
    br.inputs['Scale'].default_value = 1.0
    br.inputs['Mortar Size'].default_value = gsize
    br.inputs['Brick Width'].default_value = w
    br.inputs['Row Height'].default_value = h
    br.inputs['Color1'].default_value = (*c1, 1)
    br.inputs['Color2'].default_value = (*c2, 1)
    br.inputs['Mortar'].default_value = (*grout, 1)
    nt.links.new(vec, br.inputs['Vector'])
    nz = _noise(nt, vec, 18.0, 6, 0.6, loc=(-300, -400))
    gr = _ramp(nt, nz.outputs['Fac'], (0.93, 0.93, 0.93), (1.05, 1.05, 1.05), 0.3, 0.7, loc=(0, -300))
    mul = _n(nt, 'ShaderNodeMix', (200, 0), data_type='RGBA', blend_type='MULTIPLY')
    mul.inputs[0].default_value = 1.0
    nt.links.new(br.outputs['Color'], mul.inputs[6]); nt.links.new(gr.outputs[0], mul.inputs[7])
    nt.links.new(mul.outputs[2], p.inputs['Base Color'])
    inv = _n(nt, 'ShaderNodeMath', (100, -800), operation='SUBTRACT')
    inv.inputs[0].default_value = 1.0
    nt.links.new(br.outputs['Fac'], inv.inputs[1])
    _bump(nt, p, inv.outputs[0], 0.5, 0.002)
    # grout is rough
    rr = _n(nt, 'ShaderNodeMapRange', (100, -500))
    nt.links.new(br.outputs['Fac'], rr.inputs[0])
    rr.inputs[3].default_value = rough; rr.inputs[4].default_value = 0.9
    nt.links.new(rr.outputs[0], p.inputs['Roughness'])
    return m


def mat_fabric(name, color, ifc_name, scale=500.0, sheen=0.7, rough=0.95, voronoi=False):
    m, nt, p = _base(name, color, rough, 0, ifc_name)
    p.inputs['Sheen Weight'].default_value = sheen
    p.inputs['Sheen Roughness'].default_value = 0.5
    p.inputs['Sheen Tint'].default_value = (1, 1, 1, 1)
    tc = _n(nt, 'ShaderNodeTexCoord', (-900, -400))
    if voronoi:
        vo = _n(nt, 'ShaderNodeTexVoronoi', (-600, -400))
        vo.inputs['Scale'].default_value = scale
        nt.links.new(tc.outputs['Object'], vo.inputs['Vector'])
        h = vo.outputs['Distance']
    else:
        wv = _n(nt, 'ShaderNodeTexWave', (-600, -400))
        wv.inputs['Scale'].default_value = scale
        wv.inputs['Distortion'].default_value = 2.0
        nt.links.new(tc.outputs['Object'], wv.inputs['Vector'])
        h = wv.outputs['Fac']
    _bump(nt, p, h, 0.25, 0.001)
    nz = _noise(nt, tc.outputs['Object'], 8.0, 4, 0.5, loc=(-600, 300))
    r = _ramp(nt, nz.outputs['Fac'], tuple(c * 0.9 for c in color), tuple(min(1, c * 1.06) for c in color), 0.3, 0.7)
    nt.links.new(r.outputs[0], p.inputs['Base Color'])
    return m


def mat_quartz(name, base, vein, ifc_name, rough=0.18):
    m, nt, p = _base(name, base, rough, 0, ifc_name)
    tc = _n(nt, 'ShaderNodeTexCoord', (-1100, 0))
    nz = _noise(nt, tc.outputs['Object'], 2.0, 12, 0.6, 4.0, loc=(-800, 0))
    wv = _n(nt, 'ShaderNodeTexWave', (-600, 0))
    wv.inputs['Scale'].default_value = 1.5
    wv.inputs['Distortion'].default_value = 12
    nt.links.new(nz.outputs['Color'], wv.inputs['Vector'])
    r = _n(nt, 'ShaderNodeValToRGB', (-350, 0))
    r.color_ramp.elements[0].position = 0.0
    r.color_ramp.elements[0].color = (*vein, 1)
    r.color_ramp.elements[1].position = 0.08
    r.color_ramp.elements[1].color = (*base, 1)
    nt.links.new(wv.outputs['Fac'], r.inputs[0])
    nt.links.new(r.outputs[0], p.inputs['Base Color'])
    p.inputs['Coat Weight'].default_value = 0.3
    return m


def mat_glass(name, tint=(0.93, 0.96, 0.95), ifc_name="Szkło", alpha=0.25):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = _n(nt, 'ShaderNodeOutputMaterial', (400, 0))
    mix = _n(nt, 'ShaderNodeMixShader', (200, 0))
    lw = _n(nt, 'ShaderNodeFresnel', (0, 200))
    lw.inputs['IOR'].default_value = 1.52
    tr = _n(nt, 'ShaderNodeBsdfTransparent', (0, 0))
    tr.inputs['Color'].default_value = (*tint, 1)
    gl = _n(nt, 'ShaderNodeBsdfGlossy', (0, -200))
    gl.inputs['Roughness'].default_value = 0.0
    # architectural (thin) glass: reflect only on front faces -> no total internal reflection on exit
    geo = _n(nt, 'ShaderNodeNewGeometry', (-200, 300))
    inv = _n(nt, 'ShaderNodeMath', (-50, 300), operation='SUBTRACT')
    inv.inputs[0].default_value = 1.0
    nt.links.new(geo.outputs['Backfacing'], inv.inputs[1])
    mul = _n(nt, 'ShaderNodeMath', (100, 250), operation='MULTIPLY')
    nt.links.new(lw.outputs[0], mul.inputs[0]); nt.links.new(inv.outputs[0], mul.inputs[1])
    nt.links.new(mul.outputs[0], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(gl.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    m.diffuse_color = (*tint, alpha)
    m.blend_method = 'BLEND'
    m["ifc_name"] = ifc_name
    m["ifc_alpha"] = alpha
    MATS[name] = m
    return m


def mat_emission(name, color=(1.0, 0.78, 0.52), strength=12.0, ifc_name="Źródło światła"):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Emission Color'].default_value = (*color, 1)
    p.inputs['Emission Strength'].default_value = strength
    m.diffuse_color = (*color, 1)
    m["ifc_name"] = ifc_name
    m["ifc_alpha"] = 1.0
    MATS[name] = m
    return m


def mat_translucent(name, color, ifc_name, trans=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = _n(nt, 'ShaderNodeOutputMaterial', (400, 0))
    mix = _n(nt, 'ShaderNodeMixShader', (200, 0))
    mix.inputs[0].default_value = trans
    d = _n(nt, 'ShaderNodeBsdfDiffuse', (0, 100))
    d.inputs['Color'].default_value = (*color, 1)
    t = _n(nt, 'ShaderNodeBsdfTranslucent', (0, -100))
    t.inputs['Color'].default_value = (*color, 1)
    nt.links.new(d.outputs[0], mix.inputs[1]); nt.links.new(t.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    m.diffuse_color = (*color, 1)
    m["ifc_name"] = ifc_name
    m["ifc_alpha"] = 1.0
    MATS[name] = m
    return m


def mat_leaf(name, c1, c2, ifc_name="Roślina"):
    m, nt, p = _base(name, c1, 0.45, 0, ifc_name)
    p.inputs['Subsurface Weight'].default_value = 0.15
    p.inputs['Subsurface Radius'].default_value = (0.2, 0.6, 0.1)
    tc = _n(nt, 'ShaderNodeTexCoord', (-900, 0))
    nz = _noise(nt, tc.outputs['Object'], 6.0, 6, 0.6, loc=(-600, 0))
    r = _ramp(nt, nz.outputs['Fac'], c1, c2, 0.3, 0.7)
    nt.links.new(r.outputs[0], p.inputs['Base Color'])
    return m


def mat_foliage(name, c1, c2, ifc_name="Zieleń"):
    m, nt, p = _base(name, c1, 0.7, 0, ifc_name)
    tc = _n(nt, 'ShaderNodeTexCoord', (-900, 0))
    vo = _n(nt, 'ShaderNodeTexVoronoi', (-600, -300))
    vo.inputs['Scale'].default_value = 45.0
    nt.links.new(tc.outputs['Object'], vo.inputs['Vector'])
    nz = _noise(nt, tc.outputs['Object'], 3.0, 6, 0.6, loc=(-600, 0))
    mx = _n(nt, 'ShaderNodeMix', (-400, 0), data_type='FLOAT')
    mx.inputs[0].default_value = 0.5
    nt.links.new(nz.outputs['Fac'], mx.inputs[2]); nt.links.new(vo.outputs['Distance'], mx.inputs[3])
    r = _ramp(nt, mx.outputs[0], c1, c2, 0.2, 0.8)
    nt.links.new(r.outputs[0], p.inputs['Base Color'])
    _bump(nt, p, vo.outputs['Distance'], 0.8, 0.03)
    return m


def mat_roof(name, color, ifc_name):
    m, nt, p = _base(name, color, 0.42, 0.65, ifc_name)
    tc = _n(nt, 'ShaderNodeTexCoord', (-900, 0))
    nz = _noise(nt, tc.outputs['Object'], 3.0, 4, 0.5, loc=(-600, 0))
    r = _ramp(nt, nz.outputs['Fac'], tuple(c * 0.9 for c in color), tuple(c * 1.1 for c in color), 0.3, 0.7)
    nt.links.new(r.outputs[0], p.inputs['Base Color'])
    rr = _ramp(nt, nz.outputs['Fac'], (0.35,) * 3, (0.5,) * 3, 0.2, 0.8, loc=(-300, -200))
    nt.links.new(rr.outputs[0], p.inputs['Roughness'])
    return m


def mat_grass(name):
    m, nt, p = _base(name, (0.09, 0.16, 0.04), 0.85, 0, "Trawa")
    tc = _n(nt, 'ShaderNodeTexCoord', (-900, 0))
    nz = _noise(nt, tc.outputs['Object'], 0.6, 6, 0.6, loc=(-600, 0))
    nz2 = _noise(nt, tc.outputs['Object'], 120.0, 8, 0.7, loc=(-600, -300))
    mx = _n(nt, 'ShaderNodeMix', (-400, 0), data_type='FLOAT')
    mx.inputs[0].default_value = 0.6
    nt.links.new(nz.outputs['Fac'], mx.inputs[2]); nt.links.new(nz2.outputs['Fac'], mx.inputs[3])
    r = _n(nt, 'ShaderNodeValToRGB', (-200, 0))
    els = r.color_ramp.elements
    els[0].position = 0.3; els[0].color = (0.05, 0.10, 0.02, 1)
    els[1].position = 0.75; els[1].color = (0.20, 0.28, 0.07, 1)
    e = els.new(0.55); e.color = (0.11, 0.19, 0.04, 1)
    nt.links.new(mx.outputs[0], r.inputs[0])
    nt.links.new(r.outputs[0], p.inputs['Base Color'])
    _bump(nt, p, nz2.outputs['Fac'], 0.9, 0.02)
    return m


def mat_gravel(name):
    m, nt, p = _base(name, (0.42, 0.40, 0.37), 0.8, 0, "Żwir")
    tc = _n(nt, 'ShaderNodeTexCoord', (-900, 0))
    vo = _n(nt, 'ShaderNodeTexVoronoi', (-600, 0))
    vo.inputs['Scale'].default_value = 90.0
    nt.links.new(tc.outputs['Object'], vo.inputs['Vector'])
    r = _n(nt, 'ShaderNodeValToRGB', (-300, 0))
    r.color_ramp.elements[0].color = (0.25, 0.24, 0.22, 1)
    r.color_ramp.elements[1].color = (0.62, 0.6, 0.56, 1)
    nt.links.new(vo.outputs['Color'], r.inputs[0])
    nt.links.new(r.outputs[0], p.inputs['Base Color'])
    _bump(nt, p, vo.outputs['Distance'], 1.0, 0.01)
    return m


# ----------------------------------------------------------------------------
# primitive temp objects (local coordinates of the element being built)
# ----------------------------------------------------------------------------
def new_obj(name, verts, faces, m=None, smooth=False, mtx=None):
    me = bpy.data.meshes.new(name)
    if mtx is not None:
        verts = [tuple(mtx @ Vector(v)) for v in verts]
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    TMP.objects.link(o)
    if m:
        o.data.materials.append(M(m) if isinstance(m, str) else m)
    o["smooth"] = bool(smooth)
    return o


def mods(o, bev=0.0, seg=2, sub=0, bev_angle=40):
    if bev > 0:
        b = o.modifiers.new('bv', 'BEVEL')
        b.width = bev
        b.segments = seg
        b.limit_method = 'ANGLE'
        b.angle_limit = math.radians(bev_angle)
        o["smooth"] = True
    if sub > 0:
        s = o.modifiers.new('ss', 'SUBSURF')
        s.levels = sub
        s.render_levels = sub
        o["smooth"] = True
    return o


def box(x0, y0, z0, x1, y1, z1, m, bev=0.0, seg=2, sub=0, mtx=None):
    x0, x1 = min(x0, x1), max(x0, x1)
    y0, y1 = min(y0, y1), max(y0, y1)
    z0, z1 = min(z0, z1), max(z0, z1)
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    o = new_obj('box', v, f, m, mtx=mtx)
    return mods(o, bev, seg, sub)


def boxc(cx, cy, cz, sx, sy, sz, m, **kw):
    return box(cx - sx / 2, cy - sy / 2, cz - sz / 2, cx + sx / 2, cy + sy / 2, cz + sz / 2, m, **kw)


def _poly_area(pts):
    a = 0
    for i in range(len(pts)):
        x0, y0 = pts[i]; x1, y1 = pts[(i + 1) % len(pts)]
        a += x0 * y1 - x1 * y0
    return a / 2


def prism(pts, a0, a1, m, plane='XY', bev=0.0, seg=2, mtx=None):
    """Extrude 2D polygon. plane XY: pts=(x,y) along z[a0,a1]; YZ: pts=(y,z) along x; XZ: pts=(x,z) along y."""
    if _poly_area(pts) < 0:
        pts = list(reversed(pts))
    n = len(pts)

    def P(u, v, w):
        if plane == 'XY':
            return (u, v, w)
        if plane == 'YZ':
            return (w, u, v)
        if plane == 'XZ':
            return (u, w, v)

    verts = [P(u, v, a0) for u, v in pts] + [P(u, v, a1) for u, v in pts]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    if plane == 'XZ':  # handedness flip
        faces = [tuple(reversed(f)) for f in faces]
    o = new_obj('prism', verts, faces, m, mtx=mtx)
    return mods(o, bev, seg)


def cyl(cx, cy, z0, z1, r, m, n=32, r1=None, mtx=None, cap=True, bev=0.0, seg=2, axis='Z'):
    r1 = r if r1 is None else r1
    verts = []
    for k, (z, rr) in enumerate(((z0, r), (z1, r1))):
        for i in range(n):
            a = 2 * math.pi * i / n
            verts.append((cx + rr * math.cos(a), cy + rr * math.sin(a), z))
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    if cap:
        faces.append(tuple(range(n - 1, -1, -1)))
        faces.append(tuple(range(n, 2 * n)))
    if axis != 'Z':
        # rotate about the start point
        R = Matrix.Rotation(math.radians(90), 4, 'Y' if axis == 'X' else 'X')
        if axis == 'Y':
            R = Matrix.Rotation(math.radians(-90), 4, 'X')
        c = Vector((cx, cy, z0))
        verts = [tuple(c + R @ (Vector(v) - c)) for v in verts]
    o = new_obj('cyl', verts, faces, m, smooth=True, mtx=mtx)
    o["smooth"] = True
    return mods(o, bev, seg)


def sphere(cx, cy, cz, rx, ry, rz, m, seg=32, rings=16, zmin=None, mtx=None, sub=0):
    verts = [(cx, cy, cz - rz)]
    faces = []
    for r in range(1, rings):
        th = math.pi * r / rings - math.pi / 2
        for s in range(seg):
            ph = 2 * math.pi * s / seg
            z = cz + rz * math.sin(th)
            if zmin is not None:
                z = max(z, zmin)
            verts.append((cx + rx * math.cos(th) * math.cos(ph), cy + ry * math.cos(th) * math.sin(ph), z))
    verts.append((cx, cy, cz + rz))
    top = len(verts) - 1
    for s in range(seg):
        faces.append((0, 1 + (s + 1) % seg, 1 + s))
    for r in range(rings - 2):
        for s in range(seg):
            a = 1 + r * seg + s
            b = 1 + r * seg + (s + 1) % seg
            faces.append((a, b, b + seg, a + seg))
    base = 1 + (rings - 2) * seg
    for s in range(seg):
        faces.append((base + s, base + (s + 1) % seg, top))
    if zmin is not None:
        verts[0] = (cx, cy, max(cz - rz, zmin))
    o = new_obj('sph', verts, faces, m, smooth=True, mtx=mtx)
    o["smooth"] = True
    return mods(o, 0, 2, sub)


def torus(cx, cy, cz, R, r, m, n=48, k=12, mtx=None):
    verts, faces = [], []
    for i in range(n):
        a = 2 * math.pi * i / n
        for j in range(k):
            b = 2 * math.pi * j / k
            verts.append((cx + (R + r * math.cos(b)) * math.cos(a), cy + (R + r * math.cos(b)) * math.sin(a),
                          cz + r * math.sin(b)))
    for i in range(n):
        for j in range(k):
            a = i * k + j
            b = i * k + (j + 1) % k
            c = ((i + 1) % n) * k + (j + 1) % k
            d = ((i + 1) % n) * k + j
            faces.append((a, d, c, b))
    o = new_obj('tor', verts, faces, m, smooth=True, mtx=mtx)
    o["smooth"] = True
    return o


def tube(points, r, m, res=3, caps=True):
    cu = bpy.data.curves.new('tube', 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = r
    cu.bevel_resolution = res
    cu.use_fill_caps = caps
    sp = cu.splines.new('POLY')
    sp.points.add(len(points) - 1)
    for i, p in enumerate(points):
        sp.points[i].co = (*p, 1)
    o = bpy.data.objects.new('tube', cu)
    TMP.objects.link(o)
    o.data.materials.append(M(m))
    o["smooth"] = True
    return o


def smooth_curve(points, r, m, res=3, steps=8):
    """Bezier-smoothed tube through points."""
    cu = bpy.data.curves.new('tube', 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = r
    cu.bevel_resolution = res
    cu.use_fill_caps = True
    cu.resolution_u = steps
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(len(points) - 1)
    for i, p in enumerate(points):
        bp = sp.bezier_points[i]
        bp.co = p
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'
    o = bpy.data.objects.new('tube', cu)
    TMP.objects.link(o)
    o.data.materials.append(M(m))
    o["smooth"] = True
    return o


def cut(o, *cutters):
    for c in cutters:
        md = o.modifiers.new('bool', 'BOOLEAN')
        md.operation = 'DIFFERENCE'
        md.solver = 'EXACT'
        md.object = c
        c.hide_render = True
        c.hide_viewport = True
        c["cutter"] = True
    # keep bevels after booleans
    for md in list(o.modifiers):
        if md.type in ('BEVEL', 'SUBSURF'):
            mt = md.type
            idx = list(o.modifiers).index(md)
            o.modifiers.move(idx, len(o.modifiers) - 1)
    return o


def displace(o, strength=0.02, scale=0.3, tex='CLOUDS', sub=2):
    if sub:
        s = o.modifiers.new('ss', 'SUBSURF')
        s.levels = sub; s.render_levels = sub
    t = bpy.data.textures.new('dt', tex)
    if tex == 'CLOUDS':
        t.noise_scale = scale
    d = o.modifiers.new('disp', 'DISPLACE')
    d.texture = t
    d.strength = strength
    d.texture_coords = 'GLOBAL'
    o["smooth"] = True
    return o


def assign_faces(o, fn, mats):
    """Re-assign per-face materials: fn(center, normal) -> index into mats."""
    me = o.data
    me.materials.clear()
    for mm in mats:
        me.materials.append(M(mm))
    for p in me.polygons:
        p.material_index = fn(p.center, p.normal)


# ----------------------------------------------------------------------------
# element = one final Blender object (= one IFC product)
# ----------------------------------------------------------------------------
ELEMENTS = []


class El:
    def __init__(self, name, ifc_class, storey, origin=(0, 0, 0), rot=0.0, ptype=None, coll_name=None,
                 props=None, desc=None, auto_smooth=35):
        self.name = name
        self.ifc_class = ifc_class
        self.storey = storey
        self.origin = Vector(origin)
        self.rot = rot
        self.ptype = ptype
        self.parts = []
        self.coll = coll_name or storey
        self.props = props or {}
        self.desc = desc
        self.auto_smooth = auto_smooth

    def add(self, o):
        self.parts.append(o)
        return o

    def __iadd__(self, o):
        if isinstance(o, (list, tuple)):
            for x in o:
                self.parts.append(x)
        else:
            self.parts.append(o)
        return self

    def finish(self):
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        verts, faces, fmat, fsm = [], [], [], []
        mats = []
        for o in self.parts:
            if o.get("cutter"):
                continue
            ev = o.evaluated_get(dg)
            me = bpy.data.meshes.new_from_object(ev)
            me.transform(o.matrix_world)
            slot_map = []
            for ms in (o.data.materials if hasattr(o.data, 'materials') else []):
                if ms is None:
                    slot_map.append(0)
                    continue
                if ms not in mats:
                    mats.append(ms)
                slot_map.append(mats.index(ms))
            if not slot_map:
                slot_map = [0]
            base = len(verts)
            verts.extend([tuple(v.co) for v in me.vertices])
            sm = bool(o.get("smooth", False))
            for p in me.polygons:
                faces.append(tuple(base + i for i in p.vertices))
                mi = p.material_index if p.material_index < len(slot_map) else 0
                fmat.append(slot_map[mi])
                fsm.append(sm)
            bpy.data.meshes.remove(me)
        # parts are authored directly in the element's local coordinates
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(verts, [], faces)
        for mm in mats:
            me.materials.append(mm)
        if faces:
            me.polygons.foreach_set('material_index', fmat)
            me.polygons.foreach_set('use_smooth', fsm)
        me.use_auto_smooth = True
        me.auto_smooth_angle = math.radians(self.auto_smooth)
        me.validate()
        me.update()
        ob = bpy.data.objects.new(self.name, me)
        coll(self.coll).objects.link(ob)
        ob.location = self.origin
        ob.rotation_euler = (0.0, 0.0, self.rot)
        ob["ifc_class"] = self.ifc_class
        ob["storey"] = self.storey
        if self.ptype:
            ob["ptype"] = self.ptype
        if self.desc:
            ob["desc"] = self.desc
        ob["props"] = json.dumps(self.props, ensure_ascii=False)
        # cleanup temp
        for o in self.parts:
            data = o.data
            bpy.data.objects.remove(o)
            if isinstance(data, bpy.types.Mesh) and data.users == 0:
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Curve) and data.users == 0:
                bpy.data.curves.remove(data)
        self.parts = []
        ELEMENTS.append(ob)
        return ob


def frame(origin, rot):
    return Matrix.Translation(Vector(origin)) @ Matrix.Rotation(rot, 4, 'Z')


def face_dir(fx, fy):
    """Rotation so that local -Y (front) faces world direction (fx, fy)."""
    return math.atan2(fx, -fy)
