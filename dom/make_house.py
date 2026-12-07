"""Простой двухэтажный дом 11 x 9 м -> DXF для AutoCAD.

Выход:
  dom_2etazha.dxf    — 2D: планы 1 и 2 этажа, главный и боковой фасады,
                       экспликация, лист А3 (М 1:100) в paperspace.
  dom_2etazha_3d.dxf — 3D-модель из MESH (стены, перекрытия, лестница, крыша).
Единицы: 1 ед. = 1 мм. Отметки в метрах.
"""
import math
from pathlib import Path

import ezdxf
from ezdxf.render import MeshBuilder
from ezdxf.enums import TextEntityAlignment
from shapely.geometry import box as sbox
from shapely.ops import unary_union

OUT = Path(__file__).parent

# ---------------------------------------------------------------- параметры
L, W = 11000, 9000           # габарит по X (фасад) и по Y (глубина)
T_EXT, T_PART = 300, 120     # толщина наружной стены и перегородки
H1 = 3000                    # отметка пола 2 этажа
CEIL1, CEIL2 = 2800, 5500    # потолки 1 и 2 этажа
WALL_TOP = 5700              # верх наружных стен (низ кровли у стены)
GROUND = -450                # земля
SLOPE = 0.6                  # уклон кровли (~31°)
OVH = 500                    # вынос карниза
ROOF_T = 300                 # толщина кровли по вертикали
RIDGE = 6000 + (W / 2) * SLOPE          # 8700 — конёк
EAVE_TOP = 6000 - OVH * SLOPE           # 5700 — верх карниза
EAVE_BOT = EAVE_TOP - ROOF_T            # 5400 — низ карниза
N_RISERS, TREAD = 17, 260
STAIR_X0, STAIR_X1, STAIR_Y0 = 5060, 6160, 3000
STAIR_Y1 = STAIR_Y0 + (N_RISERS - 1) * TREAD   # 7160

# стены: имя -> (ось, c0, c1, a0, a1): вдоль оси координата a0..a1, толщина c0..c1
EXT = {
    "S": ("x", 0, T_EXT, 0, L),
    "N": ("x", W - T_EXT, W, 0, L),
    "W": ("y", 0, T_EXT, 0, W),
    "E": ("y", L - T_EXT, L, 0, W),
}
PART_COMMON = {
    "A": ("y", 4940, 5060, T_EXT, W - T_EXT),
    "B": ("y", 7260, 7380, T_EXT, W - T_EXT),
}
PART = {
    1: {**PART_COMMON, "P1": ("x", 2500, 2620, 7380, L - T_EXT)},
    2: {**PART_COMMON,
        "P2": ("x", 4440, 4560, T_EXT, 4940),
        "P3": ("x", 3000, 3120, 7380, L - T_EXT)},
}
WALLS = {f: {**EXT, **PART[f]} for f in (1, 2)}

Z1 = dict(win=(900, 2400), small=(1500, 2100), door=(0, 2100), arch=(0, 2400))


def op(wall, a0, a1, kind, into=None, hinge=None):
    return dict(wall=wall, a0=a0, a1=a1, kind=kind, into=into, hinge=hinge)


OPENINGS = {
    1: [
        op("S", 900, 2400, "win"), op("S", 2900, 4400, "win"),
        op("S", 6000, 7000, "door", into=+1, hinge=1),
        op("S", 8700, 9300, "small"),
        op("N", 1900, 3400, "win"), op("N", 8300, 9800, "win"),
        op("W", 3750, 5250, "win"), op("E", 5000, 6500, "win"),
        op("A", 1200, 2400, "arch"),
        op("B", 1200, 2000, "door", into=+1, hinge=0),
        op("B", 4000, 4900, "door", into=+1, hinge=1),
    ],
    2: [
        op("S", 900, 2400, "win"), op("S", 2900, 4400, "win"),
        op("S", 6000, 7000, "win"), op("S", 8700, 9300, "small"),
        op("N", 1900, 3400, "win"), op("N", 8300, 9800, "win"),
        op("W", 1600, 3100, "win"), op("W", 5900, 7400, "win"),
        op("E", 5000, 6500, "win"),
        op("A", 1500, 2300, "door", into=-1, hinge=0),
        op("A", 7700, 8500, "door", into=-1, hinge=1),
        op("B", 1200, 2000, "door", into=+1, hinge=0),
        op("B", 5000, 5800, "door", into=+1, hinge=1),
    ],
}

