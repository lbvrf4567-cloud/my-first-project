"""Architecture of the house (walls, slabs, roof, openings, stairs, railings).

Coordinates derived from the DWG (plan 1:50, drawing units = cm):
ground-floor plan origin (outer SW corner) = (5441.8, 1397.1); first-floor plan origin = (7039.8, 1398.1).
"""
import math
from lib import *

W, D = 9.51, 7.09          # outer dimensions (x, y)
T = 0.275                  # external wall
TP = 0.135                 # internal partition
K = 0.8438                 # roof pitch tan (40.16 deg)
EAVE = 3.80                # roof underside at outer wall face
RIDGE_Y = D / 2
GF, GF_CEIL, UF = 0.0, 2.50, 2.80
UF_CEIL = 5.80             # flat ceiling (collar ties) on the first floor
ROOF_T = 0.473             # vertical roof thickness
OVH = 0.40                 # overhangs
VOID_X = 2.817             # void (double height) from inner west face to this x
FLAT_Y0 = (UF_CEIL - EAVE) / K
FLAT_Y1 = D - FLAT_Y0

ARCH = {"walls": [], "slabs": [], "openings": [], "spaces": [], "roofs": []}


def underside(y):
    return EAVE + K * min(y, D - y)


def wall_profile(y0, y1, z0, cap=None):
    """Polygon (y,z) for a wall spanning y0..y1 whose top follows the roof underside (and optional cap)."""
    def top(y):
        t = underside(y)
        return min(t, cap) if cap is not None else t
    ys = sorted({y0, y1} | {y for y in (FLAT_Y0, FLAT_Y1, RIDGE_Y) if y0 < y < y1})
    if cap is not None and cap <= min(underside(y0), underside(y1)) and all(underside(y) >= cap for y in ys):
        ys = [y0, y1]
    pts = [(y0, z0), (y1, z0)] + [(y, top(y)) for y in reversed(ys)]
    # dedupe
    out = []
    for p in pts:
        p = (round(p[0], 5), round(p[1], 5))
        if not out or out[-1] != p:
            out.append(p)
    return out


# ----------------------------------------------------------------------------
# walls
# ----------------------------------------------------------------------------
WALLS = {}


def make_wall(name, x0, x1, y0, y1, z0, cap, storey, external, finish_out, finish_in, ptype='STANDARD',
              layers=None, desc=None, tiles=None):
    prof = wall_profile(y0, y1, z0, cap)
    WALLS[name] = dict(name=name, x0=x0, x1=x1, y0=y0, y1=y1, z0=z0, cap=cap, storey=storey, prof=prof,
                       external=external, out=finish_out, inn=finish_in, openings=[], ptype=ptype,
                       layers=layers, desc=desc, tiles=tiles or [])
    return WALLS[name]


def add_opening(wall, x0, x1, y0, y1, z0, z1, fill=None):
    w = WALLS[wall]
    w["openings"].append(dict(x0=x0, x1=x1, y0=y0, y1=y1, z0=z0, z1=z1, fill=fill))


def build_walls():
    for name, w in WALLS.items():
        el = El(name, 'IfcWall', w["storey"], ptype=w["ptype"], coll_name=w["storey"] + "_Walls",
                props=dict(IsExternal=w["external"], LoadBearing=w["external"]), desc=w["desc"])
        o = el.add(prism(w["prof"], w["x0"], w["x1"], 'Plaster_White', plane='YZ'))
        cutters = []
        for op in w["openings"]:
            e = 0.02
            # extend through the thin dimension
            if (op["x1"] - op["x0"]) <= (op["y1"] - op["y0"]) or abs((op["x1"] - op["x0"]) - (w["x1"] - w["x0"])) < 1e-6:
                pass
            cutters.append(box(op["x0"] - (e if abs(op["x0"] - w["x0"]) < 1e-4 else 0),
                               op["y0"] - (e if abs(op["y0"] - w["y0"]) < 1e-4 else 0), op["z0"],
                               op["x1"] + (e if abs(op["x1"] - w["x1"]) < 1e-4 else 0),
                               op["y1"] + (e if abs(op["y1"] - w["y1"]) < 1e-4 else 0), op["z1"], None))
        if cutters:
            cut(o, *cutters)
        # evaluate then assign finishes by face position
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        o.modifiers.clear()
        old = o.data
        o.data = me
        bpy.data.meshes.remove(old)
        x0, x1, y0, y1 = w["x0"], w["x1"], w["y0"], w["y1"]
        mats = [w["inn"], w["out"] or w["inn"], 'Tile_Bath_Wall', 'Plaster_White']
        ext_face = None
        if w["external"]:
            if abs(y0) < 1e-6 and x1 - x0 > 1:
                ext_face = ('y', y0, -1)
            elif abs(y1 - D) < 1e-6 and x1 - x0 > 1:
                ext_face = ('y', y1, 1)
            elif abs(x0) < 1e-6 or (x0 < 0 and x1 - x0 < 0.3 and w.get("vest") == 'W'):
                ext_face = ('x', x0, -1)
            elif abs(x1 - W) < 1e-6:
                ext_face = ('x', x1, 1)
        vest = w.get("vest")

        def fn(c, n):
            if vest:
                # vestibule: timber outside, plaster inside
                cx, cy = -0.851, 0.895
                if abs(n.z) < 0.5:
                    on_out = (vest == 'W' and abs(c.x - x0) < 1e-3 and n.x < -0.5) or \
                             (vest == 'S' and abs(c.y - y0) < 1e-3 and n.y < -0.5) or \
                             (vest == 'N' and abs(c.y - y1) < 1e-3 and n.y > 0.5)
                    if on_out:
                        return 1
                return 0
            for t in w["tiles"]:
                tx0, tx1, ty0, ty1 = t
                if tx0 - 1e-3 <= c.x <= tx1 + 1e-3 and ty0 - 1e-3 <= c.y <= ty1 + 1e-3 and abs(n.z) < 0.5:
                    # face lies on bathroom boundary and points inward
                    cxm, cym = (tx0 + tx1) / 2, (ty0 + ty1) / 2
                    if (cxm - c.x) * n.x + (cym - c.y) * n.y > 0 and (
                            abs(c.x - tx0) < 2e-3 or abs(c.x - tx1) < 2e-3 or abs(c.y - ty0) < 2e-3 or abs(c.y - ty1) < 2e-3):
                        return 2
            if ext_face and abs(n.z) < 0.5:
                ax, val, sgn = ext_face
                cc = c.x if ax == 'x' else c.y
                nn = n.x if ax == 'x' else n.y
                if abs(cc - val) < 1e-3 and nn * sgn > 0.5:
                    return 1
            return 0
        assign_faces(o, fn, mats)
        o["smooth"] = False
        el.finish()


