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

## Notifications (abos, config)

Table `abos(endpoint, p256dh, auth, cree)` : adresses d'abonnement des appareils (données par Apple, Google ou Mozilla, sans nom ni e-mail). `POST /abo`, `POST /desabo`, `POST /abo-test` (envoie une notif de test à cet appareil seulement), `GET /vapid` (clé publique).

Colonne `abos.joueur` : remplie seulement si la personne coche « Me prévenir quand quelqu'un me double au quiz » (`POST /abo-joueur`). Quand un score fait reculer un joueur du top 3 de la semaine, il reçoit une notif (3 au plus par jour, table `notif_dbl`).

Table `transferts(id, d, cree)` : transfert de compte vers un autre appareil. `d` est chiffré dans le navigateur avec le code, `id` est une empreinte du code ; le serveur ne voit ni l'un ni l'autre en clair. Effacé à la lecture ou après 10 minutes.
Table `config` : la clé VAPID, créée par le Worker lui-même au premier appel. Ne jamais la copier ailleurs.
Envoi chaque matin par la tâche planifiée du Worker (`50 7 * * *` UTC, soit 8 h 50 l'hiver à Paris) : l'actu de `une.json` si elle est du jour, sinon le titre de l'édition du jour. Un seul envoi par jour. Les appareils désabonnés (réponse 404 ou 410) sont retirés tout seuls.
Pour republier le Worker par l'API, remettre aussi la planification (`PUT .../schedules`).

```sql
DELETE FROM abos;  -- retire tous les abonnements
```

## Sponsor (sponsor, sponsor_vu)

Table `sponsor` (une seule ligne, id = 1) : lien, description, photo (image réduite, en data URL), actif, début et fin. Réglée depuis la page de stats (`GET`/`POST /sponsor/admin`, accès éditeur). `GET /sponsor` donne le sponsor en ligne au site. Il est montré N fois par jour : par appareil, et pour les appareils appareillés (même identifiant de joueur) N fois pour l'ensemble (table `sponsor_vus` qui compte les apparitions, gardée 3 jours ; nombre d’apparitions par jour réglable de 1 à 10, colonne `parjour`).

- `POST /abo-sujets` `{endpoint, sujets:[slug…]}` : sujets suivis par un abonné (colonne `abos.sujets`, JSON, 40 au plus ; liste vide = null). La notification du matin ajoute « 🔔 Du nouveau sur … » pour les sujets dont une étape est datée du jour dans data.json.
- Quiz protégé : `GET /quiz-cle` (clé publique RSA-OAEP, créée par le Worker, clé privée dans D1 `config.quiz_rsa`), copiée dans `tools/quiz_cle.json`. `tools/chiffre_quiz.py` remplace `bonne`/`explication` par `c` (blocs chiffrés) avant le commit du quiz. `POST /reponse` `{joueur, quiz, i, choix}` révèle la réponse et garde le premier choix (table `reponses`, effacée après 10 jours) ; `/score` compte à partir de ces choix pour les quiz chiffrés. `GET /mieux?quiz=&score=` donne le pourcentage de joueurs battus ; `/score` le renvoie aussi.
