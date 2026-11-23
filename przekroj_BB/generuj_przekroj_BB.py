# -*- coding: utf-8 -*-
"""
Generator przekroju B-B (DXF) dla domu z rysunku "DRUK A4" (rzuty + przekrój A-A).

Jednostki: 1 jednostka rysunku = 1 cm (jak w przekroju A-A), skala wydruku 1:50.
Linia B-B: pionowa płaszczyzna północ-południe, x = 250 cm od zachodniego lica
ściany zewnętrznej (przez oś dolnego biegu schodów 1-8, podest i pustkę),
widok w kierunku zachodnim -> południe po lewej, północ (taras) po prawej.

Oś pozioma rysunku:  X = 951 - y   (y - odległość od północnego lica ściany na rzucie)
Oś pionowa rysunku:  Z = rzędna w cm (±0,00 = posadzka parteru)
"""
import math
import sys

import ezdxf
from ezdxf import colors
from ezdxf.enums import TextEntityAlignment

OUT = sys.argv[1] if len(sys.argv) > 1 else "przekroj_B-B.dxf"

# ---------------------------------------------------------------- dane z rysunku
L = 951.0            # długość budynku N-S (zewn.)
W = 709.0            # szerokość budynku W-E (zewn.)
T_WALL = 27.5        # ściana Z1
X_CUT = 250.0        # położenie linii B-B od zachodniego lica (cm)

# dach (z przekroju A-A): spód krokwi +4,03 na wewn. licu ściany, spód kalenicy +6,79
ROOF_Z0 = 403.0
SLOPE = (679.0 - 403.0) / (354.5 - 27.5)          # tg kąta = 0,8440 -> ok. 40,2°
ANG = math.atan(SLOPE)
COS = math.cos(ANG)
OVERHANG = 40.0                                     # okap (A-A); przy szczytach przyjęto tak samo


def roof_under(x):
    """Rzędna spodu dachu (spód krokwi) w odległości x od zachodniego lica."""
    return ROOF_Z0 + (x - T_WALL) * SLOPE


Z_ROOF_U = roof_under(X_CUT)                        # spód dachu w płaszczyźnie B-B
D1 = [  # od wewnątrz: grubość prostopadła, kolor, opis
    (1.5, (219, 185, 138), "deskowanie / płyta"),
    (29.4, (255, 244, 184), "krokwie + izolacja"),
    (0.3, (40, 40, 40), "membrana"),
    (2.0, (255, 255, 255), "kontrłaty"),
    (3.0, (106, 106, 106), "łaty + pokrycie"),
]
D1_V = [(t / COS, c, n) for t, c, n in D1]          # grubości w pionie
Z_ROOF_T = Z_ROOF_U + sum(t for t, _, _ in D1_V)

Z1 = [  # od zewnątrz
    (2.1, (242, 222, 189)),
    (2.5, (255, 255, 255)),
    (2.1, (219, 185, 138)),
    (18.0, (255, 244, 184)),
    (2.8, (242, 242, 242)),
]
P1 = [  # od dołu
    (20.0, (245, 245, 245), "podsypka"),
    (0.5, (30, 30, 30), "folia"),
    (10.0, (230, 230, 230), "beton"),
    (15.0, (217, 236, 255), "izolacja"),
    (6.5, (228, 228, 228), "jastrych"),
    (1.0, (194, 139, 91), "posadzka"),
]
S1 = [  # od dołu, strop 250 -> 280
    (4.0, (255, 255, 255)),
    (18.0, (242, 222, 189)),
    (2.5, (219, 185, 138)),
    (2.0, (255, 244, 184)),
    (2.5, (242, 242, 242)),
    (1.0, (194, 139, 91)),
]
CONCRETE = (230, 230, 230)
XPS = (217, 236, 255)
WOOD = (219, 185, 138)
GLASS = (200, 225, 240)

# położenia na osi B-B (y od północnego lica -> X = 951 - y)
def X(y):
    return L - y

Y_STAIR_FRONT = 548.3        # czoło stopnia 1 (= krawędź otworu w stropie)
Y_LANDING_S = 340.3          # krawędź podestu od strony biegu
Y_LANDING_N = 250.0          # północna krawędź podestu / krawędź pustki
TREAD = 26.0
RISER = 17.5

