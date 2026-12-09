import re, pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32, CS_OP_IMM, CS_OP_MEM
BASE=r"D:/Gemes/Game.Dev.Story"
pe=pefile.PE(BASE+"/GameAssembly.dll"); base=pe.OPTIONAL_HEADER.ImageBase
img=pe.get_memory_mapped_image()
md=Cs(CS_ARCH_X86, CS_MODE_32); md.detail=True
fmap={}
for line in open(BASE+"/.tools/gf_fields.txt",encoding="utf-8"):
    m=re.search(r"(?:static|readonly|static readonly|readonly static)\s+([\w\[\]<>,\.]+)\s+(\w+);\s*//\s*(0x[0-9A-Fa-f]+)",line)
    if m: fmap[int(m.group(3),16)]=(m.group(2),m.group(1))
s,e=0x1C6410,0x1CE030
ins=list(md.disasm(bytes(img[base+s-base:base+e-base]),base+s))
res=[]
for i,insn in enumerate(ins):
    if insn.mnemonic=='call' and insn.operands and insn.operands[0].type==CS_OP_IMM and insn.operands[0].imm-base==0xACAB0:
        size=None
        for j in range(i-1,max(i-8,0),-1):
            o=ins[j]
            if o.mnemonic=='push' and o.operands and o.operands[0].type==CS_OP_IMM:
                v=o.operands[0].imm
                if 0<v<=0x4000: size=v; break
            if o.mnemonic=='push' and o.operands and o.operands[0].type==CS_OP_MEM: continue
        dest=None
        for k in range(i+1,min(i+30,len(ins))):
            o=ins[k]
            if o.mnemonic.startswith('mov') and len(o.operands)==2 and o.operands[0].type==CS_OP_MEM:
                m=o.operands[0].mem
                if m.base!=0 and m.index==0:
                    off=m.disp
                    if off in fmap and off>=0x100:
                        dest=(off,fmap[off]); break
            if o.mnemonic=='call' and o.operands and o.operands[0].type==CS_OP_IMM and o.operands[0].imm-base==0xACAB0:
                break
        if size is not None and dest:
            res.append((hex(insn.address-base),size,dest[0],dest[1][0],dest[1][1]))
seen=set()
for r in res:
    key=r[3]
    if key in seen: continue
    seen.add(key)
    print(f"{r[0]}  size={r[1]:<5} off={hex(r[2]):<6} {r[3]}  ({r[4]})")
