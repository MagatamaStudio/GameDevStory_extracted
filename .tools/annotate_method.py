import re, json, sys, bisect
import pefile, capstone
from capstone import CS_ARCH_X86, CS_MODE_32, CS_OP_IMM, CS_OP_REG, CS_OP_MEM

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
rv = [m[0] for m in methods]
rva2name = {}
for r, c, sig in methods:
    rva2name.setdefault(r, f"{c}::{sig}")

def next_rva(r):
    i = bisect.bisect_right(rv, r)
    return methods[i][0] if i < len(methods) else r + 0x8000

lit = {int(e["address"], 16): e["value"] for e in json.load(open(BASE + "/.tools/il2cpp_out/stringliteral.json", encoding="utf-8"))}
script = json.load(open(BASE + "/.tools/Il2CppDumper/script.json", encoding="utf-8"))
slots = {e["Address"]: e["Name"] for e in script.get("ScriptMetadata", [])}
for e in script.get("ScriptString", []):
    lit.setdefault(e["Address"], e["Value"])

def slot_note(s):
    if s in lit:
        v = lit[s]
        v = v.replace("\n", "\\n")
        return f'STR "{v[:80]}"'
    if s in slots:
        return slots[s].split(".")[-1][:40]
    return f"slot_{s:X}"

def run(start, label):
    end = next_rva(start)
    code = bytes(img[base + start - base: base + end - base])
    out = []
    regs = {}
    for ins in md.disasm(code, base + start):
        rva = ins.address - base
        txt = f"{rva:08X}  {ins.mnemonic:8s} {ins.op_str}"
        note = ""
        if ins.mnemonic == "call" and ins.operands and ins.operands[0].type == CS_OP_IMM:
            t = ins.operands[0].imm - base
            nm = rva2name.get(t)
            note = "-> " + (nm[:90] if nm else hex(t))
        for op in ins.operands:
            if op.type == CS_OP_MEM and op.mem.base == 0 and op.mem.index == 0:
                s = op.mem.disp - base
                note += f"   [{hex(s)}: {slot_note(s)}]"
        if note:
            txt += "    ; " + note
        out.append(txt)
    return f"==== {label} RVA {hex(start)}..{hex(end)} ({len(out)} insns)\n" + "\n".join(out)

pairs = []
for a in sys.argv[1:]:
    lab, r = a.split("=")
    pairs.append((lab, int(r, 0)))
res = "\n\n".join(run(r, lab) for lab, r in pairs)
open(BASE + "/.tools/annotated.txt", "w", encoding="utf-8").write(res)
print("wrote annotated.txt", len(res))
