import re, json, bisect, struct
import pefile, capstone
from capstone import CS_ARCH_X86, CS_MODE_32, CS_OP_IMM, CS_OP_REG, CS_OP_MEM

BASE=r"D:/Gemes/Game.Dev.Story"
pe=pefile.PE(BASE+"/GameAssembly.dll"); base=pe.OPTIONAL_HEADER.ImageBase
img=pe.get_memory_mapped_image()
md=capstone.Cs(CS_ARCH_X86,CS_MODE_32); md.detail=True

# ---- metadata blobs for PrivateImplementationDetails ----
met=open(BASE+"/KairoGames_Data/il2cpp_data/Metadata/global-metadata.dat","rb").read()
lines=open(BASE+"/.tools/il2cpp_out/dump.cs",encoding="utf-8").read().splitlines()
hash2blob={}
for l in lines:
    m=re.search(r'__StaticArrayInitTypeSize=(\d+)\s+([0-9A-F]{40})\s+/\*Metadata offset (0x[0-9A-Fa-f]+)\*/',l)
    if m:
        size=int(m.group(1)); off=int(m.group(3),16)
        hash2blob[m.group(2)]=met[off:off+size]

# ---- ScriptMetadata ----
d=json.load(open(BASE+"/.tools/Il2CppDumper/script.json",encoding="utf-8"))
slot2name={e["Address"]:e["Name"] for e in d["ScriptMetadata"]}
hash2slot={}
for a,n in slot2name.items():
    if n.startswith("Field$<PrivateImplementationDetails>."):
        hash2slot[n.split(".")[-1]]=a

# ---- GameForm static field offset -> name ----
off2field={}
inc=False
for l in lines:
    if 'class GameForm ' in l: inc=True; continue
    if inc and re.match(r'}\s*$',l): break
    if inc:
        m=re.match(r'\s*(?:internal|public|private|protected)\s+static\s+(?:readonly\s+)?[\w\.<>\[\]]+\s+(\w+);\s*//\s*0x([0-9A-Fa-f]+)',l)
        if m: off2field[int(m.group(2),16)]=m.group(1)

# ---- method range ----
methods=[]
cur=None
for i,l in enumerate(lines):
    mc=re.match(r'(?:public |internal |private |protected )?(?:sealed )?(?:abstract )?(?:class|struct) (\S+)',l.strip())
    if mc: cur=mc.group(1)
    m=re.match(r'\s*// RVA: 0x([0-9A-Fa-f]+)',l)
    if m and i+1<len(lines): methods.append((int(m.group(1),16),cur,lines[i+1].strip()))
methods.sort(); rv=[m[0] for m in methods]
def next_rva(r):
    i=bisect.bisect_right(rv,r); return methods[i][0] if i<len(methods) else r+0x4000

ARRAY_NEW=0xacab0; INIT=0x61e8a0

def decode(blob, length, tname):
    if not blob: return None
    es = len(blob)//length if length and len(blob)%length==0 else None
    if es is None:
        return blob.hex()
    fmt={1:'b',2:'h',4:'i',8:'q'}.get(es)
    if 'Single' in tname: return list(struct.unpack('<%df'%length,blob))
    if not fmt: return blob.hex()
    return list(struct.unpack('<%d%s'%(length,fmt),blob))

