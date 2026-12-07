#!/usr/bin/env python3
"""Делает «вставь-и-работает» версию объекта: без пользовательских параметров.
Все значения параметров зашиваются в начало 3D-скрипта, покрытия создаются
прямо в коде через DEFINE MATERIAL (цвета дерева/ткани).
Использование: make_paste.py src.gdl.txt out_dir
"""
import os
import re
import sys

# цвета покрытий по названию из таблицы параметров (R, G, B 0..1)
COLORS = [
    ("тёмн", (0.42, 0.28, 0.17)),
    ("сосн", (0.80, 0.62, 0.40)),
    ("дуб", (0.62, 0.45, 0.28)),
    ("орех", (0.38, 0.24, 0.15)),
    ("ротанг", (0.76, 0.62, 0.42)),
    ("плет", (0.76, 0.62, 0.42)),
    ("лён", (0.86, 0.82, 0.72)),
    ("ткан", (0.60, 0.66, 0.52)),
]


def color_for(val):
    v = val.lower()
    for key, rgb in COLORS:
        if key in v:
            return rgb
    return (0.62, 0.45, 0.28)


def main():
    src, out = sys.argv[1], sys.argv[2]
    txt = open(src, encoding="utf-8").read()
    title = txt.splitlines()[0]
    secs, cur = {}, None
    for line in txt.splitlines():
        if re.match(r"^#(PARAMS|MASTER|3D|2D|PARAM)\s*$", line):
            cur = line[1:].strip()
            secs[cur] = []
        elif cur:
            secs[cur].append(line)

    head = [f"! ===== {title} =====",
            "! ВСТАВЛЯТЬ В ОКНО «3D». Параметры добавлять НЕ нужно.",
            "! Хочешь другой размер — поменяй цифру ниже (метры) и нажми Sprawdź skrypt.",
            ""]
    mats = []
    for line in secs["PARAMS"]:
        if "|" not in line:
            continue
        name, typ, val, desc = [p.strip() for p in line.split("|")[:4]]
        new = {"A": "AA", "B": "BB", "ZZYZX": "HH"}.get(name, name)
        if typ.startswith("Материал"):
            mats.append((name, val, desc))
            continue
        if val in ("Вкл", "Выкл"):
            v = "1" if val == "Вкл" else "0"
            desc += "  (1 = да, 0 = нет)"
        else:
            v = val
        head.append(f"{new} = {v}".ljust(22) + f"! {desc}")
    head.append("")
    head.append("! --- покрытия (цвета задаются прямо тут: R, G, B от 0 до 1) ---")
    for name, val, desc in mats:
        r, g, b = color_for(val)
        mname = f"kot_{name}"
        head.append(f'DEFINE MATERIAL "{mname}" 2, {r:.2f}, {g:.2f}, {b:.2f}'.ljust(52) + f"! {desc}: {val}")
        head.append(f'{name} = "{mname}"')
    head.append("")

    body = "\n".join(secs["3D"])
    body = re.sub(r"\bZZYZX\b", "HH", body)
    body = re.sub(r"\bA\b", "AA", body)
    body = re.sub(r"\bB\b", "BB", body)

    os.makedirs(out, exist_ok=True)
    bom = "﻿"
    with open(os.path.join(out, "1_WKLEJ_do_3D.txt"), "w", encoding="utf-8") as f:
        f.write(bom + "\n".join(head) + "\n" + body.strip() + "\n")
    with open(os.path.join(out, "2_WKLEJ_do_2D.txt"), "w", encoding="utf-8") as f:
        f.write(bom + "PROJECT2 3, 270, 2\n")
    # формат для проверки/превью
    with open(os.path.join(out, "_check.gdl.txt"), "w", encoding="utf-8") as f:
        f.write(title + "\n\n#PARAMS\n#3D\n" + "\n".join(head) + "\n" + body + "\n#2D\nPROJECT2 3, 270, 2\n")


if __name__ == "__main__":
    main()
