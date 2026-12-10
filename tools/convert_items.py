"""Generate v5 item data for Wicked Rendition's items.

Writes wr-src/items/items.json and wr-src/lang/item_names.json (the game's files plus WR items), copies WR
item icons, and prints the C++ enum lines to append to upstream/src/items.hpp (before ITEM_ENUM_MAX).
WR items are those from TOOL_GREENTORCH on in WR's enum; names v5 already has (RAPIER, HAT_TOPHAT) reuse v5's.
Also writes tools/item_map.json: WR item id -> v5 item id (for map conversion).
"""
import json
import os
import sys
import re
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import GAME, WR  # noqa: E402
MODELS = {int(k): v for k, v in json.load(open(f"{ROOT}/tools/index_maps.json"))["models"].items()}


def enum(path):
    t = re.sub(r"//[^\n]*", "", open(path, encoding="latin-1").read())
    b = re.search(r"enum ItemType[^{]*\{(.*?)\}", t, re.S).group(1)
    return [x.strip().split("=")[0].strip() for x in b.split(",") if x.strip()]


def wr_records():
    """WR items.txt: blank-line separated blocks of tp-model, fp-model, n images, category, value, weight, images..."""
    text = open(f"{WR}/items/items.txt", encoding="latin-1").read().replace("\r", "")
    recs = []
    for block in re.split(r"\n\s*\n", text.strip()):
        t = [l.strip() for l in block.split("\n") if l.strip()]
        recs.append(dict(tp=int(t[0]), fp=int(t[1]), cat=t[3], weight=int(t[4]), value=int(t[5]),
                         images=t[6:6 + max(1, int(t[2]))]))
    return recs


def wr_levels():
    lv = {}
    for l in open(f"{WR}/items/items_global.txt", encoding="latin-1"):
        m = re.match(r"\s*(-?\d+)\s*#\s*(\w+)", l)
        if m:
            lv[m.group(2)] = int(m.group(1))
    return lv


def wr_lang():
    txt = open(f"{WR}/lang/en.txt", encoding="utf-8", errors="replace").read()
    return {int(m.group(1)): m.group(2).strip() for m in re.finditer(r"^(\d+) (.*?)#", txt, re.M | re.S)}


def function_body(src, signature):
    a = src.index(signature)
    b = src.index("\n}\n", a)
    return src[a:b]


def stat_bonuses(body, var):
    """Find `type == X ... var += N` / `return var + N` per item name."""
    out = {}
    for m in re.finditer(r"type\s*==\s*(\w+)((?:\s*\|\|\s*type\s*==\s*\w+)*)\s*\)\s*\{?\s*(?:" + var +
                         r"\s*([+-])=\s*(\d+)|return\s+" + var + r"\s*([+-])\s*(\d+))", body):
        names = [m.group(1)] + re.findall(r"type\s*==\s*(\w+)", m.group(2) or "")
        sign, num = (m.group(3), m.group(4)) if m.group(4) else (m.group(5), m.group(6))
        for n in names:
            out.setdefault(n, int(num) * (-1 if sign == "-" else 1))
    # switch form: case X: case Y: var += N;
    for m in re.finditer(r"((?:case\s+\w+:\s*)+)" + var + r"\s*([+-])=\s*(\d+)", body):
        for n in re.findall(r"case\s+(\w+):", m.group(1)):
            out.setdefault(n, int(m.group(3)) * (-1 if m.group(2) == "-" else 1))
    return out