ROOMS = {
    1: [("Гостиная", (300, 4940, 300, 8700), (2620, 4500)),
        ("Холл", (5060, 7260, 300, 8700), (6710, 2300)),
        ("Санузел", (7380, 10700, 300, 2500), (9300, 1400)),
        ("Кухня-столовая", (7380, 10700, 2620, 8700), (9040, 6000))],
    2: [("Спальня 1", (300, 4940, 300, 4440), (2620, 3300)),
        ("Спальня 2", (300, 4940, 4560, 8700), (2620, 4900 + 900)),
        ("Холл", (5060, 7260, 300, 8700), (6710, 2300)),
        ("Санузел", (7380, 10700, 300, 3000), (9300, 2000)),
        ("Спальня 3", (7380, 10700, 3120, 8700), (9040, 3900))],
}
STAIR_VOID = (STAIR_X0, STAIR_X1, STAIR_Y0, STAIR_Y1)


def room_area(name, r, floor):
    a = (r[1] - r[0]) * (r[3] - r[2])
    if floor == 2 and name == "Холл":
        v = STAIR_VOID
        a -= (v[1] - v[0]) * (v[3] - v[2])
    return a / 1e6


def wall_rect(w):
    ax, c0, c1, a0, a1 = w
    return (a0, a1, c0, c1) if ax == "x" else (c0, c1, a0, a1)


def opening_rect(f, o):
    ax, c0, c1, _, _ = WALLS[f][o["wall"]]
    return (o["a0"], o["a1"], c0, c1) if ax == "x" else (c0, c1, o["a0"], o["a1"])


def opening_z(f, o):
    z0, z1 = Z1[o["kind"]]
    base = 0 if f == 1 else H1
    return z0 + base, z1 + base


# ================================================================ 2D-чертёж
def new_doc():
    doc = ezdxf.new("R2018", setup=True, units=ezdxf.units.MM)
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LTSCALE"] = 300
    doc.header["$PSLTSCALE"] = 0
    doc.header["$LWDISPLAY"] = 1
    doc.styles.new("ARIAL", dxfattribs={"font": "arial.ttf"})
    return doc


LAYERS = [  # имя, цвет, вес (сотые мм), тип линии
    ("A-WALL", 7, 50, "Continuous"),
    ("A-WALL-HATCH", 8, 13, "Continuous"),
    ("A-DOOR", 3, 25, "Continuous"),
    ("A-WIND", 4, 25, "Continuous"),
    ("A-STAIR", 6, 25, "Continuous"),
    ("A-STAIR-ABOVE", 6, 18, "DASHED"),
    ("A-RAIL", 6, 25, "Continuous"),
    ("A-PORCH", 7, 25, "Continuous"),
    ("A-ROOM", 2, 18, "Continuous"),
    ("A-DIMS", 1, 18, "Continuous"),
    ("A-TEXT", 7, 25, "Continuous"),
    ("A-ELEV", 7, 35, "Continuous"),
    ("A-ELEV-WIND", 4, 18, "Continuous"),
    ("A-ROOF", 30, 35, "Continuous"),
    ("A-ROOF-HATCH", 8, 13, "Continuous"),
    ("A-GRND", 7, 70, "Continuous"),
    ("A-LEVEL", 7, 18, "Continuous"),
    ("A-TITLE", 7, 50, "Continuous"),
    ("A-VPORT", 8, 13, "Continuous"),
]


def setup_layers(doc):
    for name, color, lw, lt in LAYERS:
        doc.layers.add(name, color=color, linetype=lt, lineweight=lw)
    vp = doc.layers.get("A-VPORT")
    vp.off()  # рамку видового экрана не показываем и не печатаем
    vp.dxf.plot = 0
    ds = doc.dimstyles.new("ARCH100")
    ds.dxf.dimtxt = 250
    ds.dxf.dimtxsty = "ARIAL"
    ds.dxf.dimasz = 120
    ds.dxf.dimtsz = 0
    ds.set_arrows(blk=ezdxf.ARROWS.architectural_tick)
    ds.dxf.dimexe = 100
    ds.dxf.dimexo = 100
    ds.dxf.dimgap = 60
    ds.dxf.dimtad = 1
    ds.dxf.dimtih = 0
    ds.dxf.dimtoh = 0
    ds.dxf.dimdec = 0
    ds.dxf.dimlunit = 2
    ds.dxf.dimzin = 8
    ds.dxf.dimscale = 1
    ds.dxf.dimtmove = 2   # текст можно двигать без выноски
    ds.dxf.dimdle = 100   # удлинение размерной линии за засечку


def txt(msp, s, pos, h=250, layer="A-TEXT", align=TextEntityAlignment.MIDDLE_CENTER):
    t = msp.add_text(s, height=h, dxfattribs={"layer": layer, "style": "ARIAL"})
    t.set_placement(pos, align=align)
    return t


