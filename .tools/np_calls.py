import re, struct, collections
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

BASE=r"D:/Gemes/Game.Dev.Story"
# RVA -> name map, track current class
rva2name={}
cur_class=None
lines=open(BASE+"/.tools/il2cpp_out/dump.cs",encoding="utf-8").read().splitlines()
for i,l in enumerate(lines):
    m=re.match(r'(?:public |internal |private |protected )?(?:sealed )?(?:abstract )?(?:class|struct) (\S+)', l.strip())
    if m:
        cur_class=m.group(1)
    m=re.match(r'\s*// RVA: 0x([0-9A-Fa-f]+)', l)
    if m and i+1 < len(lines):
        rva=int(m.group(1),16)
        sig=lines[i+1].strip()
        rva2name.setdefault(rva, f"{cur_class}::{sig}")

pe=pefile.PE(BASE+"/GameAssembly.dll")
base=pe.OPTIONAL_HEADER.ImageBase
img=pe.get_memory_mapped_image()
sec=next(s for s in pe.sections if s.Name.rstrip(b"\x00")==b"il2cpp")
va=base+sec.VirtualAddress
data=sec.get_data()
md=Cs(CS_ARCH_X86,CS_MODE_32); md.detail=True

def calls_in(start_rva, end_rva):
    start=base+start_rva; end=base+end_rva
    code=bytes(img[start-base:end-base])
    out=collections.Counter()
    for ins in md.disasm(code,start):
        if ins.mnemonic=="call" and ins.operands and ins.operands[0].type==2:  # IMM
            tgt=ins.operands[0].imm
            out[tgt-base]+=1
    return out

# locate GameForm.NewGamePara
rva=0x1AC980
# find next GameForm method RVA greater than it
gf=set()
inc=False
for l in lines:
    if 'class GameForm ' in l: inc=True
    elif inc and re.match(r'}\s*$',l): inc=False
    elif inc:
        m=re.match(r'\s*// RVA: 0x([0-9A-Fa-f]+)',l)
        if m: gf.add(int(m.group(1),16))
nxt=min(r for r in gf if r>rva)
print("next method rva",hex(nxt), rva2name.get(nxt))
c=calls_in(rva,nxt)
for t,n in sorted(c.items()):
    key=t
    # find nearest name <= t (some methods might be at exact)
    nm=rva2name.get(key) or rva2name.get(key-0) or ""
    print(f"{t:#08x} x{n}  {nm}")
