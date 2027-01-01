#!/usr/bin/env python3
"""Chiffre les bonnes réponses du quiz avant publication.

Dans quiz.json, chaque question qui a encore « bonne » et « explication » en clair les voit remplacées par « c » :
une liste de blocs chiffrés en RSA-OAEP (SHA-256) avec la clé publique du serveur du classement (tools/quiz_cle.json).
Seul le serveur a la clé privée : il révèle la réponse quand on répond, et compte le score lui-même.
Ainsi, lire quiz.json ne donne plus les réponses.

À lancer après avoir écrit quiz.json et AVANT le commit :  python3 -I tools/chiffre_quiz.py
Sans dépendance : Python standard seulement. Relancer le script ne change rien aux questions déjà chiffrées.
"""
import base64, hashlib, json, os, secrets, sys

RAC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUIZ = os.path.join(RAC, "quiz.json")
CLE = os.path.join(RAC, "tools", "quiz_cle.json")


def b64u(s):
    return int.from_bytes(base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)), "big")


def mgf1(graine, n):
    out = b""
    for i in range((n + 31) // 32):
        out += hashlib.sha256(graine + i.to_bytes(4, "big")).digest()
    return out[:n]


def oaep(m, n, e):
    k = (n.bit_length() + 7) // 8
    if len(m) > k - 66:
        raise ValueError("bloc trop long")
    lh = hashlib.sha256(b"").digest()
    db = lh + b"\0" * (k - len(m) - 66) + b"\1" + m
    graine = secrets.token_bytes(32)
    mdb = bytes(a ^ b for a, b in zip(db, mgf1(graine, k - 33)))
    mg = bytes(a ^ b for a, b in zip(graine, mgf1(mdb, 32)))
    em = int.from_bytes(b"\0" + mg + mdb, "big")
    return base64.b64encode(pow(em, e, n).to_bytes(k, "big")).decode()


def main():
    if not os.path.exists(CLE):
        print("chiffre_quiz : tools/quiz_cle.json absent, rien n'est chiffré", file=sys.stderr)
        return 1
    cle = json.load(open(CLE, encoding="utf-8"))
    n, e = b64u(cle["n"]), b64u(cle["e"])
    taille = (n.bit_length() + 7) // 8 - 66
    data = json.load(open(QUIZ, encoding="utf-8"))
    nb = 0
    for q in data.get("quiz") or []:
        for x in q.get("questions") or []:
            if "bonne" not in x:
                continue
            m = json.dumps({"b": x["bonne"], "e": x.get("explication", "")}, ensure_ascii=False, separators=(",", ":")).encode()
            x["c"] = [oaep(m[i:i + taille], n, e) for i in range(0, len(m), taille)]
            x.pop("bonne", None)
            x.pop("explication", None)
            nb += 1
    with open(QUIZ, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("chiffre_quiz : %d question(s) chiffrée(s)" % nb)
    return 0


if __name__ == "__main__":
    sys.exit(main())
