import json, re, sys
import pefile, capstone
from capstone import CS_ARCH_X86, CS_MODE_32, CS_OP_IMM, CS_OP_MEM, CS_OP_REG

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
TYPEINFO = 0x11096E90


def name_for(addr):
    t = addr
    if t in GETT and GF_GET[0] <= t <= GF_GET[1]:
        return f"get_{fields.get(GETT[t], 'f%03X' % GETT[t])}"
    if t in SET_ENTRY and GF_SET[0] <= t <= GF_SET[1] + 6:
        return f"set_{fields.get(SET_ENTRY[t], 'f%03X' % SET_ENTRY[t])}"
    if t in SETT and GF_SET[0] <= t <= GF_SET[1]:
        return f"set_{fields.get(SETT[t], 'f%03X' % SETT[t])}"
    return None


start = int(sys.argv[1], 0); end = int(sys.argv[2], 0)
outpath = sys.argv[3] if len(sys.argv) > 3 else None
code = bytes(img[start:end])
out = []
ti = set()      # regs holding TypeInfo pointer
sf = set()      # regs holding static-fields base

for ins in md.disasm(code, base + start):
    rva = ins.address - base
    txt = f"{rva:08X}  {ins.mnemonic:8s} {ins.op_str}"
    notes = []

    def rn(rid):
        try: return ins.reg_name(rid)
        except Exception: return None

    for oi, op in enumerate(ins.operands):
        if op.type == CS_OP_MEM and op.mem.base:
            bn = rn(op.mem.base)
            disp = op.mem.disp
            if bn in sf and disp in fields:
                fname = fields[disp]
                if oi == 0 and ins.mnemonic in ("mov", "movzx", "movsx"):
                    notes.append(f"{fname} =")
                else:
                    notes.append(fname)
            elif bn in ti and disp == 0x5C:
                notes.append("static_fields_base")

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

    m = ins.mnemonic
    ops = ins.operands
    if m == "call":
        ti.clear(); sf.clear()
        if ops and ops[0].type == CS_OP_IMM and ops[0].imm - base == 0x3D80:
            sf.add("eax")
    elif m in ("idiv", "div"):
        ti.discard("eax"); ti.discard("edx"); sf.discard("eax"); sf.discard("edx")
    elif m == "cdq":
        ti.discard("edx"); sf.discard("edx")
    elif m in ("cmp", "test", "push", "jmp", "je", "jne", "jg", "jge", "jl", "jle",
               "ja", "jae", "jb", "jbe", "jz", "jnz", "jecxz", "ret", "nop", "inc", "dec"):
        pass
    else:
        if not ops:
            pass
        else:
            op0 = ops[0]
            if op0.type == CS_OP_REG:
                dst = rn(op0.reg)
                src = ops[1] if len(ops) > 1 else None
                new_ti = new_sf = False
                if m == "mov" and src is not None:
                    if src.type == CS_OP_REG:
                        s = rn(src.reg)
                        if s in ti: new_ti = True
                        if s in sf: new_sf = True
                    elif src.type == CS_OP_MEM:
                        bn = rn(src.mem.base) if src.mem.base else None
                        if src.mem.base == 0 and src.mem.disp == TYPEINFO:
                            new_ti = True
                        elif bn in ti and src.mem.disp == 0x5C:
                            new_sf = True
                if dst:
                    if new_ti: ti.add(dst)
                    else: ti.discard(dst)
                    if new_sf: sf.add(dst)
                    else: sf.discard(dst)
            else:
                # memory store: base unchanged, taint of stored value unknown
                pass
    out.append(txt)

data = "\n".join(out)
if outpath:
    open(outpath, "w", encoding="utf-8").write(data)
    print("wrote", len(out), "insns ->", outpath)
else:
    print(data)
