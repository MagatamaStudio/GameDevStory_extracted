import re, json, sys
import pefile, capstone
from capstone import CS_ARCH_X86, CS_MODE_32, CS_OP_IMM, CS_OP_MEM, CS_OP_REG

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
        return f'STR "{v[:60]}"'
    if s in slots:
        return slots[s].split(".")[-1][:40]
    return f"slot_{s:X}"

STATIC_BLOCKS = {
    0x1096E90: "GameForm", 0x1096E9C: "AppData", 0x10990F8: "Config",
    0x1098644: "Storage", 0x10984EC: "RecordStore", 0x1096EA8: "MyConfig",
}
GF = {
    0x19C: "TimeHour?", 0x568: "?", 0x724: "GameMax", 0x728: "GameIndex", 0x72C: "GameBestListGame",
    0x738: "GameEnabled", 0x73C: "GameSyukka", 0x740: "GameSeisaku", 0x744: "GameUriage",
    0x748: "GameHanbai", 0x74C: "GameCrossTen", 0x750: "GameNinki",
    0x768: "GameDay", 0x76C: "GameTopChart", 0x784: "GamePara", 0x788: "HanbaiGame", 0x78C: "HanbaiTime",
    0x790: "HanbaiBonus", 0x794: "HanbaiLong", 0x798: "HanbaiMaxLong",
    0x79C: "HanbaiNinkiLong", 0x7A0: "HanbaiWeekly", 0x7A4: "HanbaiChart",
    0x7A8: "HanbaiEvent",
}
def rn(ins, reg):
    return ins.reg_name(reg) or "?"

def field_label(block, off):
    if block == "GameForm":
        nm = GF.get(off)
        return f"GameForm.{nm}" if nm else f"GameForm+{off:#x}"
    return f"{block}+{off:#x}"

