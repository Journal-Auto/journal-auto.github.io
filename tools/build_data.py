"""Construit data.json (version publique du Journal auto) a partir des exports db_list.
Usage : python3 -I build_data.py <editions.txt> <suivi.txt> <sortie data.json> [agenda.txt fiches.txt semaines.txt galerie.txt]
Les trois derniers fichiers sont facultatifs (mettre - pour en sauter un).
On ne garde que le texte (pas de photos, pas de spots, aucun identifiant)."""
import json, sys, datetime, os, re
from zoneinfo import ZoneInfo
SITE = os.path.dirname(os.path.abspath(sys.argv[3]))
try:
    CREDITS = json.load(open(os.path.join(SITE, "photos-actu", "credits.json"), encoding="utf-8"))
except Exception:
    CREDITS = {}
# Photos : seulement celles des sites presse officiels des marques (voir tools/sources_photos.json).
try:
    OFF = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sources_photos.json"), encoding="utf-8"))
except Exception:
    OFF = {}

def officiel(dom):
    dom = (dom or "").lower()
    for d, marque in OFF.items():
        if not d.startswith("_") and (dom == d or dom.endswith("." + d)):
            return marque
    return None

def lire(path):
    out = []
    for line in open(path, encoding="utf-8"):
        i = line.find("{")
        if i < 0:
            continue
        try:
            d = json.loads(line[i:])
        except Exception:
            continue
        if isinstance(d, dict) and isinstance(d.get("data"), dict):
            out.append((d.get("id"), d["data"]))
    return out

def s(v, n=2000):
    return v[:n] if isinstance(v, str) else None

def url(v):
    return v if isinstance(v, str) and v.startswith("https://") else None

eds = []
for _id, d in lire(sys.argv[1]):
    items = []
    for it in d.get("items") or []:
        if not isinstance(it, dict):
            continue
        x = {k: s(it.get(k)) for k in ("rubrique", "titre", "quoi", "chiffres", "pourquoi", "source")} | {"url": url(it.get("url"))}
        im = it.get("image")
        if not (isinstance(im, str) and re.fullmatch(r"[0-9-]{1,20}", im)):
            im = "%s-%d" % (str(d.get("date") or _id)[:10], len(items))
        c = CREDITS.get(im)
        # Photo sous licence libre (Wikimedia Commons) : {"source": "commons.wikimedia.org", "texte": "Photo : Auteur, licence, via Wikimedia Commons"}
        libre = isinstance(c, dict) and c.get("source") == "commons.wikimedia.org" and isinstance(c.get("texte"), str)
        marque = None if isinstance(c, dict) else officiel(c)
        if (marque or libre) and re.fullmatch(r"[0-9-]{1,20}", im) \
                and os.path.exists(os.path.join(SITE, "photos-actu", im + ".jpg")):
            x["photo"] = "photos-actu/" + im + ".jpg"
            x["credit"] = s(c["texte"], 200) if libre else "Photo : " + marque + " (presse)"
        items.append(x)
    eds.append({
        "date": s(d.get("date") or _id, 10),
        "titre": s(d.get("titre")),
        "essentiel": [s(x) for x in d.get("essentiel") or [] if isinstance(x, str)],
        "items": items,
        "suite": [{"sujet": s(x.get("sujet")), "texte": s(x.get("texte"))} for x in d.get("suite") or [] if isinstance(x, dict)],
    })
eds.sort(key=lambda e: e["date"] or "", reverse=True)
# Demandé : le site ne garde que les éditions du dernier mois (31 jours), pour rester rapide.
_limite = (datetime.datetime.now(ZoneInfo("Europe/Paris")).date() - datetime.timedelta(days=31)).isoformat()
eds = [e for e in eds if (e["date"] or "") >= _limite]

suivi = []
for _id, d in lire(sys.argv[2]):
    suivi.append({
        "sujet": s(d.get("sujet")), "rubrique": s(d.get("rubrique")),
        "statut": s(d.get("statut")), "maj": s(d.get("maj"), 10),
        "entrees": [{"date": s(x.get("date"), 10), "texte": s(x.get("texte"))} for x in d.get("entrees") or [] if isinstance(x, dict)],
    })
suivi.sort(key=lambda x: x["maj"] or "", reverse=True)

def opt(i):
    return lire(sys.argv[i]) if len(sys.argv) > i and sys.argv[i] != "-" else []

agenda = [{k: s(d.get(k)) for k in ("date", "fin", "type", "marque", "titre", "details", "lieu", "source")} | {"url": url(d.get("url"))} for _id, d in opt(4)]
agenda.sort(key=lambda x: x["date"] or "")
fiches = [{k: s(d.get(k)) if not isinstance(d.get(k), (int, float)) else str(d.get(k)) for k in ("marque", "modele", "puissance", "prix", "exemplaires", "moteur", "autres", "maj", "source")} | {"url": url(d.get("url"))} for _id, d in opt(5)]
fiches.sort(key=lambda x: ((x["marque"] or "").lower(), (x["modele"] or "").lower()))
semaines = []
for _id, d in opt(6):
    semaines.append({"id": s(_id, 10), "du": s(d.get("du"), 10), "au": s(d.get("au"), 10), "titre": s(d.get("titre")), "note": s(d.get("note")),
                     "top": [{k: s(t.get(k)) for k in ("titre", "texte", "date", "source")} | {"url": url(t.get("url"))} for t in d.get("top") or [] if isinstance(t, dict)]})
semaines.sort(key=lambda x: x["id"] or "", reverse=True)

site = os.path.dirname(os.path.abspath(sys.argv[3]))
galerie = []
for _id, d in opt(7):
    gid = d.get("id") or _id
    if not (isinstance(gid, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", gid)):
        continue
    if not os.path.exists(os.path.join(site, "photos", gid + ".jpg")):
        continue
    galerie.append({"id": gid, "photo": "photos/" + gid + ".jpg", "voiture": s(d.get("voiture")), "lieu": s(d.get("lieu")), "date": s(d.get("date"), 10)})
galerie.sort(key=lambda x: x["date"] or "", reverse=True)

now = datetime.datetime.now(ZoneInfo("Europe/Paris"))
# Garde les corrections de la relecture déjà en ligne : les éditions passées, les entrées de suivi
# et les fiches inchangées sont reprises de l'ancien data.json, pas de la source.
if os.path.exists(sys.argv[3]):
    ancien = json.load(open(sys.argv[3], encoding="utf-8"))
    jour = now.date().isoformat()
    av = {e["date"]: e for e in ancien.get("editions", []) if (e["date"] or "") < jour}
    eds = [av.get(e["date"], e) for e in eds]
    av = {x["sujet"]: x["entrees"] for x in ancien.get("suivi", [])}
    for x in suivi:
        for i, (a, b) in enumerate(zip(av.get(x["sujet"], []), x["entrees"])):
            if a["date"] == b["date"] and (a["date"] or "") < jour:
                x["entrees"][i] = a
    av = {(f["marque"], f["modele"], f["maj"]): f for f in ancien.get("fiches", [])}
    fiches = [av.get((f["marque"], f["modele"], f["maj"]), f) for f in fiches]
json.dump({"maj": now.strftime("%d/%m/%Y à %Hh%M"), "editions": eds, "suivi": suivi, "agenda": agenda, "fiches": fiches, "semaines": semaines, "galerie": galerie},
          open(sys.argv[3], "w", encoding="utf-8"), ensure_ascii=False)
print("OK", len(eds), "éditions,", len(suivi), "sujets,", len(agenda), "agenda,", len(fiches), "fiches,", len(semaines), "semaines")
