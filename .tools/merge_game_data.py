import json, os, hashlib

BASE = r"D:/Gemes/Game.Dev.Story"
OUT = os.path.join(BASE, "extracted", "data")

tables = json.load(open(os.path.join(OUT, "add_tables/add_tables.json"), encoding="utf-8"))
literal = json.load(open(os.path.join(OUT, "literal_arrays.json"), encoding="utf-8"))
legacy = json.load(open(os.path.join(OUT, "game_tables.json"), encoding="utf-8"))
combo = json.load(open(os.path.join(OUT, "combo_table.json"), encoding="utf-8"))

data = {
    "meta": {
        "game": "Game Dev Story / ゲーム発展国++ (KairoGames)",
        "build": "Unity 2019.4.33f1, IL2CPP x86, metadata v24.4",
        "extraction": "IL2CPP NewGamePara / GameForm..cctor / GameForm..ctor + global-metadata array literals",
        "extracted_at": "2026-12-02",
        "usage": "local personal offline use only",
        "counts": {
            "tables": len(tables),
            "table_rows": sum(len(v["rows"]) for v in tables.values()),
            "literal_arrays": len(literal),
        },
        "checks": [
            "AddZyanru/AddNaiyo/AddHard re-extraction diff vs legacy game_tables.json = 0",
            "all Add* call-site arg counts match dump.cs signatures",
        ],
        "known_runtime_expressions": {
            "AddObjec.TX/TY": "8 rows = DeskZahyou[KaishaOffice][1][0/1] (runtime desk position)"
        },
    },
    "tables": tables,
    "literal_arrays": literal,
    "legacy_named_tables": legacy,
    "combo_table": combo,
}
path = os.path.join(OUT, "game_data.json")
with open(path, "w", encoding="utf-8", newline="") as f:
    json.dump(data, f, ensure_ascii=False, indent=1)
print("wrote", path, os.path.getsize(path), "bytes")
