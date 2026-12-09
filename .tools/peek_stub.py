import sys, pefile, capstone
from capstone import CS_ARCH_X86, CS_MODE_32
BASE=r"D:/Gemes/Game.Dev.Story"
pe=pefile.PE(BASE+"/GameAssembly.dll"); base=pe.OPTIONAL_HEADER.ImageBase
img=pe.get_memory_mapped_image()
md=capstone.Cs(CS_ARCH_X86, CS_MODE_32)
for a in sys.argv[1:]:
    s=int(a,0)
    print(f"==== {hex(s)}")
    for ins in md.disasm(bytes(img[s:s+0x60]), base+s):
        print(f"{ins.address-base:08X}  {ins.mnemonic:8s} {ins.op_str}")
