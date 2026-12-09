import re, bisect, sys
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
rva2name={}
for r,c,s in methods: rva2name.setdefault(r,f"{c}::{s}")
start=int(sys.argv[1],0); offs={int(x,0) for x in sys.argv[2:]}
i=bisect.bisect_right(rv,start)-1
assert rv[i]==start, f"not method start: {hex(rv[i])}"
end=methods[i+1][0] if i+1<len(methods) else start+0x8000
print(f"# {rva2name[start]} {hex(start)}..{hex(end)}")
code=bytes(img[start:end])
insns=list(md.disasm(code, base+start))
idx_by_off=[]
for j,ins in enumerate(insns):
    for op in ins.operands:
        if op.type==CS_OP_MEM and op.mem.disp in offs:
            idx_by_off.append((j,op.mem.disp))
print("# access count",len(idx_by_off))
shown=set()
for j,off in idx_by_off:
    a=max(0,j-30); b=min(len(insns),j+25)
    key=(a//10)
    if key in shown: 
        continue
    shown.add(key)
    print(f"\n### access {hex(off)} at {hex(insns[j].address-base)} (idx {j})")
    for ins in insns[a:b]:
        r=ins.address-base
        note=""
        if ins.mnemonic=="call" and ins.operands and ins.operands[0].type==CS_OP_IMM:
            t=ins.operands[0].imm-base
            nm=rva2name.get(t)
            note=" -> "+(nm[:70] if nm else hex(t))
        mark=">>" if r==insns[j].address-base else "  "
        print(f"{mark}{r:08X}  {ins.mnemonic:7s} {ins.op_str}{note}")
