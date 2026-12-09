import collections
import math
import os
import struct

EX = r"D:/Gemes/Game.Dev.Story/extracted"
OUT = r"D:/Gemes/Game.Dev.Story/.tools"
lines = []

def add(s=""):
    lines.append(s)

# 1) PNG validity + sizes
pngs = []
for root, _, files in os.walk(EX):
    for fn in files:
        if fn.lower().endswith(".png"):
            p = os.path.join(root, fn)
            d = open(p, "rb").read()
            ok = d[:8] == b"\x89PNG\r\n\x1a\n" and b"IEND" in d[-32:]
            w = h = -1
            if d[:8] == b"\x89PNG\r\n\x1a\n" and len(d) >= 24:
                w, h = struct.unpack(">II", d[16:24])
            pngs.append((ok, w, h, len(d), os.path.relpath(p, EX)))
add(f"PNG total={len(pngs)} valid_sig={sum(1 for x in pngs if x[0])}")
big = sorted(pngs, key=lambda x: -x[3])[:8]
for ok, w, h, sz, rel in big:
    add(f"  {rel} {w}x{h} {sz}B sig={'OK' if ok else 'BAD'}")

# 2) language CSVs
add("\n[language CSVs]")
ld = os.path.join(EX, "language")
for fn in sorted(os.listdir(ld)):
    p = os.path.join(ld, fn)
    d = open(p, "rb").read()
    ok = d[:6] == b"@title"
    n = d.count(b"\r\n")
    add(f"  {fn:28s} {len(d):8d}B lines={n} head={d[:40]}")
first = open(os.path.join(ld, "GameDevStory_SC.csv"), "rb").read()
add("  SC sample:")
add("  " + first[:300].decode("utf-8", "replace").replace("\r\n", " | "))

# 3) xls text
add("\n[xls text]")
xd = os.path.join(EX, "xls")
for rel in ["English.lproj/text.txt", "English.lproj/talk.txt", "Japanese.lproj/talk.txt"]:
    p = os.path.join(xd, *rel.split("/"))
    d = open(p, "rb").read()
    add(f"  {rel:32s} {len(d):8d}B lines={d.count(b'\\n')}")
    add("  " + d[:220].decode("utf-8", "replace").replace("\r\n", " | "))

# 4) seb sample
add("\n[seb samples]")
for rel in ["office/floor1.seb", "kairolib/balloon.seb", "game/main00.seb"]:
    p = os.path.join(EX, *rel.split("/"))
    if os.path.exists(p):
        d = open(p, "rb").read()
        hist = collections.Counter(d)
        ent = -sum((c/len(d))*math.log2(c/len(d)) for c in hist.values()) if d else 0
        add(f"  {rel:24s} {len(d):7d}B entropy={ent:.2f} head={d[:40].hex(' ')}")

# 5) plain templates
add("\n[plain templates]")
pd = os.path.join(EX, "_plain")
for fn in ["language_pack_template_en.txt", "language_pack_template_ja.txt"]:
    d = open(os.path.join(pd, fn), "rb").read()
    cnt = collections.Counter()
    for ln in d.split(b"\n"):
        parts = ln.split(b",")
        if len(parts) > 1:
            cnt[parts[1].decode("ascii", "replace")] += 1
    add(f"  {fn}: lines={d.count(b'\\n')} types={dict(cnt)}")
    add("  " + d[:160].decode("utf-8", "replace").replace("\r\n", " | "))

# 6) class name hints
add("\n[MonoScript data-ish classes]")
ms = open(os.path.join(OUT, "monoscripts.txt"), encoding="utf-8").read().splitlines()
keys = ("data", "table", "master", "param", "const", "def", "setting", "kairo", "save", "lang")
hits = [m for m in ms if any(k in m.lower() for k in keys)]
add(f"  matches={len(hits)} / {len(ms)}")
for h in hits[:60]:
    add("  " + h)

open(os.path.join(OUT, "extract_summary.txt"), "w", encoding="utf-8").write("\n".join(lines))
print("written", len(lines), "lines")
