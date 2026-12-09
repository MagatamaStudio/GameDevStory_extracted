import pefile, capstone, bisect, re
BASE=r"D:/Gemes/Game.Dev.Story"
pe=pefile.PE(BASE+"/GameAssembly.dll"); base=pe.OPTIONAL_HEADER.ImageBase
img=pe.get_memory_mapped_image()
md=capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
iv=RVA=0
lines=open(BASE+"/.tools/il2cpp_out/dump.cs",encoding="utf-8").read().splitlines()
methods=[]
cur=None
for i,l in enumerate(lines):
    m=re.match(r'\s*// RVA: 0x([0-9A-Fa-f]+)',l)
    if m and i+1<len(lines):
        methods.append((int(m.group(1),16),lines[i+1].strip()))
methods.sort(); rv=[m[0] for m in methods]
def next_rva(r):
    i=bisect.bisect_right(rv,r); return methods[i][0] if i<len(methods) else r+0x4000
CCTOR=0x1C6410; END=next_rva(CCTOR)
code=bytes(img[base+CCTOR-base:base+END-base])
insns=list(md.disasm(code,base+CCTOR))
print("range",hex(CCTOR),hex(END),len(insns))
hits=[]
for i,ins in enumerate(insns):
    if "0x7b4" in ins.op_str:
        hits.append(i)
print("hits",len(hits))
for h in hits[:20]:
    for ins in insns[max(0,h-6):h+10]:
        print(f"{ins.address-base:#08x}  {ins.mnemonic} {ins.op_str}")
    print("----")
