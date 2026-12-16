#!/usr/bin/env python3
"""Envoie la notification du matin aux appareils abonnés.
Usage : VAPID_PRIVATE=<clé> python3 -I push.py <abonnements.json> <titre> <texte> [url]
abonnements.json = liste d'abonnements (ce que le bouton « 🔔 Notif » du site donne).
La clé privée ne doit jamais être écrite dans le dépôt. Nécessite : pip install pywebpush"""
import json, os, sys
from pywebpush import webpush, WebPushException

subs = json.load(open(sys.argv[1]))
if isinstance(subs, dict): subs = [subs]
data = json.dumps({"title": sys.argv[2], "body": sys.argv[3],
                   "url": sys.argv[4] if len(sys.argv) > 4 else "https://martin02014.github.io/journal-auto/"})
key = os.environ["VAPID_PRIVATE"]
ok = 0
garder = []
for s in subs:
    try:
        r = webpush(s, data, vapid_private_key=key, ttl=43200,
                    vapid_claims={"sub": "mailto:Martin02014@users.noreply.github.com"})
        print("OK", r.status_code, s["endpoint"][:40]); ok += 1; garder.append(s)
    except WebPushException as e:
        code = e.response.status_code if e.response is not None else None
        if code in (404, 410):  # notifs coupées sur l'appareil : on le retire, ce n'est pas une erreur
            print("RETIRÉ (notifs coupées sur cet appareil)", s["endpoint"][:40]); ok += 1
        else:
            print("ECHEC", code, s.get("endpoint", "")[:40], str(e)[:200]); garder.append(s)
if len(garder) != len(subs):
    json.dump(garder, open(sys.argv[1], "w"))
sys.exit(0 if ok == len(subs) else 1)
