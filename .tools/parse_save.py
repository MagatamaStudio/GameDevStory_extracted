import re, json, bisect
import pefile, capstone
from capstone import CS_ARCH_X86, CS_MODE_32, CS_OP_IMM, CS_OP_REG, CS_OP_MEM

BASE = r"D:/Gemes/Game.Dev.Story"
pe = pefile.PE(BASE + "/GameAssembly.dll"); base = pe.OPTIONAL_HEADER.ImageBase
img = pe.get_memory_mapped_image()
md = capstone.Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True

lines = open(BASE + "/.tools/il2cpp_out/dump.cs", encoding="utf-8").read().splitlines()

# GameForm field map (static + instance) and class section bounds
gstart = gend = None
for i, l in enumerate(lines):
    if "class GameForm " in l: gstart = i
    if gstart is not None and i > gstart and re.match(r"}\s*$", l): gend = i; break
static_map, inst_map = {}, {}
for l in lines[gstart:gend]:
    m = re.match(r"\s*(?:internal|public|private|protected)\s+(static\s+)?(?:readonly\s+)?([\w\.<>\[\]]+)\s+(\w+);\s*//\s*0x([0-9A-Fa-f]+)", l)
    if m:
        d = static_map if m.group(1) else inst_map
        d[int(m.group(4), 16)] = (m.group(2), m.group(3))

methods = []
cur = None
for i, l in enumerate(lines):
    mc = re.match(r"(?:public |internal |private |protected )?(?:sealed )?(?:abstract )?(?:static )?(?:class|struct) (\S+)", l.strip())
    if mc: cur = mc.group(1)
    m = re.match(r"\s*// RVA: 0x([0-9A-Fa-f]+)", l)
    if m and i + 1 < len(lines): methods.append((int(m.group(1), 16), cur, lines[i + 1].strip()))
methods.sort(); rv = [m[0] for m in methods]
rva2 = {}
for r, c, sig in methods: rva2.setdefault(r, f"{c}::{sig}")
def next_rva(r):
    i = bisect.bisect_right(rv, r); return methods[i][0] if i < len(methods) else r + 0x8000

lit = {int(e["address"], 16): e["value"] for e in json.load(open(BASE + "/.tools/il2cpp_out/stringliteral.json", encoding="utf-8"))}
script = json.load(open(BASE + "/.tools/Il2CppDumper/script.json", encoding="utf-8"))
slots = {e["Address"]: e["Name"] for e in script.get("ScriptMetadata", [])}

WRITE = {"WriteInt": "int", "WriteUTF": "string", "WriteLong": "long", "WriteByte": "byte", "WriteShort": "short"}
READ = {"ReadInt", "ReadUTF", "ReadLong", "ReadByte", "ReadShort", "ReadBoolean", "ReadFloat", "ReadDouble"}
ARRAYGET = 0x21C0
ARRAYSET = 0x2380

def field_name(off):
    if off in static_map: return static_map[off]
    if off in inst_map: return inst_map[off]
    return ("?", f"off_0x{off:X}")

def fmt(sym):
    if not sym: return "?"
    k = sym[0]
    if k == "field":
        t, n = field_name(sym[1]); return f"{n}[{t}]"
    if k == "elem":
        return f"{fmt(sym[1])}[i]"
    if k == "imm": return str(sym[1])
    if k == "slot":
        s = sym[1]
        if s in lit: return '"' + lit[s].replace("\n", "\\n")[:60] + '"'
        return slots.get(s, f"slot_{s:X}").split(".")[-1][:40]
    return str(sym)

def field_of(s):
    depth = 0
    while s and s[0] == "elem":
        depth += 1; s = s[1]
    if s and s[0] == "field":
        t, n = field_name(s[1]); return n, t, depth
    return None, None, None

