"""Convertit une photo de la galerie en JPEG propre pour le site.
Usage : python3 -I photo.py <fichier source (octets ou base64)> <sortie .jpg>
Réduit à 1600 px max, qualité 80, et SUPPRIME toutes les métadonnées (dont la position GPS)."""
import sys, base64, io
from PIL import Image, ImageOps
raw = open(sys.argv[1], "rb").read()
try:
    img = Image.open(io.BytesIO(raw))
except Exception:
    txt = raw.decode("ascii", "ignore").strip()
    if txt.startswith("data:"):
        txt = txt.split(",", 1)[1]
    img = Image.open(io.BytesIO(base64.b64decode(txt)))
img = ImageOps.exif_transpose(img).convert("RGB")
img.thumbnail((1600, 1600))
clean = Image.new("RGB", img.size); clean.paste(img)
clean.save(sys.argv[2], "JPEG", quality=80, optimize=True)
print("OK", clean.size)
