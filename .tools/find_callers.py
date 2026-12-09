import json, re, sys, struct, bisect
import pefile

BASE = r"D:/Gemes/Game.Dev.Story"
pe = pefile.PE(BASE + "/GameAssembly.dll"); base = pe.OPTIONAL_HEADER.ImageBase
img = pe.get_memory_mapped_image()

lines = open(BASE + "/.tools/il2cpp_out/dump.cs", encoding="utf-8").read().splitlines()
methods = []
for i, l in enumerate(lines):
    m = re.match(r"\s*// RVA: 0x([0-9A-Fa-f]+)", l)
    if m and i + 1 < len(lines):
        methods.append((int(m.group(1), 16), lines[i + 1].strip()))
methods.sort()
rv = [m[0] for m in methods]

def owner(rva):
    i = bisect.bisect_right(rv, rva) - 1
    if i < 0: return "?"
    r, sig = methods[i]
    return f"{sig}  (entry @0x{r:X})"

targets = [int(x, 0) for x in sys.argv[1:]]
hits = {}
for s in pe.sections:
    if not (s.Characteristics & 0x20000000):
        continue
    va = s.VirtualAddress
    data = img[va:va + s.Misc_VirtualSize]
    for i in range(len(data) - 5):
        if data[i] == 0xE8:
            rel = struct.unpack_from("<i", data, i + 1)[0]
            nxt = base + va + i + 5
            tgt = nxt + rel
            tr = tgt - base
            if tr in targets:
                hits.setdefault(tr, []).append(va + i)
for t in targets:
    cs = sorted(hits.get(t, []))
    print(f"== target 0x{t:X}: {len(cs)} callers")
    for c in cs:
        print(f"   0x{c:X}  in {owner(c)}")