# okna przecięte linią B-B (rzędne przyjęte - brak w PDF)
WIN = {
    "S_parter": (85.0, 220.0),
    "S_pietro": (365.0, 500.0),
    "N_parter": (85.0, 220.0),
    "N_pietro": (365.0, 500.0),
}

# ---------------------------------------------------------------- dokument
doc = ezdxf.new("R2013", setup=True)
doc.header["$INSUNITS"] = 5          # cm
doc.header["$MEASUREMENT"] = 1
doc.header["$LTSCALE"] = 25
msp = doc.modelspace()

doc.styles.add("PL", font="arial.ttf")

LAYERS = {
    "S-BETON": 8, "S-IZOLACJA": 4, "S-DREWNO": 30, "S-WARSTWY": 9, "S-KONTUR": 7,
    "S-SCHODY": 7, "S-TEREN": 32, "S-RZEDNE": 7, "S-LEGENDA": 7, "A-WYMIARY": 1,
    "A-UWAGI": 7, "S-OKNA": 5, "S-WIDOK": 8, "S-BALUSTRADY": 7, "S-OSIE": 1,
}
for name, col in LAYERS.items():
    doc.layers.add(name, color=col)
doc.layers.get("S-WIDOK").dxf.lineweight = 13
doc.layers.get("S-KONTUR").dxf.lineweight = 50
doc.layers.get("S-OSIE").dxf.linetype = "DASHDOT"

dimstyle = doc.dimstyles.new("PLAN50")
dimstyle.dxf.dimtxt = 11
dimstyle.dxf.dimtsz = 4            # kreski ukośne zamiast strzałek
dimstyle.dxf.dimexe = 4
dimstyle.dxf.dimexo = 3
dimstyle.dxf.dimgap = 3
dimstyle.dxf.dimdec = 1
dimstyle.dxf.dimzin = 8            # bez zer końcowych
dimstyle.dxf.dimdsep = ord(",")
dimstyle.dxf.dimtad = 1
dimstyle.dxf.dimtxsty = "PL"
dimstyle.dxf.dimclrd = 1
dimstyle.dxf.dimclre = 1


def rect_pts(x0, z0, x1, z1):
    x0, x1 = min(x0, x1), max(x0, x1)
    z0, z1 = min(z0, z1), max(z0, z1)
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]


def fill(pts, rgb, layer, outline=True, pattern=None, pscale=1.0, angle=0.0):
    h = msp.add_hatch(dxfattribs={"layer": layer})
    if pattern:
        h.set_pattern_fill(pattern, scale=pscale, angle=angle, color=colors.BYLAYER)
        h.dxf.true_color = colors.rgb2int(rgb)
    else:
        h.set_solid_fill(rgb=rgb)
    h.paths.add_polyline_path(pts, is_closed=True)
    if outline:
        msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": "S-KONTUR", "lineweight": 18})
    return h


def box(x0, z0, x1, z1, rgb, layer, **kw):
    if abs(x1 - x0) < 1e-6 or abs(z1 - z0) < 1e-6:
        return
    return fill(rect_pts(x0, z0, x1, z1), rgb, layer, **kw)


def line(p0, p1, layer="S-KONTUR", lw=None, **kw):
    a = {"layer": layer}
    if lw:
        a["lineweight"] = lw
    a.update(kw)
    return msp.add_line(p0, p1, dxfattribs=a)


def poly(pts, layer, close=False, lw=None):
    a = {"layer": layer}
    if lw:
        a["lineweight"] = lw
    return msp.add_lwpolyline(pts, close=close, dxfattribs=a)


def text(s, x, z, h=11.0, layer="A-UWAGI", align=TextEntityAlignment.LEFT, rot=0.0):
    t = msp.add_text(s, height=h, rotation=rot, dxfattribs={"layer": layer, "style": "PL"})
    t.set_placement((x, z), align=align)
    return t


def mtext(s, x, z, h=10.0, width=None, layer="A-UWAGI"):
    m = msp.add_mtext(s, dxfattribs={"layer": layer, "style": "PL", "char_height": h})
    m.dxf.insert = (x, z)
    m.dxf.attachment_point = 1
    if width:
        m.dxf.width = width
    return m


