"""Main build script:  blender -b -P build.py -- <out_dir>"""
import sys, os, json, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
import lib
from lib import *
import arch
from arch import *
import furn
from furn import *

OUT = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else '/tmp/house_out'
os.makedirs(OUT, exist_ok=True)

reset_scene()


# ----------------------------------------------------------------------------
def materials():
    mat_plaster('Plaster_White', (0.86, 0.85, 0.82), "Tynk / farba biała (wnętrza)")
    mat_plaster('Render_Facade', (0.80, 0.79, 0.76), "Tynk elewacyjny biały", scale=25, strength=0.25)
    mat_planks('Timber_Cladding', (0.30, 0.20, 0.12), (0.40, 0.28, 0.17), "Elewacja – deska modrzewiowa pionowa",
               width=0.145, length=3.0, gap_color=(0.02, 0.015, 0.01), rough=0.7, vertical=True, mortar=0.006)
    mat_planks('Oak_Floor', (0.42, 0.28, 0.15), (0.56, 0.39, 0.22), "Podłoga – deska dębowa olejowana",
               width=0.19, length=1.9, rough=0.38)
    mat_planks('Deck_Wood', (0.24, 0.15, 0.08), (0.33, 0.21, 0.12), "Taras – deska termojesion",
               width=0.14, length=3.2, gap_color=(0.01, 0.01, 0.01), rough=0.6, mortar=0.008)
    mat_tiles('Tile_Floor', (0.36, 0.35, 0.33), (0.39, 0.38, 0.36), "Płytki gresowe 60x60 grafitowo-szare",
              w=0.6, h=0.6, grout=(0.25, 0.25, 0.24), rough=0.45)
    mat_tiles('Tile_Bath_Wall', (0.80, 0.79, 0.76), (0.83, 0.82, 0.79), "Płytki ścienne 30x60 białe satyna",
              w=0.6, h=0.3, grout=(0.7, 0.7, 0.68), rough=0.2, offset=0.0, gsize=0.002)
    mat_wood('Oak_Furniture', (0.38, 0.25, 0.14), (0.60, 0.43, 0.26), "Dąb lity (meble)", rough=0.45)
    mat_wood('Oak_Stair', (0.36, 0.23, 0.12), (0.55, 0.38, 0.21), "Dąb (stopnie, poręcze)", rough=0.4)
    mat_wood('Oak_Beam', (0.33, 0.22, 0.12), (0.50, 0.35, 0.20), "Dąb (jętki)", rough=0.6, grain_axis='Y')
    mat_wood('Oak_Door', (0.30, 0.19, 0.10), (0.46, 0.31, 0.17), "Drzwi wejściowe – dąb", rough=0.4, grain_axis='Z')
    mat_roof('Metal_Roof', (0.055, 0.058, 0.062), "Blacha na rąbek stojący RAL 7016")
    mat_plain('Soffit', (0.07, 0.072, 0.075), 0.5, 0.3, "Podbitka / obróbki RAL 7016")
    mat_plain('Frame_Anthracite', (0.045, 0.048, 0.052), 0.38, 0.4, "Profile okienne aluminium RAL 7016")
    mat_plain('Concrete', (0.45, 0.44, 0.42), 0.85, 0, "Beton", bump=0.3, bump_scale=80)
    mat_plain('Concrete_Plinth', (0.17, 0.17, 0.17), 0.8, 0, "Cokół – tynk mozaikowy grafit", bump=0.3, bump_scale=150)
    mat_plain('Stone_Sill', (0.30, 0.30, 0.29), 0.3, 0, "Parapet / próg – kwarc grafit", coat=0.2)
    mat_glass('Glass_Window', (0.95, 0.975, 0.97), "Szyba zespolona 3-szybowa")
    mat_glass('Glass_Railing', (0.95, 0.98, 0.97), "Szkło bezpieczne VSG 2x6 mm", alpha=0.3)
    mat_glass('Glass_Bottle', (0.55, 0.75, 0.60), "Szkło", alpha=0.5)
    mat_plain('Mirror', (0.95, 0.95, 0.95), 0.02, 1.0, "Lustro")
    mat_plain('Glass_Black', (0.01, 0.01, 0.012), 0.05, 0.0, "Szkło czarne", coat=1.0)
    mat_plain('Screen', (0.02, 0.025, 0.04), 0.1, 0.0, "Wyświetlacz", coat=1.0)
    mat_plain('Print_Grey', (0.2, 0.2, 0.2), 0.5, 0, "Nadruk")
    mat_plain('Aluminium', (0.70, 0.70, 0.71), 0.3, 1.0, "Aluminium")
    mat_plain('Steel_Brushed', (0.65, 0.65, 0.64), 0.28, 1.0, "Stal nierdzewna szczotkowana")
    mat_plain('Chrome', (0.85, 0.85, 0.85), 0.06, 1.0, "Chrom")
    mat_plain('Brass', (0.75, 0.55, 0.28), 0.25, 1.0, "Mosiądz")
    mat_plain('Copper', (0.75, 0.40, 0.25), 0.3, 1.0, "Miedź")
    mat_plain('Duct', (0.6, 0.6, 0.6), 0.35, 1.0, "Kanał wentylacyjny ocynk")
    mat_plain('Black_Metal', (0.025, 0.025, 0.025), 0.45, 0.7, "Stal malowana czarny mat")
    mat_plain('Paint_Black', (0.03, 0.03, 0.03), 0.55, 0.2, "Lakier czarny mat")
    mat_plain('Door_White', (0.84, 0.84, 0.82), 0.35, 0, "Drzwi wewnętrzne – lakier biały satyna")
    mat_plain('Carcass_White', (0.82, 0.82, 0.80), 0.4, 0, "Płyta meblowa biała")
    mat_plain('Kitchen_Front', (0.29, 0.34, 0.29), 0.55, 0, "Fronty kuchenne – lakier szałwiowy mat")
    mat_plain('Wardrobe_Front', (0.80, 0.79, 0.75), 0.5, 0, "Fronty szaf – lakier kremowy mat")
    mat_quartz('Quartz_White', (0.86, 0.85, 0.82), (0.55, 0.54, 0.52), "Konglomerat kwarcowy biały")
    mat_plain('Ceramic_White', (0.90, 0.90, 0.89), 0.08, 0, "Ceramika sanitarna biała", coat=0.6)
    mat_plain('Ceramic_Sand', (0.62, 0.55, 0.46), 0.5, 0, "Ceramika piaskowa", bump=0.1, bump_scale=300)
    mat_plain('Terracotta', (0.50, 0.26, 0.15), 0.75, 0, "Donica terakota", bump=0.2, bump_scale=200)
    mat_plain('Soil', (0.07, 0.05, 0.035), 0.95, 0, "Ziemia", bump=0.8, bump_scale=300)
    mat_plain('Bark', (0.15, 0.10, 0.06), 0.8, 0, "Kora")
    mat_leaf('Leaf', (0.035, 0.10, 0.02), (0.08, 0.20, 0.04))
    mat_foliage('Foliage', (0.03, 0.08, 0.015), (0.10, 0.20, 0.04))
    mat_foliage('Foliage_Hedge', (0.02, 0.06, 0.012), (0.06, 0.14, 0.03), "Żywopłot")
    mat_plain('Plastic_White', (0.85, 0.85, 0.84), 0.3, 0, "Tworzywo białe")
    mat_plain('Flush_Plate', (0.06, 0.06, 0.06), 0.3, 0.5, "Przycisk spłukujący")
    mat_plain('Fruit_Orange', (0.8, 0.30, 0.03), 0.35, 0, "Owoce")
    mat_plain('Basket', (0.45, 0.33, 0.18), 0.85, 0, "Kosz pleciony", bump=0.6, bump_scale=120)
    mat_fabric('Fabric_Sofa', (0.62, 0.59, 0.54), "Tkanina bouclé jasna", scale=350, voronoi=True)
    mat_fabric('Fabric_Chair', (0.40, 0.33, 0.26), "Tkanina tapicerska karmel", scale=600)
    mat_fabric('Fabric_Bed', (0.48, 0.47, 0.44), "Tkanina tapicerska szara", scale=500)
    mat_fabric('Fabric_Terracotta', (0.42, 0.17, 0.09), "Tkanina terakota", scale=500)
    mat_fabric('Fabric_Olive', (0.22, 0.24, 0.14), "Tkanina oliwkowa", scale=500)
    mat_fabric('Fabric_Coat1', (0.10, 0.11, 0.13), "Płaszcz granat", scale=600)
    mat_fabric('Fabric_Coat2', (0.45, 0.36, 0.25), "Płaszcz camel", scale=600)
    mat_fabric('Linen_Natural', (0.66, 0.60, 0.50), "Len naturalny", scale=700)
    mat_fabric('Linen_White', (0.82, 0.81, 0.78), "Pościel lniana biała", scale=800, sheen=0.4)
    mat_fabric('Wool_Throw', (0.55, 0.50, 0.42), "Pled wełniany", scale=150)
    mat_fabric('Wool_Rug', (0.60, 0.56, 0.48), "Dywan wełniany", scale=250, voronoi=True)
    mat_fabric('Wool_Rug2', (0.40, 0.38, 0.34), "Dywan wełniany szary", scale=250, voronoi=True)
    mat_translucent('Lampshade', (0.85, 0.78, 0.65), "Abażur lniany", 0.45)
    mat_translucent('Curtain', (0.88, 0.86, 0.80), "Zasłona lniana", 0.55)
    mat_emission('Emission_Warm', (1.0, 0.72, 0.45), 18.0)
    mat_emission('Emission_LED', (1.0, 0.80, 0.58), 6.0)
    mat_emission('Emission_Downlight', (1.0, 0.82, 0.62), 4.0)
    rr = random.Random(3)
    book_cols = [(0.55, 0.12, 0.08), (0.10, 0.18, 0.30), (0.75, 0.70, 0.60), (0.20, 0.30, 0.20), (0.80, 0.55, 0.20),
                 (0.12, 0.12, 0.12), (0.45, 0.40, 0.35), (0.65, 0.35, 0.30)]
    for i, c in enumerate(book_cols):
        mat_plain(f'Book_{i + 1}', c, 0.55, 0, "Książki")
    mat_grass('Grass')
    mat_translucent('Leaf_Tree', (0.09, 0.19, 0.035), "Liście", 0.35)
    gb = mat_plain('Grass_Blade', (0.10, 0.20, 0.04), 0.6, 0, "Trawa (źdźbła)")
    nt = gb.node_tree
    hi = nt.nodes.new('ShaderNodeHairInfo')
    rmp = nt.nodes.new('ShaderNodeValToRGB')
    e = rmp.color_ramp.elements
    e[0].position = 0.0; e[0].color = (0.05, 0.11, 0.02, 1)
    e[1].position = 1.0; e[1].color = (0.22, 0.27, 0.07, 1)
    e2 = e.new(0.6); e2.color = (0.10, 0.19, 0.04, 1)
    nt.links.new(hi.outputs['Random'], rmp.inputs[0])
    nt.links.new(rmp.outputs[0], nt.nodes['Principled BSDF'].inputs['Base Color'])
    mat_gravel('Gravel')
    mat_plain('Paving', (0.50, 0.49, 0.46), 0.75, 0, "Płyty betonowe", bump=0.3, bump_scale=60)


