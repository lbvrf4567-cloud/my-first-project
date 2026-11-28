import numpy as np, math, sys, os, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from multiprocessing import Pool

W, H, FPS = 1080, 1920, 30
T0, T1 = 33.5, 60.2           # clip window in song (s)
DROP, BAR, BEAT = 36.2, 3.0, 0.75
DUR = T1 - T0
NF = int(DUR * FPS)
WORK = sys.argv[1]
FONT = "/usr/share/fonts/opentype/inter/InterDisplay-Black.otf"
INK = (29, 26, 43)

# ---------- audio features ----------
x = np.fromfile(os.path.join(WORK, "song.f32"), dtype=np.float32); SR = 22050
seg = x[int(T0 * SR):int(T1 * SR) + SR]
hop = SR // FPS; n = 2048
fr = np.lib.stride_tricks.sliding_window_view(np.pad(seg, (0, n)), n)[::hop][:NF + 1] * np.hanning(n)
spec = np.log1p(np.abs(np.fft.rfft(fr, axis=1)) * 5)
flux = np.maximum(np.diff(spec, axis=0, prepend=spec[:1]), 0).sum(1)
flux = flux / np.percentile(flux, 98); flux = np.clip(flux, 0, 1.5)
rms = np.sqrt((fr ** 2).mean(1)); rms = rms / rms.max()

# ---------- lyrics (optional, one line per scene) ----------
LYR = []
lp = os.path.join(WORK, "lyrics.txt")
if os.path.exists(lp):
    LYR = [l.rstrip("\n") for l in open(lp, encoding="utf-8")]