# ---------------------------------------------------------------- teren
Z_TEREN = -35.0
for xa, xb in [(-160.0, -17.6), (L + 17.6, L + 500.0)]:
    line((xa, Z_TEREN), (xb, Z_TEREN), "S-TEREN", lw=50)
    box(xa, Z_TEREN - 25, xb, Z_TEREN, (190, 160, 120), "S-TEREN", outline=False,
        pattern="EARTH", pscale=0.8)
line((-17.6, Z_TEREN), (-10, Z_TEREN), "S-TEREN", lw=50)
line((L + 10, Z_TEREN), (L + 17.6, Z_TEREN), "S-TEREN", lw=50)

# ---------------------------------------------------------------- fundamenty F1
def foundation(outer_x, d):
    """outer_x - zewn. lico ściany, d = +1 (do wnętrza w +X) lub -1."""
    xo, xi = outer_x, outer_x + d * T_WALL
    box(xo, -105, xi, 0, CONCRETE, "S-BETON", pattern="AR-CONC", pscale=0.25)
    box(xo, -105, xo - d * 10, 0, XPS, "S-IZOLACJA")
    xc = outer_x + d * 13.75
    box(xc - 31.75, -135, xc + 31.75, -105, CONCRETE, "S-BETON", pattern="AR-CONC", pscale=0.25)


foundation(0.0, +1)
foundation(L, -1)

# ---------------------------------------------------------------- posadzka P1
z = -sum(t for t, _, _ in P1)
for t, c, n in P1:
    if n == "podsypka":
        box(T_WALL, z, L - T_WALL, z + t, c, "S-WARSTWY", pattern="GRAVEL", pscale=0.6)
    else:
        box(T_WALL, z, L - T_WALL, z + t, c, "S-WARSTWY")
    z += t

# ---------------------------------------------------------------- ściany Z1 z oknami
def wall(outer_x, d, openings):
    """Ściana szczytowa przecięta linią B-B: od ±0,00 do spodu dachu."""
    zs = [0.0]
    for s, hd in sorted(openings):
        zs += [s, hd]
    zs.append(Z_ROOF_U)
    segs = [(zs[i], zs[i + 1]) for i in range(0, len(zs), 2)]
    off = 0.0
    for t, c in Z1:
        for za, zb in segs:
            layer = "S-IZOLACJA" if t == 18.0 else "S-DREWNO"
            box(outer_x + d * off, za, outer_x + d * (off + t), zb, c, layer)
        off += t
    # obrys pogrubiony
    for za, zb in segs:
        poly(rect_pts(outer_x, za, outer_x + d * T_WALL, zb), "S-KONTUR", close=True, lw=50)
    for s, hd in openings:
        window(outer_x, d, s, hd)


def window(outer_x, d, sill, head):
    f0, f1 = 6.7, 14.7                                   # rama w strefie izolacji
    xa, xb = outer_x + d * f0, outer_x + d * f1
    box(xa, head - 7, xb, head, (255, 255, 255), "S-OKNA")
    box(xa, sill, xb, sill + 7, (255, 255, 255), "S-OKNA")
    xm = outer_x + d * (f0 + f1) / 2
    box(xm - 1.2, sill + 7, xm + 1.2, head - 7, GLASS, "S-OKNA")
    # parapet zewnętrzny i wewnętrzny
    fill([(outer_x - d * 4, sill - 3), (xa, sill - 1.5), (xa, sill), (outer_x - d * 4, sill - 1.5)],
         (170, 170, 170), "S-OKNA")
    box(xb, sill - 2.5, outer_x + d * (T_WALL + 3), sill, WOOD, "S-OKNA")
    # ościeże (linie widoczne za płaszczyzną cięcia)
    line((outer_x, sill), (outer_x, head), "S-WIDOK")
    line((outer_x + d * T_WALL, sill), (outer_x + d * T_WALL, head), "S-WIDOK")


wall(0.0, +1, [WIN["S_parter"], WIN["S_pietro"]])
wall(L, -1, [WIN["N_parter"], WIN["N_pietro"]])

