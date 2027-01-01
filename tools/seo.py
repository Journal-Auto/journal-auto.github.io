"""Fichiers pour les moteurs de recherche (demandé le 18 décembre 2026).

Usage : python3 -I tools/seo.py [dossier du site]   (par défaut : le dossier parent de tools/)

À partir de data.json (et fiches-complement.json), écrit :
  - hypercars/<marque-modele>.html : une vraie page par fiche technique ;
  - editions/<AAAA-MM-JJ>.html     : une page par édition du journal ;
  - hypercars/index.html, editions/index.html : les listes ;
  - sitemap.xml et feed.xml (flux RSS).
Les pages déjà créées ne sont jamais supprimées (data.json ne garde que 31 jours) :
elles restent en ligne et dans le sitemap. Le script ne met que la date des données
dans les fichiers (pas l'heure du lancement), donc il ne change rien si data.json n'a pas changé.
"""
import datetime
import html
import json
import os
import re
import sys
import unicodedata
from email.utils import format_datetime

SITE_URL = "https://journal-auto.github.io/"
NOM = "Journal auto"
SITE = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUB = {"nouveautes": "Nouveautés", "electrique": "Électrique", "marche": "Industrie et marché"}
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def e(v):
    return html.escape(str(v or ""), quote=True)


def url_ok(v):
    return v if isinstance(v, str) and v.startswith("https://") else None


def slug(t):
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:80] or "page"


def date_ok(v):
    return isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) is not None


def date_fr(d):
    try:
        x = datetime.date.fromisoformat(d)
    except Exception:
        return d or ""
    return "%d %s %d" % (x.day, MOIS[x.month - 1], x.year)


def ecrire(chemin, contenu):
    """N'écrit que si le contenu change (pas de commit inutile)."""
    chemin = os.path.join(SITE, chemin)
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    try:
        if open(chemin, encoding="utf-8").read() == contenu:
            return False
    except FileNotFoundError:
        pass
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(contenu)
    return True


def lire_json(chemin, defaut):
    try:
        return json.load(open(os.path.join(SITE, chemin), encoding="utf-8"))
    except Exception:
        return defaut


STYLE = """:root{--bg:#E9EBEE;--panel:#fff;--fg:#111317;--muted:#59606A;--line:#CDD1D7;--accent:#D50000}
@media (prefers-color-scheme:dark){:root{--bg:#0C0D0F;--panel:#17191D;--fg:#ECEEF1;--muted:#A3A9B2;--line:#2A2E35}}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 "Saira",system-ui,sans-serif}
main{max-width:760px;margin:0 auto;padding:20px 18px 60px}
.box{background:var(--panel);border-radius:14px;padding:4px 22px 18px;margin-top:16px}
h1,h2,h3{font-family:"Saira Condensed","Arial Narrow",sans-serif;line-height:1.15}
h1{font-size:34px;margin:10px 0 4px} h2{font-size:24px;margin:22px 0 6px} h3{font-size:21px;margin:18px 0 4px}
a{color:var(--accent)} .muted{color:var(--muted);font-size:14px}
.big{font:italic 800 2.4rem/1.1 "Saira Condensed","Arial Narrow",sans-serif;color:var(--accent);margin:12px 0}
dl{display:grid;grid-template-columns:max-content 1fr;gap:6px 16px;margin:12px 0} dt{color:var(--muted)} dd{margin:0}
img{max-width:100%;height:auto;border-radius:10px} ul.l{padding-left:18px} ul.l li{margin:6px 0}
.cta{display:inline-block;margin-top:18px;background:var(--accent);color:#fff;padding:10px 18px;border-radius:10px;text-decoration:none;font-weight:600}
.chip{display:inline-block;font-size:13px;font-weight:600;color:var(--accent);text-transform:uppercase;letter-spacing:.04em}"""


