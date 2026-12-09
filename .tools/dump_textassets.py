import os

import UnityPy

DATA = r"D:/Gemes/Game.Dev.Story/KairoGames_Data"
OUT = r"D:/Gemes/Game.Dev.Story/.tools/raw"
os.makedirs(OUT, exist_ok=True)

env = UnityPy.load(DATA)
for obj in env.objects:
    if obj.type.name != "TextAsset":
        continue
    d = obj.read()
    raw = d.m_Script
    if isinstance(raw, str):
        raw = raw.encode("utf-8", "surrogatepass")
    fn = os.path.join(OUT, d.m_Name + ".bin")
    with open(fn, "wb") as f:
        f.write(raw)
    head = raw[:48].hex(" ")
    print(f"{d.m_Name:34s} {len(raw):8d}  {head}")
