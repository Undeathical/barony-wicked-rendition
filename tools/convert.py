"""Build the Wicked Rendition data overlay (wr-data/) for our Barony v5 build.

- images/tiles.txt, models/models.txt: the game's lists unchanged, with WR-only entries appended
  (the engine sizes its arrays from these at startup, so new entries get real slots)
- WR tile images and models that the game doesn't have
- WR maps for the stage-1 areas, rebuilt into v5 numbering (entities, tiles, decoration models)

Usage: python3 -I convert.py <out_dir>
"""
import json
import struct
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lmp     # noqa: E402
import wrmaps  # noqa: E402

from paths import GAME, WR, WORKSHOP, USER_DIR, ROOT  # noqa: E402
from jsondelta import json_delta, json_apply, json_filter  # noqa: E402
TOOLS = os.path.dirname(os.path.abspath(__file__))
V5_TYPES = lmp.load_types(os.path.join(TOOLS, "entities_upstream.json"))

# Map families converted in stage 1 (areas). Others (farm, factory, worms, abyss, secrets) come later.
STAGE1 = re.compile(r"^((?:lastmine|burg|tundra|catacombs)(?:\d+[a-z]?)?|minetoburg|burgtolabyrinth|"
                    r"burgtotundra|swamptotundra|labyrinthtocatacombs|tundratoruins|tundratocatacombs|tundrapath|"
                    r"catacombspath|"
                    # stage 1b: catacombs ending, factory, abyss, WR secret entrance rooms
                    r"(?:factory|abyssearly|abyssmid|abysslate)(?:\d+[a-z]?)?|portalmural|boss2|necropolis|abyssbosspre|"
                    r"abyssboss|cavestofactory|factorypath|factorytreasure|burgsecret|tundrasecret|catacombssecret|"
                    # WR secret levels of the WR areas
                    r"matildasforest|crypticspiral|tundrasnowtown|catedral|catedralentrance|freezingdungeon|"
                    r"loneshop|stonepuzzle|"
                    # side areas: WR start + ant nest + key temple, vault, farm, the Gap (oasis), worms
                    r"startwr|antnest\d*|keytemple|vault|vaultsecret|minetofarm|farm(?:\d+[a-z]?)?|farmsecret|"
                    r"farmtolabyrinthortundra|wheatfield|oasis2?|oasisentrance(?:desert|tundra)|worms\d*|"
                    r"wormsentrancefrom(?:ruins|catacombs)|wormsto(?:ruins|catacombs)|timefragment\d|flesh)\.lmp$")

# New v5 editor ids we add for WR (must stay in sync with the engine code)
WR_PATH_PORTAL = 222   # hidden-room portal: picks the side path for the next band (tundra / catacombs)
WR_CITY_PORTAL = 223   # last-mine portal: picks The Burg for depths 5-9

SPRITE_MAP = {
    # official entities that moved between v3.3.3 and v5
    215: 161, 216: 162, 217: 163, 218: 164, 219: 165, 220: 166, 221: 167,
    # route entities
    179: WR_PATH_PORTAL, 180: WR_CITY_PORTAL,
    181: 11, 182: 11, 183: 11, 184: 11, 185: 11, 186: 11, 187: 11,
    # furniture / decorations
    167: 14,    # bloody fountain -> fountain
    168: 127,   # bloody rock -> decoration (model forced below)
    172: 127,   # snow grass -> decoration
    173: 127,   # sewer garbage -> decoration
    170: 231,   # blue bed -> bed with WR's model (WR::preAssignLook)
    171: 232,   # blue chair -> chair with WR's model
    175: 233,   # stool -> chair with WR's stool model
    # WR monsters -> their own v5 editor ids (134-153, see entity_shared.cpp editorSpriteTypeToMonster)
    161: 134,   # cockroach
    163: 135,   # burg guard
    164: 136,   # gargoyle
    165: 137,   # matilda
    190: 138,   # cryorune
    191: 139,   # yeti
    192: 140,   # ice demon
    193: 141,   # eyeball
    194: 142,   # fleshling
    195: 143,   # abomination
    196: 144,   # chlorosh
    197: 145,   # lich fallen
    200: 146,   # ant
    201: 147,   # dust devil
    202: 148,   # parasite
    203: 149,   # metallic beast
    204: 150,   # sku-lit
    205: 151,   # ran-gic
    206: 152,   # wan-rit
}
ITEM_MAP = {int(k): v for k, v in json.load(open(os.path.join(TOOLS, "item_map.json"), encoding="utf-8")).items()} \
    if os.path.isfile(os.path.join(TOOLS, "item_map.json")) else {}