def run(start, end, label):
    code = bytes(img[base + start - base: base + end - base])
    out = []
    sym = {}
    insns = list(md.disasm(code, base + start))
    i = 0
    stack = []
    while i < len(insns):
        ins = insns[i]; rva = ins.address - base
        mn = ins.mnemonic; ops = ins.operands
        # detect boilerplate start; skip to static-block load
        if (mn == "test" and len(ops) == 2 and ops[0].type == CS_OP_MEM and ops[0].mem.disp == 0xbb
                and ops[1].type == CS_OP_IMM and ops[1].imm == 2):
            j = i + 1
            while j < len(insns) and j < i + 14:
                if insns[j].mnemonic == "mov" and insns[j].operands[1].type == CS_OP_MEM and insns[j].operands[1].mem.disp == 0x5C:
                    break
                j += 1
            if j < len(insns) and len(insns[j].operands) > 1 and insns[j].operands[1].type == CS_OP_MEM and insns[j].operands[1].mem.disp == 0x5C:
                i = j  # process the static block load next
                continue
        if mn == "mov" and len(ops) == 2 and ops[0].type == CS_OP_REG:
            d, s = ops[0], ops[1]; dn = rn(ins, d.reg)
            if s.type == CS_OP_MEM and s.mem.base == 0 and s.mem.index == 0:
                sa = s.mem.disp - base
                if sa in STATIC_BLOCKS:
                    sym[dn] = "S:" + STATIC_BLOCKS[sa]
                    out.append(f"{rva:08X}  {dn} = &{STATIC_BLOCKS[sa]}.static")
                    i += 1; continue
                out.append(f"{rva:08X}  {dn} = {slot_note(sa)}")
                sym.pop(dn, None)
                i += 1; continue
            if s.type == CS_OP_MEM and s.mem.base != 0 and s.mem.disp == 0x5C:
                b = sym.get(rn(ins, s.mem.base), "") or ""
                if b.startswith("S:"):
                    sym[dn] = b[2:]
                    out.append(f"{rva:08X}  {dn} = &{b[2:]}  (static block)")
                    i += 1; continue
            if s.type == CS_OP_MEM and s.mem.base != 0:
                b = sym.get(rn(ins, s.mem.base), "")
                if b and not b.startswith("FIELD:"):
                    off = s.mem.disp & 0xFFFFFFFF
                    fl = field_label(b, off)
                    sym[dn] = "FIELD:" + fl
                    out.append(f"{rva:08X}  {dn} = {fl}")
                    i += 1; continue
            if s.type == CS_OP_REG:
                b = sym.get(rn(ins, s.reg))
                if b and b.startswith("FIELD:"):
                    sym[dn] = b
                    out.append(f"{rva:08X}  {dn} = {b[6:]}")
                    i += 1; continue
                sym[dn] = None
        if mn == "cmp" and len(ops) == 2:
            note = ""
            if ops[0].type == CS_OP_MEM and ops[0].mem.base != 0:
                b = sym.get(rn(ins, ops[0].mem.base))
                if b and not b.startswith("FIELD:"):
                    note = "   ; " + field_label(b, ops[0].mem.disp & 0xFFFFFFFF)
            out.append(f"{rva:08X}  cmp {ins.op_str}{note}")
            i += 1; continue
        if mn == "push" and len(ops) == 1:
            op = ops[0]
            if op.type == CS_OP_REG:
                s2 = sym.get(rn(ins, op.reg))
                v = (s2[6:] if s2 and s2.startswith("FIELD:") else (s2 if s2 else rn(ins, op.reg)))
            elif op.type == CS_OP_IMM:
                v = hex(op.imm) if op.imm > 9 else str(op.imm)
            elif op.type == CS_OP_MEM:
                if op.mem.base != 0:
                    b2 = rn(ins, op.mem.base)
                    s2 = sym.get(b2)
                    off = op.mem.disp & 0xFFFFFFFF
                    if s2 and not s2.startswith("FIELD:"):
                        v = field_label(s2[2:] if s2.startswith("S:") else s2, off)
                    elif rn(ins, op.mem.base) == "ebp":
                        v = f"local[{op.mem.disp:+#x}]"
                    else:
                        v = f"[{b2}{op.mem.disp:+#x}]"
                else:
                    sa = op.mem.disp - base
                    v = slot_note(sa) if op.mem.index == 0 else "?"
            else:
                v = "?"
            stack.append(v)
            out.append(f"{rva:08X}  push {v}")
            i += 1; continue
        if mn == "call":
            tgt = ops[0].imm - base if ops[0].type == CS_OP_IMM else 0
            nm = rva2name.get(tgt)
            s3 = sym.get("ecx"); this = None
            if s3:
                this = s3[6:] if s3.startswith("FIELD:") else (s3[2:] if s3.startswith("S:") else s3)
            if tgt == 0x21C0:
                idx = stack[-1] if stack else "?"
                out.append(f"{rva:08X}  >> {this}[{idx}]")
            elif tgt == 0x2380:
                idx = stack[-1] if stack else "?"; val = stack[-2] if len(stack) > 1 else "?"
                out.append(f"{rva:08X}  >> {this}[{idx}] = {val}")
            else:
                out.append(f"{rva:08X}  call {nm or hex(tgt)}({', '.join(reversed(stack[-7:]))})")
            stack = []; sym.pop("eax", None)
            i += 1; continue
        if mn.startswith("j"):
            tgt = ops[0].imm - base if ops and ops[0].type == CS_OP_IMM else None
            out.append(f"{rva:08X}  {mn} {hex(tgt) if tgt is not None else ins.op_str}")
            i += 1; continue
        if mn == "add" and ops[0].type == CS_OP_REG and rn(ins, ops[0].reg) == "esp":
            stack = []
            i += 1; continue
        if mn == "xor" and len(ops) == 2 and ops[0].type == CS_OP_REG and ops[1].type == CS_OP_REG and ops[0].reg == ops[1].reg:
            sym.pop(rn(ins, ops[0].reg), None)
        txt = f"{rva:08X}  {mn:8s} {ins.op_str}"
        note = ""
        for op in ops:
            if op.type == CS_OP_MEM and op.mem.base == 0 and op.mem.index == 0:
                sa = op.mem.disp - base
                note += f"   [{hex(sa)}: {slot_note(sa)}]"
        if note:
            txt += "    ; " + note
        out.append(txt)
        i += 1
    return f"==== {label} RVA {hex(start)}..{hex(end)}\n" + "\n".join(out)

outfile = BASE + "/.tools/logic_dump.txt"
res = []
for a in sys.argv[1:]:
    lab, rng = a.split("=", 1)
    s, e = [int(x, 0) for x in rng.split("..")]
    res.append(run(s, e, lab))
open(outfile, "w", encoding="utf-8").write("\n\n".join(res))
print("wrote", outfile)
