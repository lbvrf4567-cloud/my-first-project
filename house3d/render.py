"""Photoreal Cycles renders.
blender -b house_model.blend -P render.py -- <out_dir> <views,comma|all> <samples> <width> <height>
"""
import sys, os, math, ctypes, glob
import bpy
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:]
OUT = argv[0]
VIEWS = argv[1].split(',')
SAMPLES = int(argv[2]) if len(argv) > 2 else 256
RW = int(argv[3]) if len(argv) > 3 else 1920
RH = int(argv[4]) if len(argv) > 4 else 1080
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene

W, D = 9.51, 7.09

# ----------------------------------------------------------------------------
# cameras: name -> (location, target, lens, kind, exposure, hide predicate tags)
CAMS = {
    'ext_sw':      ((-12.5, -4.2, 1.60), (2.4, 3.6, 2.7), 24, 'ext', 0.0, None),
    'ext_nw':      ((-9.5, 15.5, 1.65), (2.8, 3.3, 2.6), 24, 'ext', 0.0, None),
    'ext_ne':      ((17.0, 13.0, 1.7), (4.6, 3.4, 2.8), 26, 'ext', 0.0, None),
    'int_living':  ((0.75, 6.45, 1.50), (8.8, 1.7, 1.05), 17, 'int', 1.3, None),
    'int_lounge':  ((6.95, 0.55, 1.40), (9.2, 4.9, 1.00), 18, 'int', 1.4, None),
    'int_kitchen': ((8.75, 6.55, 1.55), (4.4, 4.8, 1.05), 20, 'int', 1.3, None),
    'int_dining':  ((3.55, 6.45, 1.45), (0.2, 4.1, 2.35), 16, 'int', 1.5, None),
    'int_bedroom': ((5.45, 1.20, 4.30), (9.1, 2.70, 3.45), 17, 'int', 1.6, None),
    'int_bath':    ((6.42, 4.50, 4.35), (4.0, 2.85, 3.55), 14, 'int', 1.2, None),
    'int_hall':    ((6.30, 5.95, 4.15), (0.6, 2.8, 3.20), 16, 'int', 1.5, None),
    'axo_gf':      ((-8.5, -10.5, 13.0), (4.75, 3.55, 0.6), 0, 'axo', 0.3, 'GF'),
    'axo_uf':      ((-8.5, -10.5, 15.8), (4.75, 3.55, 3.4), 0, 'axo', 0.3, 'UF'),
}
if VIEWS == ['all']:
    VIEWS = list(CAMS)

# sun: default from west-south-west (late afternoon); some views use other times of day
SUNS = {'default': (238, 27), 'int_bedroom': (112, 24), 'int_bath': (112, 24), 'ext_ne': (148, 33),
        'int_lounge': (118, 22), 'int_dining': (112, 26), 'int_hall': (112, 26)}


def sun_vector(az, el):
    az, el = math.radians(az), math.radians(el)
    return Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))


SUN_AZ, SUN_EL = (math.radians(a) for a in SUNS['default'])
sun_vec = sun_vector(*SUNS['default'])


def setup_world():
    wd = bpy.data.worlds.new('Sky')
    sc.world = wd
    wd.use_nodes = True
    nt = wd.node_tree
    bg = nt.nodes['Background']
    sky = nt.nodes.new('ShaderNodeTexSky')
    sky.sky_type = 'NISHITA'
    sky.sun_disc = False
    sky.sun_elevation = SUN_EL
    sky.sun_rotation = math.atan2(sun_vec.x, sun_vec.y) * -1 + math.pi / 2
    sky.altitude = 200
    sky.air_density = 1.2
    sky.dust_density = 1.5
    nt.links.new(sky.outputs[0], bg.inputs[0])
    bg.inputs['Strength'].default_value = 0.20
    ld = bpy.data.lights.new('Sun', 'SUN')
    ld.energy = 4.2
    ld.angle = math.radians(0.8)
    ld.color = (1.0, 0.90, 0.78)
    so = bpy.data.objects.new('Sun', ld)
    sc.collection.objects.link(so)
    so.rotation_euler = (-sun_vec).to_track_quat('-Z', 'Y').to_euler()


