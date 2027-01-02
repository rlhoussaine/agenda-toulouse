# Serveur : comptes des visiteurs

Application Django, séparée de la collecte. Les pages de l'agenda restent des fichiers générés
chaque nuit ; le serveur ne répond qu'à `/compte/` et `/gestion/`.

## Choix

- **django-allauth** gère la connexion : code par e-mail, Google, clé d'accès, application
  d'authentification, codes de secours. Rien de tout cela n'est écrit à la main.
- **Aucun mot de passe.** La base contient l'adresse e-mail, les favoris, les sorties vues
  et les avis, et rien d'autre sur la personne.
  Le nom et la photo donnés par Google sont oubliés.
- **PostgreSQL et variables d'environnement** : changer d'hébergeur ne change pas le code. La liste
  des variables est en tête de `config/settings.py`.
- **Limites** sur le nombre de codes et d'essais, comptées dans la base.
- **Statistiques sans suivi** (`/gestion/statistiques/`) : des totaux par jour, sans cookie, sans adresse IP
  et sans identifiant. Une visite est une arrivée depuis un autre site, pas une personne.
- **Second facteur obligatoire** pour `/gestion/`. Son secret est chiffré avec `FIELD_KEY` : si cette
  clé est perdue, chacun doit refaire sa double authentification.

## Développement

Il faut un PostgreSQL local. Les codes s'affichent dans le terminal.

```bash
export DEVELOPMENT=1 DATABASE_URL=postgresql://postgres@localhost/agenda
uv run python manage.py migrate
uv run python manage.py runserver
uv run pytest
```

Ouvrir la gestion à un compte, après sa première connexion :

```bash
uv run python manage.py make_admin adresse@example.org
```

Ajouter les lieux et les spectacles de l'agenda, pour « J'ai vu » et les avis. À refaire après chaque collecte ;
un spectacle terminé reste dans la base :

```bash
uv run python manage.py load_catalogue ../site/catalogue.json
```

## Mise en ligne

`private-site.yml` envoie chaque nuit les pages (`public/`), le catalogue et ce dossier à Vercel, qui
construit le serveur et lance les commandes de `vercel.json` :

1. `migrate` met les tables à jour ;
2. `close_database` retire tout droit sur les tables aux rôles ouverts au web. Certains hébergeurs de
   bases (Neon, Supabase) peuvent sinon les publier sans passer par ce serveur ;
3. `load_catalogue` ajoute les lieux et les spectacles.

Les variables se règlent dans Vercel. `SECRET_KEY` et `FIELD_KEY` sont créées au premier envoi.
