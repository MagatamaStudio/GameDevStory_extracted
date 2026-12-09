import pefile, capstone, struct, bisect, re, json
BASE=r"D:/Gemes/Game.Dev.Story"
pe=pefile.PE(BASE+"/GameAssembly.dll"); base=pe.OPTIONAL_HEADER.ImageBase
img=pe.get_memory_mapped_image()
md=capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32); md.detail=True
# method boundaries
methods=[]
lines=open(BASE+"/.tools/il2cpp_out/dump.cs",encoding="utf-8").read().splitlines()
cur=None
for i,l in enumerate(lines):
    mclass=re.match(r'(?:public |internal |private |protected )?(?:sealed )?(?:abstract )?(?:class|struct) (\S+)',l.strip())
    if mclass: cur=mclass.group(1)
    m=re.match(r'\s*// RVA: 0x([0-9A-Fa-f]+)',l)
    if m and i+1<len(lines):
        methods.append((int(m.group(1),16),cur,lines[i+1].strip()))
methods.sort(); rv=[m[0] for m in methods]
def next_rva(r):
    i=bisect.bisect_right(rv,r)
    return methods[i][0] if i<len(methods) else r+0x4000
CCTOR=0x1C6410; END=next_rva(CCTOR)
print("end",hex(END))
code=bytes(img[base+CCTOR-base:base+END-base])
insns=list(md.disasm(code,base+CCTOR))
targets=[i for i,ins in enumerate(insns) if ins.mnemonic=='call' and ins.operands and ins.operands[0].type==2 and ins.operands[0].imm-base==0x61e8a0]
print("inits",len(targets))
out=[]
for k,t in enumerate(targets):
    out.append(f"##### init {k} at {insns[t].address-base:#x}")
    for ins in insns[max(0,t-8):t+9]:
        out.append(f"  {ins.address-base:#08x}  {ins.mnemonic} {ins.op_str}")
open(BASE+"/.tools/cctor_windows.txt","w",encoding="utf-8").write("\n".join(out))
