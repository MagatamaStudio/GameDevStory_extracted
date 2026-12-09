import collections
import json
import os
import sys

import UnityPy

DATA = r"D:/Gemes/Game.Dev.Story/KairoGames_Data"
OUT = r"D:/Gemes/Game.Dev.Story/.tools/scan_report.json"

counts = collections.Counter()
text_assets = []
textures = []
sprites = []
monos = collections.Counter()
audios = []
fonts = []
errors = []

env = UnityPy.load(DATA)
for obj in env.objects:
    t = obj.type.name
    counts[t] += 1
    if t == "TextAsset":
        try:
            d = obj.read()
            raw = d.m_Script
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8", "replace")
            preview = raw[:300].replace("\n", "\\n")
            preview = preview.encode("utf-8", "replace").decode("utf-8")
            text_assets.append({
                "name": d.m_Name,
                "path": obj.container,
                "size": len(raw),
                "preview": preview,
            })
        except Exception as e:
            errors.append(f"TextAsset {obj.path_id}: {e}")
    elif t == "Texture2D":
        try:
            d = obj.read()
            textures.append({
                "name": d.m_Name,
                "width": d.m_Width,
                "height": d.m_Height,
                "format": str(getattr(d, "m_TextureFormat", "")),
                "path": obj.container,
            })
        except Exception as e:
            errors.append(f"Texture2D {obj.path_id}: {e}")
    elif t == "Sprite":
        try:
            d = obj.read()
            sprites.append({"name": d.m_Name, "path": obj.container})
        except Exception as e:
            errors.append(f"Sprite {obj.path_id}: {e}")
    elif t == "MonoBehaviour":
        try:
            d = obj.read()
            script = getattr(d, "m_Script", None)
            monos[str(script)] += 1
        except Exception:
            monos["<unreadable>"] += 1
    elif t == "AudioClip":
        audios.append(getattr(obj, "container", obj.path_id))
    elif t == "Font":
        fonts.append(getattr(obj, "container", obj.path_id))

report = {
    "counts": dict(counts.most_common()),
    "text_assets": text_assets,
    "textures_sample": textures[:200],
    "texture_count": len(textures),
    "sprite_count": len(sprites),
    "mono_scripts": dict(monos.most_common(50)),
    "audio_count": len(audios),
    "font_count": len(fonts),
    "errors": errors[:20],
}
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)

print("counts:", dict(counts.most_common()))
print("textassets:", len(text_assets), "textures:", len(textures), "sprites:", len(sprites))
print("mono scripts:", dict(monos.most_common(10)))
print("errors:", len(errors))