def slot_and_tooltip(name, cat):
    n = name
    if re.search(r"MASK", n):
        return "mask", "tooltip_armor_mask"
    if n.startswith("QUIVER"):
        return "offhand", "tooltip_quiver"
    if n in ("TOOL_UNIHORN", "SACRIFICIAL_DAGGER", "SCROLL_LEGEND"):
        return "", "tooltip_tool_towel" if n != "SCROLL_LEGEND" else "tooltip_scroll"
    if cat == "WEAPON":
        if re.search(r"BOW|CROSSBOW|CANNON", n):
            return "mainhand", "tooltip_ranged"
        if re.search(r"SPEAR|TRIDENT|POLEARM", n):
            return "mainhand", "tooltip_polearm"
        if re.search(r"AXE", n):
            return "mainhand", "tooltip_axe"
        if re.search(r"MACE|HAMMER|MAUL", n):
            return "mainhand", "tooltip_mace"
        return "mainhand", "tooltip_sword"
    if cat == "ARMOR":
        if re.search(r"SHIELD", n):
            return "offhand", "tooltip_armor_shield"
        if re.search(r"BOOTS|SHOES", n):
            return "boots", "tooltip_armor_boots"
        if re.search(r"GLOVES|KNUCKLES|GAUNTLETS", n):
            return "gloves", "tooltip_armor_gloves"
        if re.search(r"CLOAK|BACKPACK", n):
            return "cloak", "tooltip_armor_cloak"
        if re.search(r"MASK", n):
            return "mask", "tooltip_armor_mask"
        if re.search(r"HELM|HAT|HOOD", n):
            return "helm", "tooltip_armor_helm" if "HELM" in n else "tooltip_armor_hat"
        return "torso", "tooltip_armor_breastpiece"
    if cat == "RING":
        return "ring", "tooltip_ring"
    if cat == "AMULET":
        return "amulet", "tooltip_amulet"
    if cat == "FOOD":
        return "", "tooltip_food_med"
    if cat == "SPELLBOOK":
        return "offhand", "tooltip_spellbook"
    if cat == "SCROLL":
        return "", "tooltip_scroll"
    if cat == "THROWN":
        return "mainhand", "tooltip_thrown" if False else "tooltip_sword"
    if cat == "TOOL":
        if re.search(r"CANDLE|LANTERN|TORCH", n):
            return "offhand", "tooltip_offhand_lantern" if "LANTERN" in n else "tooltip_offhand_torch"
        return "mainhand", "tooltip_tool_pickaxe" if "UNIHORN" in n else "tooltip_tool_mirror"
    return "", "tooltip_scroll"


OWN_ITEMS = [
    ("sewer_waders", {"item_id": 634, "third_person_model_index": 2792, "first_person_model_index": 2792,
                      "gold_value": 150, "weight_value": 25, "item_level": -1, "item_category": "ARMOR",
                      "equip_slot": "boots", "item_images": ["items/images/SewerWaders.png"], "stats": {"AC": 2},
                      "tooltip": {"type": "tooltip_armor_boots"}},
     "sewer waders", "rubber boots"),
    ("yeti_mantle", {"item_id": 635, "third_person_model_index": 2797, "first_person_model_index": 2797,
                     "gold_value": 240, "weight_value": 15, "item_level": -1, "item_category": "ARMOR",
                     "equip_slot": "cloak", "item_images": ["items/images/YetiMantle.png"], "stats": {"AC": 1},
                     "tooltip": {"type": "tooltip_armor_cloak"}},
     "yeti-fur mantle", "fur cloak"),
    ("bloodstone_amulet", {"item_id": 636, "third_person_model_index": 2798, "first_person_model_index": 2798,
                           "gold_value": 300, "weight_value": 5, "item_level": -1, "item_category": "AMULET",
                           "equip_slot": "amulet", "item_images": ["items/images/BloodstoneAmulet.png"], "stats": {},
                           "tooltip": {"type": "tooltip_amulet"}},
     "bloodstone amulet", "red amulet"),
    ("foreman_goggles", {"item_id": 637, "third_person_model_index": 2799, "first_person_model_index": 2799,
                         "gold_value": 280, "weight_value": 5, "item_level": -1, "item_category": "ARMOR",
                         "equip_slot": "mask", "item_images": ["items/images/ForemanGoggles.png"], "stats": {"PER": 1},
                         "tooltip": {"type": "tooltip_armor_hat2"}},
     "foreman's goggles", "brass goggles"),
]


