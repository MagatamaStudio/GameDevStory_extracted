import pefile, struct, sys
BASE=r"D:/Gemes/Game.Dev.Story"
pe=pefile.PE(BASE+"/GameAssembly.dll"); base=pe.OPTIONAL_HEADER.ImageBase
data=pe.get_memory_mapped_image()
targets=[int(a,0) for a in sys.argv[1:]]
hits={t:[] for t in targets}
start=0x132000
for i in range(start, len(data)-5):
    if data[i]==0xE8:
        rel=struct.unpack_from("<i", data, i+1)[0]
        rva=i+5+rel
        if rva in hits:
            hits[rva].append(i-5)  # rva of call insn (since data index = rva-base??)
# fix: data index equals RVA (memory mapped image starts at 0)
print("len",len(data))
for t in targets:
    print(hex(t), [hex(h) for h in hits[t]][:20])
