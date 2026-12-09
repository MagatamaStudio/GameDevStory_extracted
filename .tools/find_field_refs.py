import re, sys, bisect
import pefile, capstone
from capstone import CS_ARCH_X86, CS_MODE_32, CS_OP_MEM

BASE = r"D:/Gemes/Game.Dev.Story"
pe = pefile.PE(BASE + "/GameAssembly.dll")
base = pe.OPTIONAL_HEADER.ImageBase
img = pe.get_memory_mapped_image()
md = capstone.Cs(CS_ARCH_X86, CS_MODE_32)
md.detail = True

lines = open(BASE + "/.tools/il2cpp_out/dump.cs", encoding="utf-8", errors="replace").read().splitlines()
methods = []
cur = None
for i, l in enumerate(lines):
    mc = re.match(r"(?:public |internal |private |protected )?(?:sealed )?(?:abstract )?(?:static )?(?:class|struct) (\S+)", l.strip())
    if mc:
        cur = mc.group(1)
    m = re.match(r"\s*// RVA: 0x([0-9A-Fa-f]+)", l)
    if m and i + 1 < len(lines):
        sig = lines[i + 1].strip()
        nm = re.search(r"(\w+)\(", sig)
        methods.append((int(m.group(1), 16), cur + "::" + (nm.group(1) if nm else "?")))
methods.sort()
rvas = [x[0] for x in methods]

def owner(rva):
    i = bisect.bisect_right(rvas, rva) - 1
    if i < 0:
        return None
    return methods[i]

targets = [int(x, 0) for x in sys.argv[1:]]
text = pe.sections
sec = [s for s in text if s.Name.rstrip(b"\x00") == b"il2cpp"]
if not sec:
    sec = [s for s in text if s.Characteristics & 0x20000000]
    print("sections:", [s.Name for s in sec])
start = sec[0].VirtualAddress
size = sec[0].Misc_VirtualSize
code = bytes(img[start:start + size])
hits = {}
for ins in md.disasm(code, base + start):
    rva = ins.address - base
    for op in ins.operands:
        if op.type == CS_OP_MEM:
            try:
                disp = op.mem.disp
            except Exception:
                continue
            if disp in targets:
                o = owner(rva)
                key = o if o else (rva, "?")
                hits.setdefault(key, []).append((rva, disp, ins.mnemonic + " " + ins.op_str))
for t in targets:
    print(f"=== disp {hex(t)} ===")
    for (o, lst) in sorted(hits.items()):
        fl = [x for x in lst if x[1] == t]
        if fl:
            print(f"  {o[1]} @0x{o[0]:X}  x{len(fl)}")
            for r, d, s in fl[:6]:
                print(f"      {r:08X}  {s}")
