import collections
import math
import os

EX = r"D:/Gemes/Game.Dev.Story/extracted2"
OUT = r"D:/Gemes/Game.Dev.Story/.tools"
out = []

def add(s=""):
    out.append(s)

exts = collections.Counter()
total = 0
png_dims = collections.Counter()
for root, _, files in os.walk(EX):
    for fn in files:
        p = os.path.join(root, fn)
        sz = os.path.getsize(p)
        total += sz
        exts[os.path.splitext(fn)[1].lower() or "<none>"] += 1
        if fn.lower().endswith(".png"):
            d = open(p, "rb").read(32)
            if d[:8] == b"\x89PNG\r\n\x1a\n":
                import struct
                w, h = struct.unpack(">II", d[16:24])
                png_dims[(w, h)] += 1
add(f"total files={sum(exts.values())} bytes={total}")
add("by ext: " + ", ".join(f"{k}:{v}" for k, v in exts.most_common()))
add("png dims top: " + ", ".join(f"{w}x{h}:{c}" for (w, h), c in png_dims.most_common(12)))

# xls text samples
add("\n[xls files]")
xd = os.path.join(EX, "xls")
for root, _, files in os.walk(xd):
    for fn in sorted(files):
        p = os.path.join(root, fn)
        d = open(p, "rb").read()
        rel = os.path.relpath(p, xd)
        nl = d.count(b"\r\n")
        add(f"  {rel:42s} {len(d):7d}B rows={nl}")
add("\n[bonus.txt sample]")
p = os.path.join(xd, "English.lproj", "bonus.txt")
d = open(p, "rb").read()
add(d[:400].decode("utf-8", "replace").replace("\r\n", " | "))
add("\n[mission.txt sample]")
p = os.path.join(xd, "English.lproj", "mission.txt")
d = open(p, "rb").read()
add(d[:400].decode("utf-8", "replace").replace("\r\n", " | "))
add("\n[text.txt last 300]")
p = os.path.join(xd, "English.lproj", "text.txt")
d = open(p, "rb").read()
add(d[-300:].decode("utf-8", "replace").replace("\r\n", " | "))

# seb samples
add("\n[seb / inf]")
for rel in ["office/floor1.seb", "game/backlight.seb", "game/img.inf", "game/seb.inf"]:
    p = os.path.join(EX, *rel.split("/"))
    d = open(p, "rb").read()
    hist = collections.Counter(d)
    ent = -sum((c/len(d))*math.log2(c/len(d)) for c in hist.values()) if d else 0
    add(f"  {rel:24s} {len(d):7d}B entropy={ent:.2f} head={d[:32].hex(' ')}")
    if rel.endswith(".inf"):
        add("    text: " + d[:160].decode("utf-8", "replace").replace("\r\n", " | "))

# resources dat
add("\n[KairoLibrary.dll-resources.dat]")
p = r"D:/Gemes/Game.Dev.Story/KairoGames_Data/il2cpp_data/Resources/KairoLibrary.dll-resources.dat"
d = open(p, "rb").read()
add(f"  size={len(d)} head={d[:32].hex(' ')}")
for sig, label in [(b"\x89PNG", "PNG"), (b"PK\x03\x04", "ZIP"), (b"\x1f\x8b", "GZIP"), (b"{\"", "JSON")]:
    add(f"  {label}@{d.find(sig)}")
add("  printable runs:")
import re
runs = re.findall(rb"[\x20-\x7e]{8,}", d)[:15]
for r in runs:
    add("    " + r.decode("ascii", "replace"))

open(os.path.join(OUT, "inventory.txt"), "w", encoding="utf-8").write("\n".join(out))
print("written", len(out))