# ----------------------------------------------------------------------------
RENDER_ONLY = None


def render_only_coll():
    global RENDER_ONLY
    if RENDER_ONLY is None:
        RENDER_ONLY = bpy.data.collections.new('_render_only')
        bpy.context.scene.collection.children.link(RENDER_ONLY)
    return RENDER_ONLY


def make_leaf():
    # small curved leaf (instanced thousands of times)
    verts = [(0, 0, 0)]
    n = 7
    for i in range(1, n + 1):
        t = i / (n + 1)
        w = 0.022 * math.sin(math.pi * t)
        z = 0.012 * t * t
        verts += [(-w, t * 0.075, z - 0.004), (w, t * 0.075, z - 0.004)]
    verts.append((0, 0.075, 0.012))
    faces = [(0, 2, 1)]
    for i in range(n - 1):
        a = 1 + 2 * i
        faces.append((a, a + 1, a + 3, a + 2))
    faces.append((2 * n - 1, 2 * n, 2 * n + 1))
    me = bpy.data.meshes.new('leaf')
    me.from_pydata(verts, [], faces)
    me.materials.append(M('Leaf_Tree'))
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new('_leaf', me)
    render_only_coll().objects.link(o)
    o.location = (0, 0, -0.45)   # sample leaf hidden under the gravel; its offset applies to instances (negligible)
    return o


