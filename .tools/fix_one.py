import struct
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

PATH = r"D:/Gemes/Game.Dev.Story/GameAssembly.dll"
pe = pefile.PE(PATH); base = pe.OPTIONAL_HEADER.ImageBase
img = pe.get_memory_mapped_image()
md = Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True
call = base + 0x1b242b

for back in (200, 240, 256, 300, 320, 360, 400, 480, 512, 600, 700, 800):
    start = call - back
    code = bytes(img[start-base: call-base])
    insns = list(md.disasm(code, start))
    if not insns: continue
    last = insns[-1]
    end = last.address + last.size
    if end != call: continue
    pushes = [i for i in insns if i.mnemonic == "push"]
    print("offset", back, "insns", len(insns), "pushes", len(pushes))
    if len(pushes) >= 20:
        ps = pushes[-20:]
        for p in ps: print("   ", hex(p.address-base), p.mnemonic, p.op_str)
        break
