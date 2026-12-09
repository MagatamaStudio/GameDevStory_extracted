import json, pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32, CS_OP_MEM, CS_OP_IMM
BASE=r"D:/Gemes/Game.Dev.Story"
pe=pefile.PE(BASE+"/GameAssembly.dll"); base=pe.OPTIONAL_HEADER.ImageBase
img=pe.get_memory_mapped_image()
md=Cs(CS_ARCH_X86, CS_MODE_32); md.detail=True
lit={int(e["address"],16):e["value"] for e in json.load(open(BASE+"/.tools/il2cpp_out/stringliteral.json",encoding="utf-8"))}
def run(s,e,label):
    print("====",label,hex(s),hex(e))
    code=bytes(img[base+s-base:base+e-base])
    for ins in md.disasm(code,base+s):
        rva=ins.address-base
        refs=[]
        if ins.mnemonic=="push" and ins.operands and ins.operands[0].type==CS_OP_IMM:
            v=ins.operands[0].imm-base
            if v in lit: refs.append(lit[v])
        for op in ins.operands:
            if op.type==CS_OP_MEM and op.mem.base==0 and op.mem.index==0:
                v=op.mem.disp-base
                if v in lit: refs.append(lit[v])
        for r in refs: print(f"{rva:08X} {r!r}")
run(0x35D710,0x35E310,"Config.cctor")
