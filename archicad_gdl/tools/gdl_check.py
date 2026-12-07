#!/usr/bin/env python3
"""Простой статический проверяльщик GDL-скриптов из файлов archicad_gdl/*.gdl.txt.

Формат файла:
  #PARAMS   — строки  имя|тип|значение|описание
  #MASTER / #3D / #2D / #PARAM — тексты скриптов

Проверяет: парность ADD/ROT/MUL ↔ DEL (в т.ч. внутри FOR/IF/подпрограмм),
IF/ENDIF, FOR/NEXT, наличие меток GOSUB, число аргументов основных команд,
и что каждая переменная где-то присвоена или является параметром.
Это НЕ компилятор Archicad, а страховка от опечаток и дисбаланса стека.
"""
import re
import sys

PUSH = {"ADD", "ADDX", "ADDY", "ADDZ", "ROT", "ROTX", "ROTY", "ROTZ",
        "MUL", "MULX", "MULY", "MULZ", "ADD2", "ROT2", "MUL2"}
ARGC = {"BLOCK": 3, "BRICK": 3, "CYLIND": 2, "CONE": 5, "SPHERE": 1, "ELLIPS": 2,
        "ADD": 3, "ADDX": 1, "ADDY": 1, "ADDZ": 1, "ROTX": 1, "ROTY": 1, "ROTZ": 1,
        "MUL": 3, "MULX": 1, "MULY": 1, "MULZ": 1, "ADD2": 2, "ROT2": 1, "MUL2": 2,
        "RESOL": 1, "MATERIAL": 1, "PROJECT2": 3, "LINE2": 4, "RECT2": 4,
        "CIRCLE2": 3, "ARC2": 5, "DEL": 1, "PEN": 1}
FUNCS = {"SIN", "COS", "TAN", "ATN", "SQR", "MIN", "MAX", "ABS", "INT", "SGN",
         "GET", "NSP", "PI", "FRA", "ROUND_INT", "EXP", "LOG"}
KEYWORDS = {"IF", "THEN", "ELSE", "ENDIF", "FOR", "TO", "STEP", "NEXT", "GOSUB",
            "RETURN", "END", "AND", "OR", "NOT", "MOD", "VALUES", "RANGE",
            "PARAMETERS", "LOCK", "HIDEPARAMETER", "PUT", "PRISM_", "CPRISM_",
            "HOTSPOT2", "HOTSPOT", "EXTRUDE", "REVOLVE", "POLY2_", "POLY2",
            "ALL", "TOP", "DEL", "SET", "FILL", "DEFINE"} | set(ARGC) | FUNCS


def strip_comment(line):
    out, q = [], None
    for ch in line:
        if q:
            out.append(ch)
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
            out.append(ch)
        elif ch == "!":
            break
        else:
            out.append(ch)
    return "".join(out).strip()


def split_args(s):
    args, depth, cur, q = [], 0, [], None
    for ch in s:
        if q:
            cur.append(ch)
            if ch == q:
                q = None
            continue
        if ch in "\"'":
            q = ch
        elif ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == "," and depth == 0:
            args.append("".join(cur).strip())
            cur = []
            continue
        cur.append(ch)
    if "".join(cur).strip():
        args.append("".join(cur).strip())
    return args


def statements(text):
    """Склеивает строки, заканчивающиеся запятой, возвращает (номер_строки, текст)."""
    res, buf, start = [], "", 0
    for n, raw in enumerate(text.splitlines(), 1):
        s = strip_comment(raw)
        if not s and not buf:
            continue
        if not buf:
            start = n
        buf = (buf + " " + s).strip()
        if buf.endswith(","):
            continue
        res.append((start, buf))
        buf = ""
    if buf:
        res.append((start, buf))
    return res


def idents(expr):
    expr = re.sub(r'"[^"]*"', "", expr)
    expr = re.sub(r"\b\d+(\.\d+)?([eE][-+]?\d+)?\b", "", expr)
    return set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", expr))


