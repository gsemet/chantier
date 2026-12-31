# chantier: plugin, skill and CLI. Run `just` to list the recipes.

set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-Command"]

ruff := "ruff@0.17.5"
mypy := "mypy==1.20.0"
run-cli := "uv run --locked python"
node := "nodejs-wheel==24.19.0"
biome := "@biomejs/biome@2.6.7"

# List the recipes
default:
    @just --list

# Print the current version
version-show:
    uv run --script scripts/version.py show

# Set an exact version everywhere (just version 1.2.3)
version new_version:
    uv run --script scripts/version.py set {{new_version}}

# Bump the version everywhere: patch (default), minor or major
bump-version part="patch":
    uv run --script scripts/version.py bump {{part}}

# Structure tests: versions, manifests, agents, references, a smoke run
test *args:
    uv run --locked --group dev pytest -q -n auto --dist worksteal {{args}}

# The tests the change selects since its merge base with a base (origin/main); --list prints them
test-changed *args:
    uv run --locked --group dev python scripts/changed_tests.py {{args}}

# The scripted scenario, no model: independent units in parallel (4 at a time), GitHub and the GitLab unit
scenario *args:
    {{run-cli}} scenario/run_scenario.py {{args}}

# The eval kit's dry run: reset, setup, a staged run, the audit and the judge, on a local sandbox; no model, no GitHub
eval-dry-run:
    {{run-cli}} evals/kit/dry_run.py

# The situation quiz: a role's boot, one situation, three runs on the role's model, a judge (model spend, capped; by hand, not in check)
quiz *args:
    {{run-cli}} evals/kit/quiz.py {{args}}

# The transcript measure: what each role read and did, from your local Claude Code transcripts (never in CI)
behaviour *args:
    {{run-cli}} -I evals/kit/behaviour.py {{args}}

# The cost scorecard of a sandbox run, from its workspace, closed or not (local transcripts; never in CI)
cost-scorecard *args:
    {{run-cli}} evals/kit/cost_scorecard.py {{args}}

# Refresh the Copilot model catalog from GitHub's tables (network; by hand, not in check)
copilot-models *args:
    {{run-cli}} scripts/copilot_models.py {{args}}

# Add the journal's missing published types to forge/schemas.json (by hand, not in check)
journal-schemas:
    {{run-cli}} scripts/journal_schemas.py

# Check the hand-written agent files of both hosts against skills/chantier/roles.yaml (writes nothing)
roles *args:
    {{run-cli}} scripts/roles_check.py {{args}}

# Write board/api/protocol.json from the protocol's models (by hand, not in check)
protocol-schema:
    {{run-cli}} scripts/protocol_schema.py

# The mod's checks: `claude plugin validate .` then `claude plugin test .` (not part of check: CI has no claude)
mod:
    uv run --no-project python scripts/mod.py

# Retake the Chantier Web's screenshots in docs/ from docs/demo/ (by hand: when the UI changes, before a release; not in check)
docs-screenshots:
    uv run --script scripts/docs_screenshots.py

# A PR's before or after: the board of <checkout> (a worktree), only <views> (comma-separated, e.g. config,editor), into <out> (not in check)
docs-screenshots-pr out checkout views:
    uv run --script scripts/docs_screenshots.py --out "{{out}}" --checkout "{{checkout}}" --views "{{views}}"

# The reviewed release notes and thread of the current version (none needed before 0.8.0)
release-notes:
    uv run --script scripts/release_notes.py --check

# The code standards: format, lint, types, the lock and the web frame's Biome (tools pinned above, the types against the locked dependencies)
lint:
    uvx {{ruff}} format --check skills scripts
    uvx {{ruff}} check skills scripts
    uv run --locked --group dev --with {{mypy}} --with types-psutil mypy
    uv lock --check
    uvx --from {{node}} npx --yes {{biome}} check skills/chantier/scripts/cli/src/chantier/clients/web

# Fetch the pinned check tools into the caches, running nothing (CI runs it before `check`, retried once)
tools:
    uv sync --locked --group dev
    uv run --locked --group dev --with {{mypy}} --with types-psutil mypy --version
    uvx {{ruff}} --version
    uvx --from {{node}} npx --yes {{biome}} --version

# Expose chantier's seven skills in ~/.agents/skills/ for T3 Code (pass --uninstall or --dry-run)
install-t3code-skills *args:
    {{run-cli}} scripts/install_t3code_skills.py {{args}}

# The Windows jobs of .github/workflows/ci.yml and the macOS jobs of .github/workflows/macos.yml
# run the parts of `check` one by one, in two shards: a recipe added to `check` is added in both
# files.
# Everything a change must pass
check: lint test release-notes

# `check` with only the tests the change selects since [base] (origin/main): a worker's gate
check-changed base="": lint (test-changed base) release-notes

# Refuse a release whose claims table (evals/results/claims-v<new version>.md) is not in this tree
claims-file part="patch":
    uv run --script scripts/version.py check-claims {{part}}

# Refuse missing or invalid release notes for the version `release` would commit
notes-file part="patch":
    uv run --script scripts/release_notes.py --check --version "$(uv run --script scripts/version.py next {{part}})"

# Prepare a release on a new branch: checks first, then bump and commit in one step; safe to run again; pushes nothing
release part="patch": (claims-file part) (notes-file part) lint test
    uv run --script scripts/version.py commit-release {{part}}

# After the release PR is merged, from the main checkout: fast-forward main, tag the version on origin/main and push the tag
tag:
    uv run --script scripts/version.py ff-main
    uv run --script scripts/version.py check-tag
    git tag "v$(uv run --script scripts/version.py show)" origin/main
    git push origin "v$(uv run --script scripts/version.py show)"
