import re

DUMP = r"D:/Gemes/Game.Dev.Story/.tools/il2cpp_out/dump.cs"
text = open(DUMP, encoding="utf-8", errors="replace").read()
lines = text.splitlines()

# parse class blocks with TypeDefIndex
cls_re = re.compile(r"^(?:public|internal|private|protected|abstract|sealed|\s)*\s*(?:class|struct)\s+([^\s:<{]+).*TypeDefIndex:\s*(\d+)")
classes = []
cur = None
for i, ln in enumerate(lines):
    m = cls_re.match(ln)
    if m:
        cur = {"name": m.group(1), "idx": int(m.group(2)), "line": i, "fields": []}
        classes.append(cur)
        continue
    if cur is not None:
        s = ln.strip()
        if s.startswith("// Fields"):
            continue
        if s.startswith("// Methods"):
            cur = None
            continue
        if "//" in s and ("0x" in s or s.endswith("//")):
            # field line: type name; // 0xNN
            decl = s.split("//")[0].strip()
            if decl.endswith(";"):
                cur["fields"].append(decl)

print("classes:", len(classes))
focus = [c for c in classes if c["idx"] >= 3742 and "<" not in c["name"]]
print("assembly-csharp-ish:", len(focus))
for c in focus:
    statics = [f for f in c["fields"] if " static " in (" " + f + " ") and " const " not in (" " + f + " ")]
    arrays = [f for f in statics if "[]" in f]
    if arrays or any(k in c["name"].lower() for k in ("data", "table", "master", "param", "const", "genre", "staff", "game", "info")):
        print(f"\n{c['idx']} {c['name']} statics={len(statics)} arrays={len(arrays)}")
        for f in arrays[:20]:
            print("   A:", f)
        if not arrays:
            for f in statics[:8]:
                print("   S:", f)
