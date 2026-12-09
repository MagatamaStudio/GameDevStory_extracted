import os
import struct
import collections

OUT = r"D:/Gemes/Game.Dev.Story/.tools"
RAW = os.path.join(OUT, "raw")
DEC = os.path.join(OUT, "dec")

XORED = {"game", "office", "language", "system", "xls", "com", "load"}

def load_plain(name):
    return open(os.path.join(RAW, name + ".orig.bin"), "rb").read()

def parse_dir(data):
    if len(data) < 12:
        return None
    count = struct.unpack(">I", data[0:4])[0]
    field2 = struct.unpack(">I", data[4:8])[0]
    field3 = struct.unpack(">I", data[8:12])[0]
    off = 12
    names = []
    while off + 4 <= len(data) and len(names) < count:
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
    return count, field2, field3, names, off

report = []
for name in ["kairolib"] + sorted(XORED):
    data = load_plain(name)
    if name in XORED:
        KEY = bytes(range(0, 256, 17))
        data = bytes(b ^ KEY[i % 16] for i, b in enumerate(data))
    r = parse_dir(data)
    if not r:
        continue
    count, f2, f3, names, endoff = r
    exts = collections.Counter(os.path.splitext(n)[1].lower() or "<none>" for n in names)
    report.append(f"\n== {name} == size={len(data)} hdr=({count},{f2},{f3}) parsed={len(names)} dir_end={endoff} tail={len(data)-endoff}")
    report.append("exts: " + ", ".join(f"{k}:{v}" for k, v in exts.most_common(20)))
    report.append("first 40: " + ", ".join(names[:40]))
    report.append("last 10: " + ", ".join(names[-10:]))
    # save names
    with open(os.path.join(OUT, "names_" + name + ".txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(names))
    # dump structure right after directory
    report.append("after-dir hex: " + data[endoff:endoff+96].hex(" "))

open(os.path.join(OUT, "dirs.txt"), "w", encoding="utf-8").write("\n".join(report))
print("\n".join(report))
