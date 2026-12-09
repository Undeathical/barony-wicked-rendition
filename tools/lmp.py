"""Read and rewrite Barony .lmp map files (format versions 2.1 - 3.2), mirroring loadMap() in src/files.cpp.

Entity property layouts depend on the entity's type (checkSpriteType) and the file's format version.
Rewriting keeps the file's version and byte layout and only changes values in place, so a map can be
moved to v5 numbering as long as every remapped entity keeps the same type.
"""
import json
import os
import struct

MAPLAYERS, MAPFLAGS, ITEM_SLOT_NUM = 3, 16, 112
I = 4          # Sint32
REAL = 8       # real_t (double)


def load_types(path):
    t = json.load(open(path))["types"]
    return {int(k): v for k, v in t.items()}


def version_of(data):
    head = data[:14]
    if not head.startswith(b"BARONY LMPV"):
        if head.startswith(b"BARONY"):
            return 1      # oldest format: no skybox/flags, entities carry no properties
        raise ValueError("not a Barony map")
    major, minor = head[11:14].decode().split(".")
    v = int(major) * 10 + int(minor)
    return 2 if v == 20 else v


def prop_layout(t, sprite, v):
    """Return list of (name, size) fields after the sprite id, before x/y."""
    f = []
    if t == 1:
        f = [("sex", I), ("name", 128)] + [("stat", I)] * 25 + \
            [("item", I)] * (ITEM_SLOT_NUM if v >= 22 else 96) + [("misc", I)] * 32
    elif t == 2:
        f = [("yaw", REAL), ("skill9", I), ("locked", I)] + ([("mimic", I)] if v >= 29 else [])
    elif t == 3:
        f = [("itemtype", I), ("status", I), ("beatitude", I), ("count", I), ("identified", I)] + \
            ([("category", I)] if v >= 22 else [])
    elif t == 4:
        f = [("s", I)] * 6 + ([("s9", I)] if v >= 29 else [])
    elif t == 5:
        f = [("yaw", REAL), ("s", I), ("s", I), ("s", I)]
    elif t == 6:
        f = [("s", I)]
    elif t == 7:
        f = [("s", I)] * 3 if v >= 24 else []
    elif t == 8:
        f = [("orb", I)] + [("s", I)] * 4
    elif t == 9:
        f = [("s", I)] * 3
    elif t == 10:
        f = [("model", I)] + ([("s", I)] * 3 if v >= 28 else [])
    elif t == 11:
        f = [("s", I)] * 5
    elif t == 12:
        if sprite == 60:
            f = [("dir", I)] if v >= 25 else []
        else:
            f = [("dir", I)]
    elif t == 13:
        f = [("model", I), ("rot", I), ("height", I)]
        if v >= 25:
            f += [("xo", I), ("yo", I)] + ([("destroy", I)] if v >= 32 else []) + [("s", I)] * 52
    elif t == 14:
        f = [("s", I)] * 5
    elif t == 15:
        f = [("s", I)] * 7 + ([("rgb", I)] if v >= 30 else [])
    elif t == 16:
        f = [("s", I)] * 60
    elif t == 17:
        f = [("s", I)] * 5 + ([("s", I)] if v >= 29 else [])
    elif t == 18:
        f = [("portalsprite", I), ("frames", I), ("z", I), ("jump", I), ("notsecret", I), ("power", I)] + [("s", I)] * 8
    elif t == 19:
        f = [("s", I)] * 3 if v >= 25 else []
    elif t == 20:
        f = [("s", I)] * 16
    elif t in (21,):
        f = [("s", I)] * 3 if v >= 26 else []
    elif t in (22, 23):
        f = [("s", I)] if v >= 26 else []
    elif t == 24:
        f = [("s", I)] * 2
    elif t == 25:
        f = [("s", I)] * 2 + ([("s", I)] * 2 if v >= 27 else [])
    elif t == 26:
        f = [("s", I)] * 2
    elif t == 27:
        f = [("model", I)] + [("s", I)] * 10
    elif t == 28:
        f = [("s", I)] * 6
    elif t == 29:
        f = [("s", I)] if v >= 29 else []
    elif t == 30:
        f = [("s", I)] * 3 + ([("s", I)] * 3 if v >= 31 else [])
    elif t == 31:
        f = [("s", I)] * 2
    elif t == 32:
        f = [("s", I)] * 4
    elif t == 33:
        f = [("s", I)]
    return f


