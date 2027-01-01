"""Réduit les photos du site trop grandes (photos-actu/*.jpg) : 1120 px de large au plus, JPEG qualité 75.
Les pages les affichent à 560 px au plus, donc 1120 px reste net sur les écrans haute définition.
Usage : python3 -I tools/reduire_photos.py  (depuis la racine du dépôt ou n'importe où)."""
import glob, os
from PIL import Image
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX = 1120
gain = 0
for f in sorted(glob.glob(os.path.join(RACINE, "photos-actu", "*.jpg"))):
    avant = os.path.getsize(f)
    with Image.open(f) as im:
        if im.width <= MAX and avant < 160_000:
            continue
        im = im.convert("RGB")
        if im.width > MAX:
            im = im.resize((MAX, round(im.height * MAX / im.width)), Image.LANCZOS)
        tmp = f + ".tmp"
        im.save(tmp, "JPEG", quality=75, optimize=True, progressive=True)
    if os.path.getsize(tmp) < avant:
        os.replace(tmp, f); gain += avant - os.path.getsize(f)
    else:
        os.remove(tmp)
print(f"Photos réduites : {gain // 1024} Ko gagnés")
