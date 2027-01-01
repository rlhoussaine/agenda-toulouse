# justfile — task runner (recipes use a POSIX shell)
# Run `just` or `just --list` to see all available commands.

# List all available recipes
default:
    @just --list

# Install the project, all dependency groups and the git hooks
install:
    uv sync --all-groups
    uv run prek install --prepare-hooks

# Upgrade dependencies to their latest compatible versions
update:
    uv lock --upgrade
    uv sync --all-groups
    uv run prek autoupdate

# Run tests with coverage (native argument passing: `just test -k pattern`)
test *args:
    uv run pytest --cov {{args}}

# Unit tests only
test-ut *args:
    uv run pytest tests/ut/ {{args}}

# Integration tests only
test-it *args:
    uv run pytest tests/it/ {{args}}

# Format + lint with auto-fix, then type-check
lint:
    uv run ruff format src/ tests/
    uv run ruff check --fix src/ tests/
    uv run ty check
    uv run deptry src/

# Check without modifying anything (same as CI)
check:
    uv lock --check
    uv run ruff format --check src/ tests/
    uv run ruff check src/ tests/
    uv run ty check
    uv run deptry src/

# CVE-2026-137940 (Pillow) has no fix yet. It is in ImageMath, which we do not use.
# Remove the exception when Pillow is fixed.

# Security audit of the locked dependencies
audit:
    uv run pip-audit --skip-editable --ignore-vuln CVE-2026-137940

# Run all git hooks (prek) on the entire project
hooks:
    uv run prek run --all-files

# Build sdist + wheel and the CycloneDX SBOM of runtime dependencies
build:
    uv build
    uv export --quiet --locked --no-default-groups --format cyclonedx1.5 --output-file sbom.cdx.json


# Bump the version from Conventional Commits, update CHANGELOG.md and tag
bump *args:
    uv run cz bump {{args}}

# Clean generated artifacts
clean:
    rm -rf dist/ build/ .coverage coverage.xml htmlcov/ .pytest_cache/ .ruff_cache/ .hypothesis/ site/ sbom.cdx.json
    find . -type d -name __pycache__ -exec rm -rf {} +
