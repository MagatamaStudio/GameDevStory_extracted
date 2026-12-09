import json
import re

import pefile

OUT = r"D:/Gemes/Game.Dev.Story/.tools"
jp = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")

lits = json.load(open(r"D:/Gemes/Game.Dev.Story/.tools/il2cpp_out/stringliteral.json", encoding="utf-8"))
jp_lits = [x for x in lits if jp.search(x["value"])]
print("total literals", len(lits), "japanese", len(jp_lits))
for x in jp_lits[:40]:
    print(x["address"], x["value"][:60])

pe = pefile.PE(r"D:/Gemes/Game.Dev.Story/GameAssembly.dll")
base = pe.OPTIONAL_HEADER.ImageBase
img = pe.get_memory_mapped_image()
for word in ["アクション", "RPG", "シミュレーション", "パズル"]:
    for enc in ("utf-16-le", "utf-8"):
        b = word.encode(enc)
        pos = img.find(b)
        print(word, enc, "found@", hex(pos) if pos >= 0 else "-")

# references to slot RVA 0x109aacc
slot_rva = 0x109aacc
pat = (base + slot_rva).to_bytes(4, "little")
refs = []
start = 0
while True:
    p = img.find(pat, start)
    if p < 0:
        break
    refs.append(p)
    start = p + 1
print("refs to slot", [hex(r) for r in refs[:20]])
