import re, json, sys
import pefile, capstone
from capstone import CS_ARCH_X86, CS_MODE_32, CS_OP_IMM, CS_OP_MEM

BASE = r"D:/Gemes/Game.Dev.Story"
pe = pefile.PE(BASE + "/GameAssembly.dll"); base = pe.OPTIONAL_HEADER.ImageBase
img = pe.get_memory_mapped_image()
md = capstone.Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True

lines = open(BASE + "/.tools/il2cpp_out/dump.cs", encoding="utf-8").read().splitlines()
methods = []
cur = None
for i, l in enumerate(lines):
    mc = re.match(r"(?:public |internal |private |protected )?(?:sealed )?(?:abstract )?(?:static )?(?:class|struct) (\S+)", l.strip())
    if mc: cur = mc.group(1)
    m = re.match(r"\s*// RVA: 0x([0-9A-Fa-f]+)", l)
    if m and i + 1 < len(lines):
        methods.append((int(m.group(1), 16), cur, lines[i + 1].strip()))
methods.sort()
rva2name = {}
for r, c, sig in methods:
    rva2name.setdefault(r, f"{c}::{sig}")

lit = {int(e["address"], 16): e["value"] for e in json.load(open(BASE + "/.tools/il2cpp_out/stringliteral.json", encoding="utf-8"))}
script = json.load(open(BASE + "/.tools/Il2CppDumper/script.json", encoding="utf-8"))
slots = {e["Address"]: e["Name"] for e in script.get("ScriptMetadata", [])}
for e in script.get("ScriptString", []):
    lit.setdefault(e["Address"], e["Value"])

def slot_note(s):
    if s in lit:
        v = lit[s].replace("\n", "\\n")
        return f'STR "{v[:80]}"'
    if s in slots:
        return slots[s].split(".")[-1][:40]
    return f"slot_{s:X}"

STATIC_BLOCKS = {
    0x11096E90: ("GameForm", 0x5C),
    0x11096E9C: ("AppData", 0x5C),
    0x110990F8: ("Config", 0x5C),
    0x11098644: ("Storage", 0x5C),
    0x110984EC: ("RecordStore", 0x5C),
}
# GameForm field offsets
GF = {
    0x19C: "TimeHour?", 0x568: "?", 0x728: "list?",
    0x738: "?", 0x73C: "GameSyukka", 0x740: "?", 0x744: "GameUriage",
    0x748: "GameHanbai", 0x74C: "GameCrossTen", 0x750: "GameNinki",
    0x768: "?", 0x76C: "?", 0x784: "?", 0x788: "?", 0x78C: "?",
    0x790: "HanbaiBonus", 0x794: "HanbaiLong", 0x798: "HanbaiMaxLong",
    0x79C: "HanbaiNinkiLong", 0x7A0: "HanbaiWeekly", 0x7A4: "HanbaiChart",
    0x7A8: "HanbaiEvent",
}
REG = {1: "eax", 2: "ecx", 4: "edx", 8: "ebx", 16: "esp", 32: "ebp", 64: "esi", 128: "edi"}

def run(start, end, label):
    code = bytes(img[base + start - base: base + end - base])
    out = []
    last_static = None  # (block_name, reg_name) when reg holds static block
    for ins in md.disasm(code, base + start):
        rva = ins.address - base
        txt = f"{rva:08X}  {ins.mnemonic:8s} {ins.op_str}"
        note = ""
        if ins.mnemonic == "call" and ins.operands and ins.operands[0].type == CS_OP_IMM:
            t = ins.operands[0].imm - base
            nm = rva2name.get(t)
            note = "-> " + (nm[:100] if nm else hex(t))
        # detect load of static block pointer
        if ins.mnemonic == "mov" and len(ins.operands) == 2:
            d, s = ins.operands[0], ins.operands[1]
            # mov reg, dword ptr [TypeInfo]
            if d.type == 3 and s.type == CS_OP_MEM and s.mem.base == 0 and s.mem.index == 0:
                sa = s.mem.disp - base
                if sa in STATIC_BLOCKS:
                    last_static = (STATIC_BLOCKS[sa][0], REG.get(d.reg, "?"))
            # mov reg, dword ptr [reg2 + 0x5c]
            if s.type == CS_OP_MEM and s.mem.base != 0 and s.mem.disp == 0x5C and last_static and REG.get(s.mem.base) == last_static[1]:
                last_static = (last_static[0], REG.get(d.reg, "?"))
        for op in ins.operands:
            if op.type == CS_OP_MEM and op.mem.base == 0 and op.mem.index == 0:
                s = op.mem.disp - base
                note += f"   [{hex(s)}: {slot_note(s)}]"
            elif op.type == CS_OP_MEM and op.mem.base != 0 and last_static and REG.get(op.mem.base) == last_static[1]:
                off = op.mem.disp & 0xFFFFFFFF
                if last_static[0] == "GameForm" and off in GF:
                    note += f"   [{last_static[0]}+{off:#x}={GF[off]}]"
        if note:
            txt += "    ; " + note
        out.append(txt)
    return f"==== {label} RVA {hex(start)}..{hex(end)} ({len(out)} insns)\n" + "\n".join(out)

res = []
args = sys.argv[1:]
outfile = BASE + "/.tools/region_dump.txt"
for a in args:
    lab, rng = a.split("=", 1)
    s, e = [int(x, 0) for x in rng.split("..")]
    res.append(run(s, e, lab))
open(outfile, "w", encoding="utf-8").write("\n\n".join(res))
print("wrote", outfile, sum(len(x) for x in res))
