# Repository Guidelines

## Project Structure & Module Organization

This repository contains OpenAlex research tools and documentation; there is no application build step.

- `api/`: REST API notes, `get_subfields.py`, and committed example CSVs in `api/data/`.
- `datadump/scripts/`: snapshot download, flattening, PostgreSQL loading, and schema generation. `datadump/db_schema.svg` documents the database.
- `matching/`: OpenAlex–Scopus journal matching, normalization, scoring, API client, and database helpers. SQL lives in `matching/sql/`; generated outputs and response caches live in ignored `data/` and `cache/` directories.

## Build, Test, and Development Commands

Run from the repository root unless specified:

```bash
python -m venv .venv
source .venv/bin/activate
pip install httpx pandas matplotlib requests python-dotenv tqdm
pip install "psycopg[binary]" rapidfuzz openpyxl
python api/get_subfields.py --list
python api/get_subfields.py "Computer Science"
```

The CLI lists fields or retrieves subfields. For matching, run `python match.py --help` inside `matching/`; database operations require a loaded OpenAlex PostgreSQL database. Snapshot setup and loading are documented in `datadump/README.md` and require substantial storage.

## Coding Style & Naming Conventions

Follow surrounding code: four-space Python indentation, `snake_case` functions and modules, `UPPER_CASE` constants, descriptive docstrings, and type hints where used. Bash scripts use `set -euo pipefail`. No formatter or linter is configured.

Treat `datadump/scripts/oa_schema.py` as the schema source of truth. Keep extractor keys aligned with table columns. After changes, run these commands inside `datadump/scripts/`:

```bash
python gen_sql.py schema > sql/01_create_schema.sql
python gen_sql.py indexes > sql/02_create_indexes.sql
```

Update hand-maintained foreign keys and the schema diagram when tables change.

## Testing Guidelines

There is no centralized test framework or coverage threshold. Run embedded regression checks:

```bash
python matching/normalize.py --test
python matching/linkage.py --test
python matching/scopus_client.py --test
```

Extend existing `_run_tests()` cases for matching fixes. After schema changes, run `sudo -u postgres bash datadump/scripts/smoke_test.sh`; it downloads sample parts and creates and drops `openalex_smoke`. Use a disposable database name via `SMOKE_DB` if necessary.

## Commit & Pull Request Guidelines

History favors short, descriptive subjects such as “Add normalization and Scopus client for journal matching”; no formal prefix convention exists. Keep commits focused. PRs should explain the change, relevant issues, validation performed, and any schema or generated-data impact. Include regenerated SQL with schema changes.

## Security & Configuration

Keep API keys in the ignored root `.env` and PostgreSQL credentials in `~/.pgpass`; use `OPENALEX_DSN` to override matching connections. Never commit secrets, snapshot files, or raw Scopus caches.
