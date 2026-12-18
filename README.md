# Journal auto

L'actualité automobile du jour, préparée chaque matin par un assistant IA qui cherche les informations sur internet et les résume avec ses propres mots. Chaque info renvoie à sa source.

Site : https://journal-auto.github.io/

`data.json` est mis à jour automatiquement chaque matin. Les seules photos publiées viennent des sites presse officiels des marques (liste dans `tools/sources_photos.json`). Pas de cookies, pas de statistiques, pas d'identifiants.

Voir aussi : [Mentions légales](mentions-legales.html) · [Confidentialité](confidentialite.html)

## Pour les moteurs de recherche

- `robots.txt` et `sitemap.xml` indiquent toutes les pages aux robots.
- `feed.xml` : flux RSS, pour suivre le journal dans un lecteur RSS sans donner d'e-mail.
- `hypercars/` : une page par fiche technique ; `editions/` : une page par édition.
- Ces fichiers sont refaits par `tools/seo.py` à chaque nouvelle édition (GitHub Actions, `.github/workflows/seo.yml`), qui prévient aussi Bing, Qwant et les autres moteurs avec IndexNow.