def portals():
    """Area-light portals in every window/door opening (interior sampling)."""
    col = bpy.data.collections.new('Portals')
    sc.collection.children.link(col)
    for o in bpy.data.objects:
        if o.get('ifc_class') not in ('IfcWindow', 'IfcDoor'):
            continue
        import json
        pr = json.loads(o.get('props', '{}'))
        if 'kind' not in pr or pr['kind'] == 'interior':
            continue
        w, h = pr['width'], pr['height']
        ld = bpy.data.lights.new('portal', 'AREA')
        ld.shape = 'RECTANGLE'
        ld.size = w
        ld.size_y = h
        ld.cycles.is_portal = True
        po = bpy.data.objects.new('portal', ld)
        col.objects.link(po)
        M = o.matrix_world
        c = M @ Vector((w / 2, 0.30, h / 2))
        inward = (M.to_3x3() @ Vector((0, 1, 0))).normalized()
        po.location = c
        # area light emits along local -Z; point it inward
        po.rotation_euler = inward.to_track_quat('-Z', 'Y').to_euler()
    return col


def fixture_lights():
    col = bpy.data.collections.new('Fixture lights')
    sc.collection.children.link(col)
    warm = (1.0, 0.80, 0.62)

    def add(name, typ, loc, energy, radius=0.05, spot=None, rot=None, size=None):
        ld = bpy.data.lights.new(name, typ)
        ld.energy = energy
        ld.color = warm
        if typ in ('POINT', 'SPOT'):
            ld.shadow_soft_size = radius
        if spot:
            ld.spot_size = math.radians(spot)
            ld.spot_blend = 0.7
        if size:
            ld.shape = 'RECTANGLE'; ld.size, ld.size_y = size
        lo = bpy.data.objects.new(name, ld)
        col.objects.link(lo)
        lo.location = loc
        if rot:
            lo.rotation_euler = rot
        return lo

    for o in bpy.data.objects:
        if o.get('ifc_class') != 'IfcLightFixture':
            continue
        p = o.matrix_world.translation
        zmin = min((o.matrix_world @ Vector(c)).z for c in o.bound_box)
        if 'Oprawa wpuszczana' in o.name:
            add('L_' + o.name, 'SPOT', (p.x, p.y, p.z - 0.03), 28, 0.03, spot=125)
        elif 'Lampa wisząca' in o.name:
            add('L_' + o.name, 'POINT', (p.x, p.y, zmin + 0.07), 35, 0.04)
        elif 'Lampa podłogowa' in o.name:
            add('L_' + o.name, 'POINT', (p.x, p.y, p.z + 1.42), 30, 0.06)
        elif 'Lampka' in o.name:
            add('L_' + o.name, 'POINT', (p.x, p.y, p.z + 0.34), 12, 0.04)
    add('L_LED kuchnia', 'AREA', (4.39, 5.07, 1.49), 18, size=(1.3, 0.04))
    add('L_Lustro łazienka', 'AREA', (5.40, 2.80, 4.80), 10, size=(1.0, 0.05), rot=(math.radians(90), 0, 0))
    return col


def setup_render():
    sc.render.engine = 'CYCLES'
    cy = sc.cycles
    cy.device = 'CPU'
    cy.samples = SAMPLES
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.02
    cy.use_denoising = False
    cy.max_bounces = 10
    cy.diffuse_bounces = 5
    cy.glossy_bounces = 4
    cy.transmission_bounces = 8
    cy.transparent_max_bounces = 16
    cy.sample_clamp_indirect = 8.0
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.blur_glossy = 1.0
    cy.use_light_tree = True
    sc.render.resolution_x = RW
    sc.render.resolution_y = RH
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.render.threads_mode = 'AUTO'
    vs = sc.view_settings
    vs.view_transform = 'AgX'
    try:
        vs.look = 'AgX - Medium High Contrast'
    except Exception:
        try:
            vs.look = 'AgX - Base Contrast'
        except Exception:
            pass
    sc.display_settings.display_device = 'sRGB'
    vl = sc.view_layers[0]
    vl.cycles.denoising_store_passes = True
    # compositor → write EXR passes
    sc.use_nodes = True
    nt = sc.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    rl = nt.nodes.new('CompositorNodeRLayers')
    fo = nt.nodes.new('CompositorNodeOutputFile')
    fo.format.file_format = 'OPEN_EXR'
    fo.format.color_depth = '32'
    fo.base_path = os.path.join(OUT, '_passes')
    fo.file_slots.clear()
    for nm in ('color', 'albedo', 'normal'):
        fo.file_slots.new(nm)
    nt.links.new(rl.outputs['Image'], fo.inputs['color'])
    nt.links.new(rl.outputs['Denoising Albedo'], fo.inputs['albedo'])
    nt.links.new(rl.outputs['Denoising Normal'], fo.inputs['normal'])
    comp = nt.nodes.new('CompositorNodeComposite')
    nt.links.new(rl.outputs['Image'], comp.inputs[0])
    return fo