def parse(start, label):
    end = next_rva(start)
    code = bytes(img[base + start - base: base + end - base])
    regs = {}
    pending = []
    seq = 0
    rows = []
    def mem_sym(ins, op):
        m = op.mem
        bs = regs.get(ins.reg_name(m.base)) if m.base else None
        if m.base == 0 and m.index == 0:
            a = m.disp - base
            if a == 0x1096E90: return ("class",)
            return ("slot", a)
        if bs is None and m.base:
            # memory through unknown pointer
            return ("mem", ins.op_str)
        if bs:
            b = bs[0]
            if b == "class" and m.disp == 0x5C: return ("sblock",)
            if b == "sblock": return ("field", m.disp)
            if b == "field" and m.disp == 0x10: return ("arrdata", bs[1])
            if b == "arrdata" and m.index == 0: return ("elem", ("field", bs[1]), ("imm", (m.disp - 0x10) // 4))
            if b == "elem" and m.disp == 0x10: return ("arrdata2", bs)
        return ("mem", ins.op_str)

    for ins in md.disasm(code, base + start):
        rva = ins.address - base
        mn = ins.mnemonic
        if mn == "push" and ins.operands:
            op = ins.operands[0]
            if op.type == CS_OP_IMM: pending.append(("imm", op.imm))
            elif op.type == CS_OP_REG: pending.append(regs.get(ins.reg_name(op.reg), ("reg", ins.reg_name(op.reg))))
            elif op.type == CS_OP_MEM:
                s = mem_sym(ins, op)
                if s[0] == "arrdata2":
                    # pushing address of nested array object (rare)
                    pending.append(("elemdata", s[1]))
                else: pending.append(s)
            else: pending.append(("?", ins.op_str))
            continue
        if mn.startswith("mov") and len(ins.operands) == 2:
            dst, src = ins.operands
            if dst.type == CS_OP_REG:
                dn = ins.reg_name(dst.reg)
                if src.type == CS_OP_REG: regs[dn] = regs.get(ins.reg_name(src.reg), ("reg", ins.reg_name(src.reg)))
                elif src.type == CS_OP_IMM: regs[dn] = ("imm", src.imm)
                elif src.type == CS_OP_MEM: regs[dn] = mem_sym(ins, src)
                continue
            if dst.type == CS_OP_MEM:
                if dst.mem.base == 0: continue
                bs = regs.get(ins.reg_name(dst.mem.base))
                if not bs: continue
                sval = None
                if src.type == CS_OP_REG: sval = regs.get(ins.reg_name(src.reg))
                elif src.type == CS_OP_IMM: sval = ("imm", src.imm)
                if bs[0] == "sblock" and sval is not None:
                    rows.append({"seq": seq, "rva": hex(rva), "op": "store", "type": "int",
                                 "field": field_name(dst.mem.disp)[1], "field_type": field_name(dst.mem.disp)[0],
                                 "value": fmt(sval)}); seq += 1
                elif bs[0] == "sblock" and src.type == CS_OP_MEM:
                    rows.append({"seq": seq, "rva": hex(rva), "op": "store", "type": "int",
                                 "field": field_name(dst.mem.disp)[1], "field_type": field_name(dst.mem.disp)[0],
                                 "value": fmt(mem_sym(ins, src))}); seq += 1
                continue
        if mn == "add" and len(ins.operands) == 2 and ins.operands[0].type == CS_OP_REG and ins.reg_name(ins.operands[0].reg) == "esp" and ins.operands[1].type == CS_OP_IMM:
            n = ins.operands[1].imm // 4
            if n > 0: del pending[-min(n, len(pending)):]
            continue
        if mn == "call":
            if not ins.operands or ins.operands[0].type != CS_OP_IMM: continue
            t = ins.operands[0].imm - base
            nm = rva2.get(t, "")
            if t == ARRAYGET:
                idx = pending[-1] if pending else ("?", "")
                arr = regs.get("ecx", ("reg", "ecx"))
                if pending: del pending[-1]
                regs["eax"] = ("elem", arr, idx)
                continue
            short = ""
            mm = re.search(r"(\w+)\(", nm)
            if mm: short = mm.group(1)
            if short in WRITE:
                val = pending[-2] if len(pending) >= 2 else ("?", "")
                fn, ft, depth = field_of(val)
                rows.append({"seq": seq, "rva": hex(rva), "op": "write", "type": WRITE[short],
                             "field": fn, "field_type": ft, "depth": depth,
                             "value_raw": fmt(val)}); seq += 1
                regs["eax"] = ("?", "call")
                continue
            # other call clobbers
            for r in ("eax", "ecx", "edx"): regs[r] = ("?", "call")
            continue
        # lea etc ignored
    return rows

res = []
for lab, r in (("SaveGameData", 0x1BAB90),):
    res.append({"method": lab, "writes": parse(r, lab)})
json.dump(res, open(BASE + "/.tools/save_writes.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("writes", len(res[0]["writes"]))
