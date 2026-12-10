"""Tiny PNG reader/writer (8-bit RGBA / RGB, non-interlaced) and a hue recolour, without any imaging library.

Used to give the Wicked Rendition classes their own class-select icons, derived at install time from the
player's own copy of Barony's icons (so no game art is redistributed).
"""
import colorsys
import struct
import zlib


def read_png(path):
    data = open(path, "rb").read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path
    pos, idat, w = 8, b"", None
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        ctype = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            w, h, depth, color, _, _, interlace = struct.unpack(">IIBBBBB", body)
            assert depth == 8 and color in (2, 6) and interlace == 0, f"{path}: unsupported PNG format"
            bpp = 4 if color == 6 else 3
        elif ctype == b"IDAT":
            idat += body
        elif ctype == b"IEND":
            break
    raw = zlib.decompress(idat)
    stride = w * bpp
    rows, prev, i = [], bytearray(stride), 0
    for _ in range(h):
        f = raw[i]
        line = bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if f == 1:
                line[x] = (line[x] + a) & 255
            elif f == 2:
                line[x] = (line[x] + b) & 255
            elif f == 3:
                line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(line)
        prev = line
    pixels = []
    for line in rows:
        for x in range(w):
            px = line[x * bpp:(x + 1) * bpp]
            pixels.append(tuple(px) if bpp == 4 else tuple(px) + (255,))
    return w, h, pixels


def write_png(path, w, h, pixels):
    raw = b"".join(b"\x00" + bytes(v for px in pixels[y * w:(y + 1) * w] for v in px) for y in range(h))

    def chunk(t, body):
        return struct.pack(">I", len(body)) + t + body + struct.pack(">I", zlib.crc32(t + body) & 0xFFFFFFFF)

    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def recolour(pixels, hue, spread=0.25, tint=0.0, lighten=0.0, desat=0.0):
    """Pull every pixel's hue towards `hue` (0-360), keeping `spread` of its distance from the image's average
    hue; `tint` adds that much saturation to grey pixels (for the greyed-out icon states). `lighten` moves every
    pixel's brightness that share of the way to white and `desat` removes that share of saturation (pale fur)."""
    target = hue / 360.0
    hsv = [colorsys.rgb_to_hsv(r / 255, g / 255, b / 255) for r, g, b, _ in pixels]
    coloured = [hh for hh, s, v in hsv if s > 0.15 and v > 0.1]
    mean = sum(coloured) / len(coloured) if coloured else target
    out = []
    for (hh, s, v), (_, _, _, a) in zip(hsv, pixels):
        d = ((hh - mean + 0.5) % 1.0) - 0.5
        nh = (target + d * spread) % 1.0
        ns = max(s, tint) if s < 0.15 else s
        ns = ns * (1.0 - desat)
        nv = v + (1.0 - v) * lighten
        r, g, b = colorsys.hsv_to_rgb(nh, min(ns, 1.0), nv)
        out.append((round(r * 255), round(g * 255), round(b * 255), a))
    return out


def derive(src, dst, hue, spread=0.25, tint=0.0, lighten=0.0, desat=0.0):
    w, h, px = read_png(src)
    write_png(dst, w, h, recolour(px, hue, spread, tint, lighten, desat))


def derive_vox(src, dst, hue, spread=0.25, tint=0.0, lighten=0.0, desat=0.0):
    """Recolour a Barony .vox model (sizes, voxel grid, 256x RGB palette on a 0-63 scale)."""
    data = bytearray(open(src, "rb").read())
    pal = data[-768:]
    pixels = [(min(255, pal[i] * 4), min(255, pal[i + 1] * 4), min(255, pal[i + 2] * 4), 255) for i in range(0, 768, 3)]
    out = recolour(pixels, hue, spread, tint, lighten, desat)
    for n, (r, g, b, _) in enumerate(out):
        pal[n * 3:n * 3 + 3] = bytes((r // 4, g // 4, b // 4))
    data[-768:] = pal
    open(dst, "wb").write(bytes(data))
