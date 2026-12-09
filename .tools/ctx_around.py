import re, json, sys, bisect
import pefile, capstone
from capstone import CS_ARCH_X86, CS_MODE_32, CS_OP_IMM, CS_OP_MEM
BASE=r"D:/Gemes/Game.Dev.Story"
pe=pefile.PE(BASE+"/GameAssembly.dll"); base=pe.OPTIONAL_HEADER.ImageBase
img=pe.get_memory_mapped_image()
md=capstone.Cs(CS_ARCH_X86, CS_MODE_32); md.detail=True
lines=open(BASE+"/.tools/il2cpp_out/dump.cs",encoding="utf-8").read().splitlines()
methods=[]; cur=None
for i,l in enumerate(lines):
    mc=re.match(r"(?:public |internal |private |protected )?(?:sealed )?(?:abstract )?(?:static )?(?:class|struct) (\S+)",l.strip())
    if mc: cur=mc.group(1)
    m=re.match(r"\s*// RVA: 0x([0-9A-Fa-f]+)",l)
    if m and i+1<len(lines): methods.append((int(m.group(1),16),cur,lines[i+1].strip()))
methods.sort(); rv=[m[0] for m in methods]
rva2name={}
for r,c,s in methods: rva2name.setdefault(r,f"{c}::{s}")
def enclosing(a):
    i=bisect.bisect_right(rv,a)-1
    return methods[i] if i>=0 else None
lit={int(e["address"],16):e["value"] for e in json.load(open(BASE+"/.tools/il2cpp_out/stringliteral.json",encoding="utf-8"))}
script=json.load(open(BASE+"/.tools/Il2CppDumper/script.json",encoding="utf-8"))
slots={e["Address"]:e["Name"] for e in script.get("ScriptMetadata",[])}
for e in script.get("ScriptString",[]): lit.setdefault(e["Address"],e["Value"])
def slot_note(s):
    if s in lit: return 'STR "%s"'%lit[s].replace("\n","\n")[:80]
    if s in slots: return slots[s].split(".")[-1][:40]
    return f"slot_{s:X}"
for a in sys.argv[1:]:
    r=int(a,0); enc=enclosing(r)
    st=enc[0] if enc else r-0x100
    code=bytes(img[st: r+0x60])
    print(f"=== call-site {hex(r)} inside {rva2name.get(st,'?')} start {hex(st)}")
    for ins in md.disasm(code, base+st):
        rr=ins.address-base
        note=""
        if ins.mnemonic=="call" and ins.operands and ins.operands[0].type==CS_OP_IMM:
            t=ins.operands[0].imm-base
            nm=rva2name.get(t)
            note="-> "+(nm[:80] if nm else hex(t))
        for op in ins.operands:
            if op.type==CS_OP_MEM and op.mem.base==0 and op.mem.index==0:
                s=op.mem.disp-base
                note+=f"  [{hex(s)}: {slot_note(s)}]"
        mark=">>" if rr==r else "  "
        print(f"{mark}{rr:08X}  {ins.mnemonic:8s} {ins.op_str}"+("    ; "+note if note else ""))
    print()