# ---------------------------------------------------------------- strop S1
X_SLAB_EDGE = X(Y_STAIR_FRONT)                       # 402,7
z = 250.0
for t, c in S1:
    box(T_WALL, z, X_SLAB_EDGE, z + t, c, "S-DREWNO" if t == 18 else "S-WARSTWY")
    z += t
poly(rect_pts(T_WALL, 250, X_SLAB_EDGE, 280), "S-KONTUR", close=True, lw=50)

# balustrada na krawędzi otworu (przekrój)
box(X_SLAB_EDGE - 4, 280, X_SLAB_EDGE - 2, 386, GLASS, "S-BALUSTRADY")
box(X_SLAB_EDGE - 6, 386, X_SLAB_EDGE, 392, WOOD, "S-BALUSTRADY")
box(X_SLAB_EDGE - 6, 270, X_SLAB_EDGE, 292, (160, 160, 160), "S-BALUSTRADY")   # mocowanie boczne

# ---------------------------------------------------------------- schody (bieg 1-8 + podest)
x0 = X_SLAB_EDGE
prof = [(x0, 0.0)]
for i in range(1, 9):
    xf = x0 + TREAD * (i - 1)
    prof += [(xf, RISER * i), (xf + TREAD, RISER * i)]
x_land_s = X(Y_LANDING_S)                             # 610,7
x_land_n = X(Y_LANDING_N)                             # 701,0
z_land = RISER * 9                                    # 157,5
prof[-1] = (x_land_s, RISER * 8)
prof += [(x_land_s, z_land), (x_land_n, z_land), (x_land_n, z_land - 20)]
pitch = RISER / TREAD
off = 15.0 / math.cos(math.atan(pitch))
x_soffit_land = x0 + (z_land - 20 + off) / pitch
x_soffit_floor = x0 + off / pitch
prof += [(x_soffit_land, z_land - 20), (x_soffit_floor, 0.0)]
fill(prof, WOOD, "S-SCHODY", outline=False)
poly(prof, "S-SCHODY", close=True, lw=50)
# słupek podestu (widok)
poly(rect_pts(x_land_n - 10, 0, x_land_n, z_land - 20), "S-WIDOK", close=True)
for i in range(1, 9):
    xf = x0 + TREAD * (i - 1)
    text(str(i), xf + TREAD / 2, RISER * i + 3, h=7, layer="S-SCHODY",
         align=TextEntityAlignment.BOTTOM_CENTER)
text("9 (podest)", (x_land_s + x_land_n) / 2, z_land + 3, h=7, layer="S-SCHODY",
     align=TextEntityAlignment.BOTTOM_CENTER)
# linia biegu
line((x0 + 13, RISER + 30), (x_land_s - 13, RISER * 8 + 30), "S-SCHODY", lw=13)

# ---------------------------------------------------------------- dach D1 (przecięty wzdłuż kalenicy)
xa, xb = -OVERHANG, L + OVERHANG
z = Z_ROOF_U
for t, c, n in D1_V:
    box(xa, z, xb, z + t, c, "S-IZOLACJA" if n.startswith("krokwie") else "S-WARSTWY")
    z += t
poly(rect_pts(xa, Z_ROOF_U, xb, Z_ROOF_T), "S-KONTUR", close=True, lw=50)
# krokwie przecięte (rozstaw przyjęty ~92 cm, nad ścianami szczytowymi i na okapach)
z_k0 = Z_ROOF_U + D1_V[0][0]
z_k1 = z_k0 + D1_V[1][0]
rafters = [13.75 + i * (L - 27.5) / 10 for i in range(11)] + [-OVERHANG + 4, L + OVERHANG - 4]
for xr in rafters:
    p = rect_pts(xr - 4, z_k0, xr + 4, z_k1)
    fill(p, WOOD, "S-DREWNO")
    line(p[0], p[2], "S-DREWNO", lw=13)
    line(p[1], p[3], "S-DREWNO", lw=13)
# jętki (przekrój, spód +5,80) - przy linii B-B kończą się na boku krokwi
for xr in rafters[1:10]:
    p = rect_pts(xr - 2.5, 580, xr + 2.5, Z_ROOF_U)
    fill(p, WOOD, "S-DREWNO")
