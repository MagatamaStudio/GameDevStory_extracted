import os
import struct

OUT = r"D:/Gemes/Game.Dev.Story/.tools"
RAW = os.path.join(OUT, "raw")
KEY = bytes(range(0, 256, 17))

def unxor(d):
    return bytes(b ^ KEY[i % 16] for i, b in enumerate(d))

def hexwin(data, start, end):
    out = []
    for p in range(start, end, 16):
        chunk = data[p:min(p+16, end)]
        hx = " ".join(f"{b:02x}" for b in chunk)
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        out.append(f"{p:08x}  {hx:<48}  {asc}")
    return out

for name, anchors in [("game", [3620, 5550, 5745, 5590]), ("office", [4099, 6270, 6699])]:
    data = unxor(open(os.path.join(RAW, name + ".orig.bin"), "rb").read())
    print(f"\n===== {name} len={len(data)} =====")
    for a in anchors:
        print(f"--- window @ {a} ---")
        print("\n".join(hexwin(data, max(0, a-32), min(len(data), a+64))))
