import re, json
import pefile, capstone
from capstone import CS_ARCH_X86, CS_MODE_32, CS_OP_IMM, CS_OP_MEM

BASE=r"D:/Gemes/Game.Dev.Story"
pe=pefile.PE(BASE+"/GameAssembly.dll"); base=pe.OPTIONAL_HEADER.ImageBase
img=pe.get_memory_mapped_image()
md=capstone.Cs(CS_ARCH_X86, CS_MODE_32); md.detail=True
lines=open(BASE+"/.tools/il2cpp_out/dump.cs",encoding="utf-8").read().splitlines()

gstart=gend=None
for i,l in enumerate(lines):
    if "class GameForm " in l: gstart=i
    if gstart is not None and i>gstart and re.match(r"}\s*$",l): gend=i; break
static_map, inst_map={},{}
for l in lines[gstart:gend]:
    m=re.match(r"\s*(?:internal|public|private|protected)\s+(static\s+)?(?:readonly\s+)?([\w\.<>\[\]]+)\s+(\w+);\s*//\s*0x([0-9A-Fa-f]+)",l)
    if m:
        d=static_map if m.group(1) else inst_map
        d[int(m.group(4),16)]=(m.group(2),m.group(3))

methods=[]; cur=None
for i,l in enumerate(lines):
    mc=re.match(r"(?:public |internal |private |protected )?(?:sealed )?(?:abstract )?(?:static )?(?:class|struct) (\S+)",l.strip())
    if mc: cur=mc.group(1)
    m=re.match(r"\s*// RVA: 0x([0-9A-Fa-f]+)",l)
    if m and i+1<len(lines): methods.append((int(m.group(1),16),cur,lines[i+1].strip()))
methods.sort()
rva2={}
for r,c,sig in methods: rva2.setdefault(r,f"{c}::{sig}")

lit={int(e["address"],16):e["value"] for e in json.load(open(BASE+"/.tools/il2cpp_out/stringliteral.json",encoding="utf-8"))}
script=json.load(open(BASE+"/.tools/Il2CppDumper/script.json",encoding="utf-8"))
slots={e["Address"]:e["Name"] for e in script.get("ScriptMetadata",[])}
for e in script.get("ScriptString",[]): lit.setdefault(e["Address"],e["Value"])
def slot_note(s):
    if s in lit: return 'STR "'+lit[s].replace("\n","\n")[:70]+'"'
    if s in slots: return slots[s].split(".")[-1][:40]
    return f"slot_{s:X}"

BLOCKS={0x11096E90:"GameForm",0x11096E9C:"AppData",0x110990F8:"Config",0x11098644:"Storage",0x110984EC:"RecordStore",0x11096EA8:"MyConfig"}
def gf_note(off):
    if off in static_map:
        t,n=static_map[off]; return f"GameForm.{n}"
    return None

def run(start,end,label):
    code=bytes(img[base+start-base:base+end-base])
    out=[f"==== {label} RVA {hex(start)}..{hex(end)}"]
    for ins in md.disasm(code,base+start):
        rva=ins.address-base
        txt=f"{rva:08X}  {ins.mnemonic:8s} {ins.op_str}"
        note=""
        if ins.mnemonic=="call" and ins.operands and ins.operands[0].type==CS_OP_IMM:
            t=ins.operands[0].imm-base
            nm=rva2.get(t)
            note="-> "+(nm[:110] if nm else hex(t))
        for op in ins.operands:
            if op.type==CS_OP_MEM and op.mem.base==0 and op.mem.index==0:
                s=op.mem.disp-base
                note+=f"  [{slot_note(s)}]"
            elif op.type==CS_OP_MEM and op.mem.base!=0:
                off=op.mem.disp&0xFFFFFFFF
                if 0x100<off<0x2000:
                    g=gf_note(off)
                    if g: note+=f"  ({g})"
        if note: txt+="   ; "+note
        out.append(txt)
    return "\n".join(out)

parts=[run(0x1BAB90,0x1BE3A0,"SaveGameData"),run(0x1658E0,0x167000,"LoadGameData")]
open(BASE+"/.tools/save_methods.txt","w",encoding="utf-8").write("\n\n".join(parts))
print("ok", [len(p.splitlines()) for p in parts])
