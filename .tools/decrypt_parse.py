import os
import struct

OUT = r"D:/Gemes/Game.Dev.Story/.tools"
RAW = os.path.join(OUT, "raw")
DEC = os.path.join(OUT, "dec")
os.makedirs(DEC, exist_ok=True)

KEY = bytes(range(0, 256, 17))  # 00 11 22 ... FF

def xor(data):
    return bytes(b ^ KEY[i % 16] for i, b in enumerate(data))

def parse_archive(name, data):
    if len(data) < 16:
        return
    hdr = struct.unpack(">4I", data[:16])
    print(f"\n== {name} == size={len(data)} header={[hex(x) for x in hdr]}")
    off = 16
    names = []
    while off + 4 <= len(data):
        ln = struct.unpack(">I", data[off:off+4])[0]
        if ln == 0 or ln > 200 or off + 4 + ln > len(data):
            break
        s = data[off+4:off+4+ln]
        try:
            txt = s.decode("ascii")
        except UnicodeDecodeError:
            break
        if not all(32 <= ord(c) < 127 for c in txt):
            break
        names.append(txt)
        off += 4 + ln
    print(f"dir entries: {len(names)}  first: {names[:12]}")
    print(f"after dir offset: {off} (0x{off:x}), tail head: {data[off:off+64].hex(' ')}")
    return names, off

for fn in sorted(os.listdir(RAW)):
    if not fn.endswith(".orig.bin"):
        continue
    name = fn[:-9]
    data = open(os.path.join(RAW, fn), "rb").read()
    dec = xor(data)
    open(os.path.join(DEC, name + ".bin"), "wb").write(dec)
    parse_archive(name, dec)

# scan decrypted content for magic
print("\n--- magic scan ---")
for fn in sorted(os.listdir(DEC)):
    data = open(os.path.join(DEC, fn), "rb").read()
    hits = []
    for sig, label in [(b"\x89PNG", "PNG"), (b"OggS", "OGG"), (b"PK\x03\x04", "ZIP"), (b"\x1f\x8b", "GZIP")]:
        p = data.find(sig)
        if p >= 0:
            hits.append(f"{label}@{p}")
    zeros = data.count(0)
    print(f"{fn:24s} {len(data):9d}  zeros={zeros:8d}  {', '.join(hits) or '-'}")
