"""Turn wr-src/ (hand-edited, full files) into patches/ (what is published).

patches/ holds only our own work: JSON differences from the player's Barony files, files we made, and a list of
files to copy from the player's own Wicked Rendition download. Nothing from Barony or WR is redistributed.
"""
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import GAME, WR, ROOT  # noqa: E402
from jsondelta import json_delta  # noqa: E402

SRC = os.path.join(ROOT, "wr-src")
OUT = os.path.join(ROOT, "patches")


def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    deltas, copies, ours = {}, [], []
    derived_spec = os.path.join(ROOT, "wr-derived.json")
    derived = {d["dst"] for d in json.load(open(derived_spec))["derived"]} if os.path.isfile(derived_spec) else set()
    for dirpath, _, files in os.walk(SRC):
        for f in sorted(files):
            src = os.path.join(dirpath, f)
            rel = os.path.relpath(src, SRC).replace(os.sep, "/")
            if rel in derived:
                continue
            base, wr = os.path.join(GAME, rel), os.path.join(WR, rel)
            if f.endswith(".json") and os.path.isfile(base):
                deltas[rel] = json_delta(json.load(open(base, encoding="utf-8")), json.load(open(src, encoding="utf-8")))
            elif os.path.isfile(wr) and open(wr, "rb").read() == open(src, "rb").read():
                copies.append(rel)
            elif os.path.isfile(base) or os.path.isfile(wr):
                raise SystemExit(f"{rel}: a changed copy of a Barony/WR file; express it as a patch instead")
            else:
                dst = os.path.join(OUT, "files", rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
                ours.append(rel)
    derived_spec = os.path.join(ROOT, "wr-derived.json")
    if os.path.isfile(derived_spec):
        shutil.copy2(derived_spec, os.path.join(OUT, "derived.json"))
    json.dump(deltas, open(os.path.join(OUT, "json_deltas.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    open(os.path.join(OUT, "wr_copies.txt"), "w").write("\n".join(sorted(copies)) + "\n")
    print(f"patches: {len(deltas)} json deltas, {len(copies)} files copied from WR at install, {len(ours)} own files")


if __name__ == "__main__":
    main()
