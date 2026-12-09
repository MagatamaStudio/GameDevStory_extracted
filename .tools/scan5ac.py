import pefile, capstone, bisect, re, sys
BASE = r"D:/Gemes/Game.Dev.Story"
pe = pefile.PE(BASE + "/GameAssembly.dll")
ib = pe.OPTIONAL_HEADER.ImageBase
img = pe.get_memory_mapped_image()
sec = next(s for s in pe.sections if s.Name.rstrip(b"\x00").decode() == "il2cpp")
va = sec.VirtualAddress
size = sec.Misc_VirtualSize
code = bytes(img[va:va + size])
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
md.skipdata = True

methods = []
pat = re.compile(rb"// RVA: 0x([0-9A-Fa-f]+)")
txt = cl = None
with open(BASE + "/.tools/il2cpp_out/dump.cs", "rb") as f:
    for line in f:
        m = pat.search(line)
        if m:
            cl = (int(m.group(1), 16), line.decode("utf-8", "ignore").strip())
            continue
        if cl:
            methods.append((cl[0], line.decode("utf-8", "ignore").strip()))
            cl = None
methods.sort()
rvas = [m[0] for m in methods]

def method_of(rva):
    i = bisect.bisect_right(rvas, rva) - 1
    if i < 0:
        return "?"
    nxt = rvas[i + 1] if i + 1 < len(rvas) else 1 << 30
    return f"{methods[i][1][:70]} (+0x{rva - methods[i][0]:x})"

buf = []
hits = []
for ins in md.disasm(code, ib + va):
    rva = ins.address - ib
    if ins.mnemonic == "call" and ins.op_str.startswith("0x"):
        try:
            tgt = int(ins.op_str, 16) - ib
        except ValueError:
            tgt = -1
        if tgt in (0x2380, 0x2160):
            found = False
            import re as _re
            pat_mem = _re.compile(r"\+ 0x5ac\]")
            for b in reversed(buf[-60:]):
                if pat_mem.search(b.op_str):
                    found = True
                    break
                if b.mnemonic == "call" and b.op_str == "0x100032d0":
                    found = True
                    break
            if found:
                hits.append((rva, tgt, list(buf[-12:]), ins))
    buf.append(ins)
    if len(buf) > 200:
        buf.pop(0)

print(f"hits={len(hits)}")
for rva, tgt, ctx, ins in hits:
    print(f"\n=== hit call 0x{tgt:x} @ {rva:08X} {ins.mnemonic} {ins.op_str}  [{method_of(rva)}]")
    for b in ctx:
        print(f"  {b.address-ib:08X}  {b.mnemonic:<7} {b.op_str}")
