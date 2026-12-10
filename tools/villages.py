"""Discoverable villages: builds one extra room per room set (Burg, Tundra, Farm) for the level generator, so a
small village sometimes turns up inside an ordinary level.

Each village is drawn on one of the set's own rooms (its floor and ceiling, and the set's wall and floor tiles),
so it matches the area. The outer ring of tiles is left exactly as the template has it, so the generator connects
the room to the rest of the level the same way it does the template. Inside: two small houses (a home and a market
house with a shopkeeper), a plaza with a fountain, a table and villagers, wall torches. The room's map flags keep
monsters and traps from spawning in it. The villagers (editor humans with the "force allegiance: ally" flag) are
named "<name> the Villager" by the game when they spawn (WR::livingWorldTick).

Run by tools/convert.py after the maps are converted; reads and writes the converted (Barony 5 numbered) maps.
"""
import collections
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lmp  # noqa: E402
from paths import GAME  # noqa: E402

TOOLS = os.path.dirname(os.path.abspath(__file__))
TYPES = lmp.load_types(os.path.join(TOOLS, "entities_upstream.json"))
MAPLAYERS = 3

# Barony 5 editor ids
DOOR_EW, DOOR_NS = 2, 3
TORCH_W, TORCH_N, TORCH_E, TORCH_S = 4, 5, 6, 7   # torch on the west/north/east/south wall of its tile
FOUNTAIN, HUMAN, SHOPKEEPER, TABLE, CHAIR, BED = 14, 27, 35, 59, 60, 122
DECORATION, SIGNPOST_MODEL = 127, 1211   # a free-standing signpost (Barony's start.lmp uses it)
ALLY_FLAG = 20   # MISC_FLAGS[STAT_FLAG_FORCE_ALLEGIANCE_TO_PLAYER]
MONSTER_FORCE_PLAYER_ALLY = 1
MAP_FLAG_DISABLETRAPS, MAP_FLAG_DISABLEMONSTERS = 1, 2

VILLAGES = [  # (room set, template room)
    ("burg", "burg25"),
    ("tundra", "tundra11"),
    ("farm", "farm11"),
]


def _person_record(sprite):
    """Field bytes (everything between the sprite id and x/y) of a default Minetown human / shopkeeper."""
    m = lmp.Map(os.path.join(GAME, "maps", "minetown.lmp"), TYPES)
    for e in m.entities:
        if e["sprite"] == sprite:
            start = e["off"] + 4
            end = start + sum(size for _, size in lmp.prop_layout(TYPES.get(sprite, 0), sprite, m.version))
            return bytearray(m.data[start:end]), lmp.prop_layout(TYPES.get(sprite, 0), sprite, m.version)
    raise SystemExit(f"villages: no entity {sprite} in Barony's minetown.lmp")


def _entity(sprite, x, y, version, fields=None, person=None):
    """One entity record for a map of `version`. fields: {name: [ints]} (others zero)."""
    out = bytearray(struct.pack("<i", sprite))
    if person is not None:
        rec, layout = person
        # type 1 has the same layout for every version >= 22; WR's room sets are 24-26
        assert lmp.prop_layout(1, sprite, version) == layout, "monster layout differs between map versions"
        out += rec
    else:
        used = collections.Counter()
        for name, size in lmp.prop_layout(TYPES.get(sprite, 0), sprite, version):
            vals = (fields or {}).get(name, [])
            k = used[name]
            used[name] += 1
            if isinstance(vals, str):  # text, packed 4 characters per repeated field (signs)
                out += vals.encode().ljust(4 * (k + 1), b"\0")[4 * k:4 * k + 4]
            else:
                out += struct.pack("<i", vals[k]) if k < len(vals) else bytes(size)
    out += struct.pack("<ii", x * 16, y * 16)
    return out


def _villager(person):
    rec, layout = person
    rec = bytearray(rec)
    off = 0
    misc = 0
    for name, size in layout:
        if name == "misc":
            if misc == ALLY_FLAG:
                struct.pack_into("<i", rec, off, MONSTER_FORCE_PLAYER_ALLY)
            misc += 1
        off += size
    return rec, layout


def _most_common(values):
    c = collections.Counter(v for v in values if v)
    return c.most_common(1)[0][0] if c else 0