# ----------------------------------------------------------------------------
_lib = None


def oidn_denoise(color, albedo, normal):
    global _lib
    if _lib is None:
        libdir = glob.glob('/usr/local/lib/python3*/site-packages/oidn/lib.linux.x64')[0]
        ctypes.CDLL(os.path.join(libdir, 'libtbb.so.12.5'), mode=ctypes.RTLD_GLOBAL)
        _lib = ctypes.CDLL(glob.glob(os.path.join(libdir, 'libOpenImageDenoise.so*'))[0])
        _lib.oidnNewDevice.restype = ctypes.c_void_p
        _lib.oidnNewDevice.argtypes = [ctypes.c_int]
        _lib.oidnCommitDevice.argtypes = [ctypes.c_void_p]
        _lib.oidnNewFilter.restype = ctypes.c_void_p
        _lib.oidnNewFilter.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        _lib.oidnSetSharedFilterImage.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_int,
                                                  ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t,
                                                  ctypes.c_size_t]
        _lib.oidnSetFilter1b.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_bool]
        _lib.oidnCommitFilter.argtypes = [ctypes.c_void_p]
        _lib.oidnExecuteFilter.argtypes = [ctypes.c_void_p]
        _lib.oidnGetDeviceError.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_char_p)]
    h, w, _ = color.shape
    dev = _lib.oidnNewDevice(0)
    _lib.oidnCommitDevice(dev)
    flt = _lib.oidnNewFilter(dev, b'RT')
    out = np.zeros_like(color)
    FLOAT3 = 3
    for nm, arr in ((b'color', color), (b'albedo', albedo), (b'normal', normal), (b'output', out)):
        _lib.oidnSetSharedFilterImage(flt, nm, arr.ctypes.data, FLOAT3, w, h, 0, 0, 0)
    _lib.oidnSetFilter1b(flt, b'hdr', True)
    _lib.oidnCommitFilter(flt)
    _lib.oidnExecuteFilter(flt)
    err = ctypes.c_char_p()
    code = _lib.oidnGetDeviceError(dev, ctypes.byref(err))
    if code:
        print("OIDN error", code, err.value)
    return out


def load_exr(path):
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return np.ascontiguousarray(px.reshape(h, w, 4)[:, :, :3])


def save_png(rgb, path, w, h):
    img = bpy.data.images.new('den', w, h, float_buffer=True, alpha=False)
    px = np.ones((h, w, 4), dtype=np.float32)
    px[:, :, :3] = rgb
    img.pixels.foreach_set(px.ravel())
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_depth = '8'
    sc.render.image_settings.color_mode = 'RGB'
    img.save_render(path, scene=sc)
    bpy.data.images.remove(img)


# ----------------------------------------------------------------------------
def visibility(kind, tag):
    for o in bpy.data.objects:
        if o.type not in ('MESH', 'CURVE') or o.name == '_cut':
            continue
        hide = False
        st = o.get('storey', '')
        cls = o.get('ifc_class', '')
        if kind == 'axo':
            if st == 'ROOF':
                hide = True
            if 'Okładzina skosu' in o.name or 'Jętka' in o.name or 'Strop płaski' in o.name or 'nad pustką' in o.name:
                hide = True
            if 'Lampa wisząca nad stołem' in o.name:
                hide = True
            if tag == 'GF':
                if st == 'UF':
                    hide = True
                if o.name == 'Strop nad parterem':
                    hide = True
                if cls == 'IfcLightFixture' and o.matrix_world.translation.z > 2.4:
                    hide = True
            if cls == 'IfcGeographicElement' and ('Drzewo' in o.name or 'Żywopłot' in o.name):
                hide = True
            if 'Rynna' in o.name or 'Dach wiatrołapu' in o.name:
                hide = True
        o.hide_render = hide
    # cut the walls for axo: use a clipping via boolean would be heavy → we instead hide by height using a cutter
    return


def section_cutter(zcut):
    """Clip the house for axonometric views by booleaning a big box away above zcut (on walls only)."""
    cutter = bpy.data.objects.get('_cut')
    if cutter is None:
        me = bpy.data.meshes.new('_cut')
        import bmesh
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bm.to_mesh(me)
        cutter = bpy.data.objects.new('_cut', me)
        sc.collection.objects.link(cutter)
    cutter.scale = (40, 40, 20)
    cutter.location = (W / 2, D / 2, zcut + 10)
    cutter.hide_render = True
    for o in bpy.data.objects:
        if o.get('ifc_class') in ('IfcWall', 'IfcWindow', 'IfcDoor') and not o.hide_render:
            md = o.modifiers.get('axocut') or o.modifiers.new('axocut', 'BOOLEAN')
            md.operation = 'DIFFERENCE'
            md.solver = 'FAST'
            md.object = cutter