def add_leaves(emitter, leaf, count, seed=0, size=1.6):
    md = emitter.modifiers.new('leaves', 'PARTICLE_SYSTEM')
    ps = emitter.particle_systems[-1]
    ps.seed = seed
    st = ps.settings
    st.type = 'HAIR'
    st.count = count
    st.hair_length = 1.0
    st.emit_from = 'FACE'
    st.use_emit_random = True
    st.distribution = 'RAND'
    st.render_type = 'OBJECT'
    st.instance_object = leaf
    st.particle_size = size
    st.size_random = 0.5
    st.use_advanced_hair = True
    st.use_rotations = True
    st.rotation_mode = 'NOR'
    st.rotation_factor_random = 0.7
    st.phase_factor_random = 2.0
    st.use_rotation_instance = False
    emitter.show_instancer_for_render = False
    emitter.show_instancer_for_viewport = True


def add_grass():
    """Hair grass on the lawn around the house (render only)."""
    me = bpy.data.meshes.new('_grass')
    import bmesh
    bm = bmesh.new()
    pts = []
    x0, x1, y0, y1 = -20.0, 26.0, -16.0, 21.0
    nx, ny = 46, 37
    for j in range(ny + 1):
        for i in range(nx + 1):
            bm.verts.new((x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / ny, -0.349))
    bm.verts.ensure_lookup_table()
    for j in range(ny):
        for i in range(nx):
            vs = [bm.verts[j * (nx + 1) + i], bm.verts[j * (nx + 1) + i + 1], bm.verts[(j + 1) * (nx + 1) + i + 1],
                  bm.verts[(j + 1) * (nx + 1) + i]]
            c = sum((v.co for v in vs), Vector()) / 4
            if -4.6 < c.x < W + 1.1 and -1.1 < c.y < D + 1.1:
                continue
            if -1.9 < c.x < 0.2 and c.y > D:
                continue
            bm.faces.new(vs)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M('Grass_Blade'))
    o = bpy.data.objects.new('_grass', me)
    render_only_coll().objects.link(o)
    o.modifiers.new('grass', 'PARTICLE_SYSTEM')
    st = o.particle_systems[-1].settings
    st.type = 'HAIR'
    st.count = 260000
    st.emit_from = 'FACE'
    st.use_emit_random = True
    st.distribution = 'RAND'
    st.render_type = 'PATH'
    st.child_type = 'INTERPOLATED'
    st.rendered_child_count = 6
    st.child_radius = 0.03
    st.roughness_1 = 0.03
    st.roughness_2 = 0.04
    st.roughness_endpoint = 0.03
    st.use_advanced_hair = True
    st.factor_random = 0.015
    st.brownian_factor = 0.0
    st.root_radius = 1.0
    st.tip_radius = 0.0
    st.radius_scale = 0.0035
    st.display_step = 2
    st.render_step = 2
    st.material = 1
    st.hair_length = 0.075
    o.show_instancer_for_render = False