class Map:
    def __init__(self, path, types):
        self.path = path
        self.data = bytearray(open(path, "rb").read())
        d = self.data
        self.version = version_of(d)
        p = 6 if self.version == 1 else 14
        self.name = d[p:p + 32].split(b"\0")[0].decode("latin-1"); p += 32
        self.author = d[p:p + 32].split(b"\0")[0].decode("latin-1"); p += 32
        self.w, self.h = struct.unpack_from("<II", d, p); p += 8
        if self.version not in (1, 2, 21, 22):
            self.skybox_off = p
            p += 4
            if self.version not in (21, 22):
                self.flags_off = p
                p += 4 * MAPFLAGS
        n = self.w * self.h * MAPLAYERS
        self.tiles_off = p
        p += 4 * n
        (count,) = struct.unpack_from("<I", d, p); p += 4
        self.entities = []
        for _ in range(count):
            e = {"off": p}
            (e["sprite"],) = struct.unpack_from("<i", d, p); p += 4
            e["type"] = types.get(e["sprite"], 0)
            e["fields"] = {}
            layout = [] if self.version == 1 else prop_layout(e["type"], e["sprite"], self.version)
            for name, size in layout:
                e["fields"].setdefault(name, []).append(p)
                p += size
            e["x"], e["y"] = struct.unpack_from("<ii", d, p); p += 8
            self.entities.append(e)
        self.end = p
        self.trailing = len(d) - p

    def tiles(self):
        n = self.w * self.h * MAPLAYERS
        return struct.unpack_from(f"<{n}i", self.data, self.tiles_off)

    def get(self, e, field, i=0):
        return struct.unpack_from("<i", self.data, e["fields"][field][i])[0]

    def set(self, off, value):
        struct.pack_into("<i", self.data, off, value)

    def remap(self, sprite_map=None, tile_map=None, model_map=None, item_map=None):
        """Rewrite numbers in place. Maps are dicts; missing keys are left unchanged."""
        if tile_map:
            n = self.w * self.h * MAPLAYERS
            for i in range(n):
                off = self.tiles_off + 4 * i
                t = struct.unpack_from("<i", self.data, off)[0]
                if t in tile_map:
                    self.set(off, tile_map[t])
        for e in self.entities:
            if model_map and "model" in e["fields"]:
                m = self.get(e, "model")
                if m in model_map:
                    self.set(e["fields"]["model"][0], model_map[m])
            if item_map and "itemtype" in e["fields"]:
                it = self.get(e, "itemtype")
                if it in item_map:
                    self.set(e["fields"]["itemtype"][0], item_map[it])
            if sprite_map and e["sprite"] in sprite_map:
                self.set(e["off"], sprite_map[e["sprite"]])

    def save(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "wb").write(self.data)


def rebuild(m, target_types, sprite_map=None, tile_map=None, model_map=None, set_fields=None, item_map=None):
    """Return new map bytes with entities re-typed for another engine's sprite table.

    Fields are copied by name (and order) from the source layout to the target layout; fields the
    target has but the source lacks are zero. model_map remaps 'model' fields; set_fields maps a SOURCE
    sprite id to {field: value} applied after copying (e.g. force a decoration's model).
    """
    sprite_map = sprite_map or {}
    model_map = model_map or {}
    set_fields = set_fields or {}
    d = m.data
    out = bytearray(d[:m.tiles_off])
    if tile_map and m.version not in (1, 2, 21, 22):
        # header fields that hold tile numbers: skybox and the ceiling tile flag (MAP_FLAG_CEILINGTILE = 0)
        sky = struct.unpack_from("<i", out, m.skybox_off)[0]
        if sky:
            struct.pack_into("<i", out, m.skybox_off, tile_map.get(sky, sky))
        ceil = struct.unpack_from("<i", out, m.flags_off)[0]
        if ceil:
            struct.pack_into("<i", out, m.flags_off, tile_map.get(ceil, ceil))
    n = m.w * m.h * MAPLAYERS
    tiles = list(struct.unpack_from(f"<{n}i", d, m.tiles_off))
    if tile_map:
        tiles = [tile_map.get(t, t) for t in tiles]
    out += struct.pack(f"<{n}i", *tiles)
    out += struct.pack("<I", len(m.entities))
    for e in m.entities:
        src = e["sprite"]
        dst = sprite_map.get(src, src)
        out += struct.pack("<i", dst)
        if m.version != 1:
            layout = prop_layout(target_types.get(dst, 0), dst, m.version)
            used = {}
            for name, size in layout:
                k = used.get(name, 0)
                used[name] = k + 1
                offs = e["fields"].get(name, [])
                if k < len(offs):
                    chunk = bytes(d[offs[k]:offs[k] + size])
                else:
                    chunk = bytes(size)
                if item_map and ((name == "itemtype" and k == 0) or (name == "item" and k % 7 == 0)):
                    val = struct.unpack("<i", chunk)[0]
                    if val in item_map:
                        chunk = struct.pack("<i", item_map[val])
                if name == "height" and k == 0 and src in set_fields and "height_add" in set_fields[src]:
                    chunk = struct.pack("<i", struct.unpack("<i", chunk)[0] + set_fields[src]["height_add"])
                if name == "portalsprite" and k == 0:
                    val = struct.unpack("<i", chunk)[0]
                    chunk = struct.pack("<i", model_map.get(val, val))
                if name == "model" and k == 0:
                    val = struct.unpack("<i", chunk)[0]
                    if src in set_fields and "model" in set_fields[src]:
                        val = set_fields[src]["model"]
                    elif val in model_map:
                        val = model_map[val]
                    chunk = struct.pack("<i", val)
                out += chunk
        out += struct.pack("<ii", e["x"], e["y"])
    return bytes(out)
