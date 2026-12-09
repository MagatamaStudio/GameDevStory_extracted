import struct

import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

PATH = r"D:/Gemes/Game.Dev.Story/GameAssembly.dll"
pe = pefile.PE(PATH)
base = pe.OPTIONAL_HEADER.ImageBase

sec = None
for s in pe.sections:
    if s.Name.rstrip(b"\x00") == b"il2cpp":
        sec = s
        break
data = sec.get_data()
va = base + sec.VirtualAddress

targets = {"AddZyanru": 0x13D510, "AddNaiyo": 0x13B220, "AddHard": 0x138A30}
sites = {k: [] for k in targets}
for i in range(len(data) - 5):
    if data[i] != 0xE8:
        continue
    rel = struct.unpack_from("<i", data, i + 1)[0]
    tgt = va + i + 5 + rel
    for k, rva in targets.items():
        if tgt == base + rva:
            sites[k].append(va + i)

md = Cs(CS_ARCH_X86, CS_MODE_32)
out = []
for k, addrs in sites.items():
    out.append(f"\n########## {k} call sites: {len(addrs)} ##########")
    out.append("RVAs: " + ", ".join(hex(a - base) for a in addrs))
    for a in addrs[:4]:
        start = a - 180
        out.append(f"\n--- window before call @ RVA {a-base:#x} ---")
        for insn in md.disasm(bytes(pe.get_memory_mapped_image()[start-base: a-base+5]), start):
            mark = "  <== CALL" if insn.address == a else ""
            out.append(f"{insn.address-base:08x}  {insn.mnemonic:8s} {insn.op_str}{mark}")

open(r"D:/Gemes/Game.Dev.Story/.tools/call_windows.txt", "w", encoding="utf-8").write("\n".join(out))
print("written", len(out), "lines")