# ----------------------------------------------------------------------------
def define_walls():
    lay_ext = [("Tynk cienkowarstwowy (elewacja)", 0.010), ("Płyta wiatroizolacyjna z włókna drzewnego", 0.060),
               ("Konstrukcja szkieletowa + wełna mineralna", 0.160), ("Płyta OSB", 0.015),
               ("Warstwa instalacyjna + płyta g-k", 0.030)]
    lay_int = [("Płyta g-k", 0.0125), ("Konstrukcja + wełna akustyczna", 0.110), ("Płyta g-k", 0.0125)]
    # external – long walls (eaves), gables
    make_wall('Ściana zewn. S', 0, W, 0, T, GF, None, 'GF', True, 'Render_Facade', 'Plaster_White', layers=lay_ext,
              desc="Ściana zewnętrzna południowa (okapowa)")
    make_wall('Ściana zewn. N', 0, W, D - T, D, GF, None, 'GF', True, 'Render_Facade', 'Plaster_White', layers=lay_ext,
              desc="Ściana zewnętrzna północna (okapowa)")
    make_wall('Ściana zewn. W (szczytowa)', 0, T, T, D - T, GF, None, 'GF', True, 'Timber_Cladding', 'Plaster_White',
              layers=lay_ext, desc="Ściana szczytowa zachodnia")
    make_wall('Ściana zewn. E (szczytowa)', W - T, W, T, D - T, GF, None, 'GF', True, 'Timber_Cladding',
              'Plaster_White', layers=lay_ext, desc="Ściana szczytowa wschodnia")
    # ground floor core (bathroom + technical room)
    bath_gf = (5.030, 6.597, 2.712, 4.689)
    make_wall('Ścianka GF-1', 3.714, 3.849, 2.577, 4.824, GF - 0.015, GF_CEIL, 'GF', False, None, 'Plaster_White', 'PARTITIONING', lay_int)
    make_wall('Ścianka GF-2', 6.597, 6.732, 2.577, 4.824, GF - 0.015, GF_CEIL, 'GF', False, None, 'Plaster_White', 'PARTITIONING', lay_int, tiles=[bath_gf])
    make_wall('Ścianka GF-3', 3.849, 6.597, 2.577, 2.712, GF - 0.015, GF_CEIL, 'GF', False, None, 'Plaster_White', 'PARTITIONING', lay_int, tiles=[bath_gf])
    make_wall('Ścianka GF-4', 3.849, 6.597, 4.689, 4.824, GF - 0.015, GF_CEIL, 'GF', False, None, 'Plaster_White', 'PARTITIONING', lay_int, tiles=[bath_gf])
    make_wall('Ścianka GF-5', 4.899, 5.030, 2.712, 4.689, GF - 0.015, GF_CEIL, 'GF', False, None, 'Plaster_White', 'PARTITIONING', lay_int, tiles=[bath_gf])
    # first floor
    bath_uf = (3.849, 6.597, 2.712, 4.689)
    make_wall('Ścianka UF-1', 3.714, 3.849, 2.577, 4.824, UF - 0.015, UF_CEIL, 'UF', False, None, 'Plaster_White', 'PARTITIONING', lay_int, tiles=[bath_uf])
    make_wall('Ścianka UF-2a', 6.597, 6.732, 2.577, 4.824, UF - 0.015, UF_CEIL, 'UF', False, None, 'Plaster_White', 'PARTITIONING', lay_int, tiles=[bath_uf])
    make_wall('Ścianka UF-2b', 6.597, 6.732, 4.824, D - T, UF - 0.015, UF_CEIL, 'UF', False, None, 'Plaster_White', 'PARTITIONING', lay_int)
    make_wall('Ścianka UF-3', 3.849, 6.597, 2.577, 2.712, UF - 0.015, UF_CEIL, 'UF', False, None, 'Plaster_White', 'PARTITIONING', lay_int, tiles=[bath_uf])
    make_wall('Ścianka UF-4', 3.849, 6.597, 4.689, 4.824, UF - 0.015, UF_CEIL, 'UF', False, None, 'Plaster_White', 'PARTITIONING', lay_int, tiles=[bath_uf])
    # closure of the attic above the flat ceiling, facing the void
    w = make_wall('Ścianka nad pustką', VOID_X, VOID_X + 0.10, FLAT_Y0, FLAT_Y1, UF_CEIL, None, 'UF', False, None,
                  'Plaster_White', 'PARTITIONING', lay_int, desc="Zamknięcie poddasza nad stropem płaskim")
    # vestibule (wiatrołap) – lightweight timber walls 20 cm
    for nm, a, vest in (('Wiatrołap – ściana W', (-1.702, -1.503, 0.0, 1.790), 'W'),
                        ('Wiatrołap – ściana S', (-1.503, 0.0, 0.0, 0.199), 'S'),
                        ('Wiatrołap – ściana N', (-1.503, 0.0, 1.587, 1.790), 'N')):
        ww = make_wall(nm, a[0], a[1], a[2], a[3], GF, 2.40, 'GF', True, 'Timber_Cladding', 'Plaster_White',
                       layers=[("Deskowanie modrzewiowe", 0.022), ("Konstrukcja szkieletowa + wełna", 0.150),
                               ("Płyta g-k", 0.028)])
        ww["vest"] = vest


