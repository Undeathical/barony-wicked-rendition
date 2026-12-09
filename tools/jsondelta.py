"""JSON differences: what our files (or a mod's) change relative to Barony's own."""


def json_delta(base, mod):
    """Parts of mod that differ from base (dicts recurse; anything else is replaced whole)."""
    if isinstance(base, dict) and isinstance(mod, dict):
        d = {}
        for k, v in mod.items():
            if k not in base:
                d[k] = v
            elif base[k] != v:
                d[k] = json_delta(base[k], v)
        return d
    return mod


def json_filter(delta, pattern):
    """Keep only text changes matching pattern (dicts recurse; empty branches are dropped)."""
    out = {}
    for k, v in delta.items():
        if isinstance(v, dict):
            v = json_filter(v, pattern)
            if v:
                out[k] = v
        elif not isinstance(v, str) or pattern.search(v):
            out[k] = v
    return out


def json_apply(target, delta):
    for k, v in delta.items():
        if isinstance(v, dict) and isinstance(target.get(k), dict):
            json_apply(target[k], v)
        else:
            target[k] = v
