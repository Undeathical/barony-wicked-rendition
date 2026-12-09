"""Extract editor entity tables from a Barony source tree: sprite id -> (type, editor name)."""
import json, re, sys
src = sys.argv[1]
es = open(f"{src}/src/entity_shared.cpp", encoding="latin-1").read()
# checkSpriteType: switch with case N: ... return T;
m = re.search(r"int checkSpriteType\(Sint32 sprite\)\s*\{(.*?)\n\}", es, re.S)
types, pending = {}, []
for tok in re.finditer(r"case\s+(\d+)\s*:|return\s+(\d+)\s*;|default\s*:", m.group(1)):
    if tok.group(1): pending.append(int(tok.group(1)))
    elif tok.group(2):
        for p in pending: types[p] = int(tok.group(2))
        pending = []
    else: pending = []
# editor names: char spriteEditorNameStrings[NUM][N] = { "...", ... };
m = re.search(r"spriteEditorNameStrings(?:\[[^\]]*\]\[[^\]]*\])?\s*=\s*\{(.*?)\};", es, re.S)
names = re.findall(r'"((?:[^"\\]|\\.)*)"', re.sub(r"//[^\n]*", "", m.group(1))) if m else []
mon = re.search(r"monsterEditorNameStrings\[[^\]]*\]\[[^\]]*\]\s*=\s*\{(.*?)\};", es, re.S)
monsters = re.findall(r'"((?:[^"\\]|\\.)*)"', re.sub(r"//[^\n]*", "", mon.group(1))) if mon else []
out = {"types": types, "names": names, "monsters": monsters}
json.dump(out, open(sys.argv[2], "w"), indent=0)
print(sys.argv[1], "types:", len(types), "names:", len(names), "monsters:", len(monsters))