def page(chemin, titre, description, corps, jsonld=None, image=None):
    """Page HTML statique complète. chemin = chemin relatif dans le site (ex. hypercars/x.html)."""
    prof = chemin.count("/")
    rac = "../" * prof or "./"
    url = SITE_URL + (chemin[:-10] if chemin.endswith("index.html") else chemin)
    img = SITE_URL + (image or "og.jpg")
    ld = ('<script type="application/ld+json">%s</script>\n' % json.dumps(jsonld, ensure_ascii=False).replace("</", "<\\/")) if jsonld else ""
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(titre)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{e(url)}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="{NOM}">
<meta property="og:locale" content="fr_FR">
<meta property="og:title" content="{e(titre)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{e(url)}">
<meta property="og:image" content="{e(img)}">
<meta name="twitter:card" content="summary_large_image">
<link rel="alternate" type="application/rss+xml" title="{NOM}" href="{rac}feed.xml">
<link rel="icon" type="image/png" href="{rac}favicon.png">
<link rel="stylesheet" href="{rac}fonts/fonts.css">
<style>{STYLE}</style>
{ld}</head>
<body><main>
<p><a href="{rac}">← {NOM} : l'actualité automobile du jour</a></p>
{corps}
<p class="muted" style="margin-top:28px">Le {NOM} est préparé chaque matin par un assistant IA qui cherche les informations sur internet et les résume avec ses propres mots. Chaque information renvoie à sa source.<br>
<a href="{rac}hypercars/">Toutes les fiches techniques</a> · <a href="{rac}sujets/">Sujets suivis</a> · <a href="{rac}rappels.html">Rappels en cours</a> · <a href="{rac}editions/">Toutes les éditions</a> · <a href="{rac}feed.xml">Flux RSS</a> · <a href="{rac}mentions-legales.html">Mentions légales</a> · <a href="{rac}confidentialite.html">Confidentialité</a> · <a href="{rac}contact.html"><b>Contact</b></a></p>
</main></body>
</html>
"""


def source(x):
    u = url_ok(x.get("url"))
    s = e(x.get("source") or "Source")
    return f'<a href="{e(u)}" target="_blank" rel="noopener">{s}</a>' if u else s


# ---------------------------------------------------------------- données
data = lire_json("data.json", {})
# Retouches durables (retouches.json) : l'édition du matin réécrit data.json, ces corrections sont réappliquées à chaque fois.
def retoucher(data):
    R = lire_json("retouches.json", {}) or {}
    for f in data.get("fiches") or []:
        if isinstance(f, dict):
            f.update({k: v for k, v in ((R.get("fiches") or {}).get("%s|%s" % (f.get("marque"), f.get("modele"))) or {}).items() if isinstance(v, str)})
    for x in data.get("editions") or []:
        y = (R.get("editions") or {}).get(x.get("date")) if isinstance(x, dict) else None
        if y and isinstance(y.get("titre"), str):
            x["titre"] = y["titre"]
    for r in R.get("suivi") or []:
        for t in data.get("suivi") or []:
            if isinstance(t, dict) and t.get("sujet") == r.get("sujet"):
                if r.get("nouveau_sujet"):
                    t["sujet"] = r["nouveau_sujet"]
                if r.get("de"):
                    for x in t.get("entrees") or []:
                        if isinstance(x, dict) and isinstance(x.get("texte"), str):
                            x["texte"] = x["texte"].replace(r["de"], r.get("vers", ""))
retoucher(data)
comp = lire_json("fiches-complement.json", {})
editions = [x for x in data.get("editions") or [] if isinstance(x, dict) and date_ok(x.get("date"))]
fiches = [x for x in data.get("fiches") or [] if isinstance(x, dict) and x.get("marque") and x.get("modele")]
pages = {}  # chemin -> lastmod (AAAA-MM-JJ)

# ---------------------------------------------------------------- fiches techniques
man_h = lire_json("hypercars/index.json", {})
for f in fiches:
    c = comp.get("%s|%s" % (f["marque"], f["modele"])) or {}
    nom = "%s %s" % (f["marque"], f["modele"])
    sl = slug(nom)
    val = lambda k: f.get(k) or c.get(k) or ""
    zero = c.get("zero100_txt") or ""
    lignes = [("Puissance", val("puissance")), ("0 à 100 km/h", zero), ("Vitesse maxi", c.get("vmax_txt") or c.get("vmax") or ""),
              ("Moteur", val("moteur")), ("Prix", val("prix")), ("Exemplaires", val("exemplaires")), ("À savoir", val("autres"))]
    lignes = [(k, str(v)) for k, v in lignes if v]
    maj = f.get("maj") if date_ok(f.get("maj")) else (editions[0]["date"] if editions else "")
    titre = "Fiche technique %s : puissance, 0 à 100, prix" % nom
    resume = ", ".join("%s %s" % (k.lower(), v) for k, v in lignes[:4] if k != "À savoir")
    desc = ("%s : %s." % (nom, resume) if resume else "Fiche technique de la %s." % nom)[:300]
    sources = [source(f)] + ([e(c["sources"])] if c.get("sources") else [])
    corps = f"""<span class="chip">{e(f['marque'])}</span>
