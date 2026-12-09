import pefile, capstone, sys
BASE=r"D:/Gemes/Game.Dev.Story"
pe=pefile.PE(BASE+"/GameAssembly.dll"); base=pe.OPTIONAL_HEADER.ImageBase
img=pe.get_memory_mapped_image()
md=capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
rva=int(sys.argv[1],16)
start=base+rva-0x40; end=base+rva+0x10
for ins in md.disasm(bytes(img[start-base:end-base]), start):
    print(f"{ins.address-base:#08x}  {ins.mnemonic} {ins.op_str}")
