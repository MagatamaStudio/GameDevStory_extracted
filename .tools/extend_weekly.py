import json, re, sys, bisect
import pefile, capstone
from capstone import CS_ARCH_X86, CS_MODE_32, CS_OP_IMM, CS_OP_MEM

BASE = r"D:/Gemes/Game.Dev.Story"
pe = pefile.PE(BASE + "/GameAssembly.dll"); base = pe.OPTIONAL_HEADER.ImageBase
img = pe.get_memory_mapped_image()
md = capstone.Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True

GET = {
 0x2820:"GameEnabled",0x2840:"GameHanbai",0x2850:"GameHard",0x2910:"GameSyukka",
 0x2920:"GameTitle",0x2940:"GameUriage",0x2970:"HanbaiBonus",0x29a0:"HanbaiGame",
 0x29b0:"HanbaiLong",0x29c0:"HanbaiNinkiLong",0x29d0:"HanbaiTime",0x29e0:"HanbaiWeekly",
 0x2af0:"HardPointIndex",0x2b20:"HardSyukka",0x2f30:"InfoIndex",0x2f40:"InfoList",
 0x2f60:"InfoMode",0x30a0:"KaishaFanMax",0x33b0:"KoubaiMonth",0x34c0:"MyHardBonus",
 0x34d0:"MyHardEnabled",0x34e0:"MyHardHanbai",0x3500:"MyHardLong",0x3510:"MyHardMaxSyukka",
 0x3520:"MyHardNinkiLong",0x3530:"MyHardNinki",0x3540:"MyHardPoint",0x39c0:"SyukkaList",
 0x3b00:"TimeDay",
 0x2c30:"HumanDevProcess",0x3220:"KikakuDevSyain",0x3260:"KikakuHiyou",
 0x3270:"KikakuHousin",0x3280:"KikakuItemTimeP",0x32b0:"KikakuMode",
 0x32e0:"KikakuPara",0x32f0:"KikakuRenzokuNaiyo",0x3300:"KikakuRenzokuSyain",
 0x3310:"KikakuRenzokuZyanru",0x3320:"KikakuSeries",0x3330:"KikakuSigotoMax",
 0x3340:"KikakuSigotoNow",0x3350:"KikakuStopTime",0x3360:"KikakuUpTime",
 0x3390:"KikakuZyuchu",0x4266:"KikakuHiyou",0x4276:"KikakuHousin",
 0x42a6:"KikakuMode",0x42c6:"KikakuProject",0x42d6:"KikakuRenzokuNaiyo",
 0x42e6:"KikakuRenzokuZyanru",0x42f6:"KikakuSeries",0x4306:"KikakuSigotoMax",
 0x4316:"KikakuSigotoNow",0x4326:"KikakuStartDay",0x4336:"KikakuStopTime",
 0x4346:"KikakuUpPara",0x4366:"KikakuUpTime",0x4386:"KikakuZyuchu",
 0x4df6:"KikakuRenzokuSyain",
}
SLOT = {0x2000:"add",0x2030:"mul",0x2060:"sub",0x2160:"idx?",0x21c0:"get",0x2340:"nullchk",0x2380:"set"}

lines = open(BASE + "/.tools/il2cpp_out/dump.cs", encoding="utf-8").read().splitlines()
methods=[]; cur=None
for i,l in enumerate(lines):
    mc = re.match(r"(?:public |internal |private |protected )?(?:sealed )?(?:abstract )?(?:static )?class (\S+)", l.strip())
    if mc: cur = mc.group(1)
    m = re.match(r"\s*// RVA: 0x([0-9A-Fa-f]+)", l)
    if m and i+1 < len(lines):
        methods.append((int(m.group(1),16), cur, lines[i+1].strip()))
methods.sort(); rva2name={}
for r,c,sig in methods: rva2name.setdefault(r, f"{c}::{sig}")

start = int(sys.argv[1],0); end = int(sys.argv[2],0)
code = bytes(img[base+start-base: base+end-base])
out=[]
for ins in md.disasm(code, base+start):
    rva = ins.address - base
    txt = f"{rva:08X}  {ins.mnemonic:8s} {ins.op_str}"
    note=""
    if ins.mnemonic=="call" and ins.operands and ins.operands[0].type==CS_OP_IMM:
        t = ins.operands[0].imm - base
        nm = rva2name.get(t)
        note = "-> " + (nm[:90] if nm else hex(t))
        if t in GET: note += f"   ; GET {t:04X}={GET[t]}"
        elif t in SLOT: note += f"   ; helper {SLOT[t]}"
    if note: txt += "    ; " + note
    out.append(txt)
open(BASE+"/.tools/extend_weekly.txt","w",encoding="utf-8").write("\n".join(out))
print("wrote", len(out), "insns")