def build_village(out_maps, room_set, template):
    src = os.path.join(out_maps, template + ".lmp")
    m = lmp.Map(src, TYPES)
    W, H, v = m.w, m.h, m.version
    tiles = list(m.tiles())

    def idx(layer, x, y):
        return layer + y * MAPLAYERS + x * MAPLAYERS * H

    # the set's own look: most common wall in its base level, most common floor in its rooms' interiors
    base = lmp.Map(os.path.join(out_maps, room_set + ".lmp"), TYPES)
    bt, bn = base.tiles(), base.w * base.h
    wall = _most_common(bt[1 + i * MAPLAYERS] for i in range(bn))
    floor = _most_common(tiles[idx(0, x, y)] for x in range(1, W - 1) for y in range(1, H - 1))

    # clear the interior: plain floor, no obstacles (the outer ring stays as the template has it)
    for x in range(1, W - 1):
        for y in range(1, H - 1):
            tiles[idx(0, x, y)] = floor
            tiles[idx(1, x, y)] = 0

    ents = []
    person = _person_record(HUMAN)
    villager = _villager(person)
    keeper = _villager(_person_record(SHOPKEEPER))

    def house(x0, y0, w, h, door_x):
        """Walls on the rectangle's edge, a door in the bottom wall at door_x."""
        for x in range(x0, x0 + w):
            for y in (y0, y0 + h - 1):
                tiles[idx(1, x, y)] = wall
        for y in range(y0, y0 + h):
            for x in (x0, x0 + w - 1):
                tiles[idx(1, x, y)] = wall
        tiles[idx(1, door_x, y0 + h - 1)] = 0
        ents.append(_entity(DOOR_NS, door_x, y0 + h - 1, v))
        # torches outside, on the house's bottom wall, either side of the door
        for tx in (door_x - 1, door_x + 1):
            if x0 < tx < x0 + w - 1:
                ents.append(_entity(TORCH_N, tx, y0 + h, v))

    hw = 5 if W < 15 else 6           # house size
    left, right = 2, W - 2 - hw       # house x positions
    house(left, 2, hw, 5, left + hw // 2)
    house(right, 2, hw, 5, right + hw // 2)
    # home: a bed and a table with a chair
    ents.append(_entity(BED, left + 1, 3, v, {"dir": [2]}))
    ents.append(_entity(TABLE, left + hw - 2, 4, v))
    ents.append(_entity(CHAIR, left + hw - 2, 3, v, {"dir": [2]}))
    # market house: the shopkeeper behind a table
    ents.append(_entity(SHOPKEEPER, right + hw // 2, 3, v, person=keeper))
    ents.append(_entity(TABLE, right + 1, 4, v))
    # plaza: fountain, a table with chairs, villagers
    cx, cy = W // 2, H - 5
    ents.append(_entity(FOUNTAIN, cx, cy, v))
    ents.append(_entity(TABLE, 3, H - 4, v))
    ents.append(_entity(CHAIR, 2, H - 4, v, {"dir": [0]}))
    ents.append(_entity(CHAIR, 4, H - 4, v, {"dir": [4]}))
    # the notice board (engine: WR::onBoardUse on the "$wr_board" key)
    ents.append(_entity(DECORATION, cx + 3, cy + 2, v, {"model": [SIGNPOST_MODEL], "s": "$wr_board", "destroy": [-1]}))
    for (vx, vy) in ((cx - 2, cy), (cx + 2, cy - 1), (W - 4, H - 4), (cx, cy + 2)):
        ents.append(_entity(HUMAN, vx, vy, v, person=villager))

    data = bytearray(m.data[:m.tiles_off])
    name = b"Village"
    data[14:46] = name + bytes(32 - len(name))
    if v not in (1, 2, 21, 22):
        struct.pack_into("<i", data, m.flags_off + 4 * MAP_FLAG_DISABLETRAPS, 1)
        struct.pack_into("<i", data, m.flags_off + 4 * MAP_FLAG_DISABLEMONSTERS, 1)
    data += struct.pack(f"<{len(tiles)}i", *tiles)
    data += struct.pack("<I", len(ents))
    for e in ents:
        data += e
    # replace a village built by an earlier run; otherwise the next free number (the generator stops at the
    # first gap, so a village must never leave one)
    for f in sorted(os.listdir(out_maps)):
        if f.startswith(room_set) and f[len(room_set):-4].isdigit() and f.endswith(".lmp"):
            old = lmp.Map(os.path.join(out_maps, f), TYPES)
            if old.name == "Village":
                os.remove(os.path.join(out_maps, f))
    n = 0
    while os.path.exists(os.path.join(out_maps, f"{room_set}{n:02d}.lmp")):
        n += 1
    dst = os.path.join(out_maps, f"{room_set}{n:02d}.lmp")
    open(dst, "wb").write(data)
    check = lmp.Map(dst, TYPES)
    assert check.trailing == 0 and len(check.entities) == len(ents), dst
    return os.path.basename(dst), len(ents)


def main(out):
    made = [build_village(os.path.join(out, "maps"), s, t) for s, t in VILLAGES]
    print("villages: " + ", ".join(f"{f} ({n} entities)" for f, n in made))


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]))