# ----------------------------------------------------------------------------
# slabs, floor finishes, roof, ceilings
# ----------------------------------------------------------------------------
STAIR_HOLE = [(VOID_X, 1.675), (5.797, 1.675), (5.797, 2.577), (3.714, 2.577), (3.714, 4.139), (VOID_X, 4.139)]
UF_SLAB = [(VOID_X, T), (W - T, T), (W - T, D - T), (VOID_X, D - T), (VOID_X, 4.139), (3.714, 4.139),
           (3.714, 2.577), (5.797, 2.577), (5.797, 1.675), (VOID_X, 1.675)]


def slab(name, poly, z0, z1, storey, mat, ptype='FLOOR', ifc='IfcSlab', desc=None, layers=None, sides=None, bottom=None):
    el = El(name, ifc, storey, ptype=ptype, coll_name=storey + "_Slabs", desc=desc)
    o = el.add(prism(poly, z0, z1, mat))
    if sides or bottom:
        def fn(c, n):
            if n.z > 0.5:
                return 0
            if n.z < -0.5:
                return 2 if bottom else 1
            return 1
        assign_faces(o, fn, [mat, sides or mat, bottom or sides or mat])
    ARCH["slabs"].append(dict(name=name, poly=poly, z0=z0, z1=z1, storey=storey, ptype=ptype, ifc=ifc,
                              mat=mat, desc=desc, layers=layers))
    return el.finish()


def build_slabs():
    # foundations
    fx = [(0, 0, W, T), (0, D - T, W, D), (0, T, T, D - T), (W - T, T, W, D - T)]
    for i, (x0, y0, x1, y1) in enumerate(fx):
        slab(f'Ściana fundamentowa {i + 1}', [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], -1.05, 0.0, 'FND',
             'Concrete_Plinth', 'NOTDEFINED', 'IfcFooting', "Ściana fundamentowa żelbetowa 27,5 cm z cokołem",
             [("Beton C25/30", 0.275)])
        cx0, cy0, cx1, cy1 = x0 - 0.18, y0 - 0.18, x1 + 0.18, y1 + 0.18
        slab(f'Ława fundamentowa {i + 1}', [(cx0, cy0), (cx1, cy0), (cx1, cy1), (cx0, cy1)], -1.35, -1.05, 'FND',
             'Concrete', 'STRIP_FOOTING', 'IfcFooting', "Ława fundamentowa 63,5 x 30 cm", [("Beton C20/25", 0.30)])
    # ground slab
    gfp = [(T, T), (W - T, T), (W - T, D - T), (T, D - T)]
    slab('Płyta na gruncie', gfp, -0.50, -0.015, 'GF', 'Concrete', 'BASESLAB', desc="Podłoga na gruncie",
         layers=[("Wylewka anhydrytowa z ogrzewaniem podłogowym", 0.065), ("Styropian EPS 100", 0.20),
                 ("Płyta betonowa", 0.12), ("Podsypka zagęszczona", 0.10)])
    # vestibule slab
    slab('Płyta wiatrołapu', [(-1.702, 0), (0, 0), (0, 1.79), (-1.702, 1.79)], -0.35, -0.015, 'GF', 'Concrete',
         'BASESLAB', desc="Płyta wiatrołapu")
    # first floor slab (structure)
    slab('Strop nad parterem', UF_SLAB, GF_CEIL, UF - 0.015, 'UF', 'Plaster_White', 'FLOOR',
         desc="Strop drewniany belkowy z otworem schodowym",
         layers=[("Płyta OSB + wylewka sucha", 0.045), ("Belki stropowe + wełna akustyczna", 0.22),
                 ("Płyta g-k na ruszcie", 0.02)])
    # floor finishes (IfcCovering FLOORING)
    bath_gf = [(5.030, 2.712), (6.597, 2.712), (6.597, 4.689), (5.030, 4.689)]
    tech_gf = [(3.849, 2.712), (4.899, 2.712), (4.899, 4.689), (3.849, 4.689)]
    main_gf = [(T, T), (W - T, T), (W - T, D - T), (T, D - T)]
    cov('Podłoga – deska dębowa (parter)', main_gf, -0.015, 0.0, 'GF', 'Oak_Floor',
        holes=[[(3.714, 2.577), (6.732, 2.577), (6.732, 4.824), (3.714, 4.824)]])
    cov('Posadzka – płytki (łazienka parter)', bath_gf, -0.015, 0.0, 'GF', 'Tile_Floor')
    cov('Posadzka – płytki (kotłownia)', tech_gf, -0.015, 0.0, 'GF', 'Tile_Floor')
    cov('Posadzka – płytki (wiatrołap)', [(-1.503, 0.199), (0, 0.199), (0, 1.587), (-1.503, 1.587)], -0.015, 0.0,
        'GF', 'Tile_Floor')
    # door thresholds inside partitions (finish continues)
    cov('Próg – łazienka', [(6.597, 2.927), (6.732, 2.927), (6.732, 3.727), (6.597, 3.727)], -0.015, 0.0, 'GF', 'Oak_Furniture')
    cov('Próg – kotłownia', [(4.899, 3.408), (5.030, 3.408), (5.030, 4.208), (4.899, 4.208)], -0.015, 0.0, 'GF', 'Tile_Floor')
    cov('Próg – drzwi wejściowe', [(0, 0.478), (T, 0.478), (T, 1.380), (0, 1.380)], -0.015, 0.0, 'GF', 'Stone_Sill')
    cov('Próg – drzwi tarasowe', [(0, 2.747), (T, 2.747), (T, 5.528), (0, 5.528)], -0.015, 0.0, 'GF', 'Stone_Sill')
    bath_uf = [(3.849, 2.712), (6.597, 2.712), (6.597, 4.689), (3.849, 4.689)]
    cov('Podłoga – deska dębowa (piętro)', UF_SLAB, UF - 0.015, UF, 'UF', 'Oak_Floor',
        holes=[[(3.714, 2.577), (6.732, 2.577), (6.732, 4.824), (3.714, 4.824)]])
    cov('Posadzka – płytki (łazienka piętro)', bath_uf, UF - 0.015, UF, 'UF', 'Tile_Floor')
    cov('Próg – łazienka piętro', [(4.824, 4.689), (5.726, 4.689), (5.726, 4.824), (4.824, 4.824)], UF - 0.015, UF, 'UF', 'Tile_Floor')
    cov('Próg – sypialnia', [(6.597, 5.356), (6.732, 5.356), (6.732, 6.156), (6.597, 6.156)], UF - 0.015, UF, 'UF', 'Oak_Floor')
    # flat ceiling on first floor
    slab('Strop płaski poddasza (jętki)', [(VOID_X, FLAT_Y0), (W - T, FLAT_Y0), (W - T, FLAT_Y1), (VOID_X, FLAT_Y1)],
         UF_CEIL, UF_CEIL + 0.06, 'UF', 'Plaster_White', 'ROOF', 'IfcCovering', "Sufit podwieszany na jętkach")


