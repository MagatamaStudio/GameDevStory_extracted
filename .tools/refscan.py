import pefile, capstone, json, re, sys, bisect, argparse
from capstone import CS_ARCH_X86, CS_MODE_32, CS_OP_IMM, CS_OP_MEM, CS_OP_REG, CS_GRP_CALL, CS_GRP_JUMP, CS_GRP_RET

BASE = r"D:/Gemes/Game.Dev.Story"
pe = pefile.PE(BASE + "/GameAssembly.dll")
image_base = pe.OPTIONAL_HEADER.ImageBase
img = pe.get_memory_mapped_image()

SEC = None
for s in pe.sections:
    if s.Name.rstrip(b"\0") == b"il2cpp":
        SEC = s
sec_va = image_base + SEC.VirtualAddress
sec_off = SEC.VirtualAddress
sec_size = SEC.Misc_VirtualSize

# method RVA map
lines = open(BASE + "/.tools/il2cpp_out/dump.cs", encoding="utf-8").read().splitlines()
methods = []
for i, l in enumerate(lines):
    m = re.match(r"\s*// RVA: 0x([0-9A-Fa-f]+)", l)
    if m and i + 1 < len(lines):
        sig = lines[i + 1].strip()
        methods.append((int(m.group(1), 16), sig))
methods.sort(key=lambda x: x[0])
mrvas = [m[0] for m in methods]

def method_of(rva):
    i = bisect.bisect_right(mrvas, rva) - 1
    if i >= 0:
        r, sig = methods[i]
        # sig may be very long; trim
        return f"{sig[:110]} (+0x{rva - r:x})"
    return "?"

ap = argparse.ArgumentParser()
ap.add_argument("--disp", default="")
ap.add_argument("--call", default="")
ap.add_argument("--out", default=None)
ap.add_argument("--ctx", type=int, default=6)
args = ap.parse_args()

disps = {int(x, 0) for x in args.disp.split(",") if x.strip()}
calls = {int(x, 0) for x in args.call.split(",") if x.strip()}

md = capstone.Cs(CS_ARCH_X86, CS_MODE_32)
md.detail = True

def fmt(ins):
    return f"{ins.address - image_base:08X}  {ins.mnemonic:<7} {ins.op_str}"

out = []
output = out.append
ring = []
pending = []  # [hitline, remaining]

code = bytes(img[sec_off:sec_off + sec_size])
for ins in md.disasm(code, sec_va):
    line = fmt(ins)
    hit = None
    if ins.group(CS_GRP_CALL) and ins.operands and ins.operands[0].type == CS_OP_IMM:
        tgt = ins.operands[0].imm - image_base
        if tgt in calls:
            hit = f"CALL {tgt:06X}"
    if hit is None and ins.operands:
        for op in ins.operands:
            if op.type == CS_OP_MEM and op.mem.disp in disps and op.mem.base != 5:
                hit = f"MEM disp={op.mem.disp:03X} base={md.reg_name(op.mem.base)}"
                break
    # flush pending before-context
    if hit:
        output("")
        output(f"=== HIT {hit} @ {line}")
        output(f"    at {method_of(ins.address - image_base)}")
        for r in ring:
            output("  | " + r)
        output("  > " + line)
        pending.append([f"  > {line}", args.ctx])
    else:
        for p in pending:
            output("  + " + line)
            p[1] -= 1
        pending = [p for p in pending if p[1] > 0]
    ring.append(line)
    if len(ring) > args.ctx:
        ring.pop(0)

text = "\n".join(out)
if args.out:
    open(args.out, "w", encoding="utf-8").write(text)
    print("wrote", args.out, len(out), "lines")
else:
    print(text)