def main():
    wr_e, v5_e = enum(f"{ROOT}/wicked/src/items.hpp"), enum(f"{ROOT}/upstream/src/items.hpp")
    v5_e = v5_e[:v5_e.index("SPELLBOOK_DOMINATE") + 1]   # official v5 items only (WR's are appended after)
    first = wr_e.index("TOOL_GREENTORCH")
    wr_new = [x for x in wr_e[first:] if x not in ("NUMITEMS",)]
    recs, levels, lang = wr_records(), wr_levels(), wr_lang()
    wsrc = open(f"{ROOT}/wicked/src/items.cpp", encoding="latin-1").read()
    atk = stat_bonuses(function_body(wsrc, "Sint32 Item::weaponGetAttack("), "attack")
    ac = stat_bonuses(function_body(wsrc, "Sint32 Item::armorGetAC("), "armor")

    items = json.load(open(f"{GAME}/items/items.json"))
    names = json.load(open(f"{GAME}/lang/item_names.json"))
    added, enum_lines, item_map = [], [], {}
    next_id = len(v5_e)
    for k, name in enumerate(wr_new):
        wid = first + k
        if name in v5_e:                      # v5 has its own version: reuse it
            item_map[wid] = v5_e.index(name)
            continue
        r = recs[wid]
        key = name.lower()
        slot, tip = slot_and_tooltip(name, r["cat"])
        stats = {}
        if name in atk:
            stats["ATK"] = atk[name]
        if name in ac:
            stats["AC"] = ac[name]
        if r["cat"] == "TOOL" and re.search(r"CANDLE|LANTERN|TORCH", name):
            stats.setdefault("AC", 0)
            stats["EFF_LIGHT"] = 8 if "LANTERN" in name else 6
        items["items"][key] = {
            "item_id": next_id,
            "third_person_model_index": MODELS.get(r["tp"], r["tp"]),
            "first_person_model_index": MODELS.get(r["fp"], r["fp"]),
            "gold_value": r["value"],
            "weight_value": r["weight"],
            "item_level": levels.get(name, -1),
            "item_category": r["cat"],
            "equip_slot": slot,
            "item_images": r["images"],
            "stats": stats,
            "tooltip": {"type": tip},
        }
        ident = lang.get(5950 + k * 2, name.replace("_", " ").lower())
        unident = lang.get(5951 + k * 2, ident)
        names["items"][key] = {"name_identified": ident, "name_unidentified": unident}
        for img in r["images"]:
            src, dst = f"{WR}/{img}", f"{ROOT}/wr-src/{img}"
            if os.path.isfile(src) and not os.path.isfile(f"{GAME}/{img}"):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
        item_map[wid] = next_id
        enum_lines.append(f"\t{name}, // {next_id} Wicked Rendition")
        added.append(name)
        next_id += 1
    # WR ids of official items: same name in v5
    for wid, name in enumerate(wr_e[:first]):
        if name in v5_e:
            item_map[wid] = v5_e.index(name)
    # WR spells (written by the spell port: tools/wr_spells.json) + their icons, indexed by spell id
    sp_path = f"{ROOT}/tools/wr_spells.json"
    if os.path.isfile(sp_path):
        wr_spells = json.load(open(sp_path))["spells"]
        items["spells"].update(wr_spells)
        imgs = items["items"]["spell_item"]["item_images"]
        for key, icon in (("spell_deathcoil", "items/images/spells/deathcoil.png"),
                          ("spell_ultrahealing", "items/images/spells/ultrahealing.png")):
            sid = wr_spells[key].get("spell_id", None)
            if icon not in imgs:
                imgs.append(icon)
            src = f"{WR}/{icon}"
            if os.path.isfile(src):
                os.makedirs(os.path.dirname(f"{ROOT}/wr-src/{icon}"), exist_ok=True)
                shutil.copy2(src, f"{ROOT}/wr-src/{icon}")
        print("spells merged:", list(wr_spells), "spell icons:", len(imgs))
    os.makedirs(f"{ROOT}/wr-src/items", exist_ok=True)
    os.makedirs(f"{ROOT}/wr-src/lang", exist_ok=True)
    # items new to this port (not from WR): engine enum after WR's items, models/icons from wr-derived.json
    for key, entry, ident, unident in OWN_ITEMS:
        items["items"][key] = entry
        names["items"][key] = {"name_identified": ident, "name_unidentified": unident}
    json.dump(items, open(f"{ROOT}/wr-src/items/items.json", "w"), indent=1)
    json.dump(names, open(f"{ROOT}/wr-src/lang/item_names.json", "w"), indent=1)
    json.dump(item_map, open(f"{ROOT}/tools/item_map.json", "w"))
    open(f"{ROOT}/tools/wr_item_enum.txt", "w").write("\n".join(enum_lines) + "\n")
    no_stats = [n for n in added if not items["items"][n.lower()]["stats"] and
                items["items"][n.lower()]["item_category"] in ("WEAPON", "ARMOR")]
    print(f"added {len(added)} items (ids {len(v5_e)}..{next_id - 1}); weapons/armor without parsed stats: {no_stats}")


if __name__ == "__main__":
    main()
