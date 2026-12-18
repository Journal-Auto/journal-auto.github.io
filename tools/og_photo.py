"""Récupère la photo (og:image) d'une page du SITE PRESSE OFFICIEL d'une marque pour une nouveauté sans photo.
Les articles de médias ou de blogs sont refusés : leurs photos ne sont pas à nous (droit d'auteur).
Usage : python3 -I og_photo.py <url article> <sortie .jpg> <credits.json> <clé AAAA-MM-JJ-n>
Ne contourne aucun refus : si le site répond 403 ou n'a pas d'og:image, on abandonne."""
import sys, re, html, subprocess, io, json, os
from PIL import Image
url, out, cred, key = sys.argv[1:5]
if not url.startswith("https://"): sys.exit("url non https")
# Seulement les sites presse officiels des marques (droit d'auteur) : voir tools/sources_photos.json
OFF = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sources_photos.json"), encoding="utf-8"))
hote = re.sub(r"^www\.", "", url.split("/")[2].split(":")[0].lower())
if not any(hote == d or hote.endswith("." + d) for d in OFF if not d.startswith("_")):
    sys.exit("source non officielle : prends la photo sur le site presse de la marque")
r = subprocess.run(["curl", "-sL", "--max-time", "25", "-A", "Mozilla/5.0", "-w", "\\n%{http_code}", url], capture_output=True).stdout.decode("utf-8", "ignore")
page, code = r.rsplit("\n", 1)
if code != "200": sys.exit("refus " + code)
m = re.search(r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\'][^>]*content=["\']([^"\']+)', page) or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\']og:image', page)
if not m: sys.exit("pas d'og:image")
img = html.unescape(m.group(1)).strip().replace(" ", "%20")
if not img.startswith("https://"): sys.exit("image non https")
raw = subprocess.run(["curl", "-sL", "--max-time", "25", "-A", "Mozilla/5.0", img], capture_output=True).stdout
im = Image.open(io.BytesIO(raw)).convert("RGB"); im.thumbnail((1600, 1600))
if im.width < 1000: print("ATTENTION image petite", im.size, "- cherche une version plus grande sur le site presse si possible")
c = Image.new("RGB", im.size); c.paste(im); c.save(out, "JPEG", quality=86, optimize=True, progressive=True)
try: d = json.load(open(cred, encoding="utf-8"))
except Exception: d = {}
d[key] = re.sub(r"^www\.", "", url.split("/")[2]); json.dump(d, open(cred, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("OK", c.size)