# deska czołowa przy szczytach
box(xa - 2.5, Z_ROOF_U - 4, xa, Z_ROOF_T, WOOD, "S-DREWNO")
box(xb, Z_ROOF_U - 4, xb + 2.5, Z_ROOF_T, WOOD, "S-DREWNO")

# ---------------------------------------------------------------- widok za płaszczyzną (kierunek W)
z_eave_u = roof_under(-OVERHANG)
z_eave_t = z_eave_u + sum(t for t, _, _ in D1_V)
for xa_, xb_ in [(-OVERHANG, 0.0), (L, L + OVERHANG)]:
    poly(rect_pts(xa_, z_eave_u, xb_, z_eave_t), "S-WIDOK", close=True)    # okap zachodni
line((-OVERHANG, z_eave_t), (-OVERHANG, Z_ROOF_U), "S-WIDOK")                # krawędź szczytu (wiatrownica)
line((L + OVERHANG, z_eave_t), (L + OVERHANG, Z_ROOF_U), "S-WIDOK")
# styk połaci ze ścianą zachodnią (+4,03)
line((T_WALL, ROOF_Z0), (L - T_WALL, ROOF_Z0), "S-WIDOK")
# galeria piętra (x < 214,5): czoło stropu i balustrada
x_g0, x_g1 = X(548.3), X(250.0)
poly(rect_pts(x_g0, 250, x_g1, 280), "S-WIDOK", close=True)
line((x_g0, 390), (x_g1, 390), "S-WIDOK")
line((x_g0, 384), (x_g1, 384), "S-WIDOK")
line((x_g0, 290), (x_g1, 290), "S-WIDOK")
for xx in (x_g0, x_g1):
    line((xx, 280), (xx, 390), "S-WIDOK")
# okno w ścianie zachodniej (jadalnia), y 795-887
poly(rect_pts(X(887), 85, X(795), 220), "S-WIDOK", close=True)
poly(rect_pts(X(887) + 6, 91, X(795) - 6, 214), "S-WIDOK", close=True)
# wiatrołap (x 0-179, y -170,4..0) - widok elewacji wschodniej, wysokość przyjęta
x_w0, x_w1 = L, X(-170.4)
poly([(x_w0, 0), (x_w1, 0), (x_w1, 260), (x_w0, 260)], "S-WIDOK")
line((x_w0, 240), (x_w1, 240), "S-WIDOK")
poly(rect_pts(X(-37), 0, X(-127), 210), "S-WIDOK", close=True)               # drzwi wejściowe
text("WIATROŁAP (widok)", (x_w0 + x_w1) / 2, 140, h=9, layer="A-UWAGI",
     align=TextEntityAlignment.MIDDLE_CENTER)

# ---------------------------------------------------------------- taras (y -352,4..0)
x_t0, x_t1 = L + 1.0, X(-352.4)
box(x_t0, -5.8, x_t1, -3.0, WOOD, "S-DREWNO")                              # deski (wzdłuż osi B-B)
xj = x_t0 + 10
while xj < x_t1 - 5:
    box(xj, -15.3, xj + 4.5, -5.8, WOOD, "S-DREWNO")                       # legary przecięte
    box(xj - 5, Z_TEREN, xj + 9.5, -15.3, CONCRETE, "S-BETON")             # podkładki betonowe
    xj += 60
text("TARAS", (x_t0 + x_t1) / 2 + 60, 20, h=12, align=TextEntityAlignment.BOTTOM_CENTER)
text("-0,03 (przyjęto)", (x_t0 + x_t1) / 2 + 60, 5, h=8, align=TextEntityAlignment.BOTTOM_CENTER)

# ---------------------------------------------------------------- opisy pomieszczeń
text("PIĘTRO – POKÓJ", 210, 470, h=14, align=TextEntityAlignment.MIDDLE_CENTER)
text("PARTER – KUCHNIA + JADALNIA", 210, 160, h=14, align=TextEntityAlignment.MIDDLE_CENTER)
text("PUSTKA", 810, 470, h=14, align=TextEntityAlignment.MIDDLE_CENTER)
text("(otwarta do spodu dachu)", 810, 450, h=9, align=TextEntityAlignment.MIDDLE_CENTER)
text("HOL + STREFA POD PUSTKĄ", 820, 160, h=12, align=TextEntityAlignment.MIDDLE_CENTER)
text("otwór w stropie nad schodami: 451 cm (y 548,3 → 27,5)", 410, 262, h=8,
     align=TextEntityAlignment.LEFT)
