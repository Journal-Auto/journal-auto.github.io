#!/usr/bin/env python3
"""Récupère les nouveaux appareils inscrits avec le bouton « 🔔 Notif » et les ajoute à la liste.
Usage : python3 -I abonnes.py <dossier notif>  (contient ntfy_topic.txt, abo_prive.pem, abonnements.json)
Les abonnements arrivent chiffrés ; seul le détenteur de abo_prive.pem peut les lire. N'affiche jamais leur contenu."""
import base64, hashlib, json, os, sys, urllib.request
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

d = sys.argv[1]
topic = open(os.path.join(d, "ntfy_topic.txt")).read().strip()
priv = serialization.load_pem_private_key(open(os.path.join(d, "abo_prive.pem"), "rb").read(), None)
fichier = os.path.join(d, "abonnements.json")
subs = json.load(open(fichier)) if os.path.exists(fichier) else []
connus = {s["endpoint"] for s in subs}
u = lambda t: base64.urlsafe_b64decode(t + "=" * (-len(t) % 4))
OK = ("https://web.push.apple.com/", "https://fcm.googleapis.com/", "https://updates.push.services.mozilla.com/", "https://wns2-")
raw = urllib.request.urlopen(f"https://ntfy.sh/{topic}/json?poll=1&since=all", timeout=30).read().decode()
neufs = retires = 0
for ligne in raw.splitlines():
    try:
        m = json.loads(json.loads(ligne).get("message", ""))
        epk = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), u(m["epk"]))
        cle = hashlib.sha256(priv.exchange(ec.ECDH(), epk)).digest()
        s = json.loads(AESGCM(cle).decrypt(u(m["iv"]), u(m["ct"]), None))
        if "retirer" in s:  # l'appareil a coupé les notifs avec l'interrupteur
            if s["retirer"] in connus:
                subs = [x for x in subs if x["endpoint"] != s["retirer"]]; connus.discard(s["retirer"]); retires += 1
            continue
        e = s["endpoint"]
        if not e.startswith(OK) or not s["keys"]["p256dh"] or not s["keys"]["auth"]: continue
        if e not in connus:
            subs.append({"endpoint": e, "expirationTime": None, "keys": {"p256dh": s["keys"]["p256dh"], "auth": s["keys"]["auth"]}})
            connus.add(e); neufs += 1
    except Exception:
        continue
json.dump(subs, open(fichier, "w"))
print(f"{neufs} ajouté(s), {retires} retiré(s), {len(subs)} appareil(s) au total")