def cov(name, poly, z0, z1, storey, mat, holes=None):
    el = El(name, 'IfcCovering', storey, ptype='FLOORING', coll_name=storey + "_Finishes")
    o = el.add(prism(poly, z0, z1, mat))
    if holes:
        cs = [prism(h, z0 - 0.01, z1 + 0.01, None) for h in holes]
        cut(o, *cs)
    return el.finish()


def roof_profile(side):
    y_eave = -OVH
    z_under = EAVE + K * y_eave
    pts = [(y_eave, z_under), (RIDGE_Y, EAVE + K * RIDGE_Y), (RIDGE_Y, EAVE + K * RIDGE_Y + ROOF_T),
           (y_eave, z_under + ROOF_T)]
    if side == 'N':
        pts = [(D - y, z) for y, z in pts]
    return pts


def build_roof():
    for side in ('S', 'N'):
        prof = roof_profile(side)
        name = f'Połać dachu {side}'
        el = El(name, 'IfcSlab', 'ROOF', ptype='ROOF', coll_name='ROOF', desc="Dach dwuspadowy 40°, blacha na rąbek")
        o = el.add(prism(prof, -OVH, W + OVH, 'Metal_Roof', plane='YZ'))

        def fn(c, n):
            if n.z > 0.3:
                return 0
            return 1
        assign_faces(o, fn, ['Metal_Roof', 'Soffit'])
        # standing seams
        ys, ye = prof[0][0], prof[1][0]
        z0 = prof[0][1] + ROOF_T
        z1 = prof[1][1] + ROOF_T
        x = -OVH + 0.25
        while x < W + OVH - 0.1:
            p0 = (x, ys, z0); p1 = (x, ye, z1)
            # thin rib following the slope
            pr = [(ys, z0 - 0.005), (ye, z1 - 0.005), (ye, z1 + 0.025), (ys, z0 + 0.025)]
            el.add(prism(pr, x - 0.006, x + 0.006, 'Metal_Roof', plane='YZ'))
            x += 0.50
        ARCH["roofs"].append(dict(name=name, prof=prof, x0=-OVH, x1=W + OVH))
        el.finish()
    # ridge cap
    el = El('Gąsior kalenicy', 'IfcRoof', 'ROOF', ptype='GABLE_ROOF', coll_name='ROOF')
    zt = EAVE + K * RIDGE_Y + ROOF_T
    el.add(prism([(RIDGE_Y - 0.16, zt - 0.13), (RIDGE_Y, zt + 0.02), (RIDGE_Y + 0.16, zt - 0.13),
                  (RIDGE_Y + 0.16, zt - 0.11), (RIDGE_Y, zt + 0.045), (RIDGE_Y - 0.16, zt - 0.11)],
                 -OVH - 0.01, W + OVH + 0.01, 'Metal_Roof', plane='YZ'))
    el.finish()
    # interior sloped ceiling lining (g-k) under roof
    for side in ('S', 'N'):
        for nm, xa, xb, yl in (('pokój', VOID_X, W - T, FLAT_Y0), ('pustka', T, VOID_X, RIDGE_Y)):
            if side == 'S':
                y0, y1 = T, yl
                pts = [(y0, underside(y0) - 0.0125), (y1, underside(y1) - 0.0125), (y1, underside(y1) - 0.001),
                       (y0, underside(y0) - 0.001)]
            else:
                y0, y1 = D - yl, D - T
                pts = [(y0, underside(y0) - 0.0125), (y1, underside(y1) - 0.0125), (y1, underside(y1) - 0.001),
                       (y0, underside(y0) - 0.001)]
            el = El(f'Okładzina skosu {side} ({nm})', 'IfcCovering', 'UF', ptype='CEILING', coll_name='UF_Finishes')
            el.add(prism(pts, xa, xb, 'Plaster_White', plane='YZ'))
            el.finish()
    # decorative exposed collar beams across the void
    for i, x in enumerate((0.95, 1.90)):
        el = El(f'Jętka widoczna {i + 1}', 'IfcBeam', 'UF', ptype='BEAM', coll_name='UF_Structure',
                desc="Jętka dębowa 12x20 cm (element dekoracyjno-konstrukcyjny)")
        z = UF_CEIL
        ya, yb = (EAVE + K * 0 - z) / -K, None
        y0 = (z - EAVE) / K
        el.add(box(x - 0.06, y0 - 0.05, z - 0.20, x + 0.06, D - y0 + 0.05, z, 'Oak_Beam', bev=0.004))
        el.finish()


