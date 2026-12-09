import pefile, capstone, sys
BASE=r"D:/Gemes/Game.Dev.Story"
pe=pefile.PE(BASE+"/GameAssembly.dll"); base=pe.OPTIONAL_HEADER.ImageBase
img=pe.get_memory_mapped_image()
md=capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
call=int(sys.argv[1],16)
start=base+0x1AC980
code=bytes(img[start-base:call-base+1])
insns=list(md.disasm(code,start))
# last 70
for ins in insns[-70:]:
    print(f"{ins.address-base:#08x}  {ins.mnemonic} {ins.op_str}")