def rect_pts(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def poly(msp, pts, layer, close=True, ox=0, oy=0):
    return msp.add_lwpolyline([(x + ox, y + oy) for x, y in pts], close=close,
                              dxfattribs={"layer": layer})


def line(msp, p, q, layer, ox=0, oy=0):
    return msp.add_line((p[0] + ox, p[1] + oy), (q[0] + ox, q[1] + oy),
                        dxfattribs={"layer": layer})


def draw_plan(msp, f, ox, oy):
    walls = WALLS[f]
    geom = unary_union([sbox(*(lambda r: (r[0], r[2], r[1], r[3]))(wall_rect(w)))
                        for w in walls.values()])
    holes = unary_union([sbox(*(lambda r: (r[0], r[2], r[1], r[3]))(opening_rect(f, o)))
                         for o in OPENINGS[f]])
    geom = geom.difference(holes)
    polys = list(geom.geoms) if hasattr(geom, "geoms") else [geom]
    for pg in polys:
        hatch = msp.add_hatch(dxfattribs={"layer": "A-WALL-HATCH"})
        hatch.set_pattern_fill("ANSI31", scale=40)
        ext = [(x + ox, y + oy) for x, y in pg.exterior.coords[:-1]]
        hatch.paths.add_polyline_path(ext, is_closed=True, flags=1)
        poly(msp, pg.exterior.coords[:-1], "A-WALL", ox=ox, oy=oy)
        for ring in pg.interiors:
            pts = [(x + ox, y + oy) for x, y in ring.coords[:-1]]
            hatch.paths.add_polyline_path(pts, is_closed=True, flags=0)
            poly(msp, ring.coords[:-1], "A-WALL", ox=ox, oy=oy)

    for o in OPENINGS[f]:
        ax, c0, c1, _, _ = walls[o["wall"]]
        a0, a1 = o["a0"], o["a1"]
        P = (lambda a, c: (a, c)) if ax == "x" else (lambda a, c: (c, a))
        if o["kind"] in ("win", "small"):
            mid = (c0 + c1) / 2
            for c in (c0, c1, mid - 25, mid + 25):
                line(msp, P(a0, c), P(a1, c), "A-WIND", ox, oy)
        elif o["kind"] == "door":
            face = c1 if o["into"] > 0 else c0
            hinge_a, other_a = (a1, a0) if o["hinge"] else (a0, a1)
            w = a1 - a0
            h = P(hinge_a, face)
            leaf_end = P(hinge_a, face + o["into"] * w)
            closed = P(other_a, face)
            line(msp, h, leaf_end, "A-DOOR", ox, oy)
            ang_c = math.degrees(math.atan2(closed[1] - h[1], closed[0] - h[0]))
            ang_o = math.degrees(math.atan2(leaf_end[1] - h[1], leaf_end[0] - h[0]))
            if (ang_o - ang_c) % 360 == 90:
                s, e = ang_c, ang_o
            else:
                s, e = ang_o, ang_c
            msp.add_arc((h[0] + ox, h[1] + oy), w, s, e, dxfattribs={"layer": "A-DOOR"})

    # лестница
    cut = 7 if f == 1 else N_RISERS
    for i in range(N_RISERS):
        y = STAIR_Y0 + i * TREAD
        lay = "A-STAIR" if i <= cut else "A-STAIR-ABOVE"
        line(msp, (STAIR_X0, y), (STAIR_X1, y), lay, ox, oy)
    xm = (STAIR_X0 + STAIR_X1) / 2
    if f == 1:
        ycut = STAIR_Y0 + cut * TREAD + 130
        line(msp, (STAIR_X1, STAIR_Y0), (STAIR_X1, ycut), "A-STAIR", ox, oy)
        line(msp, (STAIR_X1, ycut), (STAIR_X1, STAIR_Y1), "A-STAIR-ABOVE", ox, oy)
        # линия обрыва
        zz = [(STAIR_X0, ycut - 150), (xm - 120, ycut - 40), (xm - 40, ycut + 120),
              (xm + 40, ycut - 120), (xm + 120, ycut + 40), (STAIR_X1, ycut + 150)]
        poly(msp, zz, "A-STAIR", close=False, ox=ox, oy=oy)
        arrow = [(xm, STAIR_Y0 + 130), (xm, ycut - 250)]
        label, lab_y = "вверх", STAIR_Y0 - 250
    else:
        line(msp, (STAIR_X1, STAIR_Y0), (STAIR_X1, STAIR_Y1), "A-STAIR", ox, oy)
        arrow = [(xm, STAIR_Y1 - 130), (xm, STAIR_Y0 + 130)]
        label, lab_y = "вниз", STAIR_Y1 + 250
        # ограждение проёма
        poly(msp, [(STAIR_X1, STAIR_Y0 - 50), (STAIR_X1 + 50, STAIR_Y0 - 50),
                   (STAIR_X1 + 50, STAIR_Y1), (STAIR_X1, STAIR_Y1)], "A-RAIL", ox=ox, oy=oy)
        poly(msp, [(STAIR_X0, STAIR_Y0 - 50), (STAIR_X1, STAIR_Y0 - 50),
                   (STAIR_X1, STAIR_Y0), (STAIR_X0, STAIR_Y0)], "A-RAIL", ox=ox, oy=oy)
    line(msp, arrow[0], arrow[1], "A-STAIR", ox, oy)
    d = -1 if arrow[1][1] < arrow[0][1] else 1
    tip = arrow[1]
    poly(msp, [tip, (tip[0] - 80, tip[1] - d * 200), (tip[0] + 80, tip[1] - d * 200)],
         "A-STAIR", ox=ox, oy=oy)
    msp.add_circle((arrow[0][0] + ox, arrow[0][1] + oy), 40, dxfattribs={"layer": "A-STAIR"})
    txt(msp, label, (xm + ox, lab_y + oy), 180, "A-STAIR")

    # крыльцо (только 1 этаж)
    if f == 1:
        poly(msp, rect_pts(5600, 7400, -900, 0), "A-PORCH", ox=ox, oy=oy)
        for y in (-300, -600):
            line(msp, (5600, y), (7400, y), "A-PORCH", ox, oy)

    # помещения
    for i, (name, r, pos) in enumerate(ROOMS[f], 1):
        a = room_area(name, r, f)
        num = f"{f}.{i}"
        txt(msp, f"{num} {name}", (pos[0] + ox, pos[1] + oy + 170), 220, "A-ROOM")
        txt(msp, f"{a:.2f} м²".replace(".", ","), (pos[0] + ox, pos[1] + oy - 170), 200, "A-ROOM")

    # размеры
    def chain(points, base, axis, at=0):
        """Цепочка размеров; at — координата грани стены, откуда идут выносные."""
        pts = sorted(set(points))
        for p, q in zip(pts, pts[1:]):
            if axis == "x":
                d = msp.add_linear_dim(base=(ox, base + oy), p1=(p + ox, at + oy), p2=(q + ox, at + oy),
                                       angle=0, dimstyle="ARCH100",
                                       dxfattribs={"layer": "A-DIMS"})
            else:
                d = msp.add_linear_dim(base=(base + ox, oy), p1=(at + ox, p + oy), p2=(at + ox, q + oy),
                                       angle=90, dimstyle="ARCH100",
                                       dxfattribs={"layer": "A-DIMS"})
            if q - p < 700:  # узкий участок — текст над соседней цепочкой не налезет
                d.set_location((((p + q) / 2 + ox, base + oy + 380) if axis == "x"
                                else (base + ox - 380, (p + q) / 2 + oy)), leader=False)
            d.render()

    sx = [0, L] + [v for o in OPENINGS[f] if o["wall"] == "S" for v in (o["a0"], o["a1"])]
    wy = [0, W] + [v for o in OPENINGS[f] if o["wall"] == "W" for v in (o["a0"], o["a1"])]
    nx = [0, L] + [v for o in OPENINGS[f] if o["wall"] == "N" for v in (o["a0"], o["a1"])]
    ey = [0, W] + [v for o in OPENINGS[f] if o["wall"] == "E" for v in (o["a0"], o["a1"])]
    chain(sx, -1500, "x")
    chain([0, L], -2200, "x")
    chain(wy, -1500, "y")
    chain([0, W], -2200, "y")
    chain(nx, W + 700, "x", at=W)
    chain(ey, L + 700, "y", at=L)

    title = "План 1-го этажа  М 1:100" if f == 1 else "План 2-го этажа  М 1:100"
    t = txt(msp, title, (L / 2 + ox, W + 1700 + oy), 400)
    lvl = "±0,000" if f == 1 else "+3,000"
    txt(msp, lvl, (2620 + ox, 900 + oy), 200, "A-LEVEL")
    return t


def level_mark(msp, x, z, text, side=-1, oy=0, ext_from=None, below=False):
    """Отметка уровня: треугольник на уровне z и полка с текстом. side=-1 — слева.
    below=True — полка под уровнем (для отметки земли, чтобы не налезала на ±0,000)."""
    y = z + oy
    k = -1 if below else 1
    if ext_from is not None:
        line(msp, (ext_from, y), (x, y), "A-LEVEL")
    poly(msp, [(x, y), (x - 150, y + k * 250), (x + 150, y + k * 250)], "A-LEVEL")
    shelf = x + side * 1300
    line(msp, (x, y + k * 250), (shelf, y + k * 250), "A-LEVEL")
    line(msp, (x, y), (x, y + k * 250), "A-LEVEL")
    txt(msp, text, ((x + shelf) / 2, y + k * 250 + k * 60), 220, "A-LEVEL",
        align=TextEntityAlignment.BOTTOM_CENTER if not below else TextEntityAlignment.TOP_CENTER)


def elev_window(msp, a0, a1, z0, z1, ox, oy):
    poly(msp, rect_pts(a0 + ox, a1 + ox, z0 + oy, z1 + oy), "A-ELEV")
    f = 60
    poly(msp, rect_pts(a0 + f + ox, a1 - f + ox, z0 + f + oy, z1 - f + oy), "A-ELEV-WIND")
    if a1 - a0 >= 1000:
        m = (a0 + a1) / 2
        line(msp, (m + ox, z0 + f + oy), (m + ox, z1 - f + oy), "A-ELEV-WIND")
        if z1 - z0 >= 1200:
            line(msp, (a0 + f + ox, z1 - 450 + oy), (a1 - f + ox, z1 - 450 + oy), "A-ELEV-WIND")
    # отлив
    poly(msp, rect_pts(a0 - 40 + ox, a1 + 40 + ox, z0 - 50 + oy, z0 + oy), "A-ELEV")


def draw_front_facade(msp, ox, oy):
    """Южный фасад: горизонталь = X, вертикаль = Z."""
    line(msp, (-1500 + ox, GROUND + oy), (L + 1500 + ox, GROUND + oy), "A-GRND")
    poly(msp, rect_pts(ox, L + ox, GROUND + oy, EAVE_BOT + oy), "A-ELEV")
    line(msp, (ox, oy), (L + ox, oy), "A-ELEV")  # верх цоколя
    # кровля: карниз + скат
    poly(msp, rect_pts(-OVH + ox, L + OVH + ox, EAVE_BOT + oy, EAVE_TOP + oy), "A-ROOF")
    roof = rect_pts(-OVH + ox, L + OVH + ox, EAVE_TOP + oy, RIDGE + oy)
    poly(msp, roof, "A-ROOF")
    h = msp.add_hatch(dxfattribs={"layer": "A-ROOF-HATCH"})
    h.set_pattern_fill("LINE", scale=60)
    h.paths.add_polyline_path(roof, is_closed=True)
    # проёмы
    for f in (1, 2):
        for o in OPENINGS[f]:
            if o["wall"] != "S":
                continue
            z0, z1 = opening_z(f, o)
            if o["kind"] == "door":
                poly(msp, rect_pts(o["a0"] + ox, o["a1"] + ox, z0 + oy, z1 + oy), "A-ELEV")
                poly(msp, rect_pts(o["a0"] + 60 + ox, o["a1"] - 60 + ox, z0 + oy, z1 - 60 + oy),
                     "A-ELEV-WIND")
                poly(msp, rect_pts(o["a0"] + 250 + ox, o["a1"] - 250 + ox, 1100 + oy, 1900 + oy),
                     "A-ELEV-WIND")
                msp.add_circle((o["a1"] - 160 + ox, 1000 + oy), 35, dxfattribs={"layer": "A-ELEV"})
            else:
                elev_window(msp, o["a0"], o["a1"], z0, z1, ox, oy)
    # крыльцо: 3 ступени по 150
    for i, (x0, x1) in enumerate([(5600, 7400), (5700, 7300), (5800, 7200)]):
        poly(msp, rect_pts(x0 + ox, x1 + ox, GROUND + i * 150 + oy, GROUND + (i + 1) * 150 + oy),
             "A-ELEV")
    xm = ox - 400
    for z, s in [(GROUND, "-0,450"), (0, "±0,000"), (H1, "+3,000"),
                 (EAVE_BOT, "+5,400"), (RIDGE, "+8,700")]:
        level_mark(msp, xm, z, s, side=-1, oy=oy, below=(z == GROUND),
                   ext_from=ox - (OVH if z >= EAVE_BOT else 0))
    txt(msp, "Главный фасад (южный)  М 1:100", (L / 2 + ox, RIDGE + 700 + oy), 400)


def draw_side_facade(msp, ox, oy):
    """Восточный фасад: горизонталь = Y (слева юг), вертикаль = Z."""
    line(msp, (-1000 + ox, GROUND + oy), (W + 1000 + ox, GROUND + oy), "A-GRND")

    def top(y):
        return RIDGE - abs(y - W / 2) * SLOPE

    under = lambda y: top(y) - ROOF_T
    poly(msp, [(ox, GROUND + oy), (W + ox, GROUND + oy), (W + ox, under(W) + oy),
               (W / 2 + ox, under(W / 2) + oy), (ox, under(0) + oy)], "A-ELEV")
    line(msp, (ox, oy), (W + ox, oy), "A-ELEV")
    roof = [(-OVH, top(-OVH)), (W / 2, top(W / 2)), (W + OVH, top(W + OVH)),
            (W + OVH, under(W + OVH)), (W / 2, under(W / 2)), (-OVH, under(-OVH))]
    poly(msp, roof, "A-ROOF", ox=ox, oy=oy)
    for f in (1, 2):
        for o in OPENINGS[f]:
            if o["wall"] == "E":
                z0, z1 = opening_z(f, o)
                elev_window(msp, o["a0"], o["a1"], z0, z1, ox, oy)
    # крыльцо сбоку (видно торцом): ступени у y = -900..0
    for i in range(3):
        y0 = -900 + i * 300
        poly(msp, rect_pts(y0 + ox, ox, GROUND + i * 150 + oy, GROUND + (i + 1) * 150 + oy),
             "A-ELEV")
    xm = ox - 1200
    for z, s in [(GROUND, "-0,450"), (0, "±0,000"), (H1, "+3,000"),
                 (EAVE_BOT, "+5,400"), (RIDGE, "+8,700")]:
        level_mark(msp, xm, z, s, side=-1, oy=oy, below=(z == GROUND),
                   ext_from=ox - (OVH if z >= EAVE_BOT else 900 if z <= 0 else 0)
                   if z != RIDGE else ox + W / 2)
    txt(msp, "Боковой фасад (восточный)  М 1:100", (W / 2 + ox, RIDGE + 700 + oy), 400)


def draw_schedule(msp, x0, y0):
    rows = []
    total = 0
    for f in (1, 2):
        for i, (name, r, _) in enumerate(ROOMS[f], 1):
            a = room_area(name, r, f)
            total += a
            rows.append((f"{f}.{i}", name, f"{a:.2f}".replace(".", ",")))
    cols = [800, 4000, 2200]
    rh = 600
    xs = [x0]
    for c in cols:
        xs.append(xs[-1] + c)
    txt(msp, "Экспликация помещений", (x0 + sum(cols) / 2, y0 + 500), 350)
    header = ("№", "Наименование", "Площадь, м²")
    allrows = [header] + rows + [("", "Итого", f"{total:.2f}".replace(".", ","))]
    n = len(allrows)
    for k in range(n + 1):
        line(msp, (x0, y0 - k * rh), (xs[-1], y0 - k * rh), "A-TITLE" if k in (0, 1, n) else "A-TEXT")
    for x in xs:
        line(msp, (x, y0), (x, y0 - n * rh), "A-TITLE" if x in (xs[0], xs[-1]) else "A-TEXT")
    for k, row in enumerate(allrows):
        yc = y0 - k * rh - rh / 2
        for j, val in enumerate(row):
            if j == 1 and k > 0:
                txt(msp, val, (xs[1] + 150, yc), 220, align=TextEntityAlignment.MIDDLE_LEFT)
            else:
                txt(msp, val, ((xs[j] + xs[j + 1]) / 2, yc), 220)
    notes = ["Примечания:",
             "1. Размеры в мм, отметки в м.",
             "2. Наружные стены 300 мм,",
             "   перегородки 120 мм.",
             "3. Высота этажа 3,0 м; потолок",
             "   1 эт. 2,8 м, 2 эт. 2,5 м.",
             "4. Лестница 17 подъёмов",
             "   176,5 x 260 мм.",
             "5. Кровля двускатная, уклон ~31°."]
    for k, s in enumerate(notes):
        txt(msp, s, (x0, y0 - n * rh - 900 - k * 380), 220, align=TextEntityAlignment.MIDDLE_LEFT)
    return total


def build_2d():
    doc = new_doc()
    setup_layers(doc)
    msp = doc.modelspace()
    draw_plan(msp, 1, 0, 0)
    draw_plan(msp, 2, 15000, 0)
    FZ = -12500
    draw_front_facade(msp, 0, FZ)
    draw_side_facade(msp, 15000, FZ)
    total = draw_schedule(msp, 29000, 9000)

    # ---- лист А3 в paperspace, видовой экран М 1:100
    doc.layouts.rename("Layout1", "А3 Планы и фасады")
    layout = doc.layouts.get("А3 Планы и фасады")
    layout.page_setup(size=(420, 297), margins=(0, 0, 0, 0), units="mm",
                      offset=(0, 0), rotation=0, scale=(1, 1))
    PW, PH = 420, 297
    def pl(pts, layer="A-TITLE", close=True):
        layout.add_lwpolyline(pts, close=close, dxfattribs={"layer": layer})
    pl(rect_pts(0, PW, 0, PH), "A-TEXT")
    pl(rect_pts(20, PW - 5, 5, PH - 5))
    model_x0, model_y1 = -3000, 12500
    vw, vh = PW - 25, PH - 10
    layout.add_viewport(center=(20 + vw / 2, 5 + vh / 2), size=(vw, vh),
                        view_center_point=(model_x0 + vw * 50, model_y1 - vh * 50),
                        view_height=vh * 100, dxfattribs={"layer": "A-VPORT"})
    # штамп 110 x 40
    bx0, by0, bx1, by1 = PW - 5 - 110, 5, PW - 5, 45
    pl(rect_pts(bx0, bx1, by0, by1))
    for y in (15, 25, 35):
        layout.add_line((bx0, y), (bx1, y), dxfattribs={"layer": "A-TEXT"})
    layout.add_line((bx0 + 70, by0), (bx0 + 70, 25), dxfattribs={"layer": "A-TEXT"})
    def ptxt(s, pos, h, align=TextEntityAlignment.MIDDLE_LEFT):
        t = layout.add_text(s, height=h, dxfattribs={"layer": "A-TEXT", "style": "ARIAL"})
        t.set_placement(pos, align=align)
    ptxt("Жилой дом, 2 этажа, 11,0 x 9,0 м", (bx0 + 3, 40), 3.5)
    ptxt(f"Планы этажей, фасады. Общая площадь {total:.2f} м²".replace(".", ","), (bx0 + 3, 30), 2.5)
    ptxt("Архитектурные решения", (bx0 + 3, 20), 2.5)
    ptxt("М 1:100", (bx0 + 73, 20), 2.5)
    ptxt("Учебный проект", (bx0 + 3, 10), 2.5)
    ptxt("Лист 1   Листов 1", (bx0 + 73, 10), 2.5)

    doc.set_modelspace_vport(height=30000, center=(16750, -1850))
    path = OUT / "dom_2etazha.dxf"
    doc.saveas(path)
    return path


# ================================================================ 3D
def box_mesh(x0, x1, y0, y1, z0, z1):
    m = MeshBuilder()
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    m.add_mesh(vertices=v, faces=[(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
                                  (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    return m


def prism_mesh(profile, d):
    """Выдавливание выпуклого профиля (список 3D-точек) на вектор d."""
    n = len(profile)
    top = [(p[0] + d[0], p[1] + d[1], p[2] + d[2]) for p in profile]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    m = MeshBuilder()
    m.add_mesh(vertices=list(profile) + top, faces=faces)
    return m


def wall_boxes(w, z0, z1, openings):
    """Стена-брус с проёмами -> набор боксов."""
    ax, c0, c1, a0, a1 = w
    cuts = sorted({a0, a1} | {v for o in openings for v in (o[0], o[1])})
    out = []
    for p, q in zip(cuts, cuts[1:]):
        hit = [o for o in openings if o[0] <= p and q <= o[1]]
        spans = [(z0, z1)]
        for o in hit:
            new = []
            for s0, s1 in spans:
                if o[2] > s0:
                    new.append((s0, min(s1, o[2])))
                if o[3] < s1:
                    new.append((max(s0, o[3]), s1))
            spans = [s for s in new if s[1] - s[0] > 1]
        for s0, s1 in spans:
            out.append((p, q, c0, c1, s0, s1) if ax == "x" else (c0, c1, p, q, s0, s1))
    return out


def build_3d():
    doc = ezdxf.new("R2018", units=ezdxf.units.MM)
    for name, color in [("3D-WALL-EXT", 254), ("3D-WALL-INT", 9), ("3D-SLAB", 8),
                        ("3D-GLASS", 151), ("3D-DOOR", 33), ("3D-STAIR", 42),
                        ("3D-RAIL", 250), ("3D-ROOF", 14), ("3D-PORCH", 8)]:
        doc.layers.add(name, color=color)
    msp = doc.modelspace()

    def put(mesh, layer):
        mesh.render_mesh(msp, dxfattribs={"layer": layer})

    def put_box(b, layer):
        put(box_mesh(*b), layer)

    # наружные стены: от земли до WALL_TOP, проёмы обоих этажей
    for name, w in EXT.items():
        ops = []
        for f in (1, 2):
            for o in OPENINGS[f]:
                if o["wall"] == name:
                    ops.append((o["a0"], o["a1"], *opening_z(f, o)))
        for b in wall_boxes(w, GROUND, WALL_TOP, ops):
            put_box(b, "3D-WALL-EXT")
    # фронтоны
    for name in ("W", "E"):
        _, c0, c1, _, _ = EXT[name]
        tri = [(c0, 0, WALL_TOP), (c0, W, WALL_TOP), (c0, W / 2, RIDGE - ROOF_T)]
        put(prism_mesh(tri, (c1 - c0, 0, 0)), "3D-WALL-EXT")
    # перегородки
    for f in (1, 2):
        z0, z1 = (0, CEIL1) if f == 1 else (H1, CEIL2)
        for name, w in PART[f].items():
            ops = [(o["a0"], o["a1"], *opening_z(f, o)) for o in OPENINGS[f] if o["wall"] == name]
            for b in wall_boxes(w, z0, z1, ops):
                put_box(b, "3D-WALL-INT")
    # стекла и входная дверь
    for f in (1, 2):
        for o in OPENINGS[f]:
            if o["wall"] not in EXT:
                continue
            ax, c0, c1, _, _ = EXT[o["wall"]]
            z0, z1 = opening_z(f, o)
            m = (c0 + c1) / 2
            if o["kind"] == "door":
                b = (o["a0"], o["a1"], c1 - 60, c1 - 10, z0, z1)
                put_box(b, "3D-DOOR")
            elif o["kind"] != "arch":
                b = ((o["a0"], o["a1"], m - 10, m + 10, z0, z1) if ax == "x"
                     else (m - 10, m + 10, o["a0"], o["a1"], z0, z1))
                put_box(b, "3D-GLASS")
    # перекрытия
    put_box((T_EXT, L - T_EXT, T_EXT, W - T_EXT, -200, 0), "3D-SLAB")
    for b in [(T_EXT, STAIR_X0, T_EXT, W - T_EXT), (STAIR_X1, L - T_EXT, T_EXT, W - T_EXT),
              (STAIR_X0, STAIR_X1, T_EXT, STAIR_Y0), (STAIR_X0, STAIR_X1, STAIR_Y1, W - T_EXT)]:
        put_box((*b, CEIL1, H1), "3D-SLAB")
    put_box((T_EXT, L - T_EXT, T_EXT, W - T_EXT, CEIL2, WALL_TOP), "3D-SLAB")
    # лестница (монолитные ступени)
    rise = H1 / N_RISERS
    for k in range(1, N_RISERS):
        y0 = STAIR_Y0 + (k - 1) * TREAD
        put_box((STAIR_X0, STAIR_X1, y0, y0 + TREAD, 0, k * rise), "3D-STAIR")
    # ограждение на 2 этаже
    put_box((STAIR_X1, STAIR_X1 + 50, STAIR_Y0 - 50, STAIR_Y1, H1, H1 + 900), "3D-RAIL")
    put_box((STAIR_X0, STAIR_X1, STAIR_Y0 - 50, STAIR_Y0, H1, H1 + 900), "3D-RAIL")
    # кровля: два ската (профиль в плоскости YZ, выдавлен по X)
    xa = -OVH
    top = lambda y: RIDGE - abs(y - W / 2) * SLOPE
    for ya, yb in [(-OVH, W / 2), (W / 2, W + OVH)]:
        prof = [(xa, ya, top(ya)), (xa, yb, top(yb)), (xa, yb, top(yb) - ROOF_T),
                (xa, ya, top(ya) - ROOF_T)]
        if ya > 0:
            prof = prof[::-1]
        put(prism_mesh(prof, (L + 2 * OVH, 0, 0)), "3D-ROOF")
    # крыльцо
    for i, (x0, x1, y0) in enumerate([(5600, 7400, -900), (5700, 7300, -600), (5800, 7200, -300)]):
        put_box((x0, x1, y0, 0, GROUND, GROUND + (i + 1) * 150), "3D-PORCH")

    doc.set_modelspace_vport(height=15000, center=(L / 2, W / 2))
    path = OUT / "dom_2etazha_3d.dxf"
    doc.saveas(path)
    return path


if __name__ == "__main__":
    print(build_2d())
    print(build_3d())
