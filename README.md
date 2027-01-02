# Agenda Toulouse

Agenda des événements culturels de Toulouse : théâtre, opéra, concerts, danse,
humour, expositions, festivals… Un seul site pour voir ce qui se passe chaque
jour, avec des filtres par lieu et par catégorie.

> **État du projet** : la collecte fonctionne pour plusieurs lieux, dont la liste est
> dans `src/agenda_toulouse/collectors/`. Les événements
> sont stockés dans une base SQLite. Rien n'est encore publié.

## Fonctionnement prévu

Chaque nuit, une GitHub Action exécute la chaîne suivante :

1. **Collecte** : un fichier Python par établissement, qui lit l'agenda à la
   source, sur le site de l'institution elle-même et non chez un agrégateur. Exception :
   deux librairies dont le site refuse les robots, lues là où elles annoncent leurs
   rencontres (Démosphère, le Marathon des mots).
2. **Normalisation** : tous les événements sont ramenés au même format, et les
   doublons entre sources sont fusionnés.
3. **Stockage** : une base SQLite.
4. **Publication** : un site statique sur GitHub Pages, avec l'agenda jour par jour, le
   programme de chaque lieu à côté d'une carte, et une page « État du site » (un feu vert ou rouge par établissement).

Seuls des faits sont conservés (titre, dates, lieu, lien vers le site
d'origine, « complet » ou « dernières places » quand le lieu le dit) : ni textes de présentation, ni images.

Le fond de la carte vient d'[OpenStreetMap](https://www.openstreetmap.org/copyright) (licence
ODbL). Il est gardé dans le projet (`src/agenda_toulouse/map/`) avec les bibliothèques qui
l'affichent, pour qu'aucun service extérieur ne voie les visiteurs.

## Mise en ligne

Le site est mis à jour chaque nuit par `.github/workflows/nightly.yml`. Rien n'est en ligne
tant que ces deux réglages du dépôt ne sont pas faits :

1. **Settings > Pages > Source** : choisir « GitHub Actions ».
2. **Settings > Secrets and variables > Actions > Variables** : créer `SITE_ONLINE`, avec la
   valeur `true`.

Pour avoir les affiches de films, créer aussi le secret `TMDB_TOKEN` (**Settings > Secrets and
variables > Actions > Secrets**) avec le « jeton d'accès en lecture » d'un compte
[TMDB](https://www.themoviedb.org/settings/api), gratuit pour un site non commercial. Sans lui,
les films gardent un dessin. En local : `TMDB_TOKEN=… uv run agenda_toulouse build`.

Les visuels et les logos des lieux (`pictures.py`, `icons.py`) ne sont montrés que pour les lieux de la liste
`AUTHORISED_VENUES`, à compléter quand un lieu donne son accord par écrit. Pour voir le site avec
tous les visuels, en local seulement : `uv run agenda_toulouse build --private`. Ce résultat ne doit
être ni mis en ligne ni ajouté au dépôt.

Pour ne pas attendre la nuit : **Actions > Nightly update > Run workflow**. Pour arrêter les
mises à jour, supprimer `SITE_ONLINE` ; pour retirer le site, **Settings > Pages > Unpublish**.
GitHub suspend les tâches planifiées d'un dépôt sans activité depuis 60 jours : il suffit alors
de les réactiver dans l'onglet Actions.

### Essai privé sur Vercel

`.github/workflows/private-site.yml` envoie chaque nuit le même site sur
[Vercel](https://vercel.com), où seules les personnes autorisées peuvent l'ouvrir. La collecte
reste sur GitHub : Vercel interdit les robots de collecte. Pour le lancer :

1. Créer un jeton sur la page [Tokens](https://vercel.com/account/settings/tokens) de Vercel.
2. **Settings > Secrets and variables > Actions > Secrets** : créer `VERCEL_TOKEN` avec ce jeton.
3. **Actions > Private site > Run workflow**.

Le site n'est pas envoyé si la protection « Vercel Authentication » du projet n'est pas active
pour toutes les adresses. Supprimer `VERCEL_TOKEN` arrête les mises à jour.

## Installation

```bash
# Install uv (if needed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Clone and install
git clone https://github.com/rlhoussaine/agenda-toulouse.git
cd agenda-toulouse
uv sync --all-groups
```

The Python version is pinned in `.python-version` and the minimum uv version in
`[tool.uv] required-version` (`pyproject.toml`).

## Usage

```bash
uv run agenda_toulouse --help
uv run agenda_toulouse collect theatre-sorano   # display one venue
uv run agenda_toulouse update                   # collect all venues into agenda.db
uv run agenda_toulouse build                    # generate the website in site/
uv run agenda_toulouse basemap                  # download the background of the map again
uv run agenda_toulouse --log-level DEBUG collect theatre-sorano
```

The map does not work when `site/lieux.html` is opened as a file, nor with `python -m http.server`,
which cannot send a part of a file. To see the website:

```bash
uvx --from rangehttpserver python -m RangeHTTPServer --directory site
```

## Development

This project uses [Just](https://github.com/casey/just) as the task runner
(`uv tool install rust-just` or see [other install methods](https://github.com/casey/just#installation)).

```bash
just              # list all available commands
just install      # install all dependencies + git hooks (prek)
just test         # run tests with the coverage gate
just lint         # format + lint with auto-fix, then type-check
just check        # verify without modifying (CI equivalent)
just audit        # dependency security audit
just build        # sdist + wheel + CycloneDX SBOM
just bump         # bump version, update CHANGELOG.md and tag (commitizen)
```

Without Just, equivalent commands:

```bash
uv sync --all-groups                 # install
uv run pytest --cov                  # test
uv run ruff format src/ tests/       # format
uv run ruff check --fix src/ tests/  # lint
uv run ty check                      # type-check (sources and tests)
uv run pip-audit --skip-editable     # audit
```

Logging is configured once by the entry point
(`agenda_toulouse.logging_config.configure_logging`); library code only uses
`logging.getLogger(__name__)`.

Dependency resolution ignores releases younger than 7 days
(`exclude-newer = "7 days"` in `pyproject.toml`): a compromised version is
usually yanked before it can reach `uv.lock`. For an urgent security fix,
exempt that package only with
[`exclude-newer-package`](https://docs.astral.sh/uv/reference/settings/#exclude-newer-package).

## Releasing

Versions come from Conventional Commits, with
[commitizen](https://commitizen-tools.github.io/commitizen/):

```bash
just bump                    # bump pyproject.toml + uv.lock, update CHANGELOG.md, tag vX.Y.Z
git push --follow-tags       # the tag triggers the release pipeline
```

The `release.yml` workflow builds the distributions, generates a CycloneDX SBOM
(`sbom.cdx.json`) and a build provenance attestation, and creates the GitHub
release with the matching `CHANGELOG.md` section as notes.

## Updating from the template

This project was generated with [Copier](https://copier.readthedocs.io/). To
pull the latest template changes (answers are stored in `.copier-answers.yml`):

```bash
uvx copier update --trust
```

## License

MIT
