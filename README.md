# Agenda Toulouse

Agenda des théâtres et opéras de Toulouse : une seule page web qui regroupe les
séances des salles du centre-ville, jour par jour, avec un filtre par salle.

> **État du projet** : squelette seulement. Aucune salle n'est encore collectée.

## Fonctionnement prévu

Chaque nuit, une GitHub Action exécute la chaîne suivante :

1. **Collecte** : un fichier Python par salle lit son agenda (API ou page web).
2. **Normalisation** : toutes les séances sont ramenées au même format.
3. **Stockage** : une base SQLite, avec une ligne par séance.
4. **Publication** : une page statique sur GitHub Pages.

Seuls des faits sont conservés (titre, date, salle, lien vers le site de la
salle) : ni textes de présentation, ni images.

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
uv run agenda_toulouse hello Ada
uv run agenda_toulouse --log-level DEBUG hello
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
