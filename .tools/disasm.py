import pefile, capstone, sys
BASE = r"D:/Gemes/Game.Dev.Story"
pe = pefile.PE(BASE + "/GameAssembly.dll")
ib = pe.OPTIONAL_HEADER.ImageBase
img = pe.get_memory_mapped_image()
start = int(sys.argv[1], 0)
end = int(sys.argv[2], 0)
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
md.skipdata = True
code = bytes(img[start:end])
for ins in md.disasm(code, ib + start):
    print(f"{ins.address - ib:08X}  {ins.mnemonic:<7} {ins.op_str}")