# ----------------------------------------------------------------------------
# windows & doors
# ----------------------------------------------------------------------------
def side_frame(side, a0, a1, z0, outer=None):
    if side == 'S':
        return frame((a0, outer if outer is not None else 0.0, z0), 0.0)
    if side == 'N':
        return frame((a1, outer if outer is not None else D, z0), math.pi)
    if side == 'E':
        return frame((outer if outer is not None else W, a0, z0), math.pi / 2)
    if side == 'W':
        return frame((outer if outer is not None else 0.0, a1, z0), -math.pi / 2)


def window(name, wall, side, a0, a1, z0, z1, storey, kind='casement', n=1, t=T, depth0=0.07, sill=True, outer=None,
           desc=None):
    """Detailed window. Local frame: X along wall, Y from outer face inward, Z up from opening bottom."""
    w, h = a1 - a0, z1 - z0
    F = side_frame(side, a0, a1, z0, outer)
    loc = F.to_translation()
    el = El(name, 'IfcWindow', storey, origin=tuple(loc), rot=F.to_euler().z, coll_name=storey + "_Windows",
            ptype='WINDOW', props=dict(width=w, height=h, kind=kind), desc=desc)
    fw, fd = 0.075, 0.085
    y0 = depth0
    fm = 'Frame_Anthracite'
    # outer frame
    el += [box(0, y0, 0, fw, y0 + fd, h, fm, bev=0.003), box(w - fw, y0, 0, w, y0 + fd, h, fm, bev=0.003),
           box(fw, y0, h - fw, w - fw, y0 + fd, h, fm, bev=0.003), box(fw, y0, 0, w - fw, y0 + fd, fw, fm, bev=0.003)]
    # sashes
    sw = (w - 2 * fw) / n
    for i in range(n):
        sx0 = fw + i * sw
        sx1 = sx0 + sw
        if kind == 'fixed':
            gy = y0 + fd / 2
            el.add(box(sx0, gy - 0.012, fw, sx1, gy + 0.012, h - fw, 'Glass_Window'))
            # glazing beads
            el += [box(sx0, y0 + fd - 0.02, fw, sx0 + 0.02, y0 + fd, h - fw, fm),
                   box(sx1 - 0.02, y0 + fd - 0.02, fw, sx1, y0 + fd, h - fw, fm),
                   box(sx0, y0 + fd - 0.02, h - fw - 0.02, sx1, y0 + fd, h - fw, fm),
                   box(sx0, y0 + fd - 0.02, fw, sx1, y0 + fd, fw + 0.02, fm)]
            if i < n - 1:
                el.add(box(sx1 - 0.03, y0, fw, sx1 + 0.03, y0 + fd, h - fw, fm, bev=0.003))
            continue
        s = 0.065
        sy0, sy1 = y0 + 0.012, y0 + fd + 0.012
        z0s, z1s = fw - 0.005, h - fw + 0.005
        el += [box(sx0, sy0, z0s, sx0 + s, sy1, z1s, fm, bev=0.004), box(sx1 - s, sy0, z0s, sx1, sy1, z1s, fm, bev=0.004),
               box(sx0 + s, sy0, z1s - s, sx1 - s, sy1, z1s, fm, bev=0.004),
               box(sx0 + s, sy0, z0s, sx1 - s, sy1, z0s + s, fm, bev=0.004)]
        gy = (sy0 + sy1) / 2
        el.add(box(sx0 + s - 0.01, gy - 0.012, z0s + s - 0.01, sx1 - s + 0.01, gy + 0.012, z1s - s + 0.01, 'Glass_Window'))
        # handle (interior), on the meeting side
        hx = sx1 - s / 2 if i % 2 == 0 else sx0 + s / 2
        hz = min(h / 2, 1.1)
        el.add(boxc(hx, sy1 + 0.008, hz, 0.03, 0.016, 0.07, 'Aluminium', bev=0.004))
        el.add(boxc(hx, sy1 + 0.035, hz - 0.05, 0.018, 0.016, 0.12, 'Aluminium', bev=0.006))
    if n > 1 and kind != 'fixed':
        pass
    # sills
    if sill:
        el.add(box(-0.02, -0.05, -0.035, w + 0.02, y0 + 0.01, -0.005, 'Frame_Anthracite', bev=0.002))  # ext flashing
        el.add(box(-0.02, y0 + fd, -0.025, w + 0.02, t + 0.025, 0.0, 'Stone_Sill', bev=0.003))
    ob = el.finish()
    return ob


def sliding_door(name, side, a0, a1, z0, z1, storey, t=T, desc=None):
    w, h = a1 - a0, z1 - z0
    F = side_frame(side, a0, a1, z0)
    el = El(name, 'IfcDoor', storey, origin=tuple(F.to_translation()), rot=F.to_euler().z,
            coll_name=storey + "_Doors", ptype='DOOR', props=dict(width=w, height=h, kind='HS sliding'), desc=desc)
    fm = 'Frame_Anthracite'
    y0, fd, fw = 0.06, 0.17, 0.08
    el += [box(0, y0, 0, fw, y0 + fd, h, fm, bev=0.003), box(w - fw, y0, 0, w, y0 + fd, h, fm, bev=0.003),
           box(fw, y0, h - fw, w - fw, y0 + fd, h, fm, bev=0.003), box(fw, y0, 0, w - fw, y0 + fd, 0.04, fm, bev=0.002)]
    pw = (w - 2 * fw) / 2 + 0.04
    for i, (px0, py) in enumerate(((fw, y0 + 0.03), (w - fw - pw, y0 + 0.10))):
        s = 0.09
        el += [box(px0, py, 0.04, px0 + s, py + 0.07, h - fw, fm, bev=0.004),
               box(px0 + pw - s, py, 0.04, px0 + pw, py + 0.07, h - fw, fm, bev=0.004),
               box(px0 + s, py, h - fw - s, px0 + pw - s, py + 0.07, h - fw, fm, bev=0.004),
               box(px0 + s, py, 0.04, px0 + pw - s, py + 0.07, 0.04 + s + 0.03, fm, bev=0.004)]
        el.add(box(px0 + s - 0.01, py + 0.023, 0.04 + s + 0.02, px0 + pw - s + 0.01, py + 0.047, h - fw - s + 0.01, 'Glass_Window'))
        if i == 1:
            el.add(box(px0 + 0.03, py + 0.07, 0.75, px0 + 0.055, py + 0.10, 1.35, 'Aluminium', bev=0.006))
    ob = el.finish()
    return ob