def check_script(name, text, params, errors):
    stmts = statements(text)
    assigned = set(params)
    labels = set()
    for _, s in stmts:
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=", s)
        if m:
            assigned.add(m.group(1).upper())
        m = re.match(r"^FOR\s+([A-Za-z_][A-Za-z0-9_]*)\s*=", s, re.I)
        if m:
            assigned.add(m.group(1).upper())
        m = re.match(r'^"([^"]+)"\s*:$', s)
        if m:
            labels.add(m.group(1))
        # однострочный IF ... THEN x = ...
        m = re.match(r"^IF\s.+\sTHEN\s+([A-Za-z_][A-Za-z0-9_]*)\s*=", s, re.I)
        if m:
            assigned.add(m.group(1).upper())

    # GDL не различает регистр: bW и bw — одна и та же переменная
    spell = {}
    for idt in idents("\n".join(s for _, s in stmts)):
        spell.setdefault(idt.upper(), set()).add(idt)
    for u, forms in spell.items():
        if len(forms) > 1 and u not in KEYWORDS:
            errors.append(f"{name}: имена {sorted(forms)} — одна переменная (регистр не важен)")

    # имя переменной/параметра совпадает с зарезервированным словом GDL
    for u in assigned:
        if u in KEYWORDS:
            errors.append(f"{name}: '{u}' — зарезервированное слово GDL, переименуй")

    depth = 0
    ctrl = []          # (тип, глубина, строка)
    ended = False

    def err(n, msg):
        errors.append(f"{name}:{n}: {msg}")

    def use(n, expr):
        for idt in idents(expr):
            u = idt.upper()
            if u in KEYWORDS or u in assigned:
                continue
            err(n, f"переменная '{idt}' нигде не задана")

    def simple(n, s):
        nonlocal depth
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$", s)
        if m:
            use(n, m.group(2))
            return
        parts = s.split(None, 1)
        cmd = parts[0].upper()
        rest = parts[1] if len(parts) > 1 else ""
        args = split_args(rest) if rest else []
        if cmd == "GOSUB":
            lab = rest.strip().strip('"')
            if lab not in labels:
                err(n, f"нет метки {lab}")
            return
        if cmd in ("RETURN", "END", "ENDIF", "ELSE", "NEXT"):
            return
        for a in args:
            use(n, a)
        if cmd in ARGC and len(args) != ARGC[cmd]:
            err(n, f"{cmd}: ожидалось {ARGC[cmd]} арг., получено {len(args)}")
        if cmd in PUSH:
            depth += 1
        if cmd == "DEL":
            if not re.fullmatch(r"\d+", args[0]):
                err(n, "DEL не с числом")
            else:
                depth -= int(args[0])
                if depth < 0:
                    err(n, "DEL больше, чем было трансформаций")
                    depth = 0
        if cmd in ("PRISM_", "CPRISM_"):
            off = 2 if cmd == "PRISM_" else 5
            nidx = 0 if cmd == "PRISM_" else 3
            if args and "GET" not in rest.upper():
                try:
                    k = int(args[nidx])
                    if len(args) != off + 3 * k:
                        err(n, f"{cmd}: n={k}, нужно {off + 3 * k} арг., есть {len(args)}")
                        return
                    st =[args[off + 3 * i + 2] for i in range(k)]
                    if "-1" in st and st[-1] != "-1":
                        err(n, f"{cmd}: последний контур не закрыт -1")
                except ValueError:
                    err(n, f"{cmd}: n не число")

    for n, s in stmts:
        su = s.upper()
        if re.match(r'^"[^"]+"\s*:$', s):
            if ctrl:
                err(n, f"метка внутри незакрытого {ctrl[-1][0]} (строка {ctrl[-1][2]})")
            if depth:
                err(n, f"перед меткой стек трансформаций = {depth}")
            depth = 0
            continue
        m = re.match(r"^IF\s+(.+?)\s+THEN\s*(.*)$", s, re.I)
        if m:
            use(n, m.group(1))
            if m.group(2):
                tail = m.group(2).split(None, 1)[0].upper()
                if tail in PUSH or tail == "DEL":
                    err(n, "трансформация в однострочном IF — опасно")
                simple(n, m.group(2))
            else:
                ctrl.append(("IF", depth, n))
            continue
        if su == "ELSE":
            if not ctrl or ctrl[-1][0] != "IF":
                err(n, "ELSE без IF")
            elif depth != ctrl[-1][1]:
                err(n, f"ветка IF несбалансирована ({depth - ctrl[-1][1]:+d})")
            if ctrl:
                depth = ctrl[-1][1]
            continue
        if su == "ENDIF":
            if not ctrl or ctrl[-1][0] != "IF":
                err(n, "ENDIF без IF")
            else:
                t = ctrl.pop()
                if depth != t[1]:
                    err(n, f"блок IF (стр.{t[2]}) несбалансирован ({depth - t[1]:+d})")
                    depth = t[1]
            continue
        m = re.match(r"^FOR\s+(\w+)\s*=\s*(.+?)\s+TO\s+(.+?)(\s+STEP\s+(.+))?$", s, re.I)
        if m:
            use(n, m.group(2))
            use(n, m.group(3))
            ctrl.append(("FOR", depth, n, m.group(1).upper()))
            continue
        m = re.match(r"^NEXT\s+(\w+)$", s, re.I)
        if m:
            if not ctrl or ctrl[-1][0] != "FOR":
                err(n, "NEXT без FOR")
            else:
                t = ctrl.pop()
                if t[3] != m.group(1).upper():
                    err(n, f"NEXT {m.group(1)} закрывает FOR {t[3]}")
                if depth != t[1]:
                    err(n, f"тело FOR (стр.{t[2]}) несбалансировано ({depth - t[1]:+d})")
                    depth = t[1]
            continue
        if su in ("END", "RETURN"):
            if ctrl:
                err(n, f"{su} внутри незакрытого {ctrl[-1][0]} (строка {ctrl[-1][2]})")
            if depth:
                err(n, f"{su}: стек трансформаций = {depth}, нужен 0")
            depth = 0
            if su == "END":
                ended = True
            continue
        simple(n, s)

    if ctrl:
        err(0, f"незакрыт {ctrl[-1][0]} со строки {ctrl[-1][2]}")
    if depth:
        err(0, f"в конце скрипта стек трансформаций = {depth}")
    if labels and not ended:
        err(0, "есть подпрограммы, но нет END")


def main(paths):
    total = 0
    for p in paths:
        txt = open(p, encoding="utf-8").read()
        secs, cur = {}, None
        for line in txt.splitlines():
            if re.match(r"^#(PARAMS|MASTER|3D|2D|PARAM)\s*$", line):
                cur = line[1:].strip()
                secs[cur] = []
            elif cur:
                secs[cur].append(line)
        params = set()
        for line in secs.get("PARAMS", []):
            if "|" in line:
                params.add(line.split("|")[0].strip().upper())
        params |= {"A", "B", "ZZYZX"}
        errors = []
        master = "\n".join(secs.get("MASTER", []))
        for sec in ("3D", "2D", "PARAM"):
            if sec in secs:
                body = master + "\n" + "\n".join(secs[sec]) if master and sec != "PARAM" else "\n".join(secs[sec])
                check_script(f"{p}[{sec}]", body, params, errors)
        status = "OK" if not errors else f"{len(errors)} ошибок"
        print(f"{p}: {status}")
        for e in errors:
            print("   ", e)
        total += len(errors)
    sys.exit(1 if total else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
