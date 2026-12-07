#!/usr/bin/env python3
"""Мини-интерпретатор подмножества GDL (только для визуальной проверки геометрии).

Поддержано: присваивания, IF/ELSE/ENDIF (и однострочный IF), FOR/NEXT [STEP],
GOSUB/RETURN/END, ADD/ADDx/ADDy/ADDz/ROTx/ROTy/ROTz/MUL*/DEL, BLOCK, CYLIND,
CONE, SPHERE, PRISM_ (с отверстиями), PUT/GET/NSP, MATERIAL, RESOL.
Рисует PNG с несколькими видами. Правила поворотов — как в GDL (правая тройка).
Использование: gdl_preview.py file.gdl.txt out.png [param=value ...]
"""
import math
import re
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from gdl_check import statements, split_args  # noqa: E402

FUNCS = {
    "sin": lambda a: math.sin(math.radians(a)),
    "cos": lambda a: math.cos(math.radians(a)),
    "tan": lambda a: math.tan(math.radians(a)),
    "atn": lambda a: math.degrees(math.atan(a)),
    "sqr": math.sqrt, "abs": abs, "int": math.floor,
    "min": min, "max": max, "sgn": lambda x: (x > 0) - (x < 0),
}


def to_py(expr):
    e = re.sub(r"<>", "!=", expr)
    e = re.sub(r"(?<![<>!=])=(?!=)", "==", e)
    e = re.sub(r"\bAND\b", " and ", e, flags=re.I)
    e = re.sub(r"\bOR\b", " or ", e, flags=re.I)
    e = re.sub(r"\bNOT\b", " not ", e, flags=re.I)
    e = e.replace("^", "**")
    return re.sub(r"[A-Za-z_][A-Za-z0-9_]*", lambda m: m.group(0).lower(), e)