def exterior():
    leaf = make_leaf()
    # terrace deck (excluding vestibule footprint) + step
    el = El('Taras drewniany', 'IfcSlab', 'GF', coll_name='Site', ptype='NOTDEFINED',
            desc="Taras: deska termojesion na legarach, poziom -0,03")
    el.add(prism([(-3.523, 0), (-1.702, 0), (-1.702, 1.79), (0, 1.79), (0, D), (-3.523, D)], -0.07, -0.03, 'Deck_Wood'))
    el.add(prism([(-3.523, 0.05), (-1.702, 0.05), (-1.702, 1.84), (-0.05, 1.84), (-0.05, D - 0.05), (-3.523, D - 0.05)],
                 -0.35, -0.07, 'Soffit'))
    el.add(box(-3.873, 0.0, -0.22, -3.523, D, -0.18, 'Deck_Wood'))
    el.add(box(-3.86, 0.05, -0.35, -3.53, D - 0.05, -0.22, 'Soffit'))
    el.finish()
    ARCH_EXTRA.append(dict(name='Taras drewniany', poly=[(-3.523, 0), (0, 0), (0, D), (-3.523, D)]))
    # vestibule roof (flat, 20 cm) with flashing
    el = El('Dach wiatrołapu', 'IfcSlab', 'GF', coll_name='GF_Slabs', ptype='ROOF', desc="Dach płaski wiatrołapu")
    el.add(box(-1.80, -0.10, 2.40, 0.0, 1.89, 2.58, 'Soffit'))
    el.add(box(-1.82, -0.12, 2.58, 0.0, 1.91, 2.62, 'Metal_Roof', bev=0.004))
    el.finish()
    # ground: grass + gravel strip + paving path
    el = El('Teren – trawnik', 'IfcGeographicElement', 'SITE', coll_name='Site', ptype='TERRAIN')
    g = box(-40, -40, -0.40, 40, 40, -0.35, 'Grass')
    hole = box(-4.0, -0.55, -0.6, W + 0.55, D + 0.55, 0.0, None)
    cut(g, hole)
    el.add(g)
    el.finish()
    el = El('Opaska żwirowa', 'IfcGeographicElement', 'SITE', coll_name='Site', ptype='TERRAIN')
    gv = box(-4.0, -0.55, -0.39, W + 0.55, D + 0.55, -0.345, 'Gravel')
    el.add(gv)
    el.finish()
    el = El('Ścieżka z płyt betonowych', 'IfcGeographicElement', 'SITE', coll_name='Site', ptype='NOTDEFINED')
    y = D + 0.6
    while y < 16:
        el.add(box(-1.35, y, -0.36, -0.35, y + 0.55, -0.32, 'Paving', bev=0.01))
        y += 0.65
    y = 1.85
    while y < D + 0.5:
        el.add(box(-1.35, y, -0.30, -0.35, y + 0.55, -0.26, 'Paving', bev=0.01))
        y += 0.65
    el.finish()
    # gutters + downpipes
    for side, yg in (('S', -OVH - 0.07), ('N', D + OVH + 0.07)):
        el = El(f'Rynna i rury spustowe {side}', 'IfcPipeSegment', 'ROOF', coll_name='ROOF', ptype='GUTTER',
                desc="Rynna Ø150 i rury spustowe Ø100, stal RAL 7016")
        zg = EAVE - K * OVH - 0.03
        gut = cyl(-OVH, yg, 0, W + 2 * OVH, 0.075, 'Soffit', n=24, axis='X', cap=True)
        gut.location = (0, 0, 0)
        # cylinder along X created starting at (cx,cy,z0)=(-OVH,yg,0) -> shift to height
        gut.location.z = zg
        el.add(gut)
        for xx in (0.25, W - 0.25):
            sgn = 1 if side == 'S' else -1
            el.add(tube([(xx, yg, zg - 0.03), (xx, yg, zg - 0.25), (xx, yg + sgn * (OVH + 0.07 - 0.07), zg - 0.55),
                         (xx, yg + sgn * (OVH + 0.0), -0.15), (xx, yg + sgn * (OVH + 0.0) + sgn * 0.12, -0.32)],
                        0.05, 'Soffit', res=3))
        el.finish()
    # outdoor furniture on terrace
    el = El('Meble ogrodowe – stół', 'IfcFurniture', 'GF', coll_name='Site', ptype='TABLE', desc="Stół ogrodowy teak")
    tx, ty, tz = -1.75, 4.15, -0.03
    el.add(box(tx - 0.45, ty - 0.85, tz + 0.72, tx + 0.45, ty + 0.85, tz + 0.75, 'Deck_Wood', bev=0.006))
    for sx in (-1, 1):
        for sy in (-1, 1):
            el.add(box(tx + sx * 0.38 - 0.025, ty + sy * 0.75 - 0.025, tz, tx + sx * 0.38 + 0.025, ty + sy * 0.75 + 0.025,
                       tz + 0.72, 'Black_Metal', bev=0.004))
    el.finish()
    for i, (cx, cy, rot) in enumerate(((-2.45, 3.70, face_dir(1, 0)), (-2.45, 4.60, face_dir(1, 0)),
                                       (-1.05, 3.70, face_dir(-1, 0)), (-1.05, 4.60, face_dir(-1, 0)))):
        chair(cx, cy, -0.03, rot, 'GF', name=f'Krzesło ogrodowe {i + 1}')
    # lounger
    el = El('Leżak ogrodowy', 'IfcFurniture', 'GF', origin=(-2.7, 6.2, -0.03), rot=face_dir(1, 0), coll_name='Site',
            ptype='NOTDEFINED', desc="Leżak ogrodowy")
    el.add(box(-0.35, -0.95, 0.10, 0.35, 0.40, 0.30, 'Deck_Wood', bev=0.02))
    c = box(-0.33, -0.93, 0.30, 0.33, 0.38, 0.38, 'Linen_Natural', bev=0.03, seg=3)
    el.add(c)
    b = box(-0.33, 0.30, 0.30, 0.33, 0.40, 1.00, 'Linen_Natural', bev=0.03, seg=3)
    b.rotation_euler = (math.radians(-35), 0, 0)
    b.location = (0, 0.15, 0.10)
    el.add(b)
    el.finish()
    # planters on terrace
    for i, (px, py) in enumerate(((-3.25, 0.30), (-3.25, D - 0.35))):
        el = El(f'Donica tarasowa {i + 1}', 'IfcFurnishingElement', 'GF', coll_name='Site', ptype='NOTDEFINED')
        el.add(box(px - 0.22, py - 0.22, -0.03, px + 0.22, py + 0.22, 0.55, 'Concrete_Plinth', bev=0.01))
        sh = sphere(px, py, 0.85, 0.35, 0.35, 0.45, 'Foliage', seg=24, rings=12)
        displace(sh, 0.12, 0.25, sub=2)
        el.add(sh)
        el.finish()
    # shrubs along facades
    rr = random.Random(11)
    shrubs = [(W + 0.9, 0.6), (W + 1.0, 4.4), (2.0, -1.1), (6.0, -1.0), (8.6, D + 1.0), (3.2, D + 1.1)]
    for i, (sx, sy) in enumerate(shrubs):
        el = El(f'Krzew {i + 1}', 'IfcGeographicElement', 'SITE', coll_name='Site', ptype='NOTDEFINED')
        s = sphere(sx, sy, -0.05, rr.uniform(0.5, 0.75), rr.uniform(0.5, 0.75), rr.uniform(0.45, 0.7), 'Foliage', seg=24, rings=12)
        displace(s, 0.2, 0.3, sub=2)
        el.add(s)
        add_leaves(el.finish(), leaf, 3500, seed=100 + i)
    # hedges at plot boundary
    for i, (x0, y0, x1, y1) in enumerate(((-14, 18, 22, 19.2), (-14, -12, -12.8, 18), (22, -12, 23.2, 18))):
        el = El(f'Żywopłot {i + 1}', 'IfcGeographicElement', 'SITE', coll_name='Site', ptype='NOTDEFINED')
        h = box(x0, y0, -0.35, x1, y1, 1.6, 'Foliage_Hedge', bev=0.3, seg=3)
        displace(h, 0.18, 0.35, sub=3)
        el.add(h)
        el.finish()
    # trees: trunk + branches (IFC), canopy volume (IFC) carrying instanced leaves for rendering
    for i, (tx, ty, th) in enumerate(((-11, 17, 7.5), (16, 14, 9.0), (15, -9, 8.0), (18, -6, 6.5), (6, 22, 10.0),
                                      (-4, 24, 8.5), (24, 6, 9.5))):
        el = El(f'Drzewo {i + 1} – pień', 'IfcGeographicElement', 'SITE', coll_name='Site', ptype='NOTDEFINED',
                desc="Drzewo liściaste (pień i konary)")
        el.add(cyl(tx, ty, -0.4, th * 0.5, 0.17, 'Bark', n=16, r1=0.10))
        crowns = []
        for k in range(9):
            a = k * 2.4 + rr.uniform(-0.3, 0.3)
            r = th * rr.uniform(0.10, 0.16)
            d = th * rr.uniform(0.08, 0.17)
            cx, cy = tx + d * math.cos(a), ty + d * math.sin(a)
            cz = th * (0.55 + 0.045 * k) + rr.uniform(-0.3, 0.3)
            el.add(tube([(tx, ty, th * rr.uniform(0.32, 0.48)), ((tx + cx) / 2, (ty + cy) / 2, (th * 0.5 + cz) / 2 + 0.3),
                         (cx, cy, cz)], 0.05 + 0.02 * rr.random(), 'Bark', res=1))
            crowns.append((cx, cy, cz, r))
        el.finish()
        el = El(f'Drzewo {i + 1} – korona', 'IfcGeographicElement', 'SITE', coll_name='Site', ptype='NOTDEFINED',
                desc="Korona drzewa (bryła uproszczona)")
        for (cx, cy, cz, r) in crowns:
            s_ = sphere(cx, cy, cz, r * rr.uniform(0.9, 1.2), r * rr.uniform(0.9, 1.2), r * 0.85, 'Foliage', seg=20, rings=10)
            displace(s_, r * 0.25, 0.6, sub=1)
            el.add(s_)
        crown = el.finish()
        add_leaves(crown, leaf, int(20000 * th / 8), seed=i, size=2.6)