SCENES = ["window", "guitar", "street", "crowd", "drums", "roof", "mic", "bench", "band"]
def scene_at(t):  # t = song time
    if t < DROP: return 0, (t - T0), DROP - T0
    k = int((t - DROP) // BAR) + 1
    k = min(k, len(SCENES) - 1)
    st = DROP + (k - 1) * BAR
    return k, t - st, BAR

# ---------- paper texture ----------
rng0 = np.random.default_rng(7)
grain = rng0.normal(0, 1, (H // 4, W // 4)).astype(np.float32)
grain = np.array(Image.fromarray(((grain * 18) + 128).clip(0, 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32)
fine = rng0.normal(0, 7, (H, W)).astype(np.float32)
PAPER = ((grain - 128) * 0.6 + fine)[..., None]
yy, xx = np.mgrid[0:H, 0:W]
VIG = (1 - 0.55 * (((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.7)) ** 2)).clip(0.35, 1)[..., None].astype(np.float32)

# ---------- wobbly drawing helpers ----------
class Pen:
    def __init__(s, d, seed, amp=1.0):
        s.d = d; s.r = np.random.default_rng(seed); s.amp = amp
    def j(s, a=3.0): return s.r.normal(0, a * s.amp)
    def blob(s, cx, cy, rx, ry, fill, rot=0, w=7, out=INK, nseg=40, amp=None):
        a = amp if amp is not None else max(1.5, min(rx, ry) * 0.04)
        ph = s.r.uniform(0, 6.28); k = s.r.integers(3, 6)
        pts = []
        for i in range(nseg):
            t = 6.283 * i / nseg
            rr = 1 + 0.025 * math.sin(k * t + ph)
            px, py = rx * rr * math.cos(t), ry * rr * math.sin(t)
            c, sn = math.cos(rot), math.sin(rot)
            pts.append((cx + px * c - py * sn + s.j(a * .4), cy + px * sn + py * c + s.j(a * .4)))
        s.d.polygon(pts, fill=fill)
        if w: s.d.line(pts + pts[:2], fill=out, width=w, joint="curve")
        return pts
    def poly(s, pts, fill, w=7, out=INK, a=2.5):
        p = [(x + s.j(a), y + s.j(a)) for x, y in pts]
        s.d.polygon(p, fill=fill)
        if w: s.d.line(p + p[:2], fill=out, width=w, joint="curve")
    def line(s, pts, w=7, col=INK, a=2.0, sub=6):
        out = []
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            for i in range(sub):
                t = i / sub; out.append((x0 + (x1 - x0) * t + s.j(a), y0 + (y1 - y0) * t + s.j(a)))
        out.append((pts[-1][0] + s.j(a), pts[-1][1] + s.j(a)))
        s.d.line(out, fill=col, width=w, joint="curve")
    def curve(s, p0, p1, p2, w=7, col=INK, a=1.5, n=14):
        pts = [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
                (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in np.linspace(0, 1, n)]
        s.line(pts, w=w, col=col, a=a, sub=1)

PINK = (245, 160, 170)
FUR = {"ginger": ((246, 166, 82), (222, 128, 52)), "grey": ((170, 176, 192), (130, 136, 156)),
       "white": ((250, 246, 238), (215, 210, 205)), "black": ((60, 58, 72), (40, 38, 50)),
       "calico": ((250, 240, 225), (230, 140, 70))}

def kitten(P, cx, cy, s, fur="ginger", tilt=0.0, eyes="open", mouth="w", arms="down", back=False, tail_ph=0.0, hood=None):
    base, dark = FUR[fur]
    c, sn = math.cos(tilt), math.sin(tilt)
    def T(x, y):  # local coords (units of s), pivot at body bottom
        x *= s; y *= s; y -= 2.3 * s
        return (cx + x * c - y * sn, cy + 2.3 * s + x * sn + y * c)
    w = max(4, int(s * 0.08))
    # tail
    tp = [T(0.6, 2.0), T(1.5 + 0.2 * math.sin(tail_ph), 1.4), T(1.3 + 0.4 * math.sin(tail_ph + 1), 0.5)]
    P.curve(*tp, w=int(s * 0.3) + w, col=INK); P.curve(*tp, w=int(s * 0.3), col=base, a=0.5)
    # body
    bx, by = T(0, 1.5)
    P.blob(bx, by, 0.8 * s, 0.95 * s, hood or base, rot=tilt, w=w)
    if not back and not hood:
        P.blob(*T(0, 1.65), 0.45 * s, 0.6 * s, (255, 248, 235) if fur != "white" else (255, 255, 255), rot=tilt, w=0)
    # arms
    for sd in (-1, 1):
        if arms == "up":
            P.curve(T(sd * 0.55, 1.0), T(sd * 1.1, 0.5), T(sd * 1.15, -0.4), w=int(s * .32) + w)
            P.curve(T(sd * 0.55, 1.0), T(sd * 1.1, 0.5), T(sd * 1.15, -0.4), w=int(s * .32), col=hood or base, a=.3)
            P.blob(*T(sd * 1.15, -0.45), .2 * s, .2 * s, base, w=w)
        elif arms == "front":
            P.blob(*T(sd * 0.35, 1.25), .22 * s, .2 * s, base, w=w)
        else:
            P.blob(*T(sd * 0.45, 2.25), .25 * s, .17 * s, base, w=w)
    # head
    hx, hy = T(0, 0)
    for sd in (-1, 1):
        P.poly([T(sd * .85, -.25), T(sd * .8, -1.15), T(sd * .2, -.75)], base, w=w)
        if not back: P.poly([T(sd * .72, -.35), T(sd * .7, -.92), T(sd * .35, -.68)], PINK, w=0, a=1)
    P.blob(hx, hy, 1.0 * s, .85 * s, base, rot=tilt, w=w)
    # stripes
    for i in (-1, 0, 1):
        P.line([T(i * .22, -.82), T(i * .18, -.6)], w=max(3, w - 1), col=dark, a=1)
    if back:
        return
    # face
    if eyes == "open":
        for sd in (-1, 1):
            ex, ey = T(sd * .38, -.05)
            P.blob(ex, ey, .17 * s, .2 * s, INK, w=0, amp=1)
            P.d.ellipse([ex - .06 * s, ey - .12 * s, ex + .02 * s, ey - .04 * s], fill="white")
            P.d.ellipse([ex + .04 * s, ey + .02 * s, ex + .08 * s, ey + .06 * s], fill="white")
    elif eyes == "closed":
        for sd in (-1, 1):
            P.curve(T(sd * .38 - .17, -.05), T(sd * .38, .08), T(sd * .38 + .17, -.05), w=w)
    elif eyes == "happy":
        for sd in (-1, 1):
            P.curve(T(sd * .38 - .17, 0), T(sd * .38, -.18), T(sd * .38 + .17, 0), w=w)
    elif eyes == "sad":
        for sd in (-1, 1):
            ex, ey = T(sd * .38, 0)
            P.blob(ex, ey, .15 * s, .17 * s, INK, w=0, amp=1)
            P.d.ellipse([ex - .05 * s, ey - .1 * s, ex + .02 * s, ey - .03 * s], fill="white")
            P.line([T(sd * .55, -.32), T(sd * .22, -.24)], w=max(3, w - 2))
    for sd in (-1, 1):
        P.blob(*T(sd * .62, .22), .13 * s, .08 * s, (250, 140, 150), w=0, amp=.5)
        for k in (-1, 0, 1):
            P.line([T(sd * .55, .25 + k * .07), T(sd * 1.2, .18 + k * .14)], w=max(2, w // 2), a=.8, sub=2)
    P.poly([T(-.08, .17), T(.08, .17), T(0, .26)], PINK, w=max(2, w // 2), a=.6)
    if mouth == "w":
        P.curve(T(-.18, .3), T(-.09, .4), T(0, .28), w=max(3, w - 2)); P.curve(T(0, .28), T(.09, .4), T(.18, .3), w=max(3, w - 2))
    elif mouth == "o":
        P.blob(*T(0, .45), .14 * s, .17 * s, (120, 30, 50), w=max(3, w - 2), amp=1)
    elif mouth == "smile":
        P.poly([T(-.2, .32), T(.2, .32), T(0, .52)], (120, 30, 50), w=max(3, w - 2), a=1)

def guitar(P, x, y, s, rot, col=(214, 40, 60)):
    c, sn = math.cos(rot), math.sin(rot)
    R = lambda a, b: (x + a * s * c - b * s * sn, y + a * s * sn + b * s * c)
    P.line([R(0, 0), R(2.6, 0)], w=int(s * .22) + 8); P.line([R(0, 0), R(2.6, 0)], w=int(s * .22), col=(120, 70, 40), a=.5)
    P.poly([R(2.5, -.2), R(3.0, -.25), R(3.0, .25), R(2.5, .2)], (40, 40, 50))
    P.blob(*R(-.15, 0), .75 * s, .62 * s, col, rot=rot, w=8)
    P.blob(*R(.45, 0), .55 * s, .45 * s, col, rot=rot, w=8)
    P.blob(*R(.1, 0), .18 * s, .18 * s, INK, w=0)

def stars(P, n, seed, ymax, tw):
    r = np.random.default_rng(seed)
    for i in range(n):
        sx, sy = r.uniform(0, W), r.uniform(0, ymax); z = r.uniform(4, 11) * (0.7 + 0.5 * abs(math.sin(tw + i)))
        P.line([(sx - z, sy), (sx + z, sy)], w=4, col=(255, 240, 180), a=.5, sub=1)
        P.line([(sx, sy - z), (sx, sy + z)], w=4, col=(255, 240, 180), a=.5, sub=1)

def skyline(P, ybase, seed, col, win=(255, 214, 110), lit=0.4):
    r = np.random.default_rng(seed); x = -20
    while x < W + 20:
        bw = r.uniform(110, 210); bh = r.uniform(250, 650)
        P.poly([(x, ybase), (x, ybase - bh), (x + bw, ybase - bh), (x + bw, ybase)], col, w=6)
        for wy in np.arange(ybase - bh + 40, ybase - 40, 70):
            for wx in np.arange(x + 25, x + bw - 30, 50):
                if r.random() < lit: P.poly([(wx, wy), (wx + 24, wy), (wx + 24, wy + 34), (wx, wy + 34)], win, w=0, a=1)
        x += bw + r.uniform(-10, 20)

def beams(img, t, cols, energy):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for i, c in enumerate(cols):
        ang = math.sin(t * 1.7 + i * 1.3) * 0.45
        ox = W * (i + .5) / len(cols)
        L = 2300
        p = [(ox, -40), (ox + L * math.sin(ang - .12), L * math.cos(ang - .12)), (ox + L * math.sin(ang + .12), L * math.cos(ang + .12))]
        d.polygon(p, fill=c + (int(40 + 70 * energy),))
    lay = lay.filter(ImageFilter.GaussianBlur(14))
    return Image.alpha_composite(img, lay)

def hatch(P, x0, y0, x1, y1, step=26, col=(0, 0, 0)):
    for k in np.arange(x0 - (y1 - y0), x1, step):
        P.line([(k, y1), (k + (y1 - y0), y0)], w=3, col=col, a=1.2, sub=3)

# ---------- scenes ----------
def draw_scene(name, img, t, lt, ln, e, beat_ph, boil):
    d = ImageDraw.Draw(img); P = Pen(d, boil)
    bob = -abs(math.sin(math.pi * beat_ph)) * 40 * (0.4 + e)
    if name == "window":
        d.rectangle([0, 0, W, H], fill=(46, 40, 86)); P.poly([(0, 1450), (W, 1450), (W, H), (0, H)], (92, 64, 70))
        hatch(P, 0, 1450, W, H, 40, (70, 48, 54))
        # window
        P.poly([(170, 260), (910, 260), (910, 1180), (170, 1180)], (24, 30, 70), w=14)
        stars(P, 14, 3, 1100, t * 3)
        P.blob(720, 450, 110, 110, (255, 238, 170), w=7)
        P.blob(760, 420, 95, 95, (24, 30, 70), w=0)
        skyline(P, 1180, 11, (40, 44, 96), lit=0.35)
        P.line([(540, 260), (540, 1180)], w=14); P.line([(170, 720), (910, 720)], w=14)
        P.poly([(120, 1180), (960, 1180), (990, 1250), (90, 1250)], (150, 100, 80), w=8)
        z = lt / ln
        kitten(P, 540, 880, 150, "grey", tilt=0.03 * math.sin(t * 2), back=True, tail_ph=t * 2)
    elif name == "guitar":
        d.rectangle([0, 0, W, H], fill=(30, 20, 50))
        img2 = beams(img, t, [(255, 80, 140), (90, 200, 255), (255, 210, 80)], e)
        img.paste(img2); d = ImageDraw.Draw(img); P = Pen(d, boil)
        P.poly([(-20, 1500), (W + 20, 1500), (W + 20, H), (-20, H)], (70, 40, 60), w=10)
        hatch(P, 0, 1500, W, H, 34, (50, 28, 44))
        for sx in (150, 930):
            P.poly([(sx - 110, 1500), (sx - 110, 1200), (sx + 110, 1200), (sx + 110, 1500)], (40, 40, 50), w=8)
            P.blob(sx, 1350, 70 + 12 * e, 70 + 12 * e, (80, 80, 95), w=7); P.blob(sx, 1350, 25, 25, INK, w=0)
        jump = bob * 2.2
        kitten(P, 540, 760 + jump, 190, "ginger", tilt=0.12 * math.sin(t * 5), eyes="closed", mouth="smile", arms="front", tail_ph=t * 6)
        guitar(P, 340, 1080 + jump, 140, -0.35)
    elif name == "street":
        d.rectangle([0, 0, W, H], fill=(22, 26, 52))
        skyline(P, 1350, 5, (36, 40, 82), lit=0.3)
        P.poly([(-20, 1350), (W + 20, 1350), (W + 20, H), (-20, H)], (52, 52, 72), w=8)
        for i in range(-1, 5):
            lx = (i * 330 - (lt * 260) % 330)
            P.line([(lx, 1750), (lx + 150, 1750)], w=12, col=(230, 220, 150), a=1)
        for i in range(-1, 4):
            lx = (i * 520 + 260 - (lt * 160) % 520)
            P.line([(lx, 1360), (lx, 600)], w=16)
            P.blob(lx + 50, 600, 60, 30, (255, 225, 120), w=7)
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
            ld.polygon([(lx + 10, 620), (lx + 90, 620), (lx + 260, 1360), (lx - 160, 1360)], fill=(255, 220, 120, 45))
            img.alpha_composite(lay); d = ImageDraw.Draw(img); P = Pen(d, boil + i)
        # rain
        r = np.random.default_rng(int(t * 30))
        for _ in range(70):
            rx, ry = r.uniform(0, W), r.uniform(0, H)
            d.line([(rx, ry), (rx - 12, ry + 50)], fill=(160, 180, 230), width=3)
        kitten(P, 540, 1000 + bob * 0.6, 170, "black", tilt=0.08 * math.sin(t * 6), eyes="sad", mouth="none", hood=(70, 90, 150), tail_ph=t * 4)
        uy = 700 + bob * .6
        dome = [(540 + 330 * math.cos(a), uy - 230 * math.sin(a)) for a in np.linspace(0, math.pi, 30)]
        sc = [(540 + 330 - 110 * k, uy + 30 * (k % 2 == 0) - 0) for k in range(7)]
        P.poly(dome + [(540 - 330 + 110 * k, uy + (25 if k % 2 else 0)) for k in range(7)], (200, 50, 70), w=8)
        for k in (-1, 0, 1): P.curve((540, uy - 230), (540 + k * 150, uy - 150), (540 + k * 120, uy + 10), w=5)
        P.line([(540, uy), (540, uy + 330)], w=10)
        P.curve((540, uy + 330), (540, uy + 380), (590, uy + 370), w=10)
    elif name == "crowd":
        d.rectangle([0, 0, W, H], fill=(60, 20, 70))
        img2 = beams(img, t, [(255, 60, 120), (255, 200, 60), (80, 220, 255), (180, 90, 255)], e); img.paste(img2)
        d = ImageDraw.Draw(img); P = Pen(d, boil)
        furs = ["ginger", "grey", "white", "black", "calico"]
        for row, (yb, sc) in enumerate([(780, 110), (1080, 140), (1420, 175)]):
            for i in range(4 - (row == 2)):
                xo = (i + 0.5 + (row % 2) * 0.5) * W / (4 - (row == 2)) - (row % 2) * 60
                ph = beat_ph + i * 0.2 + row * .3
                kitten(P, xo, yb + bob * (1 + row * .3) * (1 if (i + row) % 2 else .5), sc, furs[(i + row * 2) % 5],
                       tilt=0.3 * math.sin(math.pi * 2 * ph), eyes="happy" if (i + row) % 2 else "closed",
                       mouth="smile" if i % 2 else "o", arms="up", tail_ph=t * 5 + i)
    elif name == "drums":
        d.rectangle([0, 0, W, H], fill=(18, 44, 60))
        img2 = beams(img, t, [(80, 255, 200), (255, 120, 80)], e); img.paste(img2); d = ImageDraw.Draw(img); P = Pen(d, boil)
        P.poly([(-20, 1450), (W + 20, 1450), (W + 20, H), (-20, H)], (40, 60, 70), w=10)
        kitten(P, 540, 620, 160, "calico", tilt=0.1 * math.sin(t * 8), eyes="closed", mouth="o", arms="up", tail_ph=t * 6)
        hit = e
        for sx, sy, rr in ((260, 1040, 150), (820, 1040, 150)):
            P.blob(sx, sy - 60 * hit, rr, 40, (250, 210, 80), w=8)
            P.line([(sx, sy - 60 * hit), (sx, 1450)], w=10)
        P.blob(540, 1270, 260, 260, (230, 230, 240), w=10); P.blob(540, 1270, 180, 180, (200, 40, 60), w=8)
        P.blob(540, 1270, 80, 80, (250, 240, 230), w=6)
        for sd in (-1, 1):
            P.line([(540 + sd * 220, 760), (540 + sd * 300, 1000 - 90 * hit)], w=14, col=(200, 150, 90))
        if hit > 0.6:
            for k in range(10):
                a = k * 0.628; P.line([(540 + 300 * math.cos(a), 1270 + 300 * math.sin(a)), (540 + 380 * math.cos(a), 1270 + 380 * math.sin(a))], w=10, col=(255, 240, 120))
    elif name == "roof":
        d.rectangle([0, 0, W, H], fill=(16, 18, 48))
        stars(P, 30, 9, 1100, t * 4)
        P.blob(820, 420, 150 + 10 * e, 150 + 10 * e, (255, 236, 170), w=8)
        for (mx, my, mr) in ((780, 380, 22), (860, 470, 30), (840, 360, 14)):
            P.blob(mx, my, mr, mr, (235, 210, 140), w=4)
        skyline(P, 1600, 21, (30, 34, 76), lit=0.45)
        P.poly([(-20, 1500), (W + 20, 1500), (W + 20, H), (-20, H)], (70, 60, 80), w=10)
        hatch(P, 0, 1500, W, H, 30, (50, 44, 60))
        kitten(P, 380, 1150 + bob * .3, 150, "white", tilt=-0.05, back=True, tail_ph=t * 2)
        kitten(P, 680, 1170 + bob * .3, 130, "ginger", tilt=0.08, back=True, tail_ph=t * 2 + 2)
    elif name == "mic":
        d.rectangle([0, 0, W, H], fill=(120, 30, 60))
        for k in range(16):  # sunburst
            a0 = k * 0.3927 + t * 0.3
            col = (150, 40, 75) if k % 2 else (120, 30, 60)
            d.polygon([(540, 900), (540 + 2400 * math.cos(a0), 900 + 2400 * math.sin(a0)), (540 + 2400 * math.cos(a0 + .3927), 900 + 2400 * math.sin(a0 + .3927))], fill=col)
        s = 330 + 25 * e
        kitten(P, 540, 470 + bob * .5, s * .9, "grey", tilt=0.06 * math.sin(t * 4), eyes="closed", mouth="o", arms="none", tail_ph=t * 3)
        P.blob(540, 1250, 110, 130, (60, 60, 70), w=10)
        for k in range(-2, 3):
            P.line([(450, 1250 + k * 40), (630, 1250 + k * 40)], w=4, col=(110, 110, 120), a=1, sub=3)
        P.line([(540, 1380), (540, 1950)], w=24)
        for k in range(3):  # sound waves
            rr = 160 + k * 70 + 40 * e
            P.curve((540 - rr, 1100 - rr * .3), (540 - rr * 1.25, 1250), (540 - rr, 1400 + rr * .3), w=8, col=(255, 220, 120))
            P.curve((540 + rr, 1100 - rr * .3), (540 + rr * 1.25, 1250), (540 + rr, 1400 + rr * .3), w=8, col=(255, 220, 120))
    elif name == "bench":
        d.rectangle([0, 0, W, H], fill=(28, 36, 74))
        stars(P, 24, 13, 1000, t * 3)
        P.poly([(-20, 1400), (W + 20, 1400), (W + 20, H), (-20, H)], (40, 70, 60), w=8)
        hatch(P, 0, 1400, W, H, 36, (30, 56, 48))
        P.line([(880, 1400), (880, 520)], w=16); P.blob(880, 500, 70, 40, (255, 225, 130), w=7)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(lay).ellipse([500, 1280, 1260, 1520], fill=(255, 220, 120, 50))
        img.alpha_composite(lay); d = ImageDraw.Draw(img); P = Pen(d, boil)
        kitten(P, 400, 980, 140, "calico", tilt=0.12, back=True, tail_ph=t * 2)
        kitten(P, 640, 990, 135, "black", tilt=-0.12, back=True, tail_ph=t * 2 + 3)
        P.poly([(170, 1240), (900, 1240), (900, 1290), (170, 1290)], (140, 90, 60), w=8)
        P.poly([(170, 1120), (900, 1120), (900, 1160), (170, 1160)], (140, 90, 60), w=8)
        for lx in (220, 850): P.line([(lx, 1290), (lx, 1420)], w=14)
        hb = 0.5 + 0.5 * math.sin(t * 4)
        P.blob(520, 820 - 40 * hb, 40, 36, (240, 80, 110), w=6)
        P.blob(560, 820 - 40 * hb, 40, 36, (240, 80, 110), w=0)
    elif name == "band":
        d.rectangle([0, 0, W, H], fill=(24, 16, 40))
        img2 = beams(img, t, [(255, 70, 130), (90, 210, 255), (255, 220, 90), (150, 255, 120)], 1.2 * e); img.paste(img2)
        d = ImageDraw.Draw(img); P = Pen(d, boil)
        P.poly([(-20, 1380), (W + 20, 1380), (W + 20, H), (-20, H)], (80, 44, 70), w=10)
        jb = bob * 2
        kitten(P, 230, 900 + jb, 120, "grey", eyes="closed", mouth="smile", arms="front", tilt=-0.2, tail_ph=t * 6)
        guitar(P, 100, 1100 + jb, 95, -0.35, (60, 140, 230))
        kitten(P, 540, 760 + jb * 1.3, 150, "ginger", eyes="happy", mouth="o", arms="up", tail_ph=t * 6)
        kitten(P, 850, 900 + jb, 120, "black", eyes="closed", mouth="smile", arms="front", tilt=0.2, tail_ph=t * 6)
        guitar(P, 720, 1100 + jb, 95, -0.35)
        # confetti
        r = np.random.default_rng(5)
        for k in range(60):
            cx = (r.uniform(0, W) + 40 * math.sin(t * 2 + k)) % W; cy = (r.uniform(0, H) + t * 300 * r.uniform(.6, 1.4)) % 1400
            col = [(255, 90, 140), (255, 220, 90), (90, 210, 255), (150, 255, 120)][k % 4]
            P.poly([(cx, cy), (cx + 18, cy + 6), (cx + 12, cy + 22)], col, w=0, a=1)
    return img

def text_img(txt, size, fill=(255, 255, 255), stroke=12, maxw=W - 120):
    f = ImageFont.truetype(FONT, size)
    words = txt.split(); lines = []; cur = ""
    for wd in words:
        tt = (cur + " " + wd).strip()
        if f.getlength(tt) > maxw and cur: lines.append(cur); cur = wd
        else: cur = tt
    if cur: lines.append(cur)
    lh = int(size * 1.12)
    im = Image.new("RGBA", (W, lh * len(lines) + stroke * 4), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        d.text((W / 2, stroke * 2 + i * lh), l, font=f, fill=fill, stroke_width=stroke, stroke_fill=INK, anchor="ma")
    return im

HOOK = text_img("котики объяснили этот трек лучше любого клипа", 64, (255, 240, 200), 10)
CREDIT = text_img("Кишлак — Холодно", 42, (255, 255, 255), 7)

def frame(i):
    t = T0 + i / FPS
    k, lt, ln = scene_at(t)
    e = float(flux[min(i, len(flux) - 1)])
    beat_ph = ((t - DROP) / BEAT) % 1.0
    if t < DROP: e *= 0.5
    boil = int(i // 3) * 7 + k * 1000
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    img = draw_scene(SCENES[k], img, t, lt, ln, e, beat_ph, boil)
    # lyrics line
    if k < len(LYR) and LYR[k].strip():
        ti = text_img(LYR[k].strip(), 92, (255, 255, 255), 12)
        pop = min(1, lt / 0.18); sc = 0.6 + 0.4 * pop + 0.05 * math.sin(math.pi * min(1, lt / 0.3))
        ti = ti.resize((int(ti.width * sc), int(ti.height * sc)), Image.BICUBIC).rotate(2.5 * math.sin(boil), resample=Image.BICUBIC, expand=True)
        img.alpha_composite(ti, (int(W / 2 - ti.width / 2), int(1560 - ti.height / 2)))
    if t < DROP + BAR:
        a = HOOK.copy(); img.alpha_composite(a, (0, 150 + int(4 * math.sin(boil))))
    img.alpha_composite(CREDIT, (0, H - 180))
    # camera: punch-in on scene start, shake on hits
    arr = np.asarray(img.convert("RGB"), np.float32)
    zoom = 1 + 0.10 * max(0, 1 - lt / 0.35) ** 2 + 0.025 * e
    if t < DROP: zoom = 1 + 0.08 * (lt / ln)  # slow push-in during build-up
    sh = e > 0.75
    ox = np.random.default_rng(i).normal(0, 14) if sh else 0
    oy = np.random.default_rng(i + 99).normal(0, 14) if sh else 0
    if zoom != 1 or sh:
        im2 = Image.fromarray(arr.astype(np.uint8))
        if sh: zoom = max(zoom, 1.04)
        cw, ch = W / zoom, H / zoom
        mx, my = (W - cw) / 2 - 0.5, (H - ch) / 2 - 0.5
        ox, oy = max(-mx, min(mx, ox)), max(-my, min(my, oy))
        box = (W / 2 - cw / 2 + ox, H / 2 - ch / 2 + oy, W / 2 + cw / 2 + ox, H / 2 + ch / 2 + oy)
        arr = np.asarray(im2.resize((W, H), Image.BICUBIC, box=box), np.float32)
    # paper + vignette
    arr = arr * VIG + PAPER * 1.2
    # flash on scene cut
    fl = max(0, 1 - lt / 0.12) if t >= DROP else 0
    if fl: arr = arr * (1 - fl * .8) + 255 * fl * .8
    # progress bar
    out = arr.clip(0, 255).astype(np.uint8)
    pb = int(W * i / NF); out[H - 14:H, :pb] = (255, 210, 90)
    return out.tobytes()

if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[3] == "preview":
        for fi in map(int, sys.argv[4].split(",")):
            Image.frombytes("RGB", (W, H), frame(fi)).save(os.path.join(WORK, f"prev_{fi}.png"))
        sys.exit()
    out = sys.argv[2]
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-ss", str(T0), "-t", str(DUR), "-i", os.path.join(WORK, "song.mp3"),
                           "-af", f"afade=in:d=0.3,afade=out:st={DUR - 1.2}:d=1.2",
                           "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    with Pool(4) as p:
        for n, b in enumerate(p.imap(frame, range(NF), chunksize=4)):
            ff.stdin.write(b)
            if n % 100 == 0: print(n, NF, flush=True)
    ff.stdin.close(); ff.wait()
    print("done")
