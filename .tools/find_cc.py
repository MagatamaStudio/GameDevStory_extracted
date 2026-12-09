import json, re
import pefile, capstone
from capstone import CS_ARCH_X86, CS_MODE_32

BASE = r"D:/Gemes/Game.Dev.Story"
pe = pefile.PE(BASE + "/GameAssembly.dll"); base = pe.OPTIONAL_HEADER.ImageBase
img = pe.get_memory_mapped_image()
md = capstone.Cs(CS_ARCH_X86, CS_MODE_32)

lines = open(BASE + "/.tools/il2cpp_out/dump.cs", encoding="utf-8").read().splitlines()
methods = []; cur = None
for i, l in enumerate(lines):
    mc = re.match(r"(?:public |internal |private |protected )?(?:sealed )?(?:abstract )?(?:static )?class (\S+)", l.strip())
    if mc: cur = mc.group(1)
    m = re.match(r"\s*// RVA: 0x([0-9A-Fa-f]+)", l)
    if m and i + 1 < len(lines):
        methods.append((int(m.group(1), 16), cur, lines[i + 1].strip()))
methods.sort(); rva2name = {}
for r, c, sig in methods:
    rva2name.setdefault(r, f"{c}::{sig}")

def owner(rva):
    lo = 0; hi = len(methods)-1; best = None
    while lo <= hi:
        mid = (lo+hi)//2
        if methods[mid][0] <= rva:
            best = methods[mid]; lo = mid+1
        else:
            hi = mid-1
    return best

targets = {0x143C90, 0x143CD0}
# scan il2cpp region for E8 rel32
start = 0x132000
end = min(len(img), 0x500000)
hits = []
pc = start
while pc < end - 5:
    if img[pc] == 0xE8:
        rel = int.from_bytes(img[pc+1:pc+5], 'little', signed=True)
        va = base + pc
        tgt = (va + 5 + rel) & 0xFFFFFFFF
        trva = tgt - base
        if trva in targets:
            hits.append((pc, trva))
        pc += 5
    else:
        pc += 1

print("total hits", len(hits))
for pc, trva in hits:
    # look back up to 40 bytes for pushes / calls to know args
    st = max(0, pc-60)
    ctx = list(md.disasm(img[st:pc+5], base+st))
    o = owner(pc)
    print(f"\n@ {pc:06X} -> {trva:06X}  in {o[2] if o else '?'}  (RVA {o[0]:06X})")
    for ins in ctx[-14:]:
        print(f"  {ins.address-base:06X}  {ins.mnemonic} {ins.op_str}")
