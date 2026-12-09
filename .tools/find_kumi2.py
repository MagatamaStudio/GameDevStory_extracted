import pefile, capstone
BASE=r"D:/Gemes/Game.Dev.Story"
pe=pefile.PE(BASE+"/GameAssembly.dll"); base=pe.OPTIONAL_HEADER.ImageBase
img=pe.get_memory_mapped_image()
md=capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
for s in pe.sections:
    name=s.Name.rstrip(b'\0').decode(errors='replace')
    if not (s.Characteristics & 0x20000000):
        continue
    a=s.VirtualAddress; n=s.Misc_VirtualSize
    code=bytes(img[a:a+n])
    insns=list(md.disasm(code,base+a))
    for i,ins in enumerate(insns):
        if '0x7b4' in ins.op_str:
            print("===",name,hex(ins.address-base))
            for x in insns[max(0,i-8):i+6]:
                print(f"  {x.address-base:#08x}  {x.mnemonic} {x.op_str}")