ARCH_EXTRA = []


def furnish():
    rot = face_dir
    # ---------------- ground floor ----------------
    dining_table(1.913, 5.638, 0, 0.0)
    for i, yy in enumerate((6.200, 5.700, 5.199)):
        chair(1.262, yy, 0, rot(1, 0), name=f'Krzesło jadalniane {2 * i + 1}')
        chair(2.553, yy, 0, rot(-1, 0), name=f'Krzesło jadalniane {2 * i + 2}')
    for i, yy in enumerate((5.10, 5.64, 6.18)):
        pendant(1.913, yy, 1.62, underside(yy) - 0.01, 'GF', name=f'Lampa wisząca nad stołem {i + 1}', r=0.19)
    rug(1.913, 5.638, 0, 0, 'GF', 2.0, 2.6, 'Wool_Rug2', 'Dywan pod stołem')
    kitchen()
    bookcase(6.883, 4.576, 0, rot(1, 0), 'GF', 1.698, 0.30, 2.40, 'Regał otwarty (salon)', shelves=6)
    sofa(8.835, 4.45, 0, rot(-1, 0), depth=0.80)
    coffee_table(7.85, 4.45, 0, rot(1, 0), 'GF', w=0.55, l=1.10)
    rug(8.10, 4.45, 0, 0, 'GF', 2.0, 2.8, 'Wool_Rug', 'Dywan w salonie')
    a1 = (8.556, 2.229); a2 = (8.619, 0.917); tb = (7.878, 1.476)
    armchair(*a1, 0, rot(tb[0] - a1[0], tb[1] - a1[1]), 'GF', 'Fotel 1')
    armchair(*a2, 0, rot(tb[0] - a2[0], tb[1] - a2[1]), 'GF', 'Fotel 2')
    coffee_table(*tb, 0, 0.6, 'GF', w=0.60, round_=True, name='Stolik okolicznościowy', h=0.45)
    rug(8.25, 1.55, 0, 0.35, 'GF', 1.8, 2.3, 'Wool_Rug2', 'Dywan – kącik czytelniczy')
    floor_lamp(7.70, 0.60, 0, 0, 'GF', 'Lampa podłogowa (kącik)')
    floor_lamp(9.00, 5.85, 0, 0, 'GF', 'Lampa podłogowa (sofa)')
    plant(9.00, 3.30, 0, 'GF', 'Fikus w donicy (salon)', 1.6)
    plant(0.55, 6.55, 0, 'GF', 'Roślina w donicy (jadalnia)', 1.3)
    plant(2.10, 0.55, 0, 'GF', 'Oliwka w donicy (pod schodami)', 1.2)
    bench(1.25, 0.47, 0, rot(0, 1), 'GF', 1.10, 'Ławka przy wejściu')
    mirror_wall(1.25, 0.275, 0.0, rot(0, 1) if False else math.pi, 'GF', 0.6, 1.2, 'Lustro przy wejściu')
    # bathroom GF
    wc(5.33, 3.118, 0, rot(1, 0), 'GF', 'WC podwieszane (parter)')
    vanity(5.493, 4.479, 0, rot(0, -1), 'GF', 'Umywalka z szafką (parter)', w=0.60, d=0.42)
    washing_machine(6.296, 4.388, 0, rot(0, -1), 'GF')
    towel_radiator(6.20, 2.75, 0, rot(0, 1), 'GF', 1.0, 0.45)
    # tech room
    heat_pump(4.149, 4.384, 0, rot(1, 0), 'GF')
    recuperator(4.12, 3.60, 0, rot(1, 0), 'GF')
    el_panel(3.849, 2.88, 0, rot(1, 0), 'GF')
    # vestibule
    coat_rack(-1.48, -0.47, 0.199, 0, 'GF')
    bench(-0.95, 0.42, 0, rot(0, 1), 'GF', 0.9, 'Ławka w wiatrołapie')
    el = El('Wycieraczka', 'IfcFurnishingElement', 'GF', coll_name='GF_Decor')
    el.add(box(-1.15, 1.05, 0, -0.55, 1.50, 0.012, 'Basket', bev=0.004))
    el.finish()
    # downlights GF (ceiling 2.50) – living/kitchen area
    for i, (x, y) in enumerate(((4.30, 5.85), (5.40, 5.85), (6.40, 5.85), (7.70, 5.85), (7.70, 4.45), (7.70, 3.05),
                                (8.60, 6.10), (4.60, 1.10), (6.50, 1.10), (8.20, 1.60), (5.10, 3.6), (5.80, 3.3),
                                (4.35, 3.6), (8.80, 3.05))):
        downlight(x, y, GF_CEIL, 'GF', f'Oprawa wpuszczana GF-{i + 1}')
    # ---------------- first floor ----------------
    bed(8.10, 2.30, UF, rot(-1, 0))
    nightstand(9.00, 1.20, UF, rot(-1, 0), 'UF', 'Szafka nocna 1')
    nightstand(9.00, 3.40, UF, rot(-1, 0), 'UF', 'Szafka nocna 2')
    table_lamp(9.00, 1.22, UF + 0.50, 0, 'UF', 'Lampka nocna 1')
    table_lamp(9.00, 3.38, UF + 0.50, 0, 'UF', 'Lampka nocna 2')
    rug(7.80, 2.30, UF, 0, 'UF', 2.4, 3.0, 'Wool_Rug', 'Dywan w sypialni')
    # wardrobes under the south slope (3 units)
    for i, (a, b) in enumerate(((VOID_X + 0.02, 5.317), (5.317, 7.817), (7.817, W - T))):
        hb = underside(T) - UF - 0.04
        hf = underside(T + 0.50) - UF - 0.04
        knee_wardrobe(f'Szafa pod skosem {i + 1}', a, b, T, 0.50, 'UF', UF, hb, hf, 4 if b - a > 2 else 2, 'N')
    hb = underside(D - T) - UF - 0.04
    hf = underside(D - T - 0.66) - UF - 0.04
    knee_wardrobe('Szafki pod skosem (pokój)', 6.732, W - T, D - T, 0.66, 'UF', UF, hb, hf, 4, 'S')
    desk(8.878, 5.135, UF, rot(-1, 0), 'UF')
    office_chair(8.33, 5.15, UF, rot(1, 0), 'UF')
    plant(7.15, 0.95, UF, 'UF', 'Roślina w donicy (sypialnia)', 1.1)
    # hall
    bookcase(4.70, 6.615, UF, rot(0, -1), 'UF', 2.40, 0.36, 0.90, 'Regał niski (hol)', shelves=2, fill=0.9)
    armchair(3.55, 5.90, UF, rot(1, -0.6), 'UF', 'Fotel w holu')
    floor_lamp(3.10, 6.45, UF, 0, 'UF', 'Lampa podłogowa (hol)')
    rug(4.60, 5.65, UF, 0, 'UF', 2.6, 1.5, 'Wool_Rug2', 'Dywan w holu')
    plant(6.30, 6.45, UF, 'UF', 'Roślina w donicy (hol)', 0.55)
    # bathroom UF
    bathtub(3.849, 2.712, 4.594, 4.414, 'UF', UF)
    vanity(5.40, 2.937, UF, rot(0, 1), 'UF', 'Umywalka podwójna z szafką (piętro)', w=1.20, d=0.45, n_basins=2, mirror_w=1.10)
    wc(6.297, 4.268, UF, rot(-1, 0), 'UF', 'WC podwieszane (piętro)')
    towel_radiator(6.55, 3.55, UF, rot(-1, 0), 'UF', 1.20, 0.50)
    plant(4.75, 4.55, UF, 'UF', 'Roślina (łazienka)', 0.45)
    # UF lights
    for i, (x, y) in enumerate(((7.9, 3.55), (5.0, 3.55), (4.6, 5.6), (8.0, 5.0), (4.2, 1.1), (7.5, 1.0))):
        if i == 1:
            downlight(5.2, 3.70, UF_CEIL, 'UF', 'Oprawa wpuszczana – łazienka')
            continue
        pendant(x, y, UF_CEIL - 0.55, UF_CEIL, 'UF', f'Lampa wisząca piętro {i + 1}', r=0.17) if i in (0,) else \
            downlight(x, y, UF_CEIL if FLAT_Y0 < y < FLAT_Y1 else underside(y) - 0.012, 'UF', f'Oprawa wpuszczana UF-{i + 1}')
    # curtains on bedroom windows (gathered at sides)
    # sheer curtains beside the terrace door
    curtain(2.45, 2.85, 0.33, 0.02, 2.45, 'GF', 'Zasłona drzwi tarasowych 1', axis='y')
    curtain(5.45, 5.85, 0.33, 0.02, 2.45, 'GF', 'Zasłona drzwi tarasowych 2', axis='y')


