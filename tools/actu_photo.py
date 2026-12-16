"""Extrait la photo d'une actualité « nouveautés » depuis un export db_get (collection images).
Usage : python3 -I actu_photo.py <export db_get> <sortie .jpg>
Garde 1200 px max, JPEG qualité 82, sans métadonnées."""
import sys, json, base64, io
from PIL import Image
data = None
for line in open(sys.argv[1], encoding="utf-8"):
    i = line.find("{")
    if i < 0:
        continue
    try:
        d = json.loads(line[i:])
    except Exception:
        continue
    v = d.get("data", d)
    if isinstance(v, dict) and isinstance(v.get("data"), str):
        data = v["data"]; break
if not data or not data.startswith("data:image/"):
    sys.exit("pas d'image")
img = Image.open(io.BytesIO(base64.b64decode(data.split(",", 1)[1]))).convert("RGB")
img.thumbnail((1200, 1200))
clean = Image.new("RGB", img.size); clean.paste(img)
clean.save(sys.argv[2], "JPEG", quality=82, optimize=True)
print("OK", clean.size)
