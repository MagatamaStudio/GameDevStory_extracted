import struct

import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32, CS_OP_IMM, CS_OP_REG, CS_OP_MEM

PATH = r"D:/Gemes/Game.Dev.Story/GameAssembly.dll"
pe = pefile.PE(PATH)
base = pe.OPTIONAL_HEADER.ImageBase
img = pe.get_memory_mapped_image()

sec = next(s for s in pe.sections if s.Name.rstrip(b"\x00") == b"il2cpp")
data = sec.get_data()
va = base + sec.VirtualAddress

TARGETS = {
    "AddZyanru": (0x13D510, 11),
    "AddNaiyo": (0x13B220, 12),
    "AddHard": (0x138A30, 18),
}
sites = {k: [] for k in TARGETS}
for i in range(len(data) - 5):
    if data[i] != 0xE8:
        continue
    rel = struct.unpack_from("<i", data, i + 1)[0]
    tgt = va + i + 5 + rel
    for k, (rva, n) in TARGETS.items():
        if tgt == base + rva:
            sites[k].append(va + i)

md = Cs(CS_ARCH_X86, CS_MODE_32)
md.detail = True

def pushes_before(call_va, count):
    start = call_va - 400
    code = bytes(img[start - base: call_va - base])
    pushes = []
    for insn in md.disasm(code, start):
        if insn.mnemonic == "push":
            pushes.append(insn)
    return pushes[-count:] if len(pushes) >= count else pushes

def operand_value(insn):
    op = insn.operands[0]
    if op.type == CS_OP_IMM:
        return ("imm", op.imm)
    if op.type == CS_OP_REG:
        return ("reg", insn.reg_name(op.reg))
    if op.type == CS_OP_MEM:
        return ("mem", insn.op_str)
    return ("?", insn.op_str)

out = []
for k, (rva, nargs) in TARGETS.items():
    out.append(f"## {k}: {len(sites[k])} sites")
    for call in sites[k]:
        count = nargs + 2  # this + args + methodinfo
        ps = pushes_before(call, count)
        vals = [operand_value(p) for p in ps][::-1]
        if len(vals) != count:
            out.append(f"  site {call-base:#x}: only {len(vals)} pushes")
            continue
        this_p, params, mi = vals[0], vals[1:1+nargs], vals[-1]
        parts = []
        for v in params:
            parts.append(str(v[1]) if v[0] == "imm" else f"{v[0]}:{v[1]}")
        out.append(f"  site {call-base:#x} | " + " | ".join(parts) + f" | this={this_p[1]} mi={mi[1]}")

open(r"D:/Gemes/Game.Dev.Story/.tools/table_args.txt", "w", encoding="utf-8").write("\n".join(out))
print("written", len(out))
