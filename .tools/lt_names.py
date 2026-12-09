import struct, json, re
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32, CS_OP_IMM, CS_OP_MEM

PATH = r"D:/Gemes/Game.Dev.Story/GameAssembly.dll"
pe = pefile.PE(PATH)
base = pe.OPTIONAL_HEADER.ImageBase
img = pe.get_memory_mapped_image()
sec = next(s for s in pe.sections if s.Name.rstrip(b"\x00") == b"il2cpp")
va = base + sec.VirtualAddress
data = sec.get_data()

# literal map
lits = {}
for e in json.load(open(r"D:/Gemes/Game.Dev.Story/.tools/il2cpp_out/stringliteral.json", encoding="utf-8")):
    lits[int(e["address"],16)] = e["value"]

LT = base + 0x1DB510

def dis(start_va, end_va):
    code = bytes(img[start_va-base:end_va-base])
    md = Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True
    return list(md.disasm(code, start_va))

# find target call sites again
TARGETS = {"AddZyanru":0x13D510, "AddNaiyo":0x13B220, "AddHard":0x138A30}
sites = {k: [] for k in TARGETS}
for i in range(len(data)-5):
    if data[i] != 0xE8: continue
    rel = struct.unpack_from("<i", data, i+1)[0]
    tgt = va + i + 5 + rel
    for k, rva in TARGETS.items():
        if tgt == base + rva:
            sites[k].append(va+i)

out=[]
for k in TARGETS:
    out.append(f"## {k}: {len(sites[k])} sites")
    for call in sites[k]:
        insns = dis(call-260, call-1)
        name=None; name_src=None
        # walk backwards for call LT
        for j in range(len(insns)-1, -1, -1):
            ins = insns[j]
            if ins.mnemonic == "call" and ins.operands and ins.operands[0].type==CS_OP_IMM and ins.operands[0].imm == LT:
                # find preceding push in up to 6 insns before
                for t in range(j-1, max(j-7,-1), -1):
                    p = insns[t]
                    if p.mnemonic == "push":
                        op=p.operands[0]
                        if op.type==CS_OP_MEM:
                            m=op.mem
                            addr = m.disp
                            if m.base==0 and m.index==0:
                                name = lits.get(addr - base, None)
                                name_src=f"[{addr:#x}]"
                        elif op.type==CS_OP_IMM:
                            name_src=f"imm {op.imm:#x}"
                        else:
                            name_src=f"{p.op_str}"
                        break
                break
        out.append(f"  {call-base:#x}\t{name_src}\t{name!r}")

open("lt_names.txt","w",encoding="utf-8").write("\n".join(out))
print("\n".join(out[:40]))
