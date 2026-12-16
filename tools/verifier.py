"""Vérifie que chaque photo citée dans data.json s'affiche sur le site en ligne.
Usage : python3 -I verifier.py <data.json> [url du site]"""
import sys, json, subprocess
site = sys.argv[2] if len(sys.argv) > 2 else "https://martin02014.github.io/journal-auto/"
d = json.load(open(sys.argv[1], encoding="utf-8")); bad = []; n = 0
paths = [i["photo"] for e in d["editions"] for i in e["items"] if i.get("photo")] + [g["photo"] for g in d.get("galerie", [])]
for p in paths:
    n += 1
    r = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code} %{content_type}", site + p], capture_output=True, text=True).stdout
    if not r.startswith("200 image/"): bad.append(p + " -> " + r)
print(f"{n - len(bad)}/{n} photos OK")
for b in bad: print("MANQUANTE", b)
sys.exit(1 if bad else 0)
