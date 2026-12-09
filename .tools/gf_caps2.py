import re, pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32, CS_OP_IMM, CS_OP_MEM
BASE=r"D:/Gemes/Game.Dev.Story"
pe=pefile.PE(BASE+"/GameAssembly.dll"); base=pe.OPTIONAL_HEADER.ImageBase
img=pe.get_memory_mapped_image()
md=Cs(CS_ARCH_X86, CS_MODE_32); md.detail=True
fmap={}
for line in open(BASE+"/.tools/gf_fields.txt",encoding="utf-8"):
    m=re.search(r"(\w+)\s*;\s*//\s*(0x[0-9A-Fa-f]+)",line)
    if m: fmap[int(m.group(2),16)]=line.split(';')[0].strip()
s,e=0x1C6410,0x1CE030
ins=list(md.disasm(bytes(img[base+s-base:base+e-base]),base+s))
def is_push(o):
    return o.mnemonic=='push' and o.operands
for i,insn in enumerate(ins):
    if insn.mnemonic=='call' and insn.operands and insn.operands[0].type==CS_OP_IMM and insn.operands[0].imm-base==0xACAB0:
        pushes=[]
        for j in range(i-1,max(i-12,0),-1):
            if is_push(ins[j]):
                pushes.append(ins[j])
                if len(pushes)==2: break
        if len(pushes)<2: continue
        typ=pushes[0].operands[0]; sizep=pushes[1].operands[0]
        if not (typ.type==CS_OP_MEM and sizep.type==CS_OP_IMM): continue
        size=sizep.imm
        if not (0<size<=0x10000): continue
        # find first store of eax to a static field offset after the call
        dest=None
        for k in range(i+1,min(i+40,len(ins))):
            o=ins[k]
            if o.mnemonic.startswith('mov') and len(o.operands)==2 and o.operands[0].type==CS_OP_MEM and o.operands[1].type==0 and o.operands[1].reg in (8,):
                pass
            if o.mnemonic.startswith('mov') and len(o.operands)==2 and o.operands[0].type==CS_OP_MEM:
                m=o.operands[0].mem
                if m.base!=0 and m.index==0 and m.disp in fmap and m.disp>=0x100:
                    dest=(m.disp,fmap[m.disp]); break
        if dest:
            print(f"{hex(insn.address-base)}  size={size:<5} off={hex(dest[0]):<6} {dest[1]}")
