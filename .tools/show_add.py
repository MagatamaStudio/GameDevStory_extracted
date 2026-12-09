import json,re
BASE=r"D:/Gemes/Game.Dev.Story"
d=json.load(open(BASE+"/.tools/add_all.json",encoding="utf-8"))
# signatures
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
            raw=mm.group(2).strip(); params=[]
            if raw:
                for p in raw.split(','):
                    p=p.strip(); typ,nm=p.split(' ',1) if ' ' in p else ('',p); params.append(nm)
            SIG[mm.group(1)]=params
out=[]
for meth in ['AddSyain','AddJobType','AddJobLevel','AddEdu','AddItem','AddSenden','AddAnken','AddGaichu','AddBosyu','AddHousin','AddCPU','AddMedia','AddKeitai','AddMaker']:
    rows=d.get(meth,[]); ps=SIG[meth]
    out.append(f"===== {meth} ({len(rows)}) params={len(ps)}")
    for r in rows[:2]:
        vals=r["args"][1:1+len(ps)]
        s=[]
        for nm,v in zip(ps,vals):
            if v[0]=='i': s.append(f"{nm}={v[1]}")
            elif v[0]=='lt': s.append(f"{nm}={v[1]!r}")
            else: s.append(f"{nm}=<{v[0]}:{v[1]}>")
        out.append("  " + " | ".join(s))
open(BASE+"/.tools/show_add.txt","w",encoding="utf-8").write("\n".join(out))
