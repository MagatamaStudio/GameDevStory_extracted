import re, bisect
import pefile, capstone
from capstone import CS_ARCH_X86, CS_MODE_32, CS_OP_IMM, CS_OP_MEM, CS_OP_REG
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
methods.sort(); rv=[m[0] for m in methods]
pat=re.compile(rb"\x88[\x00-\xff][\x00-\xff]\x00\x00\x59")  # mov byte [reg+disp32=0x59], al
pat2=re.compile(rb"\xc6[\x00-\xff][\x00-\xff]\x00\x00\x59")
for idx,(r,c,sig) in enumerate(methods):
    end=methods[idx+1][0] if idx+1<len(methods) else r+0x4000
    if end-r>0x40000: end=r+0x40000
    code=bytes(img[r:end])
    if (b"\x00\x00\x59" not in code): continue
    has_cfg=False
    for ins in md.disasm(code, base+r):
        if ins.mnemonic=="mov" and len(ins.operands)==2 and ins.operands[0].type==CS_OP_MEM and (ins.operands[0].mem.disp&0xFFFFFFFF)==0x59:
            txt=f"{ins.address-base:08X} {ins.mnemonic} {ins.op_str}"
            print(f"{c}::{sig[:70]:70s} {txt}")
