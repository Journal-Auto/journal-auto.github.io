# Classement du quiz

Service : Worker Cloudflare `journal-auto-classement` (https://journal-auto-classement.mon-journal.workers.dev), base D1 `journal-auto-classement` sur le compte Cloudflare d'Elliot. Source : `worker.js`.

Données : `joueurs(joueur, pseudo, cree)` et `scores(joueur, quiz, semaine, score, total, cree)`. Ni e-mail, ni adresse IP : le Worker ne lit pas CF-Connecting-IP et n'écrit aucun journal.

## Supprimer un pseudo (demande via la page de contact)

Dans le tableau de bord Cloudflare (D1 > journal-auto-classement > Console), ou avec l'API D1 :

```sql
DELETE FROM scores WHERE joueur IN (SELECT joueur FROM joueurs WHERE pseudo = 'LePseudo' COLLATE NOCASE);
DELETE FROM joueurs WHERE pseudo = 'LePseudo' COLLATE NOCASE;
```