def run(rva, label):
    end=next_rva(rva)
    insns=list(md.disasm(bytes(img[base+rva-base:base+end-base]), base+rva))
    regs={}   # reg -> symbol
    pending=[]
    nid=[0]
    arr={}    # id -> dict
    static={} # offset -> symbol
    inits=[]
    def sym_of(op):
        if op.type==CS_OP_IMM: return ("imm",op.imm)
        if op.type==CS_OP_REG: return regs.get(ins.reg_name(op.reg),("reg",ins.reg_name(op.reg)))
        if op.type==CS_OP_MEM:
            m=op.mem
            if m.base==0 and m.index==0:
                a=m.disp-base
                if a==0x1096e90: return ("class",)
                return ("slot",a)
            if m.index==0:
                bs=regs.get(ins.reg_name(m.base))
                if bs and bs[0]=='class' and m.disp==0x5c: return ("sblock",)
                if bs and bs[0]=='sblock': return ("static",m.disp)
                if bs and bs[0]=='newarr' and m.disp==0x10: return ("vec",bs[1])
                if bs and bs[0]=='newarr' and m.disp>=0x10: return ("elem",bs[1],(m.disp-0x10)//4)
                if bs and bs[0]=='static':
                    t=static.get(bs[1])
                    if t and t[0]=='newarr' and m.disp==0x10: return ("vec",t[1])
            return ("memop",ins.op_str)
        return ("?",ins.op_str)
    for ins in insns:
        mn=ins.mnemonic
        if mn=='push' and ins.operands:
            pending.append(sym_of(ins.operands[0])); continue
        if mn=='mov' and len(ins.operands)==2:
            dst,src=ins.operands
            s=sym_of(src)
            if dst.type==CS_OP_REG:
                dn=ins.reg_name(dst.reg)
                regs[dn]=s
            elif dst.type==CS_OP_MEM:
                m=dst.mem
                if m.index!=0:
                    continue
                if m.base==0:
                    continue
                bn=ins.reg_name(m.base)
                bs=regs.get(bn)
                if dst.size==4 and bs:
                    if bs[0]=='newarr' and m.disp>=0x10:
                        aid=bs[1]; idx=(m.disp-0x10)//4
                        arr.setdefault(aid,{}).setdefault('rows',{})[idx]=s
                    elif bs[0]=='vec':
                        aid=bs[1]
                        arr.setdefault(aid,{}).setdefault('rows',{})[m.disp//4]=s
                    elif bs[0]=='sblock':
                        static[m.disp]=s
                    elif bs[0]=='static':
                        aid=static.get(bs[1])
                        if aid and aid[0]=='newarr':
                            arr.setdefault(aid[1],{}).setdefault('rows',{})[ (m.disp-0x10)//4 ]=s
            continue
        if mn=='add' and len(ins.operands)==2 and ins.operands[0].type==CS_OP_REG:
            if ins.reg_name(ins.operands[0].reg)=='esp' and ins.operands[1].type==CS_OP_IMM:
                n=ins.operands[1].imm//4
                if n>0: del pending[-min(n,len(pending)):]
            continue
        if mn=='call':
            if not ins.operands or ins.operands[0].type!=CS_OP_IMM: continue
            tr=ins.operands[0].imm-base
            if tr==ARRAY_NEW:
                length=pending[-2][1] if len(pending)>=2 and pending[-2][0]=='imm' else None
                tslot=pending[-1][1] if pending and pending[-1][0]=='slot' else None
                tname=slot2name.get(tslot,"?") if tslot is not None else "?"
                nid[0]+=1; i=nid[0]
                arr[i]={"len":length,"type":tname,"rows":{},"hash":None}
                regs['eax']=("newarr",i)
                continue
            if tr==INIT:
                # args: [mi, handle, array]
                h=next((p for p in reversed(pending) if p[0]=='slot'),None)
                a=pending[-1] if pending and pending[-1][0]=='newarr' else None
                if a and h:
                    hn=slot2name.get(h[1],"")
                    hh=hn.split('.')[-1] if hn.startswith("Field$<PrivateImplementationDetails>.") else None
                    arr[a[1]]['hash']=hh
                    inits.append(a[1])
                continue
            # other call: clobber eax/ecx/edx
            for r in ('eax','ecx','edx'): regs[r]=("call",tr)
            continue
        # other instructions clobber nothing for our purposes (leave)
    # resolve
    out=[]
    for aid in inits:
        a=arr[aid]
        blob=hash2blob.get(a['hash']) if a['hash'] else None
        out.append({"id":aid,"len":a['len'],"type":a['type'],"hash":a['hash'],
                    "blob_len":len(blob) if blob else 0,
                    "data":decode(blob,a['len'] or 0,a['type']) if blob else None,
                    "parent":None,"row":None})
    # static assignments
    for off,s in static.items():
        fname=off2field.get(off)
        if not s: continue
        if s[0]=='newarr':
            aid=s[1]; a=arr[aid]
            if fname:
                for e in out:
                    if e['id']==aid: e['parent']=fname
                    if aid in arr[aid].get('rows',{}).values(): pass
                # children rows
                for idx,cs in a.get('rows',{}).items():
                    if cs[0]=='newarr':
                        for e in out:
                            if e['id']==cs[1]:
                                e['parent']=fname; e['row']=idx
        elif s[0]=='static' and fname:
            pass
    return {"method":label,"rva":hex(rva),"static_fields":{("0x%X"%o):(off2field.get(o) or "?") + (f" <- arr#{s[1]}" if s and s[0]=='newarr' else "") for o,s in sorted(static.items())},
            "arrays":out}

res=run(0x1C6410,"GameForm..cctor")
# post-pass: map arr id -> field from static_fields strings
id2field={}
for k,v in res["static_fields"].items():
    if '<- arr#' in v:
        id2field[int(v.split('<- arr#')[1])]=v.split(' <-')[0]
for e in res["arrays"]:
    if e['id'] in id2field: e['parent']=id2field[e['id']]
# JTool.MakeArray<T>(int[] counts) dimension specs: [rva of init] -> static target
DIMS={129:("JobLevelPoint","int[][][]"),175:("FanHenkaPlus","int[][][]"),
      227:("SendenZinkoMax","int[][][]"),228:("SendenZinkoPlus","int[][][]"),
      393:("SyusiList","int[][][]")}
for e in res["arrays"]:
    e["role"]="field"
    if e['row'] is not None: e["role"]="row"
    if e['id'] in DIMS:
        e['parent'],e['target_type']=DIMS[e['id']]; e["role"]="dims"
json.dump(res,open(BASE+"/.tools/cctor_arrays.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
print("arrays",len(res["arrays"]))
for e in res["arrays"]:
    print(e['id'],e['len'],e['type'],e['parent'],e['row'],e['hash'],e['blob_len'],str(e['data'])[:70])
print("statics",json.dumps(res["static_fields"],ensure_ascii=False)[:800])