SPRITE_MAP.update({
    166: 116,   # symbol pedestal -> pedestal
    176: 125,   # green podium -> podium
    188: 224,   # mid portal jump 13 (portal mural) -> WR abyss portal
    189: 117,   # boss2's mid portal -> mid portal (on to Hell, as after Herx)
    198: 225,   # abyss column -> WR abyss column
    212: 59,    # metal table -> table
    174: 127,   # sewer pillar -> decoration (model forced)
    178: 127,   # purple floor grass -> decoration (model forced)
    169: 230,   # bloody spear trap -> spear trap with WR's model (The Flesh)
    210: 228,   # marble gate (north-south) -> gate with WR's marble model (time fragments)
    211: 229,   # marble gate (east-west) -> gate with WR's marble model
    208: 127,   # grass vines -> decoration (model forced)
    209: 127,   # tall wheat -> decoration (model forced, raised)
    213: 116,   # pedestal lock (vault golden-key slots) -> pedestal (orb type 3 = golden key, see actpedestal)
})
# exits whose meaning depends on the map (source WR ids)
PER_MAP_SPRITES = {
    "necropolis": {45: 226},          # its portal is the way on, not a secret-level portal
    "factorypath": {215: 222},        # custom exit -> route portal (picks the factory)
    "factorytreasure": {215: 224},    # custom exit -> on to the Necropolis
    "abyssbosspre": {215: 226},       # custom exit -> next floor
}
# WR custom exits jumped by offsets in WR's one long level list. Here each gets a "wr:<cmd>" map name that
# WR::customPortal (wicked.cpp) turns into a destination: {map: {(tile x, tile y): cmd}}
CUSTOM_EXITS = {
    "vault": {(10, 18): "burg", (26, 10): ("farm", {"power": 1})},   # farm exit opens with a golden key
    "farmtolabyrinthortundra": {(21, 18): "labyrinth", (1, 18): "tundra"},
    "oasisentrancedesert": {(6, 6): "oasis"},
    "oasisentrancetundra": {(6, 6): "oasis2"},
    "oasis": {(67, 9): "tundra", (2, 31): "labyrinth"},
    "oasis2": {(67, 9): "tundra", (2, 31): "labyrinth"},
    "wormsentrancefromruins": {(6, 6): "worms"},
    "wormsentrancefromcatacombs": {(6, 6): "worms"},
    "wormstoruins": {(11, 29): "next"},
    "wormstocatacombs": {(11, 29): "next"},
}


