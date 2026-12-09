import pefile, capstone, sys
BASE = r"D:/Gemes/Game.Dev.Story"
pe = pefile.PE(BASE + "/GameAssembly.dll")
ib = pe.OPTIONAL_HEADER.ImageBase
img = pe.get_memory_mapped_image()
start = int(sys.argv[1], 0)
n = int(sys.argv[2]) if len(sys.argv) > 2 else 40
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
md.skipdata = True
code = bytes(img[start:start + 0x600])
i = 0
for ins in md.disasm(code, ib + start):
    print(f"{ins.address - ib:08X}  {ins.mnemonic:<7} {ins.op_str}")
    i += 1
    if i >= n:
        break