# ----------------------------------------------------------------------------
materials()
define_walls()
OPEN = define_openings()
build_walls()
build_slabs()
build_roof()
build_stairs()
build_fills(OPEN)
spaces()
furnish()
exterior()
add_grass()

# remove temp collection (cutters)
for o in list(lib.TMP.objects):
    bpy.data.objects.remove(o)
bpy.data.collections.remove(lib.TMP)
for me in list(bpy.data.meshes):
    if me.users == 0:
        bpy.data.meshes.remove(me)

# storey parent collections
groups = {'FND': '00 Fundamenty', 'GF': '01 Parter', 'UF': '02 Piętro', 'ROOF': '03 Dach', 'SITE': '04 Teren',
          'Site': '04 Teren'}
sc = bpy.context.scene
parents = {}
for name, c in list(lib.COLL.items()):
    key = name.split('_')[0]
    pname = groups.get(key, '05 Inne')
    if pname not in parents:
        pc = bpy.data.collections.new(pname)
        sc.collection.children.link(pc)
        parents[pname] = pc
    sc.collection.children.unlink(c)
    parents[pname].children.link(c)

ARCH["extra"] = ARCH_EXTRA
ARCH["levels"] = dict(FND=-1.35, GF=0.0, UF=UF, ROOF=EAVE, SITE=-0.35)
with open(os.path.join(OUT, 'arch.json'), 'w') as f:
    json.dump(ARCH, f, ensure_ascii=False, indent=1, default=str)

bpy.context.view_layer.update()
tris = 0
for o in bpy.data.objects:
    if o.type == 'MESH':
        tris += sum(len(p.vertices) - 2 for p in o.data.polygons)
print(f"OBJECTS {len([o for o in bpy.data.objects if o.type == 'MESH'])} TRIS {tris}")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'house_model.blend'), compress=True)
print("SAVED")
