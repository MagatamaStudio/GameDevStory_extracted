import re,struct,collections
import pefile
BASE=r"D:/Gemes/Game.Dev.Story"
pe=pefile.PE(BASE+"/GameAssembly.dll"); base=pe.OPTIONAL_HEADER.ImageBase
sec=next(s for s in pe.sections if s.Name.rstrip(b"\x00")==b"il2cpp")
secva=sec.VirtualAddress; data=sec.get_data()

# method ranges: collect (rva, class, sig) then sort to build ranges
methods=[]
lines=open(BASE+"/.tools/il2cpp_out/dump.cs",encoding="utf-8").read().splitlines()
cur=None
for i,l in enumerate(lines):
    mclass=re.match(r'(?:public |internal |private |protected )?(?:sealed )?(?:abstract )?(?:class|struct) (\S+)',l.strip())
    if mclass: cur=mclass.group(1)
    m=re.match(r'\s*// RVA: 0x([0-9A-Fa-f]+)',l)
    if m and i+1<len(lines):
        sig=lines[i+1].strip()
        methods.append((int(m.group(1),16),cur,sig))
methods.sort()
rv=[m[0] for m in methods]
import bisect
def lookup(rva):
    i=bisect.bisect_right(rv,rva)-1
    return methods[i] if i>=0 else None

TARGETS={0x61e8a0:'InitializeArray',0x2380:'ArraySet',0x21c0:'ArrayGet'}
hits=collections.defaultdict(collections.Counter)
for i in range(len(data)-5):
    if data[i]!=0xE8: continue
    rel=struct.unpack_from('<i',data,i+1)[0]
    tgt=base+secva+i+5+rel-base
    if tgt in TARGETS:
        rva=secva+i
        mm=lookup(rva)
        name=f"{mm[1]}::{mm[2][:60]}" if mm else "?"
        hits[TARGETS[tgt]][name]+=1
for k,c in hits.items():
    print("=====",k, "total",sum(c.values()), "methods",len(c))
    for name,n in c.most_common(30):
        print(f"  {n:5d}  {name}")