mtext("schody: 16 podstopni × 17,5 = 280 cm,\\Pbieg 26 cm; w przekroju st. 1–8\\Pi podest 9 (+1,575)", 712, 125, h=8)


def leader(label, p_tip, p_txt):
    msp.add_line(p_tip, p_txt, dxfattribs={"layer": "A-UWAGI"})
    msp.add_line(p_txt, (p_txt[0] + (-28 if p_txt[0] < p_tip[0] else 28), p_txt[1]),
                 dxfattribs={"layer": "A-UWAGI"})
    text(label, p_txt[0] + (-30 if p_txt[0] < p_tip[0] else 30), p_txt[1] + 2, h=11,
         align=TextEntityAlignment.BOTTOM_RIGHT if p_txt[0] < p_tip[0] else TextEntityAlignment.BOTTOM_LEFT)


leader("D1", (-20, Z_ROOF_U + 20), (-80, Z_ROOF_U - 50))
leader("Z1", (14, 300), (-80, 330))
leader("S1", (150, 265), (110, 330))
leader("P1", (300, -25), (260, -90))
leader("F1", (-10, -120), (-80, -170))
leader("Z1", (L - 14, 300), (L + 90, 330))

# ---------------------------------------------------------------- rzędne
X_LVL = L + 440
_last = {"z": None, "shift": 0}


def level(z, label, x_from=None):
    # przesunięcie opisu, gdy rzędne leżą zbyt blisko siebie
    if _last["z"] is not None and abs(_last["z"] - z) < 14:
        _last["shift"] = 0 if _last["shift"] else 250
    else:
        _last["shift"] = 0
    _last["z"] = z
    xl = X_LVL + _last["shift"]
    line((xl - 30, z), (xl + 230, z), "S-RZEDNE", lw=13)
    tri = [(xl, z), (xl - 6, z + 9), (xl + 6, z + 9)]
    fill(tri, (0, 0, 0), "S-RZEDNE", outline=False)
    text(label, xl + 12, z + 2, h=10, layer="S-RZEDNE")


def fmt(z):
    v = z / 100.0
    s = f"{abs(v):.2f}".replace(".", ",")
    return ("±" if abs(v) < 0.005 else ("+" if v > 0 else "-")) + s


lv = [
    (Z_ROOF_T, "wierzch dachu w osi B-B"),
    (Z_ROOF_U, "spód dachu w osi B-B"),
    (580.0, "spód jętek"),
    (ROOF_Z0, "spód krokwi na ścianie W (widok)"),
    (WIN["N_pietro"][1], "nadproże okien piętra"),
    (WIN["N_pietro"][0], "parapet okien piętra"),
    (280.0, "posadzka piętra"),
    (250.0, "sufit parteru"),
    (WIN["N_parter"][1], "nadproże okien parteru"),
    (WIN["N_parter"][0], "parapet okien parteru"),
    (z_land, "podest schodów"),
    (0.0, "posadzka parteru"),
    (Z_TEREN, "teren"),
    (-105.0, "góra ław"),
    (-135.0, "spód ław"),
]
for z, lab in lv:
    level(z, f"{fmt(z)} {lab}")

# ---------------------------------------------------------------- wymiary
def hdim(p1, p2, z, ov=None):
    d = msp.add_linear_dim(base=(0, z), p1=p1, p2=p2, dimstyle="PLAN50",
                           dxfattribs={"layer": "A-WYMIARY"})
    d.render()


def vdim(p1, p2, x):
    d = msp.add_linear_dim(base=(x, 0), p1=p1, p2=p2, angle=90, dimstyle="PLAN50",
                           dxfattribs={"layer": "A-WYMIARY"})
    d.render()


# poziome - pod przekrojem
chain = [0.0, T_WALL, X_SLAB_EDGE, x_land_s, x_land_n, L - T_WALL, L]
for a, b in zip(chain, chain[1:]):
    hdim((a, -140), (b, -140), -175)
