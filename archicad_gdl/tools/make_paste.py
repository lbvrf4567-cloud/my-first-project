#!/usr/bin/env python3
"""Делает «вставь-и-работает» версию объекта (без пользовательских параметров).

* значения параметров зашиваются в начало 3D-скрипта;
* покрытия создаются в коде через DEFINE MATERIAL (цвет из 5-го поля таблицы
  "r,g,b[,тип]" или по ключевому слову в названии);
* размеры: если в настройках объекта A/B/высота НЕ равны значениям нового
  объекта Archicad (0.6 / 0.6 / 1.0), берутся они — так объект можно
  растягивать и вписывать размеры в настройках;
* нужные подпрограммы дописываются из tools/lib.gdl.
Использование: make_paste.py src.gdl.txt out_dir
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

COLORS = [
    ("тёмн", (0.42, 0.28, 0.17)), ("сосн", (0.80, 0.62, 0.40)),
    ("дуб", (0.62, 0.45, 0.28)), ("орех", (0.38, 0.24, 0.15)),
    ("ротанг", (0.76, 0.62, 0.42)), ("плет", (0.76, 0.62, 0.42)),
    ("лён", (0.86, 0.82, 0.72)), ("ткан", (0.60, 0.66, 0.52)),
]


def color_for(val, extra):
    if extra:
        p = [x.strip() for x in extra.split(",")]
        t = int(p[3]) if len(p) > 3 else 2
        return float(p[0]), float(p[1]), float(p[2]), t
    v = val.lower()
    for key, rgb in COLORS:
        if key in v:
            return rgb + (2,)
    return (0.62, 0.45, 0.28, 2)


def load_lib():
    subs, cur, buf = {}, None, []
    for line in open(os.path.join(HERE, "lib.gdl"), encoding="utf-8").read().splitlines():
        m = re.match(r'^"([^"]+)":\s*$', line)
        if m:
            cur, buf = m.group(1), [line]
            continue
        if cur:
            buf.append(line)
            if line.strip().upper() == "RETURN":
                subs[cur] = "\n".join(buf)
                cur = None
    return subs


def parse(src):
    txt = open(src, encoding="utf-8").read()
    title = txt.splitlines()[0]
    secs, cur = {}, None
    for line in txt.splitlines():
        if re.match(r"^#(PARAMS|MASTER|3D|2D|PARAM)\s*$", line):
            cur = line[1:].strip()
            secs[cur] = []
        elif cur:
            secs[cur].append(line)
    return title, secs


def main():
    src, out = sys.argv[1], sys.argv[2]
    title, secs = parse(src)
    lib = load_lib()

    dims, vals, mats = {}, [], []
    for line in secs["PARAMS"]:
        if "|" not in line:
            continue
        f = [p.strip() for p in line.split("|")]
        name, typ, val, desc = f[:4]
        extra = f[4] if len(f) > 4 else ""
        if name in ("A", "B", "ZZYZX"):
            dims[name] = (val, desc)
        elif typ.startswith("Материал") or typ.startswith("Покрытие"):
            mats.append((name, val, desc, extra))
        else:
            if val in ("Вкл", "Выкл"):
                val = "1" if val == "Вкл" else "0"
                desc += "  (1 = да, 0 = нет)"
            vals.append((name, val, desc))

    dimlines = [
        f"AA = {dims['A'][0]}".ljust(22) + f"! {dims['A'][1]}",
        f"BB = {dims['B'][0]}".ljust(22) + f"! {dims['B'][1]}",
        f"HH = {dims['ZZYZX'][0]}".ljust(22) + f"! {dims['ZZYZX'][1]}",
        "! если в настройках объекта вписан свой размер — берём его",
        "IF ABS(A - 0.6) > 0.001 OR ABS(B - 0.6) > 0.001 OR ABS(ZZYZX - 1) > 0.001 THEN",
        "\tAA = A",
        "\tBB = B",
        "\tHH = ZZYZX",
        "ENDIF",
    ]

    head = [f"! ===== {title} =====",
            "! ВСТАВЛЯТЬ В ОКНО «3D». Параметры добавлять НЕ нужно.",
            "! Размер: впиши ширину/глубину/высоту в настройках объекта в Archicad",
            "! или поменяй цифры ниже (метры) и нажми Sprawdź skrypt.",
            ""] + dimlines + [""]
    for name, val, desc in vals:
        head.append(f"{name} = {val}".ljust(22) + f"! {desc}")
    head += ["", "! --- покрытия (цвет R, G, B от 0 до 1) ---"]
    for name, val, desc, extra in mats:
        r, g, b, t = color_for(val, extra)
        mname = f"kot_{name}"
        head.append(f'DEFINE MATERIAL "{mname}" {t}, {r:.2f}, {g:.2f}, {b:.2f}'.ljust(52)
                    + f"! {desc}: {val}")
        head.append(f'{name} = "{mname}"')
    head.append("")

    body = "\n".join(secs["3D"]).strip()
    body = re.sub(r"\bZZYZX\b", "HH", body)
    body = re.sub(r"\bA\b", "AA", body)
    body = re.sub(r"\bB\b", "BB", body)
    if not re.search(r"^END\s*$", body, re.M):
        body += "\n\nEND"
    # дописать подпрограммы из библиотеки (рекурсивно)
    while True:
        defined = set(re.findall(r'^"([^"]+)":', body, re.M))
        need = set(re.findall(r'GOSUB\s+"([^"]+)"', body)) - defined
        if not need:
            break
        for n in sorted(need):
            if n not in lib:
                sys.exit(f"{src}: нет подпрограммы {n}")
            body += "\n\n" + lib[n]

    code3d = "\n".join(head) + "\n" + body + "\n"
    code2d = "\n".join(["! ВСТАВЛЯТЬ В ОКНО «2D»"] + dimlines + [
        "PROJECT2 3, 270, 2",
        "HOTSPOT2 0, 0", "HOTSPOT2 AA, 0", "HOTSPOT2 AA, BB", "HOTSPOT2 0, BB"]) + "\n"

    os.makedirs(out, exist_ok=True)
    bom = "﻿"
    open(os.path.join(out, "1_WKLEJ_do_3D.txt"), "w", encoding="utf-8").write(bom + code3d)
    open(os.path.join(out, "2_WKLEJ_do_2D.txt"), "w", encoding="utf-8").write(bom + code2d)
    open(os.path.join(out, "_check.gdl.txt"), "w", encoding="utf-8").write(
        f"{title}\n\n#PARAMS\nA|Длина|0.6|\nB|Длина|0.6|\nZZYZX|Длина|1.0|\n#3D\n{code3d}\n#2D\n{code2d}")


if __name__ == "__main__":
    main()