def set_exit_names(m, fn):
    want = dict(CUSTOM_EXITS.get(fn, {}))
    for e in m.entities:
        key = (e["x"] // 16, e["y"] // 16)
        if e["sprite"] == 215 and key in want:
            cmd = want.pop(key)
            cmd, extra = cmd if isinstance(cmd, tuple) else (cmd, {})
            for field, value in extra.items():
                m.set(e["fields"][field][0], value)
            name = ("wr:" + cmd).encode().ljust(32, b"\0")
            for i, off in enumerate(e["fields"]["s"]):
                m.data[off:off + 4] = name[4 * i:4 * i + 4]
    assert not want, (fn, want)


# Items added to WR maps (v5 item ids): the Key Temple holds the golden key that opens the Vault's farm exit
GOLDEN_KEY_V5 = 626
EXTRA_ITEMS = {"keytemple": [(44, 17, GOLDEN_KEY_V5)]}


def add_entities(data, m, ents):
    """Append entities to map bytes (data: v5 bytes of map m). ents: [(sprite, x, y, {field: int or str})];
    a str value fills that repeated field as text (custom exit map names)."""
    if not ents:
        return data
    out = bytearray(data)
    count_off = m.tiles_off + 4 * m.w * m.h * lmp.MAPLAYERS
    (count,) = struct.unpack_from("<I", out, count_off)
    struct.pack_into("<I", out, count_off, count + len(ents))
    for sprite, x, y, fields in ents:
        out += struct.pack("<i", sprite)
        used = {}
        for name, size in lmp.prop_layout(V5_TYPES.get(sprite, 0), sprite, m.version):
            k = used.get(name, 0)
            used[name] = k + 1
            v = fields.get(name, 0)
            if isinstance(v, str):
                out += v.encode().ljust(4 * (k + 1), b"\0")[4 * k:4 * k + 4]
            else:
                out += struct.pack("<i", v if k == 0 else 0)
        out += struct.pack("<ii", x * 16, y * 16)
    return bytes(out)


def add_items(data, m, fn):
    item = {"status": 4, "beatitude": 0, "count": 1, "identified": 1, "category": 0}  # 4 = excellent
    return add_entities(data, m, [(8, x, y, dict(item, itemtype=t)) for x, y, t in EXTRA_ITEMS.get(fn, [])])


# WR's time fragments were entered from its copies of official secret levels; v5 rebuilt those maps, so
# its own versions get a fragment portal beside their exit. (secret depth of the map, portal tile)
TIME_FRAGMENTS = {
    "greatcastle": (1, 9, (21, 9)),
    "minotaur": (2, 14, (9, 44)),
    "mysticlibrary": (3, 17, (2, 13)),
    "caveslair": (4, 29, (43, 25)),
    "bramscastle": (5, 34, (16, 3)),
}


def add_time_fragment_portals(out, model_map):
    for name, (n, depth, (x, y)) in TIME_FRAGMENTS.items():
        m = lmp.Map(f"{GAME}/maps/{name}.lmp", V5_TYPES)
        exit_fields = {"portalsprite": model_map[1472], "frames": 4, "z": 30, "jump": depth + 1,
                       "notsecret": 0, "power": 0, "s": f"timefragment{n}"}
        data = add_entities(bytes(m.data), m, [(161, x, y, exit_fields)])
        open(f"{out}/maps/{name}.lmp", "wb").write(data)
        assert lmp.Map(f"{out}/maps/{name}.lmp", V5_TYPES).trailing == 0, name


# ---- Other Steam Workshop mods merged into the build ------------------------------------------------------
# Each mod is applied as its differences from base Barony, on top of WR, so no mod's file replaces another's.
MODS = [
    ("1649360178", "music pack", {}),
    ("2665193278", "Morshu shopkeepers", {}),
    # Flintlocks' language file is from an older Barony: only its firearm wording is taken
    ("3421925871", "Flintlocks", {"lang_filter": r"bullet|ammo|firearm|flintlock|musket|pistol|gun"}),
    ("3664363246", "Item Randomizer V501", {}),
]
SKIP_FILES = {"preview.png", "preview.PNG", "barony.exe", "models.cache"}
LIST_FILES = {"images/tiles.txt", "models/models.txt", "sound/sounds.txt", "images/sprites.txt",
              "maps/levels.txt", "maps/secretlevels.txt"}





LANG_ENTRY = re.compile(r"^(\d+) (.*?)#", re.M | re.S)


def lang_entries(path):
    text = open(path, encoding="utf-8", errors="replace").read().replace("\r", "")
    return {int(m.group(1)): m.group(2) for m in LANG_ENTRY.finditer(text)}


def apply_patches(out):
    pdir = os.path.join(ROOT, "patches")
    for rel, delta in json.load(open(os.path.join(pdir, "json_deltas.json"), encoding="utf-8")).items():
        dst = os.path.join(out, rel)
        target = json.load(open(os.path.join(GAME, rel), encoding="utf-8"))  # always from Barony's own file
        json_apply(target, delta)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        json.dump(target, open(dst, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    for rel in open(os.path.join(pdir, "wr_copies.txt"), encoding="utf-8").read().split():
        os.makedirs(os.path.dirname(os.path.join(out, rel)), exist_ok=True)
        shutil.copy2(os.path.join(WR, rel), os.path.join(out, rel))
    derived = os.path.join(pdir, "derived.json")
    if os.path.isfile(derived):
        import pngtint
        models_txt = os.path.join(out, "models/models.txt")
        for d in json.load(open(derived, encoding="utf-8"))["derived"]:
            dst = os.path.join(out, d["dst"])
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            make = pngtint.derive_vox if d["dst"].endswith(".vox") else pngtint.derive
            make(os.path.join(GAME, d["src"]), dst, d["hue"], d.get("spread", 0.25), d.get("tint", 0.0),
                 d.get("lighten", 0.0), d.get("desat", 0.0))
            if "model_index" in d:
                lines = [l for l in open(models_txt, encoding="latin-1").read().replace("\r\n", "\n").split("\n") if l.strip()]
                assert len(lines) == d["model_index"], f"{d['dst']}: next model index is {len(lines)}, engine expects {d['model_index']}"
                lines.append(d["dst"])
                open(models_txt, "w", encoding="latin-1", newline="\n").write("\n".join(lines) + "\n")
    files = os.path.join(pdir, "files")
    if os.path.isdir(files):
        shutil.copytree(files, out, dirs_exist_ok=True)


def merge_mods(out):
    report = []
    for mod_id, title, opts in MODS:
        root = os.path.join(WORKSHOP, mod_id)
        if not os.path.isdir(root):
            report.append(f"{title}: not installed, skipped")
            continue
        n_files = n_json = n_lang = 0
        for dirpath, _, files in os.walk(root):
            for f in files:
                src = os.path.join(dirpath, f)
                rel = os.path.relpath(src, root).replace(os.sep, "/")
                if f in SKIP_FILES or ("/" not in rel and f.endswith(".txt")):
                    continue
                assert rel not in LIST_FILES, f"{title} has {rel}: index lists need a hand-written merge"
                dst = os.path.join(out, rel)
                base = os.path.join(GAME, rel)
                if rel == "lang/en.txt":
                    pattern = re.compile(opts["lang_filter"], re.I) if "lang_filter" in opts else None
                    b, m = lang_entries(base), lang_entries(src)
                    changed = {k: v for k, v in m.items() if b.get(k) != v and (not pattern or pattern.search(v))}
                    current = dst if os.path.exists(dst) else base
                    text = open(current, encoding="utf-8", errors="replace").read().replace("\r", "")
                    for k, v in changed.items():
                        text, hit = re.subn(rf"^{k} .*?#", lambda _m: f"{k} {v}#", text, count=1, flags=re.M | re.S)
                        if not hit:
                            text += f"\n{k} {v}#\n"
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    open(dst, "w", encoding="utf-8", newline="\n").write(text)
                    n_lang += len(changed)
                elif f.endswith(".json") and os.path.exists(base):
                    delta = json_delta(json.load(open(base, encoding="utf-8")), json.load(open(src, encoding="utf-8")))
                    if "lang_filter" in opts and rel.startswith("lang/"):
                        delta = json_filter(delta, re.compile(opts["lang_filter"], re.I))
                    target = json.load(open(dst if os.path.exists(dst) else base, encoding="utf-8"))
                    json_apply(target, delta)
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    json.dump(target, open(dst, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
                    n_json += 1
                else:
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copy2(src, dst)
                    n_files += 1
        report.append(f"{title}: {n_files} files, {n_json} json merged, {n_lang} text entries")
    print("mods: " + "; ".join(report))


# Campaign mods replace the whole dungeon, so they stay switchable: each is written as a local mod for the
# game's Mods menu (WR's routes stand down while its levels.txt is active, see WR::campaignModActive).
CAMPAIGN_MODS = [("3555910208", "prince_of_nightmares")]
LOCAL_MODS = os.path.join(USER_DIR, "mods")


def _force_remove(func, path, _exc):
    """rmtree helper: files copied from Steam can be read-only, which makes rmtree fail on Windows."""
    os.chmod(path, 0o700)
    func(path)


def build_campaign_mods(out):
    merged_sounds = read_list(f"{out}/sound/sounds.txt")[1]
    base_sounds = read_list(f"{GAME}/sound/sounds.txt")[1]
    for mod_id, folder in CAMPAIGN_MODS:
        root = os.path.join(WORKSHOP, mod_id)
        if not os.path.isdir(root):
            continue
        dst_root = os.path.join(LOCAL_MODS, folder)
        if os.path.isdir(dst_root):
            shutil.rmtree(dst_root, onerror=_force_remove)
        shutil.copytree(root, dst_root, ignore=shutil.ignore_patterns("barony.exe", "models.cache"))
        mod_sounds = read_list(os.path.join(root, "sound/sounds.txt"))[1]
        # the mod's list is an older base with some entries swapped: keep our full list, apply the swaps
        sounds = list(merged_sounds)
        swaps = 0
        for i, name in enumerate(mod_sounds):
            if name.strip() and i < len(base_sounds) and name.strip() != base_sounds[i].strip():
                sounds[i] = name.strip()
                swaps += 1
        open(os.path.join(dst_root, "sound/sounds.txt"), "w", encoding="latin-1", newline="\n").write("\n".join(s.rstrip("\r") for s in sounds))
        print(f"campaign mod {folder}: written to {dst_root} ({swaps} sound swaps)")


# WR forced these models in code; keep them (WR model numbers, remapped below)
FORCED_MODEL = {168: 1171, 172: 1175, 173: 1176, 174: 1177, 178: 1180, 208: 1422, 209: 1423}
# WR drew tall wheat 7.5 higher than other floor decorations (v5: z = 7.5 - height / 4)
HEIGHT_ADD = {209: 30}


def read_list(path):
    raw = open(path, "rb").read().decode("latin-1")
    return raw, [l for l in raw.replace("\r\n", "\n").split("\n")]


def merge_list(base_path, wr_path, out_path, copy_root):
    """Append WR-only names to the base list. Returns {wr_index: merged_index} and stats."""
    raw, base = read_list(base_path)
    _, wr = read_list(wr_path)
    pos = {}
    for i, n in enumerate(base):
        pos.setdefault(n.strip(), i)
    appended, missing, late = [], [], []
    remap = {}
    for i, n in enumerate(wr):
        n = n.strip()
        if not n:
            continue
        if n not in pos:
            src = os.path.join(WR, n)
            if not os.path.isfile(src):
                # WR's lists don't always match file name case (IceGloves_FP_Left.vox vs ..._left.vox).
                # Such entries go at the END so every other entry keeps the index ported code relies on.
                d = os.path.dirname(src)
                hit = [f for f in os.listdir(d) if f.lower() == os.path.basename(src).lower()] if os.path.isdir(d) else []
                if hit:
                    late.append((i, n, os.path.join(d, hit[0])))
                else:
                    missing.append(n)
                continue
            pos[n] = len(base) + len(appended)
            appended.append(n)
            dst = os.path.join(copy_root, n)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
        remap[i] = pos[n]
    for i, n, src in late:
        pos[n] = len(base) + len(appended)
        appended.append(n)
        dst = os.path.join(copy_root, n)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        remap[i] = pos[n]
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write((raw + "".join("\r\n" + n for n in appended)).encode("latin-1"))
    return remap, len(appended), missing


def main(out):
    tile_map, nt, mt = merge_list(f"{GAME}/images/tiles.txt", f"{WR}/images/tiles.txt", f"{out}/images/tiles.txt", out)
    model_map, nm, mm = merge_list(f"{GAME}/models/models.txt", f"{WR}/models/models.txt", f"{out}/models/models.txt", out)
    sound_map, ns, ms = merge_list(f"{GAME}/sound/sounds.txt", f"{WR}/sound/sounds.txt", f"{out}/sound/sounds.txt", out)
    sprite_map, nsp, msp = merge_list(f"{GAME}/images/sprites.txt", f"{WR}/images/sprites.txt", f"{out}/images/sprites.txt", out)
    print(f"tiles: +{nt} (missing {mt})  models: +{nm} (missing {len(mm)})  sounds: +{ns} (missing {len(ms)})  "
          f"sprites: +{nsp} (missing {len(msp)})")
    # WR's area music (Burg, Tundra, Catacombs, ...): new file names only, picked by WR::areaMusic in the engine
    os.makedirs(f"{out}/music", exist_ok=True)
    wr_music = [f for f in sorted(os.listdir(f"{WR}/music")) if f.lower().endswith(".ogg")
                and not os.path.isfile(f"{GAME}/music/{f}")]
    for f in wr_music:
        shutil.copy2(f"{WR}/music/{f}", f"{out}/music/{f}")
    print(f"music: {len(wr_music)} WR tracks")
    # WR -> merged index tables, used when porting WR code (tools/port_monster.py)
    try:  # development aid only; the tools folder of an installed package may be read-only
        json.dump({"tiles": tile_map, "models": model_map, "sounds": sound_map, "sprites": sprite_map},
                  open(os.path.join(TOOLS, "index_maps.json"), "w"))
    except OSError:
        pass
    forced = {s: {"model": model_map[m]} for s, m in FORCED_MODEL.items()}
    for s_, add in HEIGHT_ADD.items():
        forced.setdefault(s_, {})["height_add"] = add
    os.makedirs(f"{out}/maps", exist_ok=True)
    report = {"converted": [], "unmapped_wr_entities": {}}
    names = json.load(open(os.path.join(TOOLS, "entities_wicked.json")))["names"]
    for fn in sorted(os.listdir(f"{WR}/maps")):
        if not STAGE1.match(fn):
            continue
        m = wrmaps.open_wr(f"{WR}/maps/{fn}")
        if m is None:
            print("SKIP (unreadable):", fn)
            continue
        for e in m.entities:
            s = e["sprite"]
            if s >= 161 and s not in SPRITE_MAP and s not in PER_MAP_SPRITES.get(fn[:-4], {}):
                report["unmapped_wr_entities"].setdefault(names[s] if s < len(names) else f"id {s}", []).append(fn)
        set_exit_names(m, fn[:-4])
        smap = dict(SPRITE_MAP)
        smap.update(PER_MAP_SPRITES.get(fn[:-4], {}))
        data = lmp.rebuild(m, V5_TYPES, smap, tile_map, model_map, forced, ITEM_MAP)
        data = add_items(data, m, fn[:-4])
        open(f"{out}/maps/{fn}", "wb").write(data)
        check = lmp.Map(f"{out}/maps/{fn}", V5_TYPES)          # must parse exactly with v5's table
        assert check.trailing == 0, fn
        report["converted"].append(fn)
    add_time_fragment_portals(out, {int(k): v for k, v in model_map.items()})
    # Books: v5 lists every .txt in books/ and compiles them into the user folder. Its listing finds nothing in
    # the game's own books folder in this install (the folder is a symlink into the Steam install), so v5's books
    # are copied here too, along with WR's own lore books.
    os.makedirs(f"{out}/books", exist_ok=True)
    for src in (f"{GAME}/books", f"{WR}/books"):
        for b in os.listdir(src):
            if b.endswith(".txt") and not os.path.exists(f"{out}/books/{b}"):
                shutil.copy2(f"{src}/{b}", f"{out}/books/{b}")
    # monster limb offsets: v5 loads models/creatures/<monstertypename>/limbs.txt (lower-case type names)
    creatures = f"{WR}/models/creatures"
    for d in sorted(os.listdir(creatures)):
        src = os.path.join(creatures, d, "limbs.txt")
        if os.path.isfile(src) and d != "denome":
            dst = os.path.join(out, "models", "creatures", d.lower(), "limbs.txt")
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
    # our own WR data: patches/ (regenerated from wr-src/ when it exists, i.e. in the development tree)
    if os.path.isdir(os.path.join(ROOT, "wr-src")):
        import make_patches
        make_patches.main()
    apply_patches(out)
    merge_mods(out)  # last: applied on top of WR's files
    build_campaign_mods(out)
    json.dump(report, open(f"{out}/convert-report.json", "w"), indent=1)
    print(f"maps: {len(report['converted'])} converted; unmapped WR entities: "
          f"{ {k: len(v) for k, v in report['unmapped_wr_entities'].items()} }")
    import villages
    villages.main(out)
    # the level generator loads rooms <set>00, <set>01, ... and stops at the first missing number
    sets = {}
    for d in (f"{out}/maps", f"{GAME}/maps"):
        for f in os.listdir(d):
            r = re.match(r"^([a-z]+)(\d\d)\.lmp$", f)
            if r:
                sets.setdefault(r.group(1), set()).add(int(r.group(2)))
    for name, nums in sorted(sets.items()):
        gap = next((i for i in range(max(nums) + 1) if i not in nums), None)
        if gap is not None and any(os.path.isfile(f"{out}/maps/{name}{i:02d}.lmp") for i in nums):
            print(f"WARNING: room set '{name}' is missing room {gap:02d}: rooms after it will never be used")


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]))