hdim((0, -140), (L, -140), -205)
hdim((L, -140), (x_t1, -140), -175)
hdim((-OVERHANG, Z_ROOF_T), (0, Z_ROOF_T), Z_ROOF_T + 40)
hdim((0, Z_ROOF_T), (L, Z_ROOF_T), Z_ROOF_T + 40)
hdim((L, Z_ROOF_T), (L + OVERHANG, Z_ROOF_T), Z_ROOF_T + 40)
hdim((-OVERHANG, Z_ROOF_T), (L + OVERHANG, Z_ROOF_T), Z_ROOF_T + 70)

# pionowe - z lewej
vz = [-135.0, -105.0, Z_TEREN, 0.0, 250.0, 280.0, Z_ROOF_U, Z_ROOF_T]
for a, b in zip(vz, vz[1:]):
    vdim((-40, a), (-40, b), -200)
vdim((-40, -135), (-40, Z_ROOF_T), -240)
# okna ściany południowej
vw = [0.0, WIN["S_parter"][0], WIN["S_parter"][1], 250.0, 280.0, WIN["S_pietro"][0],
      WIN["S_pietro"][1], Z_ROOF_U]
for a, b in zip(vw, vw[1:]):
    vdim((-5, a), (-5, b), -130)

# ---------------------------------------------------------------- tytuł, uwagi
text("PRZEKRÓJ B-B", L / 2, -290, h=30, align=TextEntityAlignment.BOTTOM_CENTER)
text("skala 1:50   widok w kierunku zachodnim (linia B-B: x = 250 cm od zachodniego lica ścian, "
     "przez oś dolnego biegu schodów)", L / 2, -320, h=10, align=TextEntityAlignment.BOTTOM_CENTER)
text("POŁUDNIE", 0, -260, h=10, align=TextEntityAlignment.BOTTOM_LEFT)
text("PÓŁNOC", x_t1, -260, h=10, align=TextEntityAlignment.BOTTOM_RIGHT)

notes = (
    "UWAGI\\P"
    "Wymiary w cm, rzędne w m. 1 jednostka rysunku = 1 cm (jak w przekroju A-A).\\P"
    "Przekrój B-B prostopadły do A-A: płaszczyzna N–S w odległości x = 250 cm od zachodniego\\P"
    "lica ściany (oś biegu st. 1–8), widok na zachód; południe po lewej, taras po prawej.\\P"
    "Przekrój przechodzi przez: okna N i S parteru i piętra, bieg schodów 1–8 i podest (+1,575),\\P"
    "otwór w stropie (y 27,5–548,3 od płn. lica = pustka + klatka), strop S1 nad kuchnią.\\P"
    "Dach D1 przecięty równolegle do kalenicy: spód w osi B-B = +4,03 + (250-27,5)×tg40,2° = "
    f"{fmt(Z_ROOF_U)}.\\P"
    "PRZYJĘTO (brak danych na rysunku – do weryfikacji): wysokości okien (parter 0,85/2,20,\\P"
    "piętro 3,65/5,00), wysięg dachu przy szczytach 40 cm jak na okapie, rozstaw krokwi ok. 92 cm,\\P"
    "taras -0,03 na legarach, wysokość wiatrołapu +2,60, konstrukcja schodów schematyczna.\\P"
    "Warstwy: S-BETON, S-IZOLACJA, S-DREWNO, S-WARSTWY, S-KONTUR, S-SCHODY, S-TEREN,\\P"
    "S-RZEDNE, S-OKNA, S-BALUSTRADY, S-WIDOK (elementy za płaszczyzną), S-LEGENDA,\\P"
    "A-WYMIARY (DIMSTYLE PLAN50), A-UWAGI."
)
mtext(notes, X_LVL - 20, -260, h=9, width=620)

