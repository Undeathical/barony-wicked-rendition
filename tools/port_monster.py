"""Port Wicked Rendition monster files onto Barony v5 by three-way merge.

  base   = official v3.3.3 template monster (e.g. monster_rat.cpp), names swapped to the WR monster
  ours   = v5's version of that template, names swapped the same way
  theirs = WR's monster file
Model / sound / sprite numbers in base and theirs are remapped to v5's merged lists (index_maps.json).
Output: upstream/src/monster_wr_<name>.cpp (with conflict markers where both sides changed a line).

Usage: python3 -I port_monster.py [name ...]     (default: all)
"""
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OFFICIAL = open(f"{ROOT}/wicked-official-base.txt").read().strip()
MAPS = {k: {int(a): b for a, b in v.items()} for k, v in json.load(open(f"{ROOT}/tools/index_maps.json")).items()}

# WR file, template file, WR enum, template enum
MONSTERS = {
    "cockroach": ("rat", "COCKROACH", "RAT"),
    "burgguard": ("goblin", "BURGGUARD", "GOBLIN"),
    "gargoyle": ("cockatrice", "GARGOYLE", "COCKATRICE"),
    "matilda": ("spider", "MATILDA", "SPIDER"),
    "cryorune": ("rat", "CRYORUNE", "RAT"),
    "yeti": ("troll", "YETI", "TROLL"),
    "icedemon": ("demon", "ICEDEMON", "DEMON"),
    "eyeball": ("rat", "EYEBALL", "RAT"),
    "fleshling": ("gnome", "FLESHLING", "GNOME"),
    "abomination": ("shadow", "ABOMINATION", "SHADOW"),
    "cholorosh": ("goatman", "CHOLOROSH", "GOATMAN"),
    "lichfallen": ("lichice", "LICH_FALLEN", "LICH_ICE"),
    "ant": ("rat", "ANT", "RAT"),
    "dustdevil": ("kobold", "DUSTDEVIL", "KOBOLD"),
    "parasite": ("slime", "PARASITE", "SLIME"),
    "metallicbeast": ("demon", "METALLICBEAST", "DEMON"),
    "sku-lit": ("rat", "SKU_LIT", "RAT"),
    "ran-gic": ("rat", "RAN_GIC", "RAT"),
    "wan-rit": ("rat", "WAN_RIT", "RAT"),
    "clonefallen": ("lichice", "CLONE_FALLEN", "LICH_ICE"),
}


def camel_of(text):
    m = re.search(r"void init([A-Z][A-Za-z]*)\(Entity", text)
    return m.group(1)


def renamer(t_camel, w_camel, t_enum, w_enum):
    """Swap template identifiers for the WR monster's: RAT->COCKROACH, initRat->initCockroach, ratDie->cockroachDie."""
    lo = lambda x: x[0].lower() + x[1:]
    rules = [
        (re.compile(r"\b" + re.escape(t_enum) + r"\b"), w_enum),
        (re.compile(r"(?<![A-Za-z])" + re.escape(t_camel) + r"(?![a-z])"), w_camel),   # Rat in initRat, RatDie
        (re.compile(r"(?<![A-Za-z])" + re.escape(lo(t_camel)) + r"(?![a-z])"), lo(w_camel)),  # ratDie
        (re.compile(r"(?<=[a-z])" + re.escape(t_camel) + r"(?![a-z])"), w_camel),       # actRatLimb
    ]

    def apply(text):
        for rx, rep in rules:
            text = rx.sub(rep, text)
        return text
    return apply


def remap_numbers(text):
    """WR/official 3.3.3 model, sound and sprite numbers -> v5 merged lists."""
    m = MAPS["models"]
    text = re.sub(r"(\bsprite\s*=\s*)(\d+)", lambda x: x.group(1) + str(m.get(int(x.group(2)), int(x.group(2)))), text)
    s = MAPS["sounds"]
    text = re.sub(r"(playSound\w*\(\s*[^,()]+(?:\([^()]*\))?\s*,\s*)(\d+)",
                  lambda x: x.group(1) + str(s.get(int(x.group(2)), int(x.group(2)))), text)
    text = re.sub(r"(playSound\(\s*)(\d+)", lambda x: x.group(1) + str(s.get(int(x.group(2)), int(x.group(2)))), text)
    return text


def git_show(path):
    return subprocess.run(["git", "-C", f"{ROOT}/wicked", "show", f"{OFFICIAL}:{path}"], capture_output=True,
                          text=True, errors="replace", check=True).stdout


def port(name):
    tmpl, w_enum, t_enum = MONSTERS[name]
    theirs = open(f"{ROOT}/wicked/src/monster_{name}.cpp", encoding="latin-1").read()
    base = git_show(f"src/monster_{tmpl}.cpp")
    ours = open(f"{ROOT}/upstream/src/monster_{tmpl}.cpp", encoding="latin-1").read()
    ren = renamer(camel_of(base), camel_of(theirs), t_enum, w_enum)
    base, ours = remap_numbers(ren(base)), ren(ours)
    theirs = remap_numbers(theirs)
    with tempfile.TemporaryDirectory() as d:
        paths = []
        for label, txt in (("ours", ours), ("base", base), ("theirs", theirs)):
            p = os.path.join(d, label)
            open(p, "w", encoding="latin-1").write(txt)
            paths.append(p)
        r = subprocess.run(["git", "merge-file", "-p", "-L", "v5", "-L", "3.3.3", "-L", "WR", *paths],
                           capture_output=True, text=True, errors="replace")
    out_name = "monster_wr_" + name.replace("-", "") + ".cpp"
    open(f"{ROOT}/upstream/src/{out_name}", "w", encoding="latin-1").write(r.stdout)
    return out_name, r.stdout.count("<<<<<<<"), len(r.stdout.splitlines())


if __name__ == "__main__":
    for n in (sys.argv[1:] or MONSTERS):
        f, conflicts, lines = port(n)
        print(f"{n:14} -> {f:32} {lines:5} lines, {conflicts:3} conflicts")
