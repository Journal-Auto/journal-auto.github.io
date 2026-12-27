# Classement du quiz

Service : Worker Cloudflare `journal-auto-classement` (https://journal-auto-classement.mon-journal.workers.dev), base D1 `journal-auto-classement` sur le compte Cloudflare du site. Source : `worker.js`.

Données : `joueurs(joueur, pseudo, cree)`, `scores(joueur, quiz, semaine, score, total, cree)`, `votes(duel, votant, choix, cree)` (duel du jour, `votant` = même identifiant aléatoire que `joueur`) et `stats(jour, cle, n)` (compteurs de visites, aucun identifiant). Ni e-mail, ni adresse IP : le Worker ne lit pas CF-Connecting-IP et n'écrit aucun journal.

## Supprimer un pseudo (demande via la page de contact)

Dans le tableau de bord Cloudflare (D1 > journal-auto-classement > Console), ou avec l'API D1 :

```sql
DELETE FROM votes WHERE votant IN (SELECT joueur FROM joueurs WHERE pseudo = 'LePseudo' COLLATE NOCASE);
DELETE FROM scores WHERE joueur IN (SELECT joueur FROM joueurs WHERE pseudo = 'LePseudo' COLLATE NOCASE);
DELETE FROM joueurs WHERE pseudo = 'LePseudo' COLLATE NOCASE;
```

## Supprimer les votes du duel d'un appareil sans pseudo

La personne donne l'identifiant de son appareil (clé `ja-joueur` du navigateur, 32 caractères) :

```sql
DELETE FROM votes WHERE votant = 'identifiant32caracteres';
```

## Accès éditeur (page /stats/) et messages de contact

`/stats` et `/idees` demandent l'identifiant et le mot de passe de l'éditeur (en-tête `Authorization: Basic`). Ils sont gardés en **secrets du Worker** `ADMIN_USER` et `ADMIN_PASS`, jamais dans ce dépôt. Après 100 essais ratés dans la journée, l'accès est bloqué jusqu'au lendemain.
Table `idees(id, jour, votant, type, texte, cree)` : messages de la page Contact (5 par appareil et par jour au plus).

Important : pour republier le Worker par l'API, garder les secrets avec `"keep_bindings": ["secret_text"]` dans les métadonnées, sinon ils sont effacés.

```sql
DELETE FROM idees WHERE votant = 'identifiant32caracteres';
```
