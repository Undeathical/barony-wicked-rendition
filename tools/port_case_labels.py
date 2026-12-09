"""Copy WR's `case <WR monster>:` labels into the matching switch groups of v5's shared code.

For every WR label that shares a case group with official labels (e.g. `case RAT: case COCKROACH:`),
insert it after the same official label inside the same function in v5. Labels that have their own
case body, or `type == X` comparisons, are listed for manual porting instead.
Usage: python3 -I port_case_labels.py file.cpp [...]   (paths relative to src/)
"""
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEW = ["COCKROACH", "BURGGUARD", "GARGOYLE", "MATILDA", "CRYORUNE", "YETI", "ICEDEMON", "EYEBALL", "FLESHLING",
       "ABOMINATION", "CHOLOROSH", "LICH_FALLEN", "ANT", "DUSTDEVIL", "PARASITE", "METALLICBEAST", "SKU_LIT",
       "RAN_GIC", "WAN_RIT", "CLONE_FALLEN"]
import os
if os.environ.get("WR_LABELS_FILE"):
    NEW = [l.strip() for l in open(os.environ["WR_LABELS_FILE"]) if l.strip()]
CASE = re.compile(r"^\s*case\s+\(?\s*(?:1000\s*\+\s*)?([A-Z_][A-Z_0-9]*)\s*\)?\s*:")
FUNC = re.compile(r"^[A-Za-z][^;=]*?([A-Za-z_][A-Za-z0-9_:~]*)\s*\([^;]*$")


def functions(lines):
    """Index of the enclosing top-level function name for each line."""
    names, cur = [], None
    for l in lines:
        m = FUNC.match(l)
        if m and not l.startswith(("if", "else", "for", "while", "switch", "return", "#")):
            cur = m.group(1)
        names.append(cur)
    return names


def groups(lines):
    """Yield lists of (line index, label) for consecutive case-label runs."""
    run = []
    for i, l in enumerate(lines):
        m = CASE.match(l)
        stripped = l.strip()
        if m:
            run.append((i, m.group(1)))
        elif stripped == "" or stripped.startswith("//"):
            continue
        else:
            if run:
                yield run
            run = []
    if run:
        yield run


def port(rel):
    wr = open(f"{ROOT}/wicked/src/{rel}", encoding="latin-1").read().splitlines()
    v5 = open(f"{ROOT}/upstream/src/{rel}", encoding="latin-1").read().splitlines()
    wr_fn, v5_fn = functions(wr), functions(v5)
    inserts, manual = {}, []
    for run in groups(wr):
        labels = [lab for _, lab in run]
        new = [lab for lab in labels if lab in NEW]
        if not new:
            continue
        official = [lab for lab in labels if lab not in NEW]
        fn = wr_fn[run[0][0]]
        if not official:
            manual.append((fn, new, "own case body"))
            continue
        # find in v5: same function, a case run containing the first official label
        target = None
        for vrun in groups(v5):
            if v5_fn[vrun[0][0]] != fn:
                continue
            vlabels = [lab for _, lab in vrun]
            if any(o in vlabels for o in official):
                target = vrun
                if all(o in vlabels for o in official):
                    break
        if target is None:
            manual.append((fn, new, f"no v5 group with {official[:3]}"))
            continue
        have = {lab for _, lab in target}
        last_i = target[-1][0]
        indent = re.match(r"^(\s*)", v5[last_i]).group(1)
        for lab in new:
            if lab not in have:
                inserts.setdefault(last_i, []).append(f"{indent}case {lab}:")
                have.add(lab)
    out = []
    for i, l in enumerate(v5):
        out.append(l)
        out.extend(inserts.get(i, []))
    open(f"{ROOT}/upstream/src/{rel}", "w", encoding="latin-1").write("\n".join(out) + "\n")
    # comparisons like `type == COCKROACH` need a human
    cmp = [(wr_fn[i], l.strip()[:110]) for i, l in enumerate(wr)
           if re.search(r"==\s*(" + "|".join(NEW) + r")\b", l) and not CASE.match(l)]
    n_ins = sum(len(v) for v in inserts.values())
    print(f"== {rel}: inserted {n_ins} labels; {len(manual)} groups manual; {len(cmp)} comparisons manual")
    for m in manual:
        print("   MANUAL case:", m)
    for c in cmp:
        print("   MANUAL cmp :", c)


if __name__ == "__main__":
    for f in sys.argv[1:]:
        port(f)
