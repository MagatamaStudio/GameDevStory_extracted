import os
import struct

OUT = r"D:/Gemes/Game.Dev.Story/.tools"
RAW = os.path.join(OUT, "raw")
EX = r"D:/Gemes/Game.Dev.Story/extracted2"
KEY = bytes(range(0, 256, 17))
XORED = {"game", "office", "language", "system", "xls", "com", "load"}

def unxor(d):
    return bytes(b ^ KEY[i % 16] for i, b in enumerate(d))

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

def extract(name, data):
    names, endoff = parse_names(data)
    n = len(names)
    sizes = struct.unpack(">%dI" % n, data[endoff+4*n:endoff+8*n])
    flags = data[endoff+8*n:endoff+9*n]
    pos = endoff + 9*n
    payloads = []
    ok = True
    for i in range(n):
        if pos + 4 > len(data) or struct.unpack(">I", data[pos:pos+4])[0] != sizes[i]:
            ok = False
            break
        pos += 4
        payloads.append(data[pos:pos+sizes[i]])
        pos += sizes[i]
    if not ok:
        return None, names, flags
    # data order swaps the two .inf files relative to name order
    order = list(range(n))
    if name != "language" and names[:2] == ["img.inf", "seb.inf"]:
        order[0], order[1] = 1, 0
    root = os.path.join(EX, name)
    for i in range(n):
        nm = names[i]
        payload = payloads[order[i]]
        safe = nm.replace("\\", "/").lstrip("/").replace("..", "_")
        path = os.path.join(root, *safe.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(payload)
    png_ok = sum(1 for nm, p in zip(names, [payloads[order[i]] for i in range(n)]) if nm.lower().endswith(".png") and p[:8] == b"\x89PNG\r\n\x1a\n")
    png_n = sum(1 for nm in names if nm.lower().endswith(".png"))
    return (n, png_n, png_ok, sorted(set(flags))[:10], len(set(flags))), names, flags

for name in ["game", "office", "kairolib", "com", "system", "xls", "language", "load"]:
    data = open(os.path.join(RAW, name + ".orig.bin"), "rb").read()
    if name in XORED:
        data = unxor(data)
    r, names, flags = extract(name, data)
    print(f"{name:10s} -> {r}")