def clear_cutter():
    for o in bpy.data.objects:
        md = o.modifiers.get('axocut')
        if md:
            o.modifiers.remove(md)


def make_cam(name, loc, tgt, lens, kind):
    cd = bpy.data.cameras.new(name)
    co = bpy.data.objects.new(name, cd)
    sc.collection.objects.link(co)
    co.location = loc
    dirv = Vector(tgt) - Vector(loc)
    co.rotation_euler = dirv.to_track_quat('-Z', 'Y').to_euler()
    if kind == 'axo':
        cd.type = 'ORTHO'
        cd.ortho_scale = 15.5
    else:
        cd.lens = lens
        cd.sensor_width = 36
    cd.clip_start = 0.05
    cd.clip_end = 300
    if kind in ('int', 'ext'):
        # two-point perspective: camera level, verticals stay vertical, target framed with lens shift
        pitch = math.atan2(dirv.z, math.hypot(dirv.x, dirv.y))
        yaw = math.atan2(dirv.y, dirv.x)
        co.rotation_euler = (math.pi / 2, 0, yaw - math.pi / 2)
        cd.shift_y = cd.lens * math.tan(pitch) / cd.sensor_width
    return co


bpy.context.view_layer.update()
bpy.context.view_layer.update()
setup_world()
fixture_lights()
fo = setup_render()
portal_col = None

if VIEWS == ['setup']:
    # presentation scene: all cameras, sky, sun, portals, fixture lights; ready to render in any Blender 4.x
    portals()
    for v, (loc, tgt, lens, kind, expo, tag) in CAMS.items():
        make_cam('CAM_' + v, loc, tgt, lens, kind)
    sc.camera = bpy.data.objects['CAM_int_living']
    sc.view_settings.exposure = 1.3
    sc.use_nodes = False
    sc.cycles.samples = 512
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 3840, 2160
    sc.render.resolution_percentage = 50
    for o in bpy.data.objects:
        o.hide_render = (o.name == '_cut')
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'house_render_scene.blend'), compress=True)
    print("SAVED setup scene")
    sys.exit(0)

for v in VIEWS:
    loc, tgt, lens, kind, expo, tag = CAMS[v]
    clear_cutter()
    visibility(kind, tag)
    if kind == 'axo':
        section_cutter(1.45 if tag == 'GF' else 2.80 + 1.45)
    if kind == 'int' and portal_col is None and not os.environ.get('NOPORTAL'):
        portal_col = portals()
    if portal_col is not None:
        portal_col.hide_render = (kind != 'int')
    az, el = SUNS.get(v, SUNS['default'])
    sv = sun_vector(az, el)
    bpy.data.objects['Sun'].rotation_euler = (-sv).to_track_quat('-Z', 'Y').to_euler()
    sk = sc.world.node_tree.nodes['Sky Texture']
    sk.sun_elevation = math.radians(el)
    sk.sun_rotation = math.radians(-az + 90) if False else (math.pi / 2 - math.atan2(sv.y, sv.x))
    cam = make_cam('CAM_' + v, loc, tgt, lens, kind)
    sc.camera = cam
    sc.view_settings.exposure = expo
    for f in glob.glob(os.path.join(OUT, '_passes', '*')):
        os.remove(f)
    bpy.ops.render.render(write_still=False)
    pas = os.path.join(OUT, '_passes')
    fc = sorted(glob.glob(os.path.join(pas, 'color*.exr')))[-1]
    fa = sorted(glob.glob(os.path.join(pas, 'albedo*.exr')))[-1]
    fn = sorted(glob.glob(os.path.join(pas, 'normal*.exr')))[-1]
    import subprocess
    dn = os.path.join(pas, 'denoised.exr')
    subprocess.run(['/usr/local/bin/python3', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'denoise.py'),
                    fc, fa, fn, dn], check=True)
    img = bpy.data.images.load(dn)
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_depth = '8'
    sc.render.image_settings.color_mode = 'RGB'
    img.save_render(os.path.join(OUT, f'{v}.png'), scene=sc)
    bpy.data.images.remove(img)
    print("RENDERED", v, flush=True)