def door(name, side, a0, a1, z0, z1, storey, t, kind='interior', outer=None, desc=None, hinge_left=True):
    w, h = a1 - a0, z1 - z0
    F = side_frame(side, a0, a1, z0, outer)
    el = El(name, 'IfcDoor', storey, origin=tuple(F.to_translation()), rot=F.to_euler().z,
            coll_name=storey + "_Doors", ptype='DOOR', props=dict(width=w, height=h, kind=kind), desc=desc)
    if kind == 'interior':
        fm, lm = 'Door_White', 'Door_White'
        cw = 0.06
        # wrap-around frame + architraves both sides
        el += [box(-cw, -0.012, 0, 0.012, t + 0.012, h + cw, fm, bev=0.002),
               box(w - 0.012, -0.012, 0, w + cw, t + 0.012, h + cw, fm, bev=0.002),
               box(-cw, -0.012, h - 0.012, w + cw, t + 0.012, h + cw, fm, bev=0.002)]
        ly0 = t / 2 - 0.02
        el.add(box(0.012, ly0, 0.008, w - 0.012, ly0 + 0.04, h - 0.012, lm, bev=0.003))
        hx = w - 0.07 if hinge_left else 0.07
        for yy, sgn in ((ly0, -1), (ly0 + 0.04, 1)):
            el.add(boxc(hx, yy + sgn * 0.004, 1.0, 0.05, 0.008, 0.05, 'Black_Metal', bev=0.003))
            el.add(cyl(hx, yy, 1.0, 1.0, 0.009, 'Black_Metal', n=16, axis='Y') if False else
                   boxc(hx, yy + sgn * 0.025, 1.0, 0.018, 0.042, 0.018, 'Black_Metal', bev=0.006))
            lever_x0 = hx - (0.13 if hinge_left else -0.13)
            el.add(box(min(hx, lever_x0) - 0.009, yy + sgn * 0.046 - 0.009, 0.991, max(hx, lever_x0) + 0.009,
                       yy + sgn * 0.046 + 0.009, 1.009, 'Black_Metal', bev=0.006))
    else:  # entrance
        fm = 'Frame_Anthracite'
        fw = 0.08
        y0, fd = 0.04, 0.10
        el += [box(0, y0, 0, fw, y0 + fd, h, fm, bev=0.003), box(w - fw, y0, 0, w, y0 + fd, h, fm, bev=0.003),
               box(fw, y0, h - fw, w - fw, y0 + fd, h, fm, bev=0.003)]
        el.add(box(fw - 0.005, y0 + 0.01, 0.005, w - fw + 0.005, y0 + 0.08, h - fw + 0.005, 'Oak_Door', bev=0.004))
        # vertical glass slit
        el.add(box(w - fw - 0.20, y0 + 0.0, 0.30, w - fw - 0.10, y0 + 0.09, h - fw - 0.30, 'Glass_Window'))
        # long bar handle outside, small inside
        hx = fw + 0.12
        el.add(box(hx - 0.015, y0 - 0.06, 0.55, hx + 0.015, y0 - 0.04, 1.75, 'Black_Metal', bev=0.006))
        for zz in (0.65, 1.65):
            el.add(box(hx - 0.008, y0 - 0.05, zz - 0.008, hx + 0.008, y0 + 0.01, zz + 0.008, 'Black_Metal'))
        el.add(box(hx - 0.06, y0 + 0.08, 1.0, hx + 0.08, y0 + 0.10, 1.02, 'Black_Metal', bev=0.006))
        el.add(box(-0.02, -0.04, -0.02, w + 0.02, y0 + 0.01, 0.0, 'Frame_Anthracite'))
    return el.finish()


