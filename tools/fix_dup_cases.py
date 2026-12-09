"""Remove WR-monster case labels that the compiler reports as duplicates (keeps the first occurrence)."""
import re
NEW = set("COCKROACH BURGGUARD GARGOYLE MATILDA CRYORUNE YETI ICEDEMON EYEBALL FLESHLING ABOMINATION CHOLOROSH "
          "LICH_FALLEN ANT DUSTDEVIL PARASITE METALLICBEAST SKU_LIT RAN_GIC WAN_RIT CLONE_FALLEN".split())
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if os.path.isfile(ROOT + "/tools/wr_item_names.txt"):
    NEW |= set(l.strip() for l in open(ROOT + "/tools/wr_item_names.txt") if l.strip())
errs = {}
for l in open(ROOT + "/build-upstream.log", errors="replace"):
    m = re.match(r"/w/upstream/src/([\w/]+\.cpp):(\d+):\d+: error: duplicate case value", l)
    if m:
        errs.setdefault(m.group(1), set()).add(int(m.group(2)))
total = 0
for f, lines in errs.items():
    p = ROOT + "/upstream/src/" + f
    src = open(p, encoding="latin-1").read().split("\n")
    for n in sorted(lines, reverse=True):
        m = re.match(r"^\s*case (\w+):\s*(//.*)?$", src[n - 1])
        if m and m.group(1) in NEW:
            del src[n - 1]
            total += 1
        else:
            print("NOT removed", f, n, src[n - 1].strip())
    open(p, "w", encoding="latin-1").write("\n".join(src))
print("removed", total)
