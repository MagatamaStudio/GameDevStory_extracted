import re, struct
import pefile
BASE=r"D:/Gemes/Game.Dev.Story"
pe=pefile.PE(BASE+"/GameAssembly.dll"); base=pe.OPTIONAL_HEADER.ImageBase
sec=next(s for s in pe.sections if s.Name.rstrip(b"\x00")==b"il2cpp")
va=base+sec.VirtualAddress; data=sec.get_data()

SIGS = {}
lines=open(BASE+"/.tools/il2cpp_out/dump.cs",encoding="utf-8").read().splitlines()
cur=None
for i,l in enumerate(lines):
    if 'class GameForm ' in l: cur='GameForm'
    m=re.match(r'\s*// RVA: 0x([0-9A-Fa-f]+)', l)
    if m and cur=='GameForm' and i+1<len(lines):
        sig=lines[i+1].strip()
        mm=re.match(r'public .*?(Add\w+)\((.*)\)', sig)
        if mm:
            params=[] if mm.group(2).strip()=='' else [p.strip() for p in mm.group(2).split(',')]
            SIGS[mm.group(1)]=(int(m.group(1),16), params, sig)
    if cur=='GameForm' and re.match(r'}\s*$',l): pass

want=set(SIGS)
sites={k:[] for k in want}
START=0x1AC980; END=0x1B5180
off=sec.VirtualAddress
for i in range(START-off, END-off-5):
    if data[i]!=0xE8: continue
    rel=struct.unpack_from('<i',data,i+1)[0]
    tgt=va+i+5+rel-base
    for k,(rva,_,_) in SIGS.items():
        if tgt==rva:
            sites[k].append(i)
for k in sorted(sites):
    if sites[k]:
        print(f"{k}\t{len(sites[k])}\t{len(SIGS[k][1])}\t{sites[k][0]:#x}")
