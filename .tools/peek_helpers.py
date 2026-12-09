import pefile, capstone
BASE=r"D:/Gemes/Game.Dev.Story"
pe=pefile.PE(BASE+"/GameAssembly.dll"); base=pe.OPTIONAL_HEADER.ImageBase
img=pe.get_memory_mapped_image()
md=capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
for rva in (0x20b0,0x21c0,0x2380):
    print(f"=== {rva:#x}")
    start=base+rva
    for ins in md.disasm(bytes(img[start-base:start-base+48]), start):
        print(f"  {ins.address-base:#08x}  {ins.mnemonic} {ins.op_str}")