def define_openings():
    """Openings (cut into walls) + register fills."""
    S = 'Ściana zewn. S'; N = 'Ściana zewn. N'; Wg = 'Ściana zewn. W (szczytowa)'; E = 'Ściana zewn. E (szczytowa)'
    O = []
    # ground floor windows  (sill +0.85, h 1.35)
    O.append(dict(name='O-01 Okno N (jadalnia)', wall=N, side='N', a=(1.042, 2.790), z=(0.85, 2.20), st='GF', kind='casement', n=2))
    O.append(dict(name='O-02 Okno N (kuchnia)', wall=N, side='N', a=(6.221, 7.969), z=(0.85, 2.20), st='GF', kind='casement', n=2))
    O.append(dict(name='O-03 Okno E (salon)', wall=E, side='E', a=(1.075, 3.075), z=(0.85, 2.20), st='GF', kind='casement', n=2))
    O.append(dict(name='O-04 Okno E (salon)', wall=E, side='E', a=(5.728, 6.626), z=(0.85, 2.20), st='GF', kind='casement', n=1))
    O.append(dict(name='D-02 Drzwi tarasowe HS', wall=Wg, side='W', a=(2.747, 5.528), z=(0.0, 2.40), st='GF', kind='hs'))
    O.append(dict(name='D-01 Drzwi wejściowe', wall=Wg, side='W', a=(0.478, 1.380), z=(0.0, 2.10), st='GF', kind='entrance'))
    # first floor gable windows
    O.append(dict(name='O-05 Okno E (pokój)', wall=E, side='E', a=(1.473, 3.075), z=(3.65, 4.90), st='UF', kind='casement', n=2))
    O.append(dict(name='O-06 Okno E (pokój)', wall=E, side='E', a=(3.898, 5.500), z=(3.65, 4.90), st='UF', kind='casement', n=2))
    O.append(dict(name='O-07 Przeszklenie szczytu W (pustka)', wall=Wg, side='W', a=(2.747, 5.528), z=(2.80, 4.90), st='UF', kind='fixed', n=3))
    # vestibule door
    O.append(dict(name='D-03 Drzwi zewn. wiatrołapu', wall='Wiatrołap – ściana N', side='N', a=(-1.300, -0.403),
                  z=(0.0, 2.10), st='GF', kind='entrance', t=0.203, outer=1.790))
    # interior doors
    O.append(dict(name='D-04 Drzwi – łazienka parter', wall='Ścianka GF-2', side='E', a=(2.927, 3.727), z=(0, 2.05),
                  st='GF', kind='interior', t=TP, outer=6.732))
    O.append(dict(name='D-05 Drzwi – kotłownia', wall='Ścianka GF-5', side='E', a=(3.408, 4.208), z=(0, 2.05),
                  st='GF', kind='interior', t=TP, outer=5.030))
    O.append(dict(name='D-06 Drzwi – łazienka piętro', wall='Ścianka UF-4', side='N', a=(4.824, 5.726), z=(UF, UF + 2.05),
                  st='UF', kind='interior', t=TP, outer=4.824))
    O.append(dict(name='D-07 Drzwi – pokój', wall='Ścianka UF-2b', side='W', a=(5.356, 6.156), z=(UF, UF + 2.05),
                  st='UF', kind='interior', t=TP, outer=6.597))
    for o in O:
        w = WALLS[o["wall"]]
        a0, a1 = o["a"]
        z0, z1 = o["z"]
        if o["side"] in ('N', 'S'):
            add_opening(o["wall"], a0, a1, w["y0"], w["y1"], z0, z1, o["name"])
        else:
            add_opening(o["wall"], w["x0"], w["x1"], a0, a1, z0, z1, o["name"])
    return O


def build_fills(O):
    for o in O:
        a0, a1 = o["a"]; z0, z1 = o["z"]
        t = o.get("t", T)
        if o["kind"] in ('casement', 'fixed'):
            window(o["name"], o["wall"], o["side"], a0, a1, z0, z1, o["st"], o["kind"], o.get("n", 1),
                   sill=not (o["kind"] == 'fixed'))
        elif o["kind"] == 'hs':
            sliding_door(o["name"], o["side"], a0, a1, z0, z1, o["st"])
        elif o["kind"] == 'entrance':
            door(o["name"], o["side"], a0, a1, z0, z1, o["st"], t, 'entrance', outer=o.get("outer"))
        else:
            door(o["name"], o["side"], a0, a1, z0, z1, o["st"], t, 'interior', outer=o.get("outer"))
    for name, w in WALLS.items():
        ARCH["walls"].append(dict((k, v) for k, v in w.items()))


# ----------------------------------------------------------------------------
# stairs + railings
# ----------------------------------------------------------------------------
RISER, TREAD = 0.175, 0.26


