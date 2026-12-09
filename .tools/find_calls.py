import struct

import pefile

PATH = r"D:/Gemes/Game.Dev.Story/GameAssembly.dll"
pe = pefile.PE(PATH)
base = pe.OPTIONAL_HEADER.ImageBase
text = None
for s in pe.sections:
    name = s.Name.rstrip(b"\x00").decode("latin1")
    if name == ".text":
        text = s
        break
data = text.get_data()
va = base + text.VirtualAddress
print(f"imagebase=0x{base:x} text_va=0x{va:x} size={len(data)}")

targets = {"AddZyanru": 0x13D510, "AddNaiyo": 0x13B220, "AddHard": 0x138A30}
hits = {k: [] for k in targets}
for i in range(len(data) - 5):
    if data[i] != 0xE8:
        continue
    rel = struct.unpack_from("<i", data, i + 1)[0]
    absolute = va + i + 5 + rel
    for name, rva in targets.items():
        if absolute == base + rva:
            hits[name].append(va + i)
for k, v in hits.items():
    print(k, "calls:", len(v), "first:", [hex(x - base) for x in v[:10]])