# legenda warstw (kolory jak na przekroju)
lx, lz = -820, 400
text("LEGENDA WARSTW (kolory jak na przekroju)", lx, lz, h=12, layer="S-LEGENDA")
rows = [
    ("F1 – ława 63,5 × 30 cm; mur fund. 27,5 cm; izolacja zewn. 10 cm",
     [(CONCRETE, ""), (XPS, "")]),
    ("P1 – posadzka na gruncie, od dołu (cm)", [(c, f"{t:g}".replace(".", ",")) for t, c, _ in P1]),
    ("Z1 – ściana szkieletowa 27,5 cm, od zewnątrz (cm)", [(c, f"{t:g}".replace(".", ",")) for t, c in Z1]),
    ("S1 – strop 30 cm, od dołu (cm)", [(c, f"{t:g}".replace(".", ",")) for t, c in S1]),
    ("D1 – dach, prostopadle, od wewnątrz (cm)", [(c, f"{t:g}".replace(".", ",")) for t, c, _ in D1]),
]
lz -= 35
for title, sw in rows:
    text(title, lx, lz, h=9, layer="S-LEGENDA")
    for i, (c, lab) in enumerate(sw):
        bx = lx + i * 34
        box(bx, lz - 32, bx + 20, lz - 12, c, "S-LEGENDA")
        if lab:
            text(lab, bx + 10, lz - 44, h=8, layer="S-LEGENDA", align=TextEntityAlignment.BOTTOM_CENTER)
    lz -= 70

# ---------------------------------------------------------------- schemat położenia linii B-B
SC = 0.32
kx, kz = -760, 520


def kp(x, y):                       # rzut parteru, północ u góry
    return (kx + x * SC, kz + (L - y) * SC)


text("SCHEMAT – położenie linii B-B (rzut parteru)", kx, kz + (L + 352.4) * SC + 45, h=10, layer="S-LEGENDA")
poly([kp(0, 0), kp(W, 0), kp(W, L), kp(0, L)], "S-LEGENDA", close=True, lw=35)
poly([kp(27.5, 27.5), kp(W - 27.5, 27.5), kp(W - 27.5, L - 27.5), kp(27.5, L - 27.5)],
     "S-LEGENDA", close=True)
poly([kp(0, -352.4), kp(W, -352.4), kp(W, 0), kp(0, 0)], "S-LEGENDA", close=True)
poly([kp(0, -170.4), kp(179, -170.4), kp(179, 0), kp(0, 0)], "S-LEGENDA", close=True)
text("taras", *kp(450, -200), h=8, layer="S-LEGENDA")
# schody
poly([kp(214.5, 250), kp(304.8, 250), kp(304.8, 548.3), kp(214.5, 548.3)], "S-LEGENDA", close=True)
for i in range(1, 9):
    yy = 548.3 - 26 * i
    line(kp(214.5, yy), kp(304.8, yy), "S-LEGENDA")
poly([kp(304.8, 250), kp(461, 250), kp(461, 340), kp(304.8, 340)], "S-LEGENDA", close=True)
poly([kp(304.7, 344.9), kp(568.1, 344.9), kp(568.1, 646.7), kp(304.7, 646.7)], "S-LEGENDA", close=True)
# linia A-A
line(kp(-60, 294.5), kp(W + 60, 294.5), "S-OSIE", lw=35)
text("A", *kp(-90, 280), h=12, layer="S-LEGENDA")
text("A", *kp(W + 70, 280), h=12, layer="S-LEGENDA")
# linia B-B
line(kp(X_CUT, -420), kp(X_CUT, L + 60), "S-OSIE", lw=35)
for yy, lab in ((-420, "B"), (L + 60, "B")):
    p = kp(X_CUT, yy)
    line(p, (p[0] - 40 * SC * 2, p[1]), "S-OSIE", lw=35)
    fill([(p[0] - 80 * SC, p[1]), (p[0] - 55 * SC, p[1] + 9), (p[0] - 55 * SC, p[1] - 9)],
         (0, 0, 0), "S-LEGENDA", outline=False)
    text(lab, p[0] + 6, p[1] - 5, h=12, layer="S-LEGENDA")
text("N ↑", kx + W * SC + 40, kz + L * SC, h=12, layer="S-LEGENDA")
text("widok →  zachód (strzałki)", kx, kz - 40, h=8, layer="S-LEGENDA")

doc.set_modelspace_vport(height=2200, center=(L / 2, 300))
doc.saveas(OUT)
print("zapisano", OUT, "| spód dachu w B-B:", round(Z_ROOF_U, 1), "wierzch:", round(Z_ROOF_T, 1))
