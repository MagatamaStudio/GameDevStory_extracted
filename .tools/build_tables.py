import csv, json, re, os

BASE = r"D:/Gemes/Game.Dev.Story"
OUT = os.path.join(BASE, "extracted", "data")
os.makedirs(OUT, exist_ok=True)

# ---- parse numeric rows ----
rows = {}
cur = None
for line in open(os.path.join(BASE, ".tools", "table_args.txt"), encoding="utf-8"):
    line = line.rstrip("\n")
    if line.startswith("## "):
        cur = line[3:].split(":")[0]
        rows[cur] = []
        continue
    m = re.match(r"\s+site (0x[0-9a-f]+) \| (.*?) \| this=", line)
    if not m:
        continue
    site = m.group(1)
    parts = [p.strip() for p in m.group(2).split(" | ")]
    rows[cur].append((site, parts))

# fix the one site (Super Famicom) that was misaligned and dropped by the parser
rows["AddHard"].append(("0x1b242b", ['4','1','NAME','1','4','7','8','11','7','30','64','4000000','50000','6000','400','0','0','0']))

# ---- names ----
names = {}
for line in open(os.path.join(BASE, ".tools", "lt_names.txt"), encoding="utf-8"):
    m = re.match(r"\s+(0x[0-9a-f]+)\t(\[0x[0-9a-f]+\]|None)\t(.*)", line)
    if not m:
        continue
    site, src, val = m.group(1), m.group(2), m.group(3).strip()
    if val.startswith("'") and val.endswith("'"):
        val = val[1:-1]
    elif val == "None":
        val = None
    names[site] = val

# ---- english map ----
raw = open(os.path.join(BASE, "extracted/xls/English.lproj/text.txt"), "rb").read().decode("utf-8-sig")
en = {}
for line in raw.split("\r\n"):
    if line.count("\t") == 1:
        ja, e = line.split("\t")
        if ja and e and ja not in en:
            en[ja] = e

SIGS = {
    "AddZyanru": ["TPoint","TEnabled","TName","THiyou","TNinki","TSigoto","TJobIndex","TJobLevel","THoukou0","THoukou1","THoukou2"],
    "AddNaiyo":  ["TPoint","TEnabled","TName","THiyou","TNinki","TSigoto","TPara0","TPara1","TPara2","THoukou0","THoukou1","THoukou2"],
    "AddHard":   ["TPoint","TEnabled","TName","TMaker","TGraph","TYear","TMonth","TEndYear","TEndMonth","TNinki","TSigoto","TSyukka","TLicenseNedan","TKaihatuhi","THiyouKeisu","TLSaiko","TLHatubai","TLShikin"],
}

result = {}
for cls, sig in SIGS.items():
    recs = []
    for site, parts in rows.get(cls, []):
        if parts and parts[0].startswith("mem:"):
            continue  # save/load site
        assert len(parts) == len(sig), (cls, site, len(parts), len(sig))
        name_ja = names.get(site)
        name_en = en.get(name_ja, "")
        rec = {"site": site, "name_ja": name_ja, "name_en": name_en}
        for k, v in zip(sig, parts):
            if k == "TName":
                rec[k] = name_ja
            else:
                rec[k] = int(v, 0) if re.match(r"^-?\d+$", v) else v
        recs.append(rec)
    recs.sort(key=lambda r: r["TPoint"])
    result[cls] = recs

# write CSVs
for cls, recs in result.items():
    cols = ["TPoint","TEnabled","name_ja","name_en"] + [c for c in SIGS[cls] if c not in ("TPoint","TEnabled","TName")]
    with open(os.path.join(OUT, cls + ".csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in recs:
            w.writerow(r)

with open(os.path.join(OUT, "game_tables.json"), "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

for cls in result:
    print(cls, len(result[cls]))
print("unmapped names:", [r["site"] for cls in result for r in result[cls] if not r["name_ja"]])
print("missing en:", [(r["TPoint"], r["name_ja"]) for cls in result for r in result[cls] if not r["name_en"]])