class Interp:
    def __init__(self, stmts, env):
        self.s = stmts
        self.env = env
        self.stack = [np.eye(4)]
        self.buf = []
        self.polys = []
        self.mat = "?"
        self.resol = 12
        self.labels = {}
        for i, (_, t) in enumerate(stmts):
            m = re.match(r'^"([^"]+)"\s*:$', t)
            if m:
                self.labels[m.group(1)] = i

    # --- выражения ---
    def ev(self, expr):
        env = dict(FUNCS)
        env.update(self.env)
        env["nsp"] = len(self.buf)
        return eval(to_py(expr), {"__builtins__": {}}, env)

    def args(self, rest):
        out = []
        for a in split_args(rest):
            m = re.fullmatch(r"GET\s*\((.+)\)", a.strip(), re.I)
            if m:
                n = int(self.ev(m.group(1)))
                out += self.buf[:n]
                self.buf = self.buf[n:]
            else:
                out.append(self.ev(a))
        return out

    # --- трансформации ---
    def push(self, M):
        self.stack.append(self.stack[-1] @ M)

    @staticmethod
    def T(x, y, z):
        M = np.eye(4)
        M[:3, 3] = [x, y, z]
        return M

    @staticmethod
    def R(axis, a):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        M = np.eye(4)
        if axis == "x":
            M[1:3, 1:3] = [[c, -s], [s, c]]
        elif axis == "y":
            M[0, 0], M[0, 2], M[2, 0], M[2, 2] = c, s, -s, c
        else:
            M[0:2, 0:2] = [[c, -s], [s, c]]
        return M

    def add_poly(self, pts):
        M = self.stack[-1]
        P = np.c_[np.array(pts, float), np.ones(len(pts))] @ M.T
        self.polys.append((P[:, :3], self.mat))

    # --- примитивы ---
    def prism(self, contours, h):
        for cnt in contours:
            n = len(cnt)
            for i in range(n):
                (x1, y1), (x2, y2) = cnt[i], cnt[(i + 1) % n]
                self.add_poly([(x1, y1, 0), (x2, y2, 0), (x2, y2, h), (x1, y1, h)])
        outer = contours[0]
        self.add_poly([(x, y, 0) for x, y in outer])
        self.add_poly([(x, y, h) for x, y in outer])

    def cone(self, h, r1, r2):
        n = max(3, self.resol)
        a = [2 * math.pi * i / n for i in range(n)]
        for i in range(n):
            j = (i + 1) % n
            self.add_poly([(r1 * math.cos(a[i]), r1 * math.sin(a[i]), 0),
                           (r1 * math.cos(a[j]), r1 * math.sin(a[j]), 0),
                           (r2 * math.cos(a[j]), r2 * math.sin(a[j]), h),
                           (r2 * math.cos(a[i]), r2 * math.sin(a[i]), h)])
        self.add_poly([(r2 * math.cos(t), r2 * math.sin(t), h) for t in a])

    def sphere(self, r):
        n = max(4, self.resol)
        for i in range(n // 2):
            t1, t2 = math.pi * i / (n // 2) - math.pi / 2, math.pi * (i + 1) / (n // 2) - math.pi / 2
            for k in range(n):
                p1, p2 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
                f = lambda t, p: (r * math.cos(t) * math.cos(p), r * math.cos(t) * math.sin(p), r * math.sin(t))
                self.add_poly([f(t1, p1), f(t1, p2), f(t2, p2), f(t2, p1)])

    # --- исполнение ---
    def find_block_end(self, i, opener, closers):
        depth = 0
        for j in range(i + 1, len(self.s)):
            t = self.s[j][1].upper()
            if re.match(rf"^{opener}\b", t) and (opener != "IF" or re.search(r"THEN\s*$", t)):
                depth += 1
            elif any(re.match(rf"^{c}\b", t) for c in closers):
                if depth == 0:
                    return j
                if re.match(r"^(ENDIF|NEXT)\b", t):
                    depth -= 1
        raise RuntimeError(f"нет закрытия для строки {self.s[i][0]}")

    def run(self, pc=0):
        loops = []
        while pc < len(self.s):
            line, t = self.s[pc]
            tu = t.upper()
            if tu in ("END",):
                return
            if tu == "RETURN":
                return
            if re.match(r'^"[^"]+"\s*:$', t):
                pc += 1
                continue
            m = re.match(r"^IF\s+(.+?)\s+THEN\s*(.*)$", t, re.I)
            if m:
                cond = self.ev(m.group(1))
                if m.group(2):
                    if cond:
                        self.exec_simple(m.group(2))
                    pc += 1
                    continue
                if cond:
                    pc += 1
                else:
                    j = self.find_block_end(pc, "IF", ["ELSE", "ENDIF"])
                    pc = j + 1
                continue
            if tu == "ELSE":
                pc = self.find_block_end(pc, "IF", ["ENDIF"]) + 1
                continue
            if tu == "ENDIF":
                pc += 1
                continue
            m = re.match(r"^FOR\s+(\w+)\s*=\s*(.+?)\s+TO\s+(.+?)(?:\s+STEP\s+(.+))?$", t, re.I)
            if m:
                var = m.group(1).lower()
                start, end = self.ev(m.group(2)), self.ev(m.group(3))
                step = self.ev(m.group(4)) if m.group(4) else 1
                self.env[var] = start
                j = self.find_block_end(pc, "FOR", ["NEXT"])
                if (step > 0 and start > end) or (step < 0 and start < end):
                    pc = j + 1
                else:
                    loops.append((var, end, step, pc + 1))
                    pc += 1
                continue
            if re.match(r"^NEXT\b", tu):
                var, end, step, body = loops[-1]
                self.env[var] += step
                if (step > 0 and self.env[var] <= end + 1e-9) or (step < 0 and self.env[var] >= end - 1e-9):
                    pc = body
                else:
                    loops.pop()
                    pc += 1
                continue
            m = re.match(r'^GOSUB\s+"([^"]+)"', t, re.I)
            if m:
                self.run(self.labels[m.group(1)] + 1)
                pc += 1
                continue
            self.exec_simple(t)
            pc += 1

    def exec_simple(self, t):
        m = re.match(r"^([A-Za-z_]\w*)\s*=(.*)$", t)
        if m:
            self.env[m.group(1).lower()] = self.ev(m.group(2))
            return
        parts = t.split(None, 1)
        cmd, rest = parts[0].upper(), (parts[1] if len(parts) > 1 else "")
        a = self.args(rest) if rest and cmd not in ("MATERIAL", "DEFINE") else []
        if cmd == "DEFINE":
            return
        if cmd == "MATERIAL":
            self.mat = self.env.get(rest.strip().lower(), rest.strip())
        elif cmd == "RESOL":
            self.resol = int(a[0])
        elif cmd == "ADD":
            self.push(self.T(*a))
        elif cmd in ("ADDX", "ADDY", "ADDZ"):
            v = [0, 0, 0]
            v["XYZ".index(cmd[-1])] = a[0]
            self.push(self.T(*v))
        elif cmd in ("ROTX", "ROTY", "ROTZ"):
            self.push(self.R(cmd[-1].lower(), a[0]))
        elif cmd == "MUL":
            self.push(np.diag([a[0], a[1], a[2], 1]))
        elif cmd in ("MULX", "MULY", "MULZ"):
            v = [1, 1, 1, 1]
            v["XYZ".index(cmd[-1])] = a[0]
            self.push(np.diag(v))
        elif cmd == "DEL":
            for _ in range(int(a[0])):
                self.stack.pop()
        elif cmd == "PUT":
            self.buf += a
        elif cmd in ("BLOCK", "BRICK"):
            x, y, z = a
            self.prism([[(0, 0), (x, 0), (x, y), (0, y)]], z)
        elif cmd == "CYLIND":
            self.cone(a[0], a[1], a[1])
        elif cmd == "CONE":
            self.cone(a[0], a[1], a[2])
        elif cmd == "SPHERE":
            self.sphere(a[0])
        elif cmd == "PRISM_":
            n, h, pts = int(a[0]), a[1], a[2:]
            conts, cur = [], []
            for i in range(n):
                x, y, s = pts[3 * i:3 * i + 3]
                if s == -1:
                    conts.append(cur)
                    cur = []
                else:
                    cur.append((x, y))
            if cur:
                conts.append(cur)
            self.prism(conts, h)
        else:
            raise RuntimeError(f"не поддержано: {t}")


def main():
    src, out = sys.argv[1], sys.argv[2]
    over = dict(kv.split("=") for kv in sys.argv[3:])
    secs, cur = {}, None
    for line in open(src, encoding="utf-8").read().splitlines():
        if re.match(r"^#(PARAMS|MASTER|3D|2D|PARAM)\s*$", line):
            cur = line[1:].strip()
            secs[cur] = []
        elif cur:
            secs[cur].append(line)
    env = {}
    for line in secs["PARAMS"]:
        if "|" not in line:
            continue
        name, typ, val = [p.strip() for p in line.split("|")[:3]]
        if val in ("Вкл", "Выкл"):
            v = 1 if val == "Вкл" else 0
        else:
            try:
                v = float(val)
            except ValueError:
                v = name
        env[name.lower()] = v
    for k, v in over.items():
        env[k.lower()] = float(v)
    code = "\n".join(secs.get("MASTER", []) + secs["3D"])
    it = Interp(statements(code), env)
    it.run()
    if len(it.stack) != 1:
        print("ВНИМАНИЕ: стек трансформаций в конце =", len(it.stack) - 1)

    mats = sorted({m for _, m in it.polys})
    cmap = plt.get_cmap("tab10")
    colors = {m: cmap(i % 10) for i, m in enumerate(mats)}
    allp = np.vstack([p for p, _ in it.polys])
    lo, hi = allp.min(0), allp.max(0)
    print(f"{src}: полигонов {len(it.polys)}, габарит X {lo[0]:.3f}..{hi[0]:.3f}  "
          f"Y {lo[1]:.3f}..{hi[1]:.3f}  Z {lo[2]:.3f}..{hi[2]:.3f}")
    views = [(25, -60, "аксонометрия спереди"), (20, 130, "аксонометрия сзади"),
             (0, -90, "фасад (спереди)"), (0, 0, "сбоку (справа)"), (90, -90, "план")]
    fig = plt.figure(figsize=(20, 5))
    span = (hi - lo).max() / 2
    mid = (hi + lo) / 2
    for i, (el, az, title) in enumerate(views):
        ax = fig.add_subplot(1, len(views), i + 1, projection="3d")
        pc = Poly3DCollection([p for p, _ in it.polys],
                              facecolors=[colors[m] for _, m in it.polys],
                              edgecolors="k", linewidths=0.15, alpha=1.0)
        ax.add_collection3d(pc)
        for k, d in enumerate("xyz"):
            getattr(ax, f"set_{d}lim")(mid[k] - span, mid[k] + span)
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(el, az)
        ax.set_title(title)
        ax.set_axis_off()
    handles = [plt.Rectangle((0, 0), 1, 1, color=colors[m]) for m in mats]
    fig.legend(handles, mats, loc="lower center", ncol=len(mats))
    plt.tight_layout()
    plt.savefig(out, dpi=80)


if __name__ == "__main__":
    main()
