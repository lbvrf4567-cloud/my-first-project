"""Furniture, fixtures, sanitary, lighting, décor. Local frame: front faces -Y, origin at floor level."""
import math, random
from lib import *

R = random.Random(7)


def E(name, cls, st, x, y, z, rot, ptype=None, coll='Furniture', desc=None, props=None):
    return El(name, cls, st, origin=(x, y, z), rot=rot, ptype=ptype, coll_name=f"{st}_{coll}", desc=desc,
              props=props)


# ----------------------------------------------------------------------------
def dining_table(x, y, z, rot, st='GF', w=0.90, l=1.70):
    el = E('Stół jadalniany dębowy', 'IfcFurniture', st, x, y, z, rot, 'TABLE', desc=f"Stół {w:.2f}x{l:.2f} m, lity dąb")
    h = 0.75
    el.add(box(-w / 2, -l / 2, h - 0.035, w / 2, l / 2, h, 'Oak_Furniture', bev=0.006, seg=3))
    # apron
    el += [box(-w / 2 + 0.07, -l / 2 + 0.12, h - 0.11, w / 2 - 0.07, -l / 2 + 0.14, h - 0.035, 'Oak_Furniture', bev=0.002),
           box(-w / 2 + 0.07, l / 2 - 0.14, h - 0.11, w / 2 - 0.07, l / 2 - 0.12, h - 0.035, 'Oak_Furniture', bev=0.002)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * (w / 2 - 0.08), sy * (l / 2 - 0.13)
            el.add(cyl(cx, cy, 0, h - 0.035, 0.022, 'Oak_Furniture', n=20, r1=0.03))
    return el.finish()


def chair(x, y, z, rot, st='GF', name='Krzesło'):
    el = E(name, 'IfcFurniture', st, x, y, z, rot, 'CHAIR', desc="Krzesło drewniane z tapicerowanym siedziskiem")
    sh = 0.46
    # legs (splayed, tapered)
    for sx in (-1, 1):
        for sy in (-1, 1):
            top = (sx * 0.18, sy * 0.18, sh - 0.03)
            bot = (sx * 0.21, sy * 0.21 + (0.02 if sy > 0 else 0), 0.0)
            el.add(tube([bot, top], 0.015, 'Oak_Furniture', res=2))
    # seat frame + upholstered cushion
    el.add(box(-0.22, -0.22, sh - 0.05, 0.22, 0.22, sh - 0.02, 'Oak_Furniture', bev=0.008, seg=3))
    el.add(box(-0.215, -0.225, sh - 0.025, 0.215, 0.205, sh + 0.02, 'Fabric_Chair', bev=0.018, seg=4))
    # back posts + curved back rest
    for sx in (-1, 1):
        el.add(tube([(sx * 0.19, 0.20, sh - 0.03), (sx * 0.20, 0.23, sh + 0.33)], 0.014, 'Oak_Furniture', res=2))
    pts = []
    for i in range(9):
        a = -0.9 + 1.8 * i / 8
        pts.append((0.23 * math.sin(a / 1.2), 0.20 + 0.06 * math.cos(a / 1.2), 0))
    br = smooth_curve([(p[0], p[1] + 0.03, sh + 0.30) for p in pts], 0.03, 'Oak_Furniture')
    br.data.bevel_depth = 0.0
    br.data.extrude = 0.045
    br.data.offset = 0
    br.data.fill_mode = 'FULL'
    # give the back rail some thickness via solidify
    s = br.modifiers.new('sol', 'SOLIDIFY'); s.thickness = 0.018
    el.add(br)
    return el.finish()


def pendant(x, y, z_bottom, cord_top, st='GF', name='Lampa wisząca', r=0.20):
    el = E(name, 'IfcLightFixture', st, x, y, 0, 0, 'DIRECTIONSOURCE', coll='Lighting',
           desc="Lampa wisząca, klosz metalowy czarny mat")
    # dome shade (geometry relative to the element origin at (x, y, 0))
    x, y = 0.0, 0.0
    pts_n = 24
    verts, faces = [], []
    prof = [(0.03, 0.30 * r * 1.6), (0.25 * r, 0.27 * r * 1.6), (0.55 * r, 0.20 * r * 1.6), (0.82 * r, 0.10 * r * 1.6),
            (0.97 * r, 0.02), (r, 0.0)]
    for j, (rr, hz) in enumerate(prof):
        for i in range(pts_n):
            a = 2 * math.pi * i / pts_n
            verts.append((x + rr * math.cos(a), y + rr * math.sin(a), z_bottom + hz))
    for j in range(len(prof) - 1):
        for i in range(pts_n):
            a = j * pts_n + i; b = j * pts_n + (i + 1) % pts_n
            faces.append((a, b, b + pts_n, a + pts_n))
    o = new_obj('shade', verts, faces, 'Paint_Black', smooth=True)
    sol = o.modifiers.new('sol', 'SOLIDIFY'); sol.thickness = 0.004
    o["smooth"] = True
    el.add(o)
    # inner white
    el.add(sphere(x, y, z_bottom + 0.05, 0.045, 0.045, 0.045, 'Emission_Warm', seg=16, rings=8))
    el.add(cyl(x, y, z_bottom + 0.30 * r * 1.6, z_bottom + 0.30 * r * 1.6 + 0.08, 0.018, 'Paint_Black', n=16))
    el.add(cyl(x, y, z_bottom + 0.30 * r * 1.6 + 0.08, cord_top, 0.0025, 'Paint_Black', n=8))
    el.add(cyl(x, y, cord_top - 0.02, cord_top, 0.05, 'Paint_Black', n=24))
    return el.finish()


def sofa(x, y, z, rot, st='GF', length=2.20, depth=0.95):
    el = E('Sofa 3-osobowa', 'IfcFurniture', st, x, y, z, rot, 'SOFA', desc="Sofa tapicerowana 3-osobowa, tkanina bouclé")
    L, Dp = length, depth
    fab = 'Fabric_Sofa'
    # plinth/base
    el.add(box(-L / 2 + 0.02, -Dp / 2 + 0.06, 0.06, L / 2 - 0.02, Dp / 2 - 0.02, 0.22, fab, bev=0.03, seg=3))
    # wooden legs
    for sx in (-1, 1):
        for sy in (-1, 1):
            el.add(cyl(sx * (L / 2 - 0.10), sy * (Dp / 2 - 0.12), 0, 0.07, 0.022, 'Oak_Furniture', n=16, r1=0.018))
    # arms
    for sx in (-1, 1):
        el.add(box(sx * L / 2 - (0.17 if sx > 0 else 0), -Dp / 2 + 0.04, 0.06, sx * L / 2 + (0 if sx > 0 else 0.17),
                   Dp / 2, 0.62, fab, bev=0.06, seg=4, sub=1))
    # back
    el.add(box(-L / 2 + 0.12, Dp / 2 - 0.20, 0.20, L / 2 - 0.12, Dp / 2, 0.70, fab, bev=0.06, seg=4, sub=1))
    # seat cushions
    inner = L - 0.34
    cw = inner / 3
    for i in range(3):
        cx = -inner / 2 + cw * (i + 0.5)
        c = box(cx - cw / 2 + 0.008, -Dp / 2 + 0.04, 0.21, cx + cw / 2 - 0.008, Dp / 2 - 0.20, 0.42, fab, bev=0.06, seg=4)
        displace(c, 0.012, 0.25, sub=2)
        el.add(c)
        # back cushions (leaning)
        bc = box(cx - cw / 2 + 0.01, Dp / 2 - 0.36, 0.40, cx + cw / 2 - 0.01, Dp / 2 - 0.17, 0.86, fab, bev=0.08, seg=4)
        bc.rotation_euler = (math.radians(-10), 0, 0)
        bc.location = (0, 0.06, -0.02)
        displace(bc, 0.015, 0.25, sub=2)
        el.add(bc)
    # throw pillows
    for px, mm, ang in ((-L / 2 + 0.38, 'Fabric_Terracotta', 15), (L / 2 - 0.40, 'Fabric_Olive', -12),
                        (L / 2 - 0.62, 'Linen_Natural', -5)):
        p = boxc(px, Dp / 2 - 0.33, 0.62, 0.42, 0.14, 0.42, mm, bev=0.06, seg=3, sub=2)
        p.rotation_euler = (math.radians(-14), math.radians(ang * 0.3), math.radians(ang))
        el.add(p)
    # folded throw blanket on an arm
    t = box(L / 2 - 0.17, -0.25, 0.62, L / 2 + 0.005, 0.15, 0.66, 'Wool_Throw', bev=0.015, seg=3)
    displace(t, 0.01, 0.2, sub=2)
    el.add(t)
    return el.finish()


def armchair(x, y, z, rot, st='GF', name='Fotel'):
    el = E(name, 'IfcFurniture', st, x, y, z, rot, 'CHAIR', desc="Fotel wypoczynkowy, rama dębowa, poduchy lniane")
    w, d = 0.72, 0.80
    # oak frame: side panels
    for sx in (-1, 1):
        el.add(box(sx * w / 2 - 0.03, -d / 2, 0.0, sx * w / 2 + 0.03, d / 2, 0.06, 'Oak_Furniture', bev=0.01))
        el.add(box(sx * w / 2 - 0.025, -d / 2 + 0.03, 0.06, sx * w / 2 + 0.025, -d / 2 + 0.07, 0.56, 'Oak_Furniture', bev=0.01))
        el.add(box(sx * w / 2 - 0.025, d / 2 - 0.07, 0.06, sx * w / 2 + 0.025, d / 2 - 0.03, 0.56, 'Oak_Furniture', bev=0.01))
        el.add(box(sx * w / 2 - 0.035, -d / 2 + 0.01, 0.55, sx * w / 2 + 0.035, d / 2 - 0.01, 0.585, 'Oak_Furniture', bev=0.012, seg=3))
    el.add(box(-w / 2, -d / 2 + 0.05, 0.20, w / 2, d / 2 - 0.05, 0.24, 'Oak_Furniture', bev=0.005))
    seat = box(-w / 2 + 0.04, -d / 2 + 0.03, 0.24, w / 2 - 0.04, d / 2 - 0.10, 0.40, 'Linen_Natural', bev=0.05, seg=4)
    displace(seat, 0.01, 0.2, sub=2)
    el.add(seat)
    back = box(-w / 2 + 0.05, d / 2 - 0.22, 0.36, w / 2 - 0.05, d / 2 - 0.06, 0.82, 'Linen_Natural', bev=0.06, seg=4)
    back.rotation_euler = (math.radians(-14), 0, 0)
    back.location = (0, 0.08, 0.0)
    displace(back, 0.012, 0.2, sub=2)
    el.add(back)
    el.add(box(-w / 2 + 0.03, d / 2 - 0.08, 0.20, w / 2 - 0.03, d / 2 - 0.03, 0.80, 'Oak_Furniture', bev=0.01))
    return el.finish()


def coffee_table(x, y, z, rot, st='GF', w=0.55, l=1.10, round_=False, name='Stolik kawowy', h=0.38):
    el = E(name, 'IfcFurniture', st, x, y, z, rot, 'TABLE', desc="Stolik, blat dębowy, podstawa stal czarna")
    if round_:
        el.add(cyl(0, 0, h - 0.03, h, w / 2, 'Oak_Furniture', n=48, bev=0.006))
        el.add(cyl(0, 0, h - 0.06, h - 0.03, w / 2 - 0.05, 'Black_Metal', n=48))
        for i in range(3):
            a = 2 * math.pi * i / 3
            el.add(tube([(0.7 * w / 2 * math.cos(a), 0.7 * w / 2 * math.sin(a), 0),
                         (0.45 * w / 2 * math.cos(a), 0.45 * w / 2 * math.sin(a), h - 0.05)], 0.012, 'Black_Metal'))
    else:
        el.add(box(-l / 2, -w / 2, h - 0.03, l / 2, w / 2, h, 'Oak_Furniture', bev=0.01, seg=4))
        el.add(box(-l / 2 + 0.06, -w / 2 + 0.06, 0.06, l / 2 - 0.06, w / 2 - 0.06, 0.08, 'Oak_Furniture', bev=0.004))
        for sx in (-1, 1):
            el.add(box(sx * (l / 2 - 0.05) - 0.012, -w / 2 + 0.04, 0, sx * (l / 2 - 0.05) + 0.012, w / 2 - 0.04, h - 0.03,
                       'Black_Metal', bev=0.003))
        # décor: books + bowl
        el.add(box(-0.30, -0.12, h, 0.02, 0.12, h + 0.025, 'Book_3', bev=0.002))
        el.add(box(-0.27, -0.10, h + 0.025, 0.0, 0.10, h + 0.045, 'Book_5', bev=0.002))
        bowl = sphere(0.28, 0.0, h + 0.07, 0.12, 0.12, 0.07, 'Ceramic_Sand', seg=32, rings=12, zmin=h + 0.002)
        el.add(bowl)
    return el.finish()


def rug(x, y, z, rot, st, w, l, mat='Wool_Rug', name='Dywan'):
    el = E(name, 'IfcFurnishingElement', st, x, y, z, rot, coll='Furniture', desc=f"Dywan wełniany {w:.1f}x{l:.1f} m")
    el.add(box(-w / 2, -l / 2, 0.0, w / 2, l / 2, 0.012, mat, bev=0.005, seg=2))
    return el.finish()


def floor_lamp(x, y, z, rot, st, name='Lampa podłogowa'):
    el = E(name, 'IfcLightFixture', st, x, y, z, rot, 'POINTSOURCE', coll='Lighting', desc="Lampa podłogowa, abażur lniany")
    el.add(cyl(0, 0, 0, 0.02, 0.15, 'Black_Metal', n=32, bev=0.004))
    el.add(cyl(0, 0, 0.02, 1.42, 0.011, 'Black_Metal', n=12))
    shade = cyl(0, 0, 1.30, 1.62, 0.23, 'Lampshade', n=40, r1=0.19, cap=False)
    sol = shade.modifiers.new('sol', 'SOLIDIFY'); sol.thickness = 0.004
    el.add(shade)
    el.add(sphere(0, 0, 1.42, 0.045, 0.045, 0.06, 'Emission_Warm', seg=16, rings=8))
    return el.finish()


def table_lamp(x, y, z, rot, st, name='Lampka nocna'):
    el = E(name, 'IfcLightFixture', st, x, y, z, rot, 'POINTSOURCE', coll='Lighting', desc="Lampka ceramiczna z abażurem")
    el.add(sphere(0, 0, 0.12, 0.09, 0.09, 0.12, 'Ceramic_Sand', seg=32, rings=14, zmin=0.0))
    el.add(cyl(0, 0, 0.23, 0.33, 0.008, 'Brass', n=12))
    shade = cyl(0, 0, 0.28, 0.46, 0.15, 'Lampshade', n=40, r1=0.12, cap=False)
    sol = shade.modifiers.new('sol', 'SOLIDIFY'); sol.thickness = 0.003
    el.add(shade)
    el.add(sphere(0, 0, 0.34, 0.03, 0.03, 0.04, 'Emission_Warm', seg=12, rings=6))
    return el.finish()


def books_row(el, x0, x1, y0, depth, z, max_h=0.30, lean=False):
    x = x0
    while x < x1 - 0.03:
        t = R.uniform(0.018, 0.045)
        if x + t > x1:
            break
        h = R.uniform(0.18, max_h)
        d = R.uniform(depth * 0.7, depth)
        m = f'Book_{R.randint(1, 8)}'
        el.add(box(x, y0, z, x + t, y0 + d, z + h, m, bev=0.0015, seg=1))
        x += t + R.uniform(0.0, 0.004)
        if R.random() < 0.08:
            x += R.uniform(0.05, 0.15)


def bookcase(x, y, z, rot, st, w, d, h, name='Regał', shelves=5, fill=0.8):
    el = E(name, 'IfcFurniture', st, x, y, z, rot, 'SHELF', desc=f"Regał otwarty {w:.2f}x{d:.2f}x{h:.2f} m")
    t = 0.025
    m = 'Oak_Furniture'
    el += [box(-w / 2, -d / 2, 0, -w / 2 + t, d / 2, h, m, bev=0.002), box(w / 2 - t, -d / 2, 0, w / 2, d / 2, h, m, bev=0.002),
           box(-w / 2, -d / 2, h - t, w / 2, d / 2, h, m, bev=0.002), box(-w / 2, d / 2 - 0.008, 0, w / 2, d / 2, h, m),
           box(-w / 2 + t, -d / 2 + 0.02, 0, w / 2 - t, d / 2, 0.08, m)]
    zs = [0.08 + (h - 0.08 - t) * i / shelves for i in range(shelves + 1)]
    for zz in zs[1:-1]:
        el.add(box(-w / 2 + t, -d / 2, zz - t / 2, w / 2 - t, d / 2 - 0.008, zz + t / 2, m, bev=0.002))
    for i in range(shelves):
        zb = zs[i] + (t / 2 if i else 0)
        gap = zs[i + 1] - zb - t / 2
        if R.random() < fill:
            xa = -w / 2 + t + R.uniform(0.0, 0.15)
            xb = w / 2 - t - R.uniform(0.0, 0.30)
            books_row(el, xa, xb, -d / 2 + 0.02, d - 0.05, zb, min(gap - 0.03, 0.32))
        else:
            # vase / object
            el.add(sphere(R.uniform(-w / 4, w / 4), 0, zb + 0.1, 0.07, 0.07, 0.1, 'Ceramic_Sand', seg=24, rings=10, zmin=zb))
    return el.finish()


# ----------------------------------------------------------------------------
def kitchen(st='GF'):
    """Kitchen run on the north face of the core (x 3.714..5.996, y 4.824..5.425), fridge column + fin."""
    el = El('Zabudowa kuchenna', 'IfcFurniture', st, coll_name=f'{st}_Kitchen', ptype='NOTDEFINED',
            desc="Kuchnia: szafki dolne, blat kwarcowy, zlew, płyta indukcyjna, szafki górne, okap")
    y0, y1 = 4.824, 5.425
    x0, x1 = 3.714, 5.996
    fr = 'Kitchen_Front'
    # plinth
    el.add(box(x0, y0 + 0.02, 0, x1, y1 - 0.06, 0.10, 'Black_Metal'))
    # carcass
    el.add(box(x0, y0 + 0.02, 0.10, x1, y1 - 0.03, 0.86, 'Carcass_White'))
    # fronts
    fronts = [(3.714, 3.934, 'door'), (3.934, 4.534, 'door2'), (4.534, 5.064, 'dw'), (5.064, 5.664, 'drawers'),
              (5.664, 5.996, 'door')]
    g = 0.0015
    yf = y1 - 0.03
    for a, b, kind in fronts:
        if kind == 'drawers':
            zz = [0.10, 0.36, 0.62, 0.855]
            for i in range(3):
                el.add(box(a + g, yf, zz[i] + g, b - g, yf + 0.019, zz[i + 1] - g, fr, bev=0.0015))
                el.add(box((a + b) / 2 - 0.16, yf + 0.019, zz[i + 1] - 0.035, (a + b) / 2 + 0.16, yf + 0.031,
                           zz[i + 1] - 0.025, 'Black_Metal', bev=0.002))
        elif kind == 'door2':
            m = (a + b) / 2
            for aa, bb in ((a, m), (m, b)):
                el.add(box(aa + g, yf, 0.10 + g, bb - g, yf + 0.019, 0.855 - g, fr, bev=0.0015))
                el.add(box((aa + bb) / 2 - 0.08, yf + 0.019, 0.82, (aa + bb) / 2 + 0.08, yf + 0.031, 0.83, 'Black_Metal', bev=0.002))
        else:
            el.add(box(a + g, yf, 0.10 + g, b - g, yf + 0.019, 0.855 - g, fr, bev=0.0015))
            el.add(box((a + b) / 2 - 0.08, yf + 0.019, 0.82, (a + b) / 2 + 0.08, yf + 0.031, 0.83, 'Black_Metal', bev=0.002))
    # worktop with sink cut-out
    wt = box(x0, y0, 0.86, x1, y1 + 0.02, 0.90, 'Quartz_White', bev=0.003)
    sx, sy = 4.234, 5.13
    sink_c = box(sx - 0.25, sy - 0.20, 0.70, sx + 0.25, sy + 0.20, 0.95, None, bev=0.0)
    cut(wt, sink_c)
    el.add(wt)
    # stainless sink bowl (open box)
    bw = []
    bt = 0.004
    el += [box(sx - 0.25, sy - 0.20, 0.70, sx + 0.25, sy + 0.20, 0.70 + bt, 'Steel_Brushed'),
           box(sx - 0.25, sy - 0.20, 0.70, sx - 0.25 + bt, sy + 0.20, 0.895, 'Steel_Brushed'),
           box(sx + 0.25 - bt, sy - 0.20, 0.70, sx + 0.25, sy + 0.20, 0.895, 'Steel_Brushed'),
           box(sx - 0.25, sy - 0.20, 0.70, sx + 0.25, sy - 0.20 + bt, 0.895, 'Steel_Brushed'),
           box(sx - 0.25, sy + 0.20 - bt, 0.70, sx + 0.25, sy + 0.20, 0.895, 'Steel_Brushed')]
    el.add(cyl(sx, sy, 0.704, 0.708, 0.03, 'Chrome', n=24))
    # faucet (black, arched spout)
    fx, fy = sx, y0 + 0.08
    el.add(cyl(fx, fy, 0.90, 0.93, 0.03, 'Black_Metal', n=24))
    el.add(smooth_curve([(fx, fy, 0.92), (fx, fy, 1.20), (fx, fy + 0.06, 1.28), (fx, fy + 0.20, 1.24), (fx, fy + 0.22, 1.16)],
                        0.013, 'Black_Metal', steps=12))
    el.add(box(fx + 0.03, fy - 0.01, 1.0, fx + 0.11, fy + 0.01, 1.015, 'Black_Metal', bev=0.004))
    # induction cooktop
    cx, cy = 5.364, 5.13
    el.add(box(cx - 0.29, cy - 0.255, 0.899, cx + 0.29, cy + 0.255, 0.906, 'Glass_Black', bev=0.002))
    for dx, dy, rr in ((-0.14, -0.10, 0.09), (0.14, -0.10, 0.07), (-0.14, 0.12, 0.07), (0.14, 0.12, 0.09)):
        el.add(torus(cx + dx, cy + dy, 0.9062, rr, 0.0012, 'Print_Grey', n=48, k=4))
    # backsplash
    el.add(box(x0, y0, 0.90, x1, y0 + 0.012, 1.50, 'Quartz_White'))
    # upper cabinets with integrated hood
    uy0, uy1 = y0, y0 + 0.36
    el.add(box(x0, uy0, 1.50, x1, uy1 - 0.02, 2.40, 'Carcass_White'))
    ups = [(3.714, 4.284), (4.284, 4.854), (4.854, 5.064), (5.064, 5.664), (5.664, 5.996)]
    for a, b in ups:
        if (a, b) == (5.064, 5.664):
            # hood: recessed underside + steel strip
            el.add(box(a + g, uy1 - 0.02, 1.62 + g, b - g, uy1, 2.40 - g, fr, bev=0.0015))
            el.add(box(a + g, uy0 + 0.02, 1.50, b - g, uy1, 1.62, 'Steel_Brushed', bev=0.002))
            el.add(box(a + 0.05, uy0 + 0.05, 1.498, b - 0.05, uy1 - 0.03, 1.50, 'Print_Grey'))
            continue
        el.add(box(a + g, uy1 - 0.02, 1.50 + g, b - g, uy1, 2.40 - g, fr, bev=0.0015))
    # LED strip under upper cabinets
    el.add(box(x0 + 0.02, uy1 - 0.08, 1.496, 5.06, uy1 - 0.06, 1.50, 'Emission_LED'))
    # tall fridge column + fin
    el.add(box(5.996, y0 + 0.02, 0.0, 6.597, y1 - 0.03, 2.40, 'Carcass_White'))
    el.add(box(5.996 + g, y1 - 0.03, 0.10, 6.597 - g, y1 - 0.011, 1.35 - g, fr, bev=0.0015))
    el.add(box(5.996 + g, y1 - 0.03, 1.35 + g, 6.597 - g, y1 - 0.011, 2.40 - g, fr, bev=0.0015))
    el.add(box(5.996, y1 - 0.06, 0, 6.597, y1 - 0.03, 0.10, 'Black_Metal'))
    for z0, z1 in ((0.45, 1.25), (1.45, 1.95)):
        el.add(box(6.02, y1 - 0.011, z0, 6.035, y1 + 0.015, z1, 'Black_Metal', bev=0.003))
    el.add(box(6.597, y0, 0.0, 6.732, y1 + 0.02, 2.40, fr, bev=0.002))
    # some objects: cutting board, bottles, bowl
    el.add(box(4.70, y0 + 0.02, 0.90, 5.00, y0 + 0.04, 1.30, 'Oak_Furniture', bev=0.01))
    for i, (bx, h) in enumerate(((4.62, 0.26), (4.55, 0.22))):
        el.add(cyl(bx, y0 + 0.10, 0.90, 0.90 + h * 0.7, 0.035, 'Glass_Bottle', n=24))
        el.add(cyl(bx, y0 + 0.10, 0.90 + h * 0.7, 0.90 + h, 0.035, 'Glass_Bottle', n=24, r1=0.012))
    el.add(sphere(3.95, 5.15, 0.96, 0.13, 0.13, 0.065, 'Ceramic_Sand', seg=32, rings=12, zmin=0.902))
    for k in range(4):
        el.add(sphere(3.93 + 0.05 * (k % 2), 5.13 + 0.04 * (k // 2), 0.95, 0.035, 0.035, 0.035, 'Fruit_Orange', seg=16, rings=8))
    return el.finish()


def stools(st='GF'):
    pass


# ----------------------------------------------------------------------------
def bed(x, y, z, rot, st='UF', w=1.60, l=2.05):
    el = E('Łóżko podwójne 160x200', 'IfcFurniture', st, x, y, z, rot, 'BED',
           desc="Łóżko tapicerowane 160x200 z wezgłowiem, pościel lniana")
    # frame (upholstered), head at +Y
    el.add(box(-w / 2 - 0.04, -l / 2, 0.10, w / 2 + 0.04, l / 2, 0.32, 'Fabric_Bed', bev=0.03, seg=3))
    for sx in (-1, 1):
        for sy in (-1, 1):
            el.add(cyl(sx * (w / 2 - 0.05), sy * (l / 2 - 0.08), 0, 0.10, 0.025, 'Oak_Furniture', n=16))
    # headboard
    hb = box(-w / 2 - 0.06, l / 2, 0.10, w / 2 + 0.06, l / 2 + 0.09, 1.05, 'Fabric_Bed', bev=0.04, seg=4)
    el.add(hb)
    # mattress
    el.add(box(-w / 2, -l / 2 + 0.02, 0.32, w / 2, l / 2 - 0.02, 0.54, 'Linen_White', bev=0.05, seg=4))
    # duvet with wrinkles, folded back at the head
    dv = box(-w / 2 - 0.06, -l / 2 - 0.03, 0.47, w / 2 + 0.06, l / 2 - 0.55, 0.60, 'Linen_White', bev=0.06, seg=4)
    displace(dv, 0.025, 0.18, sub=3)
    el.add(dv)
    fold = box(-w / 2 - 0.05, l / 2 - 0.70, 0.55, w / 2 + 0.05, l / 2 - 0.50, 0.63, 'Linen_White', bev=0.04, seg=3)
    displace(fold, 0.02, 0.15, sub=2)
    el.add(fold)
    # throw across the foot
    th = box(-w / 2 - 0.08, -l / 2 - 0.05, 0.585, w / 2 + 0.08, -l / 2 + 0.45, 0.625, 'Wool_Throw', bev=0.02, seg=3)
    displace(th, 0.015, 0.15, sub=2)
    el.add(th)
    # pillows
    for sx in (-1, 1):
        p = boxc(sx * 0.38, l / 2 - 0.25, 0.66, 0.66, 0.42, 0.16, 'Linen_White', bev=0.07, seg=4, sub=2)
        p.rotation_euler = (math.radians(-12), 0, math.radians(sx * 2))
        el.add(p)
        p2 = boxc(sx * 0.30, l / 2 - 0.40, 0.70, 0.48, 0.14, 0.40, 'Fabric_Olive' if sx > 0 else 'Fabric_Terracotta',
                  bev=0.06, seg=3, sub=2)
        p2.rotation_euler = (math.radians(-18), 0, math.radians(-sx * 4))
        el.add(p2)
    return el.finish()


def nightstand(x, y, z, rot, st, name):
    el = E(name, 'IfcFurniture', st, x, y, z, rot, 'NOTDEFINED', desc="Szafka nocna dębowa z szufladą")
    el.add(box(-0.22, -0.18, 0.12, 0.22, 0.18, 0.50, 'Oak_Furniture', bev=0.006))
    el.add(box(-0.20, -0.185, 0.33, 0.20, -0.18, 0.48, 'Oak_Furniture', bev=0.002))
    el.add(box(-0.05, -0.19, 0.40, 0.05, -0.185, 0.41, 'Brass', bev=0.002))
    for sx in (-1, 1):
        for sy in (-1, 1):
            el.add(cyl(sx * 0.18, sy * 0.14, 0, 0.12, 0.012, 'Black_Metal', n=12))
    return el.finish()


def knee_wardrobe(name, x0, x1, y_wall, depth, st, z_floor, h_back, h_front, n_doors, facing='N'):
    """Built-in wardrobe under the sloped roof. y_wall = wall face; depth into the room."""
    el = El(name, 'IfcFurniture', st, coll_name=f'{st}_Furniture', ptype='NOTDEFINED',
            desc="Zabudowa meblowa pod skosem (szafa)")
    if facing == 'N':  # south wall, fronts face north
        ya, yb = y_wall, y_wall + depth
        prof = [(ya, z_floor), (yb, z_floor), (yb, z_floor + h_front), (ya, z_floor + h_back)]
        yfront = yb
        sgn = 1
    else:
        ya, yb = y_wall - depth, y_wall
        prof = [(ya, z_floor), (yb, z_floor), (yb, z_floor + h_back), (ya, z_floor + h_front)]
        yfront = ya
        sgn = -1
    el.add(prism(prof, x0, x1, 'Carcass_White', plane='YZ'))
    dw = (x1 - x0) / n_doors
    g = 0.002
    for i in range(n_doors):
        a, b = x0 + i * dw + g, x0 + (i + 1) * dw - g
        el.add(box(a, yfront, z_floor + 0.08, b, yfront + sgn * 0.019, z_floor + h_front - 0.02, 'Wardrobe_Front', bev=0.0015))
        # recessed finger pull (oak strip)
        hx = b - 0.04 if i % 2 == 0 else a + 0.04
        el.add(box(hx - 0.012, yfront + sgn * 0.019, z_floor + 0.85, hx + 0.012, yfront + sgn * 0.026, z_floor + 1.25,
                   'Oak_Furniture', bev=0.002))
    el.add(box(x0, yfront, z_floor, x1, yfront + sgn * 0.01, z_floor + 0.08, 'Carcass_White'))
    return el.finish()


def desk(x, y, z, rot, st):
    el = E('Biurko', 'IfcFurniture', st, x, y, z, rot, 'DESK', desc="Biurko dębowe 125x60 cm")
    w, d, h = 1.25, 0.60, 0.75
    el.add(box(-w / 2, -d / 2, h - 0.03, w / 2, d / 2, h, 'Oak_Furniture', bev=0.004))
    el.add(box(-w / 2 + 0.03, -d / 2 + 0.05, h - 0.15, -w / 2 + 0.45, d / 2 - 0.02, h - 0.03, 'Carcass_White', bev=0.003))
    for sx in (-1, 1):
        for sy in (-1, 1):
            el.add(box(sx * (w / 2 - 0.04) - 0.015, sy * (d / 2 - 0.04) - 0.015, 0, sx * (w / 2 - 0.04) + 0.015,
                       sy * (d / 2 - 0.04) + 0.015, h - 0.03, 'Black_Metal', bev=0.002))
    # laptop + lamp + books
    el.add(box(-0.10, -0.05, h, 0.24, 0.18, h + 0.012, 'Aluminium', bev=0.004))
    sc = box(-0.10, 0.17, h + 0.012, 0.24, 0.18, h + 0.24, 'Aluminium', bev=0.003)
    sc.rotation_euler = (math.radians(-12), 0, 0)
    sc.location = (0, 0.03, 0.10)
    el.add(sc)
    el.add(box(-0.09, 0.172, h + 0.03, 0.23, 0.174, h + 0.22, 'Screen'))
    # desk lamp
    el.add(cyl(0.48, 0.18, h, h + 0.02, 0.07, 'Black_Metal', n=24))
    el.add(tube([(0.48, 0.18, h + 0.02), (0.46, 0.16, h + 0.38), (0.36, 0.02, h + 0.45)], 0.006, 'Black_Metal'))
    el.add(cyl(0.36, 0.02, h + 0.36, h + 0.45, 0.06, 'Black_Metal', n=24, r1=0.03, cap=False))
    books_row(el, -0.58, -0.36, 0.05, 0.22, h, 0.28)
    return el.finish()


def office_chair(x, y, z, rot, st):
    el = E('Krzesło biurowe', 'IfcFurniture', st, x, y, z, rot, 'CHAIR', desc="Krzesło do biurka, tapicerowane")
    # 4 oak legs + shell seat
    for sx in (-1, 1):
        for sy in (-1, 1):
            el.add(tube([(sx * 0.21, sy * 0.21, 0), (sx * 0.17, sy * 0.17, 0.44)], 0.014, 'Oak_Furniture'))
    seat = box(-0.23, -0.23, 0.43, 0.23, 0.21, 0.49, 'Fabric_Olive', bev=0.025, seg=4)
    el.add(seat)
    bk = box(-0.22, 0.17, 0.52, 0.22, 0.23, 0.86, 'Fabric_Olive', bev=0.025, seg=4)
    bk.rotation_euler = (math.radians(-8), 0, 0)
    bk.location = (0, 0.04, 0.0)
    el.add(bk)
    for sx in (-1, 1):
        el.add(tube([(sx * 0.17, 0.19, 0.46), (sx * 0.18, 0.24, 0.62)], 0.012, 'Oak_Furniture'))
    return el.finish()


# ----------------------------------------------------------------------------
# sanitary
# ----------------------------------------------------------------------------
def wc(x, y, z, rot, st, name):
    el = E(name, 'IfcSanitaryTerminal', st, x, y, z, rot, 'TOILETPAN', coll='Sanitary',
           desc="Miska WC podwieszana, stelaż podtynkowy, przycisk spłukujący")
    # installation box (back), local back at +Y
    el.add(box(-0.30, 0.10, 0, 0.30, 0.30, 1.12, 'Tile_Bath_Wall'))
    el.add(box(-0.30, 0.10, 1.12, 0.30, 0.30, 1.14, 'Quartz_White', bev=0.002))
    el.add(box(-0.12, 0.095, 0.90, 0.12, 0.10, 1.05, 'Flush_Plate', bev=0.003))
    for dx in (-0.055, 0.055):
        el.add(box(dx - 0.05, 0.093, 0.92, dx + 0.05, 0.095, 1.03, 'Chrome', bev=0.004))
    # bowl
    bowl = sphere(0, -0.15, 0.36, 0.18, 0.27, 0.16, 'Ceramic_White', seg=40, rings=16)
    el.add(bowl)
    el.add(box(-0.17, -0.04, 0.24, 0.17, 0.10, 0.40, 'Ceramic_White', bev=0.05, seg=4))
    seat = sphere(0, -0.15, 0.415, 0.185, 0.275, 0.022, 'Ceramic_White', seg=40, rings=8)
    el.add(seat)
    return el.finish()


def vanity(x, y, z, rot, st, name, w=0.60, d=0.45, n_basins=1, mirror_w=None):
    el = E(name, 'IfcSanitaryTerminal', st, x, y, z, rot, 'WASHHANDBASIN', coll='Sanitary',
           desc="Szafka podumywalkowa podwieszana z blatem i umywalką nablatową, bateria, lustro")
    # cabinet (wall-hung), back at +Y
    el.add(box(-w / 2, -d / 2 + 0.02, 0.35, w / 2, d / 2, 0.80, 'Oak_Furniture', bev=0.004))
    el.add(box(-w / 2, -d / 2, 0.80, w / 2, d / 2, 0.83, 'Quartz_White', bev=0.003))
    nd = max(1, round(w / 0.6))
    for i in range(nd):
        a = -w / 2 + w * i / nd + 0.002; b = -w / 2 + w * (i + 1) / nd - 0.002
        el.add(box(a, -d / 2 + 0.005, 0.352, b, -d / 2 + 0.02, 0.795, 'Oak_Furniture', bev=0.002))
        el.add(box((a + b) / 2 - 0.10, -d / 2 - 0.005, 0.765, (a + b) / 2 + 0.10, -d / 2 + 0.005, 0.775, 'Black_Metal', bev=0.002))
    for k in range(n_basins):
        bx = 0 if n_basins == 1 else (-w / 4 if k == 0 else w / 4)
        basin = sphere(bx, -0.03, 0.83 + 0.07, 0.22 if n_basins == 1 else 0.20, 0.17, 0.07, 'Ceramic_White', seg=40, rings=16,
                       zmin=0.83)
        inner = sphere(bx, -0.03, 0.83 + 0.075, 0.20 if n_basins == 1 else 0.185, 0.155, 0.065, None, seg=40, rings=16)
        cut(basin, inner)
        el.add(basin)
        el.add(cyl(bx, -0.03, 0.836, 0.838, 0.02, 'Chrome', n=16))
        # wall-mounted spout
        el.add(cyl(bx, d / 2, 1.05, 1.05, 0.03, 'Black_Metal', n=24, axis='Y'))
        el.add(tube([(bx, d / 2, 1.05), (bx, d / 2 - 0.18, 1.05)], 0.011, 'Black_Metal'))
        el.add(boxc(bx + 0.10, d / 2 - 0.01, 1.05, 0.06, 0.02, 0.06, 'Black_Metal', bev=0.01))
    # mirror
    mw = mirror_w or w
    el.add(box(-mw / 2, d / 2 - 0.02, 1.15, mw / 2, d / 2, 1.95, 'Oak_Furniture', bev=0.004))
    el.add(box(-mw / 2 + 0.02, d / 2 - 0.022, 1.17, mw / 2 - 0.02, d / 2 - 0.02, 1.93, 'Mirror'))
    # soap bottle, towel
    el.add(cyl(w / 2 - 0.08, 0.05, 0.83, 0.98, 0.03, 'Ceramic_Sand', n=20))
    return el.finish()


def bathtub(x0, y0, x1, y1, st, z):
    el = El('Wanna 170x75 w zabudowie', 'IfcSanitaryTerminal', st, coll_name=f'{st}_Sanitary', ptype='BATH',
            desc="Wanna akrylowa 170x75 w zabudowie z płytek, bateria, parawan szklany")
    h = 0.57
    shell = box(x0, y0, z, x1, y1, z + h, 'Tile_Bath_Wall')
    rim = box(x0, y0, z + h, x1, y1, z + h + 0.02, 'Quartz_White', bev=0.003)
    inner = box(x0 + 0.08, y0 + 0.08, z + 0.15, x1 - 0.08, y1 - 0.08, z + h + 0.05, None, bev=0.12, seg=6)
    inner2 = box(x0 + 0.08, y0 + 0.08, z + 0.15, x1 - 0.08, y1 - 0.08, z + h + 0.05, None, bev=0.12, seg=6)
    cut(shell, inner)
    cut(rim, inner2)
    el.add(shell); el.add(rim)
    # acrylic basin surface
    tub = box(x0 + 0.08, y0 + 0.08, z + 0.15, x1 - 0.08, y1 - 0.08, z + h + 0.01, 'Ceramic_White', bev=0.12, seg=6)
    el.add(tub)
    # mixer + shower set on the wall (x0 side = wall)
    cx = (x0 + x1) / 2
    el.add(box(cx - 0.08, y0 - 0.0, z + 0.80, cx + 0.08, y0 + 0.05, z + 0.86, 'Black_Metal', bev=0.01))
    el.add(tube([(cx, y0 + 0.02, z + 0.80), (cx, y0 + 0.17, z + 0.72)], 0.012, 'Black_Metal'))
    el.add(tube([(cx + 0.30, y0 + 0.02, z + 0.85), (cx + 0.30, y0 + 0.02, z + 2.05), (cx + 0.30, y0 + 0.30, z + 2.05)],
                0.011, 'Black_Metal'))
    el.add(cyl(cx + 0.30, y0 + 0.30, z + 2.0, z + 2.02, 0.12, 'Black_Metal', n=40))
    # fixed glass screen on the outer long side near shower
    el.add(box(x1 - 0.010, y0 + 0.02, z + h + 0.02, x1 - 0.002, y0 + 0.82, z + 2.10, 'Glass_Railing'))
    return el.finish()


def washing_machine(x, y, z, rot, st):
    el = E('Pralka', 'IfcElectricAppliance', st, x, y, z, rot, 'WASHINGMACHINE', coll='Appliances',
           desc="Pralka ładowana od frontu 60x60x85")
    el.add(box(-0.298, -0.29, 0, 0.298, 0.30, 0.85, 'Plastic_White', bev=0.012, seg=3))
    el.add(box(-0.29, -0.295, 0.74, 0.29, -0.288, 0.83, 'Plastic_White', bev=0.003))
    el.add(box(-0.27, -0.297, 0.765, -0.10, -0.29, 0.81, 'Print_Grey', bev=0.003))
    el.add(cyl(0.18, -0.29, 0.785, 0.785, 0.025, 'Chrome', axis='Y', n=24) if False else
           boxc(0.18, -0.296, 0.785, 0.05, 0.01, 0.05, 'Chrome', bev=0.012))
    ring = torus(0, -0.305, 0.40, 0.19, 0.035, 'Chrome', n=48, k=12)
    ring.rotation_euler = (math.radians(90), 0, 0)
    ring.location = (0, -0.305 + 0.305, 0.40 - 0.40)
    # torus created around z axis at (0,-0.305,0.40): rotate about its centre
    el.add(torus_y(0, -0.30, 0.40, 0.19, 0.03, 'Chrome'))
    bpy.data.objects.remove(ring)
    el.add(sphere(0, -0.30, 0.40, 0.17, 0.04, 0.17, 'Glass_Black', seg=32, rings=12))
    return el.finish()


def torus_y(cx, cy, cz, R_, r, m, n=48, k=12):
    verts, faces = [], []
    for i in range(n):
        a = 2 * math.pi * i / n
        for j in range(k):
            b = 2 * math.pi * j / k
            rr = R_ + r * math.cos(b)
            verts.append((cx + rr * math.cos(a), cy + r * math.sin(b), cz + rr * math.sin(a)))
    for i in range(n):
        for j in range(k):
            a = i * k + j; b = i * k + (j + 1) % k
            c = ((i + 1) % n) * k + (j + 1) % k; d = ((i + 1) % n) * k + j
            faces.append((a, b, c, d))
    o = new_obj('tory', verts, faces, m, smooth=True)
    o["smooth"] = True
    return o


def towel_radiator(x, y, z, rot, st, h=1.20, w=0.50):
    el = E('Grzejnik łazienkowy drabinkowy', 'IfcFlowTerminal', st, x, y, z, rot, 'NOTDEFINED', coll='Sanitary',
           desc="Grzejnik drabinkowy czarny mat")
    for sx in (-1, 1):
        el.add(cyl(sx * w / 2, 0, 0.25, 0.25 + h, 0.016, 'Black_Metal', n=16))
    k = 12
    for i in range(k):
        zz = 0.30 + (h - 0.10) * i / (k - 1)
        el.add(cyl(-w / 2, 0, zz, zz, 0.011, 'Black_Metal', n=12) if False else
               tube([(-w / 2, 0, zz), (w / 2, 0, zz)], 0.010, 'Black_Metal', res=2))
    t = box(-w / 2 + 0.05, -0.05, 0.55, w / 2 - 0.05, -0.01, 1.05, 'Linen_Natural', bev=0.01)
    displace(t, 0.008, 0.1, sub=2)
    el.add(t)
    return el.finish()


# ----------------------------------------------------------------------------
# technical room
# ----------------------------------------------------------------------------
def heat_pump(x, y, z, rot, st):
    el = E('Pompa ciepła – moduł wewnętrzny z zasobnikiem CWU', 'IfcUnitaryEquipment', st, x, y, z, rot,
           'NOTDEFINED', coll='MEP', desc="Moduł wewnętrzny pompy ciepła powietrze-woda z zasobnikiem 180 l (piec/PC + zasobnik)")
    el.add(box(-0.298, -0.30, 0.0, 0.298, 0.30, 1.85, 'Plastic_White', bev=0.01, seg=3))
    el.add(box(-0.20, -0.305, 1.45, 0.20, -0.30, 1.70, 'Glass_Black', bev=0.003))
    el.add(box(-0.12, -0.306, 1.53, 0.12, -0.304, 1.62, 'Screen'))
    for dx in (-0.12, -0.04, 0.04, 0.12):
        el.add(cyl(dx, 0.0, 1.85, 2.48, 0.016, 'Copper', n=16))
    return el.finish()


def recuperator(x, y, z, rot, st):
    el = E('Rekuperator', 'IfcUnitaryEquipment', st, x, y, z, rot, 'AIRHANDLER', coll='MEP',
           desc="Centrala wentylacyjna z odzyskiem ciepła, montaż ścienny")
    el.add(box(-0.29, -0.27, 1.25, 0.29, 0.27, 1.95, 'Plastic_White', bev=0.01, seg=3))
    el.add(box(-0.08, -0.275, 1.80, 0.08, -0.27, 1.88, 'Screen'))
    for dx in (-0.18, -0.06, 0.06, 0.18):
        el.add(cyl(dx, 0.0, 1.95, 2.48, 0.08, 'Duct', n=32))
    return el.finish()


def el_panel(x, y, z, rot, st):
    el = E('Rozdzielnica główna (RG)', 'IfcElectricDistributionBoard', st, x, y, z, rot, 'DISTRIBUTIONBOARD',
           coll='MEP', desc="Rozdzielnica elektryczna podtynkowa")
    el.add(box(-0.17, -0.04, 1.30, 0.17, 0.0, 1.90, 'Plastic_White', bev=0.006))
    el.add(box(-0.15, -0.045, 1.32, 0.15, -0.04, 1.88, 'Glass_Black', bev=0.002))
    return el.finish()


# ----------------------------------------------------------------------------
def plant(x, y, z, st, name='Roślina doniczkowa', h=1.4, kind='fig'):
    el = E(name, 'IfcFurnishingElement', st, x, y, z, 0, coll='Decor', desc="Roślina w donicy ceramicznej")
    pr = 0.18 if h > 1 else 0.11
    ph = 0.34 if h > 1 else 0.18
    pot = cyl(0, 0, 0, ph, pr * 0.8, 'Terracotta', n=40, r1=pr, bev=0.004)
    el.add(pot)
    el.add(cyl(0, 0, ph - 0.03, ph - 0.025, pr * 0.95, 'Soil', n=40))
    rr = random.Random(int(x * 100 + y * 10))
    trunk_top = (0, 0, h * 0.55)
    el.add(tube([(0, 0, ph - 0.03), (0.02, -0.01, h * 0.35), trunk_top], 0.018 if h > 1 else 0.008, 'Bark'))
    n = 46 if h > 1 else 22
    for i in range(n):
        t = i / n
        a = i * 2.39996
        zz = ph + (h - ph) * (0.45 + 0.55 * t) if h > 1 else ph + 0.05 + (h - ph) * t
        rad = (0.32 * (1 - t * 0.6) if h > 1 else 0.14) * rr.uniform(0.6, 1.1)
        cx, cy = rad * math.cos(a), rad * math.sin(a)
        lf = sphere(cx, cy, zz, 0.075 if h > 1 else 0.04, 0.045 if h > 1 else 0.022, 0.006, 'Leaf', seg=10, rings=5)
        lf.rotation_euler = (rr.uniform(-0.5, 0.5), rr.uniform(-0.6, 0.6), a)
        el.add(lf)
        if h > 1 and i % 2 == 0:
            el.add(tube([trunk_top, (cx * 0.85, cy * 0.85, zz - 0.01)], 0.004, 'Bark', res=1))
    return el.finish()


def downlight(x, y, z, st, name='Oprawa wpuszczana'):
    el = E(name, 'IfcLightFixture', st, x, y, z, 0, 'DIRECTIONSOURCE', coll='Lighting', desc="Oprawa LED wpuszczana Ø9 cm")
    el.add(cyl(0, 0, -0.004, 0.0, 0.048, 'Plastic_White', n=32))
    el.add(cyl(0, 0, -0.005, -0.004, 0.036, 'Emission_Downlight', n=32))
    return el.finish()


def bench(x, y, z, rot, st, l=1.0, name='Ławka'):
    el = E(name, 'IfcFurniture', st, x, y, z, rot, 'NOTDEFINED', desc="Ławka dębowa")
    el.add(box(-l / 2, -0.18, 0.40, l / 2, 0.18, 0.45, 'Oak_Furniture', bev=0.006))
    for sx in (-1, 1):
        el.add(box(sx * (l / 2 - 0.06) - 0.02, -0.16, 0, sx * (l / 2 - 0.06) + 0.02, 0.16, 0.40, 'Oak_Furniture', bev=0.004))
    el.add(box(-l / 2 + 0.06, -0.16, 0.10, l / 2 - 0.06, 0.16, 0.12, 'Oak_Furniture', bev=0.003))
    # baskets / shoes
    el.add(box(-l / 2 + 0.10, -0.14, 0.12, -l / 2 + 0.40, 0.14, 0.30, 'Basket', bev=0.02, seg=3))
    return el.finish()


def coat_rack(x0, x1, y, z, st):
    el = El('Wieszak ścienny', 'IfcFurniture', st, coll_name=f'{st}_Furniture', ptype='NOTDEFINED',
            desc="Listwa dębowa z wieszakami")
    el.add(box(x0, y, z + 1.55, x1, y + 0.025, z + 1.70, 'Oak_Furniture', bev=0.004))
    n = 6
    for i in range(n):
        xx = x0 + 0.08 + (x1 - x0 - 0.16) * i / (n - 1)
        el.add(cyl(xx, y + 0.025, z + 1.62, z + 1.62, 0.012, 'Black_Metal', axis='Y', n=12) if False else
               tube([(xx, y + 0.02, z + 1.62), (xx, y + 0.09, z + 1.64)], 0.009, 'Black_Metal'))
    # two coats
    for xx, mm in ((x0 + 0.25, 'Fabric_Coat1'), (x0 + 0.55, 'Fabric_Coat2')):
        c = box(xx - 0.24, y + 0.04, z + 0.65, xx + 0.24, y + 0.22, z + 1.62, mm, bev=0.06, seg=3)
        displace(c, 0.02, 0.2, sub=2)
        el.add(c)
    return el.finish()


def mirror_wall(x, y, z, rot, st, w=0.6, h=1.6, name='Lustro'):
    el = E(name, 'IfcFurnishingElement', st, x, y, z, rot, coll='Decor', desc="Lustro w ramie dębowej")
    el.add(box(-w / 2, -0.03, 0.3, w / 2, 0.0, 0.3 + h, 'Oak_Furniture', bev=0.006))
    el.add(box(-w / 2 + 0.03, -0.032, 0.33, w / 2 - 0.03, -0.03, 0.27 + h, 'Mirror'))
    return el.finish()


def curtain(x0, x1, y, z0, z1, st, name='Zasłona', axis='x'):
    el = El(name, 'IfcFurnishingElement', st, coll_name=f'{st}_Decor', desc="Zasłona lniana na szynie sufitowej")
    n = int(abs(x1 - x0) / 0.02)
    verts, faces = [], []
    for i in range(n + 1):
        u = x0 + (x1 - x0) * i / n
        off = 0.035 * math.sin(i / n * abs(x1 - x0) / 0.12 * 2 * math.pi)
        for zz in (z0, z1):
            if axis == 'x':
                verts.append((u, y + off, zz))
            else:
                verts.append((y + off, u, zz))
    for i in range(n):
        faces.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    o = new_obj('curtain', verts, faces, 'Curtain', smooth=True)
    s = o.modifiers.new('sol', 'SOLIDIFY'); s.thickness = 0.002
    el.add(o)
    if axis == 'x':
        el.add(box(min(x0, x1) - 0.05, y - 0.01, z1, max(x0, x1) + 0.05, y + 0.01, z1 + 0.02, 'Black_Metal'))
    else:
        el.add(box(y - 0.01, min(x0, x1) - 0.05, z1, y + 0.01, max(x0, x1) + 0.05, z1 + 0.02, 'Black_Metal'))
    return el.finish()
