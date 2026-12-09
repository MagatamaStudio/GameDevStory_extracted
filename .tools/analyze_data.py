import collections
import os

import UnityPy

DATA = r"D:/Gemes/Game.Dev.Story/KairoGames_Data"
OUT = r"D:/Gemes/Game.Dev.Story/.tools"

env = UnityPy.load(DATA)

# 1) MonoScript names
rows = []
for obj in env.objects:
    if obj.type.name == "MonoScript":
        try:
            d = obj.read()
            ns = getattr(d, "m_Namespace", "") or ""
            cls = getattr(d, "m_ClassName", "") or ""
            asm = getattr(d, "m_AssemblyName", "") or ""
            rows.append(f"{asm}\t{ns}\t{cls}")
        except Exception as e:
            rows.append(f"<err>\t\t{e}")
with open(os.path.join(OUT, "monoscripts.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(sorted(set(rows))))
print("MonoScript count:", len(set(rows)))

# 2) recover original TextAsset bytes (undo surrogateescape) and analyze
import zlib

def analyze(name, raw):
    n = len(raw)
    hist = collections.Counter(raw)
    entropy = 0.0
    from math import log2
    for c in hist.values():
        p = c / n
        entropy -= p * log2(p)
    sig = []
    if raw[:2] == b"\x78\x9c":
        sig.append("zlib")
    if raw[:2] == b"\x1f\x8b":
        sig.append("gzip")
    if raw[:4] == b"\x04\x22\x4d\x18":
        sig.append("lz4")
    return f"{name:34s} {n:9d}  entropy={entropy:5.2f}  sig={','.join(sig) or '-'}  head={raw[:24].hex(' ')}"

lines = []
for obj in env.objects:
    if obj.type.name != "TextAsset":
        continue
    d = obj.read()
    s = d.m_Script
    if isinstance(s, bytes):
        raw = s
    else:
        raw = s.encode("utf-8", "surrogateescape")
    with open(os.path.join(OUT, "raw", d.m_Name + ".orig.bin"), "wb") as f:
        f.write(raw)
    line = analyze(d.m_Name, raw)
    lines.append(line)
    print(line)

# try zlib/gzip/lz4 at several offsets on the big blobs
print("--- decompress attempts ---")
for name in ["game", "office", "language", "system", "xls", "com", "load"]:
    path = os.path.join(OUT, "raw", name + ".orig.bin")
    raw = open(path, "rb").read()
    found = False
    for off in (0, 8, 16, 32):
        try:
            out = zlib.decompress(raw[off:])
            print(name, "zlib @", off, "->", len(out), "bytes")
            found = True
            break
        except Exception:
            pass
    if not found:
        import gzip
        for off in (0, 8, 16, 32):
            try:
                out = gzip.decompress(raw[off:])
                print(name, "gzip @", off, "->", len(out), "bytes")
                found = True
                break
            except Exception:
                pass
    if not found:
        print(name, "no zlib/gzip match")
