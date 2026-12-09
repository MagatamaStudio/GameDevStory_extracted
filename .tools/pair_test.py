import os
import struct

OUT = r"D:/Gemes/Game.Dev.Story/.tools"
RAW = os.path.join(OUT, "raw")
KEY = bytes(range(0, 256, 17))

def unxor(data):
    return bytes(b ^ KEY[i % 16] for i, b in enumerate(data))

def parse_names(data):
    off = 12
    names = []
    while off + 4 <= len(data):
        ln = struct.unpack(">I", data[off:off+4])[0]
        if ln == 0 or ln > 512 or off + 4 + ln > len(data):
            break
        raw = data[off+4:off+4+ln]
        try:
            s = raw.decode("utf-8")
        except UnicodeDecodeError:
            break
        if any(ord(c) < 32 for c in s):
            break
        names.append(s)
        off += 4 + ln
    return names, off

for name in ["office", "language", "game"]:
    data = unxor(open(os.path.join(RAW, name + ".orig.bin"), "rb").read())
    names, endoff = parse_names(data)
    n = len(names)
    offs = struct.unpack(">%dI" % n, data[endoff:endoff+4*n])
    sizes = struct.unpack(">%dI" % n, data[endoff+4*n:endoff+8*n])
    base0 = endoff + 8*n
    print(f"\n== {name} n={n} base0={base0}")
    for i in [0, 1, 2, 3, 10, n-1]:
        pos = base0 + 12 + offs[i]
        sz = struct.unpack(">I", data[pos:pos+4])[0] if pos+4 <= len(data) else -1
        head = data[pos+4:pos+28]
        print(f"  i={i:4d} name={names[i]:24s} offs={offs[i]:8d} size_tbl={sizes[i]:8d} size_field={sz:8d} head={head[:16]!r}")
