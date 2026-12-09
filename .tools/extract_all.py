import re, json, struct
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32, CS_OP_IMM, CS_OP_REG, CS_OP_MEM

BASE=r"D:/Gemes/Game.Dev.Story"
pe=pefile.PE(BASE+"/GameAssembly.dll"); base=pe.OPTIONAL_HEADER.ImageBase
img=pe.get_memory_mapped_image()
sec=next(s for s in pe.sections if s.Name.rstrip(b"\x00")==b"il2cpp")
secva=sec.VirtualAddress; data=sec.get_data()
md=Cs(CS_ARCH_X86,CS_MODE_32); md.detail=True

FUNC=0x1AC980; FUNC_END=0x1B5180
LT=0x1DB510

# parse GameForm Add* signatures
SIG={}
lines=open(BASE+"/.tools/il2cpp_out/dump.cs",encoding="utf-8").read().splitlines()
cur=None
for i,l in enumerate(lines):
    if 'class GameForm ' in l: cur='GameForm'
    m=re.match(r'\s*// RVA: 0x([0-9A-Fa-f]+)',l)
    if m and cur=='GameForm' and i+1<len(lines):
        sig=lines[i+1].strip()
        mm=re.match(r'public .*?(Add\w+)\((.*)\)',sig)
        if mm:
            raw=mm.group(2).strip()
            params=[]
            if raw:
                for p in raw.split(','):
                    p=p.strip()
                    typ,nm=p.split(' ',1) if ' ' in p else ('',p)
                    params.append((typ,nm))
            SIG[mm.group(1)]=(int(m.group(1),16),params,sig)

# call sites inside function (file offsets relative to section)
off0=FUNC-secva; off1=FUNC_END-secva
rva2add={rva:name for name,(rva,_,_) in SIG.items()}
sites={}
for i in range(off0,off1-5):
    if data[i]!=0xE8: continue
    rel=struct.unpack_from('<i',data,i+1)[0]
    tgt=base+secva+i+5+rel-base
    if tgt in rva2add:
        sites.setdefault(tgt,[]).append(base+secva+i)

lits={int(e["address"],16):e["value"] for e in json.load(open(BASE+"/.tools/il2cpp_out/stringliteral.json",encoding="utf-8"))}

def mark_push(op):
    if op.type==CS_OP_IMM: return ("i",op.imm)
    if op.type==CS_OP_REG: return ("r",ins.reg_name(op.reg))
    if op.type==CS_OP_MEM:
        m=op.mem
        if m.base==0 and m.index==0:
            return ("slot",m.disp-base)
        return ("loc",ins.op_str)
    return ("?",ins.op_str)

code=bytes(img[base+FUNC-base:base+FUNC_END-base])
regs={}
pending=[]
records=[]
for ins in md.disasm(code, base+FUNC):
    rva=ins.address-base
    mn=ins.mnemonic
    if mn=='push' and ins.operands:
        op=ins.operands[0]
        if op.type==CS_OP_MEM:
            m=op.mem
            if m.base==0 and m.index==0:
                pending.append(("slot",m.disp-base)); continue
            pending.append(("loc",ins.op_str)); continue
        if op.type==CS_OP_REG:
            rn=ins.reg_name(op.reg)
            pending.append(regs.get(rn,("r",rn))); continue
        if op.type==CS_OP_IMM:
            pending.append(("i",op.imm)); continue
        pending.append(("?",ins.op_str)); continue
    if mn.startswith('mov') and len(ins.operands)==2:
        dst,src=ins.operands
        if dst.type==CS_OP_REG:
            dn=ins.reg_name(dst.reg)
            if src.type==CS_OP_REG:
                regs[dn]=regs.get(ins.reg_name(src.reg),("r",ins.reg_name(src.reg)))
            elif src.type==CS_OP_IMM:
                regs[dn]=("i",src.imm)
            elif src.type==CS_OP_MEM:
                m=src.mem
                regs[dn]=("slot",m.disp-base) if (m.base==0 and m.index==0) else ("loc",ins.op_str)
        continue
    if mn=='add' and len(ins.operands)==2 and ins.operands[0].type==CS_OP_REG:
        if ins.reg_name(ins.operands[0].reg)=='esp' and ins.operands[1].type==CS_OP_IMM:
            n=ins.operands[1].imm//4
            if n>0:
                del pending[-min(n,len(pending)):]
        continue
    if mn=='call':
        tgt=ins.operands[0].imm if ins.operands and ins.operands[0].type==CS_OP_IMM else None
        if tgt is None: continue
        trva=tgt-base
        if trva==LT:
            lit=("?",None)
            if pending and pending[-1][0]=='slot':
                lit=("lt", lits.get(pending[-1][1]))
            regs['eax']=lit; continue
        if trva in rva2add:
            name=rva2add[trva]
            nargs=len(SIG[name][1])
            need=nargs+2
            if len(pending)>=need:
                args=list(reversed(pending[-need:]))
                records.append({"method":name,"site":hex(rva),"args":[a for a in args]})
            else:
                records.append({"method":name,"site":hex(rva),"args":None,"got":len(pending)})
            pending.clear()
            regs={'eax':('?','call')}
            continue
        # other calls clobber eax/ecx/edx
        for r in ('eax','ecx','edx'): regs[r]=('?','call')
        continue

# organize
out={}
for r in records:
    out.setdefault(r["method"],[]).append(r)
json.dump(out,open(BASE+"/.tools/add_all.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
print({k:len(v) for k,v in sorted(out.items())})
bad=[(r["method"],r["site"],r.get("got"),len(r["args"] or [])) for k,v in out.items() for r in v if r["args"] is None]
print("bad",bad[:10])