<h1>{e(nom)} : fiche technique</h1>
<p class="muted">{('Mise à jour le ' + date_fr(maj)) if maj else ''}</p>
<div class="box">
{f'<div class="big">{e(val("puissance"))}</div>' if val("puissance") else ''}
<dl>{''.join(f'<dt>{e(k)}</dt><dd>{e(v)}</dd>' for k, v in lignes)}</dl>
<p class="muted">Sources : {' · '.join(sources)}</p>
</div>
<a class="cta" href="../#fiches">Comparer avec les autres hypercars</a>"""
    ld = {"@context": "https://schema.org", "@type": "Car", "name": nom, "brand": {"@type": "Brand", "name": f["marque"]},
          "description": desc, "url": SITE_URL + "hypercars/" + sl + ".html"}
    ecrire("hypercars/%s.html" % sl, page("hypercars/%s.html" % sl, titre, desc, corps, ld))
    man_h[sl] = {"nom": nom, "marque": f["marque"], "maj": maj}
for sl in list(man_h):
    if not os.path.exists(os.path.join(SITE, "hypercars", sl + ".html")):
        del man_h[sl]
ecrire("hypercars/index.json", json.dumps(man_h, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
liste = sorted(man_h.items(), key=lambda kv: (kv[1]["marque"].lower(), kv[1]["nom"].lower()))
corps = "<h1>Fiches techniques des hypercars</h1>\n<p>Puissance, 0 à 100 km/h, prix et nombre d'exemplaires des hypercars et voitures d'exception suivies par le " + NOM + ".</p>\n<div class=\"box\"><ul class=\"l\">" + \
    "".join(f'<li><a href="{e(sl)}.html">{e(m["nom"])}</a></li>' for sl, m in liste) + "</ul></div>"
maj_h = max([m["maj"] for m in man_h.values() if m.get("maj")] or [""])
def _ch(t):
    t = str(t or "").replace("\u202f", " ").replace("\xa0", " ")
    vals = []
    for m in re.finditer(r"(\d[\d ]{0,6})\s*(ch|hp|bhp)\b", t):
        v = int(m.group(1).replace(" ", ""))
        vals.append(round(v * 1.014) if m.group(2) != "ch" else v)
    return max(vals) if vals else None
def _nb(t):
    m = re.match(r"\s*(\d[\d ]*)", str(t or "").replace("\u202f", " "))
    return int(m.group(1).replace(" ", "")) if m else None
def _prix(t):
    t = str(t or "").replace("\u202f", " ")
    m = re.search(r"(\d+(?:,\d+)?)\s*millions?", t)
    if m:
        v = float(m.group(1).replace(",", ".")) * 1e6
    else:
        m = re.search(r"(\d[\d ]{2,})\s*€", t)
        v = float(m.group(1).replace(" ", "")) if m else None
    if v and "dollar" in t and "€" not in t and "euro" not in t:
        v *= 0.92
    return v
cl = []
for f in fiches:
    nom = "%s %s" % (f["marque"], f["modele"])
    cl.append({"nom": nom, "sl": slug(nom), "ch": _ch(f.get("puissance")), "p": f.get("puissance"), "nb": _nb(f.get("exemplaires")), "ex": f.get("exemplaires"), "prix": _prix(f.get("prix")), "px": f.get("prix")})
def _top(cle, aff, rev=True):
    L = sorted([x for x in cl if x[cle]], key=lambda x: x[cle], reverse=rev)[:5]
    return "".join(f'<li><a href="{e(x["sl"])}.html">{e(x["nom"])}</a> <span class="muted">· {e(x[aff])}</span></li>' for x in L)
def _z(f):
    c = comp.get("%s|%s" % (f["marque"], f["modele"])) or {}
    return c.get("zero100_txt") or ""
def _carte(f, x):
    stats = [("0 à 100", _z(f)), ("Prix", f.get("prix") or ""), ("Exemplaires", f.get("exemplaires") or ""), ("Moteur", f.get("moteur") or "")]
    stats = "".join(f'<div><span>{e(k)}</span><b>{e(v)}</b></div>' for k, v in stats if v and v != "Non publié")
    pt = str(f.get("puissance") or "")
    if x["ch"]:
        big = "{:,}".format(x["ch"]).replace(",", "\xa0") + " ch"
        puis = f'<div class="fp">{e(big)}</div>' + (f'<div class="muted" style="font-size:13px">{e(pt)}</div>' if pt.strip() != big.replace("\xa0", " ") and len(pt) > 10 else "")
    else:
        puis = f'<div class="fp" style="font-size:20px">{e(pt)}</div>' if pt else ""
    cherche = sn_py(" ".join([f["marque"], f["modele"], f.get("moteur") or ""]))
    return (f'<article class="fc" data-m="{e(f["marque"])}" data-t="{e(cherche)}" data-ch="{x["ch"] or 0}" data-nb="{x["nb"] or 0}" data-prix="{int(x["prix"] or 0)}" data-nom="{e(x["nom"].lower())}">'
            f'<span class="chip">{e(f["marque"])}</span><h3><a href="{e(x["sl"])}.html">{e(f["modele"])}</a></h3>'
            f'{puis}'
            f'<div class="fs">{stats}</div><a class="fv" href="{e(x["sl"])}.html">Voir la fiche →</a></article>')
def sn_py(t):
    import unicodedata
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()).strip()
marques = sorted({f["marque"] for f in fiches}, key=str.lower)
cartes = "".join(_carte(f, x) for f, x in sorted(zip(fiches, cl), key=lambda fx: -(fx[1]["ch"] or 0)))
corps = f"""<h1>Fiches techniques des hypercars</h1>
<p>{len(fiches)} hypercars et voitures d'exception suivies par le {NOM} : puissance, 0 à 100 km/h, prix et nombre d'exemplaires.</p>
<style>
.outils{{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0 10px}}.outils input,.outils select{{flex:1 1 170px;font:inherit;padding:10px 12px;border-radius:10px;border:1px solid var(--line);background:var(--panel);color:var(--fg)}}
.marques{{display:flex;gap:6px;overflow-x:auto;padding-bottom:6px;margin-bottom:12px}}.marques button{{flex:none;font:inherit;font-size:14px;padding:5px 12px;border-radius:999px;border:1px solid var(--line);background:var(--panel);color:var(--fg);cursor:pointer}}.marques button[aria-pressed=true]{{background:var(--accent);border-color:var(--accent);color:#fff}}
.grille{{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px}}
.fc{{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px;display:flex;flex-direction:column;gap:6px;position:relative}}
.fc .rang{{position:absolute;top:10px;right:12px;font-weight:800;color:var(--muted);font-size:14px}}
.fc h3{{margin:0;font-size:19px;line-height:1.2}}.fc h3 a{{color:inherit;text-decoration:none}}
.fp{{font-family:"Saira Condensed",sans-serif;font-weight:800;font-size:30px;color:var(--accent);line-height:1.1}}
.fs{{display:grid;grid-template-columns:1fr 1fr;gap:6px 10px;font-size:13px}}.fs span{{display:block;color:var(--muted);text-transform:uppercase;font-size:11px;letter-spacing:.04em}}.fs b{{font-weight:600}}
.fv{{margin-top:auto;padding-top:6px;font-weight:700}}
</style>
<div class="outils" id="classements"><input id="fq" type="search" placeholder="Chercher une voiture (ex. : Tourbillon)" aria-label="Chercher une voiture">
<select id="ftri" aria-label="Trier"><option value="ch">🏆 Les plus puissantes</option><option value="nb">💎 Les plus rares</option><option value="prix">💰 Les plus chères</option><option value="nom">A → Z</option></select></div>
<div class="marques" id="fm"><button aria-pressed="true" data-m="">Toutes</button>{"".join(f'<button aria-pressed="false" data-m="{e(m)}">{e(m)}</button>' for m in marques)}</div>
<p class="muted" id="fn"></p>
<div class="grille" id="fg">{cartes}</div>
<p class="muted">Rares et chères : seulement les fiches dont le nombre d'exemplaires ou le prix est connu. Prix en dollars convertis à titre indicatif.</p>
<script>
(()=>{{const g=document.getElementById('fg'),C=[...g.children];let M='';
const sn=t=>t.normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
function maj(){{const q=sn(document.getElementById('fq').value.trim()),t=document.getElementById('ftri').value;
 const V=C.filter(c=>(!M||c.dataset.m===M)&&(!q||c.dataset.t.includes(q))&&(t==='ch'||t==='nom'||+c.dataset[t]>0));
 V.sort((a,b)=>t==='nom'?a.dataset.nom.localeCompare(b.dataset.nom):t==='nb'?a.dataset.nb-b.dataset.nb:b.dataset[t]-a.dataset[t]);
 C.forEach(c=>{{c.hidden=true;c.querySelector('.rang')?.remove()}});
 V.forEach((c,i)=>{{c.hidden=false;g.appendChild(c);if(t!=='nom'&&i<3){{const r=document.createElement('span');r.className='rang';r.textContent=['🥇','🥈','🥉'][i];c.appendChild(r)}}}});
 document.getElementById('fn').textContent=V.length+' fiche'+(V.length>1?'s':'')}}
document.getElementById('fq').addEventListener('input',maj);document.getElementById('ftri').addEventListener('change',maj);
document.getElementById('fm').addEventListener('click',ev=>{{const b=ev.target.closest('button');if(!b)return;M=b.dataset.m;document.querySelectorAll('#fm button').forEach(x=>x.setAttribute('aria-pressed',x===b));maj()}});
const h=location.hash.slice(1);if(['ch','nb','prix','nom'].includes(h))document.getElementById('ftri').value=h;maj()}})();
</script>"""
ecrire("hypercars/index.html", page("hypercars/index.html", "Fiches techniques des hypercars : puissance, prix, exemplaires · " + NOM,
                                    "Les fiches techniques des hypercars : Bugatti, Lamborghini, Rimac, Koenigsegg… Puissance, 0 à 100 km/h, prix et exemplaires.", corps))
for sl, m in man_h.items():
    pages["hypercars/%s.html" % sl] = m.get("maj") or ""
pages["hypercars/"] = maj_h

# ---------------------------------------------------------------- éditions
man_e = lire_json("editions/index.json", {})
for ed in editions:
    d = ed["date"]
    titre_ed = ed.get("titre") or "Édition du %s" % date_fr(d)
    ess = [x for x in ed.get("essentiel") or [] if x]
    blocs = []
    photo = None
    for it in ed.get("items") or []:
        if not isinstance(it, dict) or not it.get("titre"):
            continue
        ph = it.get("photo") if isinstance(it.get("photo"), str) and re.fullmatch(r"photos-actu/[0-9-]{1,20}\.jpg", it.get("photo") or "") else None
        if ph and not os.path.exists(os.path.join(SITE, ph)):
            ph = None
        photo = photo or ph
        blocs.append(f"""<div class="box"><span class="chip">{e(RUB.get(it.get('rubrique'), it.get('rubrique') or ''))}</span>
<h2>{e(it['titre'])}</h2>
{f'<img src="../{e(ph)}" alt="{e(it["titre"])}" loading="lazy"><p class="muted">{e(it.get("credit") or "")}</p>' if ph else ''}
<p>{e(it.get('quoi'))}</p>
{f'<p><b>{e(it["chiffres"])}</b></p>' if it.get('chiffres') else ''}
{f'<p>{e(it["pourquoi"])}</p>' if it.get('pourquoi') else ''}
<p class="muted">Source : {source(it)}</p></div>""")
    suite = [x for x in ed.get("suite") or [] if isinstance(x, dict) and x.get("sujet")]
    if suite:
        blocs.append("<div class=\"box\"><h2>À suivre</h2><ul class=\"l\">" + "".join(f"<li><b>{e(x['sujet'])}</b> : {e(x.get('texte'))}</li>" for x in suite) + "</ul></div>")
    desc = (" ".join(ess) or titre_ed)[:300]
    corps = f"""<p class="muted">Édition du {date_fr(d)}</p>
<h1>{e(titre_ed)}</h1>
{('<div class="box"><h2>L’essentiel</h2><ul class="l">' + ''.join(f'<li>{e(x)}</li>' for x in ess) + '</ul></div>') if ess else ''}
{''.join(blocs)}
<a class="cta" href="../">Lire le journal du jour</a>"""
    ld = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": titre_ed[:110], "datePublished": d, "dateModified": d,
          "inLanguage": "fr", "description": desc, "mainEntityOfPage": SITE_URL + "editions/" + d + ".html",
          "author": {"@type": "Organization", "name": NOM, "url": SITE_URL}, "publisher": {"@type": "Organization", "name": NOM, "url": SITE_URL},
          "image": [SITE_URL + (photo or "icon-512.png")]}
    ecrire("editions/%s.html" % d, page("editions/%s.html" % d, "%s · %s du %s" % (titre_ed, NOM, date_fr(d)), desc, corps, ld, photo))
    man_e[d] = {"titre": titre_ed, "resume": desc}
for d in list(man_e):
    if not os.path.exists(os.path.join(SITE, "editions", d + ".html")):
        del man_e[d]
ecrire("editions/index.json", json.dumps(man_e, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
dates = sorted(man_e, reverse=True)
corps = "<h1>Toutes les éditions du " + NOM + "</h1>\n<p>Chaque matin, l'actualité automobile du jour : nouveautés, électrique, industrie et marché.</p>\n<div class=\"box\"><ul class=\"l\">" + \
    "".join(f'<li><a href="{d}.html">{date_fr(d)}</a> : {e(man_e[d]["titre"])}</li>' for d in dates) + "</ul></div>"
ecrire("editions/index.html", page("editions/index.html", "Archives : toutes les éditions · " + NOM, "Toutes les éditions du " + NOM + ", l'actualité automobile du jour.", corps))
for d in dates:
    pages["editions/%s.html" % d] = d
pages["editions/"] = dates[0] if dates else ""

# ---------------------------------------------------------------- une page par article (pour le partage)
POURTOI = (lire_json("pourtoi.json", {}) or {}).get("textes") or {}
man_a = lire_json("articles/index.json", {}) or {}
nb_art = 0
for ed in editions:
    d = ed["date"]
    for it in ed.get("items") or []:
        if not isinstance(it, dict) or not it.get("titre"):
            continue
        # Adresse fixe : la première adresse donnée à un article ne change plus, même si son titre est corrigé.
        # Les adresses des anciens titres deviennent des redirections (articles/index.json).
        k = "%s|%s" % (d, it.get("url") or it["titre"])
        cur = "%s-%s" % (d, slug(it["titre"]))
        m = man_a.setdefault(k, {"slug": cur, "alias": []})
        if cur != m["slug"] and cur not in m["alias"]:
            m["alias"].append(cur)
        sl = m["slug"]
        ph = it.get("photo") if isinstance(it.get("photo"), str) and re.fullmatch(r"photos-actu/[0-9a-z-]{1,30}\.jpg", it.get("photo") or "") and os.path.exists(os.path.join(SITE, it.get("photo"))) else None
        cred = re.sub(r"^Photos?\s*:\s*", "", str(it.get("credit") or ""), flags=re.I)
        desc = (it.get("quoi") or it["titre"])[:300]
        corps = f"""<span class="chip">{e(RUB.get(it.get('rubrique'), it.get('rubrique') or ''))}</span>
<h1>{e(it['titre'])}</h1>
<p class="muted">{date_fr(d)}</p>
{f'<img src="../{e(ph)}" alt="{e(it["titre"])}"><p class="muted">Photo d’illustration{(" · " + e(cred)) if cred else ""}</p>' if ph else ''}
<div class="box">
<p><b>Ce qui se passe.</b> {e(it.get('quoi'))}</p>
{f'<p><b>Chiffres clés.</b> {e(it["chiffres"])}</p>' if it.get('chiffres') else ''}
{f'<p><b>Pourquoi ça compte.</b> {e(it["pourquoi"])}</p>' if it.get('pourquoi') else ''}
{f'<p><b>👤 Ce que ça change pour toi.</b> {e(POURTOI[it["url"]])}</p>' if POURTOI.get(it.get("url") or "") else ''}
<p class="muted">Source : {source(it)}</p>
</div>
<a class="cta" href="../">Lire le journal du jour</a> <a class="cta" href="../editions/{d}.html">Toute l’édition du {date_fr(d)}</a>
<p class="muted">Résumé par une IA à partir de la source citée. <a href="../contact.html#erreur">Signaler une erreur</a> · <a href="../corrections.html">Corrections</a></p>
<script>/* Lecture comptée pour « Articles les plus appréciés » : un compteur anonyme, une fois par session, sans identifiant. */
if(location.hostname==='journal-auto.github.io')try{{const k='ja-lu-{sl}';if(!sessionStorage.getItem(k)){{sessionStorage.setItem(k,1);fetch('https://journal-auto-classement.mon-journal.workers.dev/art',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{t:'lu',slug:'{sl}'}}),keepalive:true}}).catch(()=>{{}})}}}}catch(_){{}}</script>"""
        ld = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": it["titre"][:110], "datePublished": d, "dateModified": d,
              "inLanguage": "fr", "description": desc, "mainEntityOfPage": SITE_URL + "articles/" + sl + ".html",
              "author": {"@type": "Organization", "name": NOM, "url": SITE_URL}, "publisher": {"@type": "Organization", "name": NOM, "url": SITE_URL},
              "image": [SITE_URL + (ph or "og.jpg")]}
        ecrire("articles/%s.html" % sl, page("articles/%s.html" % sl, "%s · %s" % (it["titre"], NOM), desc, corps, ld, ph or "og.jpg"))
        pages["articles/%s.html" % sl] = d
        nb_art += 1
        for al in m["alias"]:
            cible = "%s.html" % sl
            ecrire("articles/%s.html" % al, f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><title>{e(it['titre'])} · {NOM}</title><meta name="robots" content="noindex">
<link rel="canonical" href="{e(SITE_URL + 'articles/' + cible)}"><meta http-equiv="refresh" content="0; url={e(cible)}"></head>
<body><p><a href="{e(cible)}">{e(it['titre'])}</a></p><script>location.replace({json.dumps(cible)})</script></body></html>
""")
ecrire("articles/index.json", json.dumps(man_a, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
print("articles :", nb_art)

# ---------------------------------------------------------------- sujets suivis : une page par sujet
# Mots-clés d'un sujet : on garde les noms courts (BMW, M3, GT) et on écarte les mots trop généraux (électrique, record…),
# sinon un sujet comme « BMW M3 électrique » ramassait toutes les électriques du jour.
STOP = set(("avec dans pour plus sans entre leur leurs cette cela elle elles nouvelle nouveau nouveaux premier premiere premieres premiers depuis avant apres sous chez vers suivi "
            "les des une aux sur par est son ses qui que ont pas mais fin ans "
            "electrique electriques hybride hybrides voiture voitures modele modeles prix vente ventes record records france europe monde marque marques "
            "livraison livraisons premieres lancement annonce nouvelle serie ecologique 2025 2026 2027 2028").split())
def mots(t):
    return {m for m in re.findall(r"[a-z0-9]{2,}", slug(t).replace("-", " ")) if m not in STOP and not (len(m) == 2 and m.isalpha() and m not in {"gt", "ds", "mg"})}
tous_items = [(ed["date"], it) for ed in editions for it in ed.get("items") or [] if isinstance(it, dict) and it.get("titre")]
man_s = {}
for t in data.get("suivi") or []:
    if not isinstance(t, dict) or not t.get("sujet"):
        continue
    sl = slug(t["sujet"])
    ent = sorted([x for x in t.get("entrees") or [] if isinstance(x, dict) and date_ok(x.get("date"))], key=lambda x: x["date"])
    if not ent:
        continue
    cle = mots(t["sujet"])
    lies = []
    for d, it in tous_items:
        m = mots(it.get("titre", "") + " " + it.get("quoi", ""))
        if len(cle & m) >= min(2, len(cle)) and any(x["date"] == d for x in ent):
            lies.append((d, it))
    clos = t.get("statut") == "clos"
    der = ent[-1]
    a_suivre = der["texte"].split("À suivre :", 1)[1].strip() if "À suivre :" in der["texte"] else ""
    chrono = "".join(
        f'<li><b>{date_fr(x["date"])}</b>{(" · <a href=\"../editions/%s.html\">l\'édition</a>" % x["date"]) if os.path.exists(os.path.join(SITE, "editions", x["date"] + ".html")) else ""}<br>{e(x["texte"])}</li>'
        for x in reversed(ent))
    art = "".join(f'<li><a href="../articles/{e((man_a.get("%s|%s" % (d, it.get("url") or it["titre"])) or {}).get("slug") or d + "-" + slug(it["titre"]))}.html">{e(it["titre"])}</a> <span class="muted">({date_fr(d)}) · Source : {source(it)}</span></li>' for d, it in reversed(lies))
    photo = next((it.get("photo") for d, it in reversed(lies) if isinstance(it.get("photo"), str) and re.fullmatch(r"photos-actu/[0-9-]{1,20}\.jpg", it["photo"]) and os.path.exists(os.path.join(SITE, it["photo"]))), None)
    titre = "%s : tout ce qu'on sait · %s" % (t["sujet"], NOM)
    desc = ("%s. Dernière info (%s) : %s" % (t["sujet"], date_fr(der["date"]), der["texte"]))[:300]
    corps = f"""<span class="chip">{'Sujet terminé' if clos else 'Sujet suivi · en cours'}</span>
<h1>{e(t['sujet'])} : tout ce qu'on sait</h1>
<p class="muted">Mis à jour le {date_fr(der['date'])} · {len(ent)} étape{'s' if len(ent) > 1 else ''}</p>
{f'<div class="box"><h2>Prochaine étape</h2><p>{e(a_suivre[:1].upper() + a_suivre[1:])}</p></div>' if a_suivre and not clos else ''}
{f'<img src="../{e(photo)}" alt="{e(t["sujet"])}" loading="lazy"><p class="muted">Photo d\'illustration</p>' if photo else ''}
<p><button type="button" class="cta" id="suiv" data-s="{sl}" data-d="{der['date']}" style="border:0;cursor:pointer;font:inherit;font-weight:600">🔕 Suivre ce sujet</button></p>
<script>(()=>{{const b=document.getElementById('suiv'),k=b.dataset.s,g=()=>{{try{{return JSON.parse(localStorage.getItem('ja-suivis'))||{{}}}}catch(_){{return {{}}}}}},m=()=>{{const on=k in g();b.textContent=on?'🔔 Tu suis ce sujet':'🔕 Suivre ce sujet';b.setAttribute('aria-pressed',on)}};
const S=g();if(k in S&&S[k]<b.dataset.d){{S[k]=b.dataset.d;localStorage.setItem('ja-suivis',JSON.stringify(S))}}m();
b.addEventListener('click',()=>{{const S=g();if(k in S)delete S[k];else S[k]=b.dataset.d;try{{localStorage.setItem('ja-suivis',JSON.stringify(S))}}catch(_){{}}m()}})}})()</script>
<p class="muted">Suivre un sujet le met en tête de la page d'accueil et te signale ses nouvelles étapes. Si tu as activé les notifications, la notification du matin te le dira aussi.</p>
{'<p><a class="cta" href="../malus.html">🧮 Calculer le malus 2027 d&#x27;une voiture</a></p>' if 'malus' in sl else ''}
<div class="box"><h2>La chronologie</h2><ul class="l">{chrono}</ul></div>
{f'<div class="box"><h2>Les articles</h2><ul class="l">{art}</ul></div>' if art else ''}
<a class="cta" href="../">Lire le journal du jour</a> <a class="cta" href="./">Tous les sujets suivis</a>"""
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": (t["sujet"] + " : tout ce qu'on sait")[:110], "dateModified": der["date"],
          "datePublished": ent[0]["date"], "inLanguage": "fr", "description": desc, "mainEntityOfPage": SITE_URL + "sujets/" + sl + ".html",
          "author": {"@type": "Organization", "name": NOM, "url": SITE_URL}, "publisher": {"@type": "Organization", "name": NOM, "url": SITE_URL}}
    ecrire("sujets/%s.html" % sl, page("sujets/%s.html" % sl, titre, desc, corps, ld, photo))
    man_s[sl] = {"sujet": t["sujet"], "maj": der["date"], "clos": clos}
liste_s = sorted(man_s.items(), key=lambda kv: (kv[1]["clos"], kv[1]["maj"]), reverse=False)
liste_s = sorted(man_s.items(), key=lambda kv: kv[1]["maj"], reverse=True)
liste_s = [kv for kv in liste_s if not kv[1]["clos"]] + [kv for kv in liste_s if kv[1]["clos"]]
corps = "<h1>Les sujets suivis</h1>\n<p>Les histoires que le " + NOM + " suit dans le temps : chaque page rassemble la chronologie, les chiffres et les sources.</p>\n<div class=\"box\"><ul class=\"l\">" + \
    "".join(f'<li><a href="{e(sl)}.html">{e(m["sujet"])}</a> <span class="muted">· {"terminé" if m["clos"] else "en cours"} · mis à jour le {date_fr(m["maj"])}</span></li>' for sl, m in liste_s) + "</ul></div>"
ecrire("sujets/index.html", page("sujets/index.html", "Sujets suivis : tout ce qu'on sait · " + NOM, "Les sujets automobiles suivis jour après jour : chronologie, chiffres et sources.", corps))
for sl, m in man_s.items():
    pages["sujets/%s.html" % sl] = m["maj"]
pages["sujets/"] = max([m["maj"] for m in man_s.values()] or [""])

# ---------------------------------------------------------------- sitemap.xml
dern = dates[0] if dates else ""
pages[""] = max([dern, maj_h])
for p in ("mentions-legales.html", "confidentialite.html", "contact.html", "corrections.html", "rappels.html", "ces.html", "malus.html"):
    if os.path.exists(os.path.join(SITE, p)):
        pages[p] = ""
ordre = sorted(pages, key=lambda p: (p != "", not p.endswith("/"), p))
sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
for p in ordre:
    sm.append("  <url><loc>%s</loc>%s</url>" % (e(SITE_URL + p), ("<lastmod>%s</lastmod>" % pages[p]) if pages[p] else ""))
sm.append("</urlset>")
ecrire("sitemap.xml", "\n".join(sm) + "\n")

# ---------------------------------------------------------------- feed.xml (RSS 2.0)
def rfc822(d):
    x = datetime.datetime.fromisoformat(d + "T07:30:00+01:00")
    return format_datetime(x)


items = []
for d in dates[:30]:
    ed = next((x for x in editions if x["date"] == d), None)
    if ed:
        corps = "".join("<p>%s</p>" % e(x) for x in ed.get("essentiel") or [] if x) + "<ul>" + "".join(
            "<li><b>%s</b> : %s</li>" % (e(it.get("titre")), e(it.get("quoi"))) for it in ed.get("items") or [] if isinstance(it, dict) and it.get("titre")) + "</ul>"
    else:
        corps = "<p>%s</p>" % e(man_e[d].get("resume"))
    u = SITE_URL + "editions/" + d + ".html"
    items.append(f"""  <item>
   <title>{e(man_e[d]['titre'])}</title>
   <link>{u}</link>
   <guid isPermaLink="true">{u}</guid>
   <pubDate>{rfc822(d)}</pubDate>
   <description>{e(corps)}</description>
  </item>""")
rss = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
 <channel>
  <title>{NOM}</title>
  <link>{SITE_URL}</link>
  <atom:link href="{SITE_URL}feed.xml" rel="self" type="application/rss+xml"/>
  <description>L'actualité automobile du jour, chaque matin, avec la source de chaque information.</description>
  <language>fr</language>
{('  <lastBuildDate>' + rfc822(dern) + '</lastBuildDate>') if dern else ''}
{chr(10).join(items)}
 </channel>
</rss>
"""
ecrire("feed.xml", rss)

print("OK", len(man_h), "fiches,", len(man_e), "éditions,", len(pages), "adresses dans le sitemap")
