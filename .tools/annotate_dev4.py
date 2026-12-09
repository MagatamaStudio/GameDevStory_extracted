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
arrays = set()
for l in lines:
    m = re.search(r"static (?:readonly )?(int|long|string|sbyte|short|JRandom|Font|Image)(\[\])*\s+(\w+); // 0x([0-9A-F]+)", l)
    if m and int(m.group(4), 16) not in fields:
        fields[int(m.group(4), 16)] = m.group(3)
        if m.group(2):
            arrays.add(m.group(3))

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

GET_ARRAY = {}
for a, off in GETT.items():
    if GF_GET[0] <= a <= GF_GET[1] and fields.get(off) in arrays:
        GET_ARRAY[a] = fields[off]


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
ti = set(); sf = set()
reg_id = {}     # reg -> array identity
slot_id = {}    # ebp offset -> array identity
slot_sf = set() # ebp slots holding static-fields base


def slot_key(op):
    if op.type == CS_OP_MEM and op.mem.base and (op.mem.base == 5 or True):
        return None
    return None


for ins in md.disasm(code, base + start):
    rva = ins.address - base
    txt = f"{rva:08X}  {ins.mnemonic:8s} {ins.op_str}"
    notes = []

    def rn(rid):
        try: return ins.reg_name(rid)
        except Exception: return None

    ops = ins.operands

    def ident_of(op):
        if op.type == CS_OP_REG:
            return reg_id.get(rn(op.reg))
        if op.type == CS_OP_MEM and rn(op.mem.base) == "ebp":
            return slot_id.get(op.mem.disp)
        return None

    for oi, op in enumerate(ops):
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

    if ins.mnemonic == "call" and ops and ops[0].type == CS_OP_IMM:
        t = ops[0].imm - base
        nm = name_for(t)
        note = nm or rva2name.get(t) or ""
        if t in HELP:
            note = (note + " " if note else "") + f"[{HELP[t]}]"
        if t == 0x2380:  # set(array, index, value)
            aid = reg_id.get("ecx")
            if aid:
                note += f"  {aid}[idx]=val"
        if note:
            notes.append(note)

    if notes:
        txt += "    ; " + " | ".join(notes)

    m = ins.mnemonic
    if m == "call":
        t = ops[0].imm - base if ops and ops[0].type == CS_OP_IMM else None
        ti.clear(); sf.clear()
        for k in list(reg_id):
            if k != "eax" or t not in GET_ARRAY:
                reg_id.pop(k, None)
        # arrays returned in eax survive only for getter calls
        if t in GET_ARRAY:
            reg_id["eax"] = GET_ARRAY[t]
        elif t == 0x3D80:
            sf.add("eax")
        slot_sf.clear()
    elif m in ("idiv", "div"):
        ti.discard("eax"); ti.discard("edx"); sf.discard("eax"); sf.discard("edx")
        reg_id.pop("eax", None); reg_id.pop("edx", None)
    elif m == "cdq":
        ti.discard("edx"); sf.discard("edx"); reg_id.pop("edx", None)
    elif m in ("cmp", "test", "push", "jmp", "je", "jne", "jg", "jge", "jl", "jle",
               "ja", "jae", "jb", "jbe", "jz", "jnz", "jecxz", "ret", "nop", "inc", "dec"):
        pass
    else:
        if not ops:
            continue
        op0 = ops[0]; src = ops[1] if len(ops) > 1 else None
        if op0.type == CS_OP_REG:
            dst = rn(op0.reg)
            new_ti = new_sf = False
            new_id = None
            if m == "mov" and src is not None:
                if src.type == CS_OP_REG:
                    s = rn(src.reg)
                    if s in ti: new_ti = True
                    if s in sf: new_sf = True
                    new_id = reg_id.get(s)
                elif src.type == CS_OP_MEM:
                    bn = rn(src.mem.base) if src.mem.base else None
                    if src.mem.base == 0 and src.mem.disp == TYPEINFO:
                        new_ti = True
                    elif bn in ti and src.mem.disp == 0x5C:
                        new_sf = True
                    elif bn in sf and src.mem.disp in fields:
                        fn = fields[src.mem.disp]
                        if fn in arrays:
                            new_id = fn
                    elif bn == "ebp":
                        new_id = slot_id.get(src.mem.disp)
                        if src.mem.disp in slot_sf: new_sf = True
            if dst:
                if new_ti: ti.add(dst)
                else: ti.discard(dst)
                if new_sf: sf.add(dst)
                else: sf.discard(dst)
                if new_id: reg_id[dst] = new_id
                else: reg_id.pop(dst, None)
        elif op0.type == CS_OP_MEM and rn(op0.mem.base) == "ebp":
            off = op0.mem.disp
            if m == "mov" and src is not None:
                if src.type == CS_OP_REG:
                    s = rn(src.reg)
                    if s in sf: slot_sf.add(off)
                    else: slot_sf.discard(off)
                    nid = reg_id.get(s)
                    if nid: slot_id[off] = nid
                    else: slot_id.pop(off, None)
                elif src.type == CS_OP_MEM and src.mem.base:
                    bn = rn(src.mem.base)
                    if bn in sf and src.mem.disp in fields and fields[src.mem.disp] in arrays:
                        slot_id[off] = fields[src.mem.disp]
            elif m in ("movzx", "movsx"):
                slot_id.pop(off, None)
    out.append(txt)

data = "\n".join(out)
if outpath:
    open(outpath, "w", encoding="utf-8").write(data)
    print("wrote", len(out), "insns ->", outpath)
else:
    print(data)
