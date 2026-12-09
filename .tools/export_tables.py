import json, re, os, csv, struct

BASE = r"D:/Gemes/Game.Dev.Story"
OUT = os.path.join(BASE, "extracted", "data")
TBL = os.path.join(OUT, "add_tables")
os.makedirs(TBL, exist_ok=True)

# ---- signatures from dump.cs ----
lines = open(os.path.join(BASE, ".tools/il2cpp_out/dump.cs"), encoding="utf-8").read().splitlines()
cur = None
SIG = {}
for i, l in enumerate(lines):
    if "class GameForm " in l: cur = "GameForm"
    m = re.match(r"\s*// RVA: 0x([0-9A-Fa-f]+)", l)
    if m and cur == "GameForm" and i + 1 < len(lines):
        sig = lines[i + 1].strip()
        mm = re.match(r"public .*?(Add\w+)\((.*)\)", sig)
        if mm:
            raw = mm.group(2).strip()
            params = []
            if raw:
                for p in raw.split(","):
                    p = p.strip()
                    t, n = p.split(" ", 1) if " " in p else ("", p)
                    params.append((t, n))
            SIG[mm.group(1)] = params

# ---- string tables ----
lt = {int(e["address"], 16): e["value"] for e in json.load(open(os.path.join(BASE, ".tools/il2cpp_out/stringliteral.json"), encoding="utf-8"))}
script = json.load(open(os.path.join(BASE, ".tools/Il2CppDumper/script.json"), encoding="utf-8"))
ss = {e["Address"]: e["Value"] for e in script.get("ScriptString", [])}
raw = open(os.path.join(BASE, "extracted/xls/English.lproj/text.txt"), "rb").read().decode("utf-8-sig")
en = {}
for line in raw.split("\r\n"):
    if line.count("\t") == 1:
        ja, e = line.split("\t")
        if ja and e and ja not in en:
            en[ja] = e

def conv(v):
    kind = v[0]
    if kind == "i": return v[1]
    if kind == "lt": return v[1]
    if kind == "slot":
        return ss.get(v[1], "<slot:0x%X>" % v[1])
    return "<%s:%s>" % (kind, v[1] if len(v) > 1 else "")

add = json.load(open(os.path.join(BASE, ".tools/add_all.json"), encoding="utf-8"))
# AddObjec TX/TY read DeskZahyou[KaishaOffice][1][0/1] at runtime
OBJEC_DESK = {"0x1ace44", "0x1acf33", "0x1ad022", "0x1ad111",
              "0x1ad445", "0x1ad534", "0x1ad623", "0x1ad712"}
for r in add.get("AddObjec", []):
    if r["site"] in OBJEC_DESK:
        r["args"][2] = ("expr", "DeskZahyou[KaishaOffice][1][0]")
        r["args"][3] = ("expr", "DeskZahyou[KaishaOffice][1][1]")
result = {}
for method, recs in add.items():
    params = SIG[method]
    rows = []
    for r in recs:
        args = r["args"]
        assert len(args) == len(params) + 2, (method, r["site"], len(args))
        row = {"site": r["site"]}
        for (typ, nm), v in zip(params, args[1:1 + len(params)]):
            row[nm] = conv(v)
            if typ == "string":
                row[nm + "_en"] = en.get(row[nm], "")
        rows.append(row)
    result[method] = {"signature": [{"type": t, "name": n} for t, n in params], "rows": rows}
    idx = next((n for t, n in params if n in ("TPoint", "TIndex", "T0", "P0", "TSyurui")), None)
    if idx:
        rows.sort(key=lambda r: r[idx] if isinstance(r[idx], int) else 0)

    str_params = [n for t, n in params if t == "string"]
    cols = ["site"]
    for t, n in params:
        cols.append(n)
        if n in str_params: cols.append(n + "_en")
    with open(os.path.join(TBL, method + ".csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)

with open(os.path.join(TBL, "add_tables.json"), "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

# ---- literal arrays (cctor) ----
cc = json.load(open(os.path.join(BASE, ".tools/cctor_arrays.json"), encoding="utf-8"))
lit = []
for e in cc["arrays"]:
    lit.append({"source": "GameForm..cctor", "id": e["id"], "field": e["parent"],
                "role": e.get("role", "field"), "row": e["row"],
                "length": e["len"], "hash": e["hash"], "data": e["data"]})

# ---- literal arrays (ctor) ----
met = open(os.path.join(BASE, "KairoGames_Data/il2cpp_data/Metadata/global-metadata.dat"), "rb").read()
hash2blob = {}
for l in lines:
    m = re.search(r"__StaticArrayInitTypeSize=(\d+)\s+([0-9A-F]{40})\s+/\*Metadata offset (0x[0-9A-Fa-f]+)\*/", l)
    if m:
        hash2blob[m.group(2)] = met[int(m.group(3), 16):int(m.group(3), 16) + int(m.group(1))]
CTOR = [
    ("EFF33C65A4F3862C231F9E4D6FEFA7B34398DBF2", "imgHardware_list", None, 5),
    ("79309C2A3119F1EE514180548DC540ACAE7872D8", "BodyFaceUke", 0, 14),
    ("2A3672521CFB885BD8D41F22979F41C41A016D96", "BodyFaceUke", 1, 14),
    ("4F61D5E238C76ABCA355B86EE0F908E3F426C6A8", "TEv", 0, 25),
    ("92F056B5B645E9B56B249E263AC4A09CFFA5F239", "TEv", 1, 34),
]
for i, (h, field, row, n) in enumerate(CTOR):
    blob = hash2blob[h]
    data = list(struct.unpack("<%di" % n, blob[:4 * n]))
    lit.append({"source": "GameForm..ctor", "id": 1000 + i, "field": field,
                "role": "field" if row is None else "row", "row": row,
                "length": n, "hash": h, "data": data})

with open(os.path.join(OUT, "literal_arrays.json"), "w", encoding="utf-8") as f:
    json.dump(lit, f, ensure_ascii=False, indent=2)
with open(os.path.join(OUT, "literal_arrays.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["source", "field", "role", "row", "length", "data"])
    for e in lit:
        w.writerow([e["source"], e["field"], e["role"], e["row"], e["length"], json.dumps(e["data"])])

print("tables", len(result), "rows", sum(len(v["rows"]) for v in result.values()))
print("literal arrays", len(lit))
print("files", sorted(os.listdir(TBL))[:5], "...")
