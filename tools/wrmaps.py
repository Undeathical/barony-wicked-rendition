"""Shared helpers: open a WR map trying the historical type variants."""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lmp
from paths import WR  # noqa: E402
WR_MAPS = os.path.join(WR, "maps")
BASE = lmp.load_types(os.path.join(os.path.dirname(os.path.abspath(__file__)), "entities_wicked.json"))
VARIANTS = [{}, {167: 0}, {161: 0, 167: 0}, {167: 0, 169: 0}, {161: 0, 167: 0, 169: 0}]

def plausible(m):
    """Every entity has a known WR editor id and lies inside the map (catches mis-aligned parses)."""
    W, H = m.w * 16, m.h * 16
    return all(0 <= e["sprite"] <= 222 and -16 <= e["x"] <= W + 16 and -16 <= e["y"] <= H + 16 for e in m.entities)


def _try(path, var):
    t = dict(BASE); t.update(var)
    try:
        m = lmp.Map(path, t)
    except Exception:
        return None
    if m.trailing == 0 and plausible(m):
        m.variant = var
        return m
    return None


def open_wr(path):
    for var in VARIANTS:
        m = _try(path, var)
        if m:
            return m
    # older saves: one or two WR ids had no properties yet (type 0) or a different property set
    ids = list(range(134, 223))
    for a in ids:
        for ta in (0, 12, 13):
            m = _try(path, {a: ta})
            if m:
                return m
    for a in ids:
        for b in ids:
            if b <= a:
                continue
            for ta in (0, 12, 13):
                for tb in (0, 12, 13):
                    m = _try(path, {a: ta, b: tb})
                    if m:
                        return m
    # last resort: a clean parse except for leftover editor junk (crypticspiral: id 288 on the top edge;
    # lastmine05: an empty id 0 entity with a garbage position). WR's own loader creates them as inert sprites; drop them.
    try:
        m = lmp.Map(path, BASE)
    except Exception:
        return None
    if m.trailing == 0:
        W, H = m.w * 16, m.h * 16
        inside = lambda e: -16 <= e["x"] <= W + 16 and -16 <= e["y"] <= H + 16
        # unknown ids, or id 0 (nothing) with a garbage position (lastmine05)
        junk = [e for e in m.entities if not (0 <= e["sprite"] <= 222) or (e["sprite"] == 0 and not inside(e))]
        rest = [e for e in m.entities if e not in junk]
        if junk and len(junk) <= 2 and all(inside(e) for e in rest):
            m.entities = rest
            m.variant = {}
            m.dropped = [(e["sprite"], e["x"], e["y"]) for e in junk]
            return m
    return None
