import os
import struct

OUT = r"D:/Gemes/Game.Dev.Story/.tools"
RAW = os.path.join(OUT, "raw")
DEC = os.path.join(OUT, "dec")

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

def load(name, xored):
    data = open(os.path.join(RAW, name + ".orig.bin"), "rb").read()
    if xored:
        KEY = bytes(range(0, 256, 17))
        data = bytes(b ^ KEY[i % 16] for i, b in enumerate(data))
    return data

def try_extract(name, data):
    names, endoff = parse_names(data)
    n = len(names)
    if n == 0:
        return None
    # candidate: n offsets then n sizes at endoff
    for extra in (0, -4, 4, 8):
        table_end = endoff + 8 * n + extra
        if table_end > len(data):
            continue
        offs = struct.unpack(">%dI" % n, data[endoff:endoff+4*n])
        sizes = struct.unpack(">%dI" % n, data[endoff+4*n:endoff+8*n])
        base = table_end
        ok = True
        previews = []
        for i in range(min(n, 3)):
            s = base + offs[i]
            e = s + sizes[i]
            if s < 0 or e > len(data) or sizes[i] == 0:
                ok = False
                break
            previews.append(data[s:s+40])
        if ok:
            return names, offs, sizes, base, previews
    return names, None, None, None, []

for name, xored in [("language", True), ("xls", True), ("office", True), ("kairolib", False), ("game", True), ("system", True), ("com", True), ("load", True)]:
    data = load(name, xored)
    r = try_extract(name, data)
    print("\n==", name, "==")
    if not r or r[1] is None:
        print("extract layout FAILED; names:", len(r[0]) if r else 0)
        continue
    names, offs, sizes, base, previews = r
    print(f"names={len(names)} base={base} sum_sizes={sum(sizes)} remain={len(data)-base}")
    for nm, pv in zip(names[:3], previews):
        print("  ", nm, "->", pv[:40].hex(" "))

print("\n--- plain filelist ---")
print(open(os.path.join(RAW, "filelist.orig.bin"), "rb").read().decode("utf-8", "replace"))
print("\n--- plain applist head/tail ---")
al = open(os.path.join(RAW, "applist.txt.orig.bin"), "rb").read().decode("utf-8", "replace")
print(al[:600])
print("...")
print(al[-400:])
print("\n--- plain snd ---")
print(open(os.path.join(RAW, "snd.orig.bin"), "rb").read().decode("utf-8", "replace"))
