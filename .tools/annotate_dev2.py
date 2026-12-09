import json, re, sys
import pefile, capstone
from capstone import CS_ARCH_X86, CS_MODE_32, CS_OP_IMM, CS_OP_MEM, CS_OP_REG
from capstone.x86 import X86_REG_EAX

BASE = r"D:/Gemes/Game.Dev.Story"
pe = pefile.PE(BASE + "/GameAssembly.dll"); base = pe.OPTIONAL_HEADER.ImageBase
img = pe.get_memory_mapped_image()
md = capstone.Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True

th = json.load(open(BASE + "/.tools/field_thunks.json"))
GETT = {int(k): int(v) for k, v in th["get"].items()}
SETT = {int(k): int(v) for k, v in th["set"].items()}

lines = open(BASE + "/.tools/il2cpp_out/dump.cs", encoding="utf-8").read().splitlines()
fields = {}
for l in lines:
    m = re.search(r"static (?:readonly )?(?:int|long|string|sbyte|short|JRandom|Font|Image)(?:\[\]|\s)*\s+(\w+); // 0x([0-9A-F]+)", l)
    if m and int(m.group(2), 16) not in fields:
        fields[int(m.group(2), 16)] = m.group(1)

methods = []; cur = None
for i, l in enumerate(lines):
    mc = re.match(r"(?:public |internal |private |protected )?(?:sealed )?(?:abstract )?(?:static )?class (\S+)", l.strip())
    if mc: cur = mc.group(1)
    m = re.match(r"\s*// RVA: 0x([0-9A-Fa-f]+)", l)
    if m and i + 1 < len(lines):
        methods.append((int(m.group(1), 16), cur, lines[i + 1].strip()))
methods.sort(); rva2name = {}
for r, c, sig in methods:
    rva2name.setdefault(r, f"{c}::{sig}")

HELP = {0x2000: "add", 0x2010: "add64", 0x2030: "mul", 0x2040: "mul64", 0x2060: "sub",
        0x2070: "sub64", 0x1084F0: "div64", 0x2160: "elemaddr", 0x2190: "getbyte",
        0x21C0: "get", 0x21F0: "getshort", 0x2340: "nullchk", 0x2380: "set",
        0x23A0: "setbyte", 0x23B0: "setshort", 0xACAB0: "newarr", 0xAD560: "debug_check",
        0x3D80: "static_fields"}

GF_GET = (0x2700, 0x3D70)
GF_SET = (0x3D70, 0x4700)

SET_ENTRY = {a - 6: disp for a, disp in SETT.items()}


def name_for(addr):
    t = addr
    if t in GETT and GF_GET[0] <= t <= GF_GET[1]:
        off = GETT[t]
        return f"get_{fields.get(off, 'f%03X' % off)}"
    if t in SET_ENTRY and GF_SET[0] <= t <= GF_SET[1] + 6:
        off = SET_ENTRY[t]
        return f"set_{fields.get(off, 'f%03X' % off)}"
    if t in SETT and GF_SET[0] <= t <= GF_SET[1]:
        off = SETT[t]
        return f"set_{fields.get(off, 'f%03X' % off)}"
    return None


REGS = ["eax", "ebx", "ecx", "edx", "esi", "edi", "ebp", "esp"]
WROTE0 = set("mov movzx movsx lea add sub xor and or imul dec inc neg not sar shl shr sal " \
             "adc sbb ror rol imul movsxd".split())
DIV = set("idiv div".split())


def mem_field(op):
    if op.type != CS_OP_MEM:
        return None
    b = op.mem.base
    if b == 0:
        return None
    name = REGS[b] if b < len(REGS) and b > 0 else None
    # capstone reg ids for x86: eax=19.. use ins.reg_name
    return None


start = int(sys.argv[1], 0); end = int(sys.argv[2], 0)
outpath = sys.argv[3] if len(sys.argv) > 3 else None
code = bytes(img[start:end])
out = []
known = set()  # registers holding GameForm static_fields base

for ins in md.disasm(code, base + start):
    rva = ins.address - base
    txt = f"{rva:08X}  {ins.mnemonic:8s} {ins.op_str}"
    notes = []

    def reg_name(rid):
        try:
            return ins.reg_name(rid)
        except Exception:
            return None

    # annotate memory operands
    for oi, op in enumerate(ins.operands):
        if op.type == CS_OP_MEM and op.mem.base:
            bn = reg_name(op.mem.base)
            disp = op.mem.disp
            if bn in known and disp in fields:
                fname = fields[disp]
                if oi == 0 and ins.mnemonic.startswith("mov"):
                    notes.append(f"{fname} =")
                else:
                    notes.append(fname)

    if ins.mnemonic == "call" and ins.operands and ins.operands[0].type == CS_OP_IMM:
        t = ins.operands[0].imm - base
        nm = name_for(t)
        note = nm or rva2name.get(t) or ""
        if t in HELP:
            note = (note + " " if note else "") + f"[{HELP[t]}]"
        if note:
            notes.append(note)

    if notes:
        txt += "    ; " + " | ".join(notes)

    # ---- update known registers ----
    m = ins.mnemonic
    if m == "call":
        known.discard("eax"); known.discard("ecx"); known.discard("edx")
        if ins.operands and ins.operands[0].type == CS_OP_IMM and ins.operands[0].imm - base == 0x3D80:
            known.add("eax")
    elif m in DIV:
        known.discard("eax"); known.discard("edx")
    elif m == "cdq":
        known.discard("edx")
    elif m == "pop":
        for op in ins.operands:
            if op.type == CS_OP_REG:
                rn = reg_name(op.reg)
                if rn: known.discard(rn)
    elif m in ("cmp", "test", "push", "jmp", "je", "jne", "jg", "jge", "jl", "jle",
               "ja", "jae", "jb", "jbe", "jz", "jnz", "jecxz", "ret", "nop"):
        pass
    else:
        # destination operand
        if ins.operands:
            op0 = ins.operands[0]
            if op0.type == CS_OP_REG:
                rn = reg_name(op0.reg)
                if rn:
                    if m == "mov" and ins.operands[1].type == CS_OP_REG and reg_name(ins.operands[1].reg) in known:
                        known.add(rn)
                    else:
                        known.discard(rn)
            elif op0.type == CS_OP_MEM:
                # store; does not change base reg, but memory value unknown—no tracking
                known.discard("eax") if False else None
    out.append(txt)

data = "\n".join(out)
if outpath:
    open(outpath, "w", encoding="utf-8").write(data)
    print("wrote", len(out), "insns ->", outpath)
else:
    print(data)
