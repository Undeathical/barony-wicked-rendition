"""Add Wicked Rendition's monsters to v5's per-monster tables.

Reads WR's tables (wicked/src) and v5's (upstream/src), then rewrites v5's literal tables at the new
size: v5's values stay for v5 monsters, WR's values are used for anything involving a WR monster
(old monsters are matched between the two games by enum name). Idempotent: run on a clean tree.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WR_SRC, V5_SRC = f"{ROOT}/wicked/src", f"{ROOT}/upstream/src"
NEW = ["COCKROACH", "BURGGUARD", "GARGOYLE", "MATILDA", "CRYORUNE", "YETI", "ICEDEMON", "EYEBALL", "FLESHLING",
       "ABOMINATION", "CHOLOROSH", "LICH_FALLEN", "ANT", "DUSTDEVIL", "PARASITE", "METALLICBEAST", "SKU_LIT",
       "RAN_GIC", "WAN_RIT", "CLONE_FALLEN"]


def read(p):
    return open(p, encoding="latin-1").read()


def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def enum_names(src):
    t = strip_comments(read(f"{src}/monster.hpp"))
    body = re.search(r"enum Monster : int\s*\{(.*?)\}", t, re.S).group(1)
    return [n.strip() for n in body.split(",") if n.strip()]


def literal(text, name):
    """Return (start, end, body) of `name[...] = { body };` (end is after the ';')."""
    m = re.search(re.escape(name) + r"(\s*\[[^\]]*\])+\s*=\s*\{", text)
    if not m:
        raise KeyError(name)
    i, depth = m.end() - 1, 0
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                end = text.index(";", j) + 1
                return m.start(), end, text[i + 1:j]
    raise ValueError(name)


def numbers(body):
    return [x for x in re.findall(r"-?\d+\.?\d*(?:e-?\d+)?|true|false", strip_comments(body))]


def strings(body):
    return re.findall(r'"((?:[^"\\]|\\.)*)"', strip_comments(body))


def main():
    wr_e, v5_e = enum_names(WR_SRC), enum_names(V5_SRC)
    assert v5_e[-1] == "MAX_MONSTER" and not any(n in v5_e for n in NEW), "run on a clean v5 tree"
    old_n = v5_e.index("MAX_MONSTER")
    v5_names = v5_e[:old_n] + NEW
    n = len(v5_names)
    wr_index = {name: i for i, name in enumerate(wr_e)}
    W = len(wr_e) if wr_e[-1] != "MAX_MONSTER" else len(wr_e) - 1

    def wr_of(v5_i):          # WR index for a v5 index, or None
        return wr_index.get(v5_names[v5_i])

    # --- monster.hpp: enum, gibtype, damagetables, monstertypename, monsterSprites
    hpp = read(f"{V5_SRC}/monster.hpp")
    hpp = hpp.replace("\tMONSTER_UNUSED_8,\n", "\tMONSTER_UNUSED_8,\n\t// Wicked Rendition\n" +
                      "".join(f"\t{x},\n" for x in NEW), 1)
    assert "COCKROACH" in hpp, "enum insert failed"
    wr_hpp = read(f"{WR_SRC}/monster.hpp")

    s, e, body = literal(wr_hpp, "gibtype")
    wr_gib = numbers(body)
    s, e, body = literal(hpp, "gibtype")
    gib = numbers(body)[:old_n] + [wr_gib[wr_index[x]] for x in NEW]
    hpp = hpp[:s] + "gibtype[NUMMONSTERS] =\n{\n\t" + ",\n\t".join(gib) + "\n};" + hpp[e:]

    s, e, body = literal(wr_hpp, "damagetables")
    wr_dmg = numbers(body)
    s, e, body = literal(hpp, "damagetables")
    dmg = numbers(body)
    rows = [dmg[i * 7:(i + 1) * 7] for i in range(old_n)] + \
           [wr_dmg[wr_index[x] * 7:(wr_index[x] + 1) * 7] for x in NEW]
    hpp = hpp[:s] + "damagetables[NUMMONSTERS][7] =\n{\n" + \
        ",\n".join("\t{ " + ", ".join(r) + " }" for r in rows) + "\n};" + hpp[e:]

    s, e, body = literal(wr_hpp, "monstertypename")
    wr_tn = strings(body)
    s, e, body = literal(hpp, "monstertypename")
    tn = strings(body)[:old_n] + [wr_tn[wr_index[x]] for x in NEW]
    hpp = hpp[:s] + "monstertypename[][32] =\n{\n" + ",\n".join(f'\t"{x}"' for x in tn) + "\n};" + hpp[e:]

    # monsterSprites: one (initially empty) entry per WR monster after MONSTER_UNUSED_8
    a = hpp.index("\t//MONSTER_UNUSED_8\n", hpp.index("monsterSprites[NUMMONSTERS]"))
    b = hpp.index("};", a)
    hpp = hpp[:a] + "\t//MONSTER_UNUSED_8\n\t{\n\t},\n" + "".join(f"\t//{x}\n\t{{\n\t}},\n" for x in NEW) + hpp[b:]
    open(f"{V5_SRC}/monster.hpp", "w", encoding="latin-1").write(hpp)

    # --- actmonster.cpp: swornenemies, monsterally, sightranges
    cpp = read(f"{V5_SRC}/actmonster.cpp")
    wr_cpp = read(f"{WR_SRC}/actmonster.cpp")
    for name in ("swornenemies", "monsterally"):
        s, e, body = literal(wr_cpp, name)
        wm = numbers(body)
        s, e, body = literal(cpp, name)
        vm = numbers(body)
        assert len(vm) == old_n * old_n and len(wm) == W * W, (name, len(vm), len(wm))
        out = []
        for a in range(n):
            row = []
            for b in range(n):
                if a < old_n and b < old_n:
                    row.append(vm[a * old_n + b])
                else:
                    wa, wb = wr_of(a), wr_of(b)
                    row.append(wm[wa * W + wb] if wa is not None and wb is not None else "0")
            out.append("\t{ " + ", ".join(row) + " }" + ("," if a < n - 1 else "") + " // " + v5_names[a])
        cpp = cpp[:s] + f"{name}[NUMMONSTERS][NUMMONSTERS] =\n{{\n" + "\n".join(out) + "\n};" + cpp[e:]
    s, e, body = literal(wr_cpp, "sightranges")
    wsr = numbers(body)
    s, e, body = literal(cpp, "sightranges")
    sr = numbers(body)[:old_n] + [wsr[wr_index[x]] for x in NEW]
    cpp = cpp[:s] + "sightranges[NUMMONSTERS] =\n{\n" + "\n".join(f"\t{x}{',' if i < n - 1 else ''} // {v5_names[i]}" for i, x in enumerate(sr)) + \
        "\n};" + cpp[e:]
    open(f"{V5_SRC}/actmonster.cpp", "w", encoding="latin-1").write(cpp)

    # --- entity_shared.cpp: editor names
    es = read(f"{V5_SRC}/entity_shared.cpp")
    wr_es = read(f"{WR_SRC}/entity_shared.cpp")
    s, e, body = literal(wr_es, "monsterEditorNameStrings")
    wnames = strings(body)
    s, e, body = literal(es, "monsterEditorNameStrings")
    names = strings(body)[:old_n] + [(wnames[wr_index[x]] if wr_index[x] < len(wnames) else wr_tn[wr_index[x]]).upper()
                                     for x in NEW]
    es = es[:s] + "monsterEditorNameStrings[NUMMONSTERS][32] =\n{\n" + ",\n".join(f'\t"{x}"' for x in names) + "\n};" + es[e:]
    open(f"{V5_SRC}/entity_shared.cpp", "w", encoding="latin-1").write(es)
    print(f"monsters: {old_n} -> {n}; tables rewritten")


if __name__ == "__main__":
    main()
