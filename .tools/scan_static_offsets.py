import re, bisect, json, sys
import pefile, capstone
from capstone import CS_ARCH_X86, CS_MODE_32, CS_OP_IMM, CS_OP_MEM
BASE=r"D:/Gemes/Game.Dev.Story"
pe=pefile.PE(BASE+"/GameAssembly.dll"); base=pe.OPTIONAL_HEADER.ImageBase
img=pe.get_memory_mapped_image()
md=capstone.Cs(CS_ARCH_X86, CS_MODE_32); md.detail=True
lines=open(BASE+"/.tools/il2cpp_out/dump.cs",encoding="utf-8").read().splitlines()
methods=[]; cur=None
for i,l in enumerate(lines):
    mc=re.match(r"(?:public |internal |private |protected )?(?:sealed )?(?:abstract )?(?:static )?(?:class|struct) (\S+)",l.strip())
    if mc: cur=mc.group(1)
    m=re.match(r"\s*// RVA: 0x([0-9A-Fa-f]+)",l)
    if m and i+1<len(lines): methods.append((int(m.group(1),16),cur,lines[i+1].strip()))
methods=sorted(set(methods)); rv=[m[0] for m in methods]
offs={int(x,0) for x in sys.argv[1:]}
hits={}
for idx,(r,c,sig) in enumerate(methods):
    end=methods[idx+1][0] if idx+1<len(methods) else r+0x4000
    if end-r>0x20000: end=r+0x20000
    code=bytes(img[r:end])
    found=set()
    for ins in md.disasm(code, base+r):
        for op in ins.operands:
            if op.type==CS_OP_MEM and op.mem.disp in offs:
                found.add(op.mem.disp)
    if found:
        k=f"{c}::{sig}"
        hits.setdefault(k,set()).update(found)
for k,v in sorted(hits.items(), key=lambda kv:-len(kv[1])):
    print(f"{sorted(hex(x) for x in v)}  {k}")