def build_stairs():
    yA, yB = 1.675, 2.577           # east flight width (y)
    xA, xB = VOID_X, 3.714          # north flight width (x)
    x_start = 5.797
    cap = 0.04
    # --- flight 1 (steps 1..8, going west)
    el = El('Bieg schodów 1 (st. 1–8)', 'IfcStairFlight', 'GF', coll_name='GF_Stairs', ptype='STRAIGHT',
            props=dict(NumberOfRiser=9, NumberOfTreads=8, RiserHeight=RISER, TreadLength=TREAD))
    prof = [(x_start, 0.0)]
    for i in range(1, 9):
        xr = x_start - TREAD * (i - 1)
        prof += [(xr, RISER * i - cap), (xr - TREAD, RISER * i - cap)]
    land_top = RISER * 9
    xl = x_start - TREAD * 8
    # soffit
    slope = RISER / TREAD
    prof += [(xl, land_top - 0.30)]
    prof += [(x_start - 0.05, 0.0)]
    # build in XZ plane extruded along y
    body = prism([(p[0], p[1]) for p in prof], yA, yB, 'Plaster_White', plane='XZ')
    el.add(body)
    for i in range(1, 9):
        xr = x_start - TREAD * (i - 1)
        el.add(box(xr - TREAD - 0.0, yA, RISER * i - cap, xr + 0.025, yB, RISER * i, 'Oak_Stair', bev=0.003))
    el.finish()
    # --- landing
    el = El('Spocznik schodów (st. 9, +1,575)', 'IfcSlab', 'GF', coll_name='GF_Stairs', ptype='LANDING')
    el.add(box(xA, yA, land_top - 0.30, xB, yB, land_top - cap, 'Plaster_White'))
    el.add(box(xA, yA, land_top - cap, xB + 0.025, yB, land_top, 'Oak_Stair', bev=0.003))
    el.finish()
    # --- flight 2 (steps 10..15 + arrival, going north)
    el = El('Bieg schodów 2 (st. 10–16)', 'IfcStairFlight', 'GF', coll_name='GF_Stairs', ptype='STRAIGHT',
            props=dict(NumberOfRiser=7, NumberOfTreads=6, RiserHeight=RISER, TreadLength=TREAD))
    prof = [(yB, land_top - 0.30), (yB, land_top)]
    for k, i in enumerate(range(10, 16)):
        yr = yB + TREAD * k
        prof += [(yr, RISER * i - cap), (yr + TREAD, RISER * i - cap)]
    y_end = yB + TREAD * 6
    prof += [(y_end, UF - 0.30)]
    body = prism(prof, xA, xB, 'Plaster_White', plane='YZ')
    el.add(body)
    for k, i in enumerate(range(10, 16)):
        yr = yB + TREAD * k
        el.add(box(xA, yr - 0.025, RISER * i - cap, xB, yr + TREAD, RISER * i, 'Oak_Stair', bev=0.003))
    el.finish()
    # --- railings (glass + oak handrail)
    def glass_rail(name, pts_bottom, height, storey, normal_axis, coord):
        """pts_bottom: list of (u, z) along the edge; glass panel plane at fixed coord."""
        el = El(name, 'IfcRailing', storey, coll_name=storey + "_Railings", ptype='GUARDRAIL',
                props=dict(Height=height))
        u0, zb0 = pts_bottom[0]; u1, zb1 = pts_bottom[-1]
        poly = [(u0, zb0 + 0.02), (u1, zb1 + 0.02), (u1, zb1 + height - 0.06), (u0, zb0 + height - 0.06)]
        if normal_axis == 'x':
            el.add(prism(poly, coord - 0.006, coord + 0.006, 'Glass_Railing', plane='YZ'))
            el.add(tube([(coord, u0, zb0 + height - 0.03), (coord, u1, zb1 + height - 0.03)], 0.026, 'Oak_Stair'))
            for u, zb in ((u0, zb0), (u1, zb1)):
                pass
        else:
            el.add(prism(poly, coord - 0.006, coord + 0.006, 'Glass_Railing', plane='XZ'))
            el.add(tube([(u0, coord, zb0 + height - 0.03), (u1, coord, zb1 + height - 0.03)], 0.026, 'Oak_Stair'))
        # stainless clamps
        n = max(2, int(abs(u1 - u0) / 0.8) + 1)
        for i in range(n):
            f = (i + 0.5) / n
            u = u0 + (u1 - u0) * f
            zb = zb0 + (zb1 - zb0) * f
            if normal_axis == 'x':
                el.add(boxc(coord, u, zb + 0.05, 0.03, 0.05, 0.06, 'Steel_Brushed', bev=0.004))
            else:
                el.add(boxc(u, coord, zb + 0.05, 0.05, 0.03, 0.06, 'Steel_Brushed', bev=0.004))
        return el.finish()

    # stair flight 1 open side (south, y = yA)
    glass_rail('Balustrada biegu 1', [(x_start, 0.0), (xl, land_top - RISER)], 1.0, 'GF', 'y', yA + 0.01)
    glass_rail('Balustrada spocznika S', [(xl, land_top), (xA, land_top)], 1.0, 'GF', 'y', yA + 0.01)
    glass_rail('Balustrada spocznika W', [(yA, land_top), (yB, land_top)], 1.0, 'GF', 'x', xA + 0.01)
    glass_rail('Balustrada biegu 2', [(yB, land_top), (y_end, UF - RISER)], 1.0, 'GF', 'x', xA + 0.01)
    # first floor edges
    glass_rail('Balustrada pustki S', [(T, UF), (yA, UF)], 1.0, 'UF', 'x', VOID_X + 0.012)
    glass_rail('Balustrada pustki N', [(y_end, UF), (D - T, UF)], 1.0, 'UF', 'x', VOID_X + 0.012)
    glass_rail('Balustrada otworu schodowego S', [(VOID_X, UF), (5.797, UF)], 1.0, 'UF', 'y', yA - 0.012)
    glass_rail('Balustrada otworu schodowego E', [(yA, UF), (yB, UF)], 1.0, 'UF', 'x', 5.797 + 0.012)


def spaces():
    S = ARCH["spaces"]
    S.append(dict(name='0.1', long='Тамбур / Wiatrołap', st='GF', poly=[(-1.503, 0.199), (0, 0.199), (0, 1.587), (-1.503, 1.587)], h=2.40))
    S.append(dict(name='0.2', long='Кухня-столовая-гостиная / Kuchnia + jadalnia + salon', st='GF',
                  poly=[(T, T), (W - T, T), (W - T, D - T), (T, D - T), (T, T)][:4], h=2.50,
                  holes=[[(3.714, 2.577), (6.732, 2.577), (6.732, 4.824), (3.714, 4.824)]]))
    S.append(dict(name='0.3', long='Санузел / Łazienka', st='GF', poly=[(5.030, 2.712), (6.597, 2.712), (6.597, 4.689), (5.030, 4.689)], h=2.50))
    S.append(dict(name='0.4', long='Котельная / Kotłownia', st='GF', poly=[(3.849, 2.712), (4.899, 2.712), (4.899, 4.689), (3.849, 4.689)], h=2.50))
    S.append(dict(name='1.1', long='Холл / Hol', st='UF', poly=[(VOID_X, 4.139), (3.714, 4.139), (3.714, 4.824), (6.597, 4.824), (6.597, D - T), (VOID_X, D - T)], h=2.60))
    S.append(dict(name='1.2', long='Спальня / Pokój', st='UF', poly=[(VOID_X, T), (W - T, T), (W - T, D - T), (6.732, D - T), (6.732, 2.577), (5.797, 2.577), (5.797, 1.675), (VOID_X, 1.675)], h=2.60))
    S.append(dict(name='1.3', long='Ванная / Łazienka', st='UF', poly=[(3.849, 2.712), (6.597, 2.712), (6.597, 4.689), (3.849, 4.689)], h=2.60))
    S.append(dict(name='1.4', long='Второй свет над столовой / Pustka', st='UF', poly=[(T, T), (VOID_X, T), (VOID_X, D - T), (T, D - T)], h=3.9))
