# Design map (draft)

> Generated from code links (every channel in the inventory) and git dates.
> Comments and commit messages are never evidence: commit messages are not even read.
> The file lists are the tool's. Every TODO is yours: name each problem, write its constraints and why it exists.

Files: 24 (live 15, manual 2, unclear 2, unused 4, skipped 1). Problems: 4, plus a shared foundation of 2 file(s). Git commits read: 8.

## Shared foundation: TODO name what these files provide to every problem

First seen 2025-01-10; changed in 1 commit(s); last change 2025-01-10.

- Files (2): `app/__init__.py`, `app/money.py`
- TODO constraints: what must stay true here
- TODO design: how it actually works, in two lines

## Problem 1: TODO name the problem this solves

First seen 2025-01-10; changed in 5 commit(s); last change 2025-06-10.

- Entry point `app/server.py`: systemd deploy/systemd/fakeapp.service:6
- Files (9): `app/billing.py`, `app/plugins/__init__.py`, `app/plugins/export_csv.py`, `app/routes.py`, `app/server.py`, `web/static/app.js`, `web/static/style.css`, `web/templates/index.html`, `web/templates/reports/summary.html`
- Uses the shared foundation: `app/__init__.py`, `app/money.py`
- Nearby, not live: `app/plugins/export_pdf.py` (unclear: a live file may load it by a computed name (app/plugins/__init__.py:13) but no config names it)
- Changes together with the group listed after it ("jobs/nightly_report.py") in 1 commit(s), below the merge threshold of 2
- TODO constraints: what must stay true here
- TODO design: how it actually works, in two lines

## Problem 2: TODO name the problem this solves

First seen 2025-03-05; changed in 2 commit(s); last change 2025-06-01.

- Entry point `jobs/nightly_report.py`: cron deploy/cron/fakeapp:3
- Files (1): `jobs/nightly_report.py`
- Uses the shared foundation: `app/__init__.py`, `app/money.py`
- Changes together with the group listed before it ("app/server.py") in 1 commit(s), below the merge threshold of 2
- TODO constraints: what must stay true here
- TODO design: how it actually works, in two lines

## Problem 3: TODO name the problem this solves

First seen 2025-03-20; changed in 1 commit(s); last change 2025-03-20.

- Entry point `scripts/backup.sh`: cron deploy/cron/fakeapp:4
- Files (2): `scripts/backup.sh`, `scripts/lib.sh`
- TODO constraints: what must stay true here
- TODO design: how it actually works, in two lines

## Problem 4: TODO name the problem this solves

First seen 2025-04-02; changed in 1 commit(s); last change 2025-04-02.

- Entry point `jobs/cleanup.py`: scheduler config/scheduler.toml:2
- Files (1): `jobs/cleanup.py`
- TODO constraints: what must stay true here
- TODO design: how it actually works, in two lines

## Not attached to any problem

Review these in the inventory before moving or deleting anything:

- `app/legacy_billing.py`: unused (medium)
- `app/textfmt.py`: unclear
- `jobs/old_sync.py`: unused (medium)
- `scripts/migrate_2023.sh`: unused (strong)
- `web/static/old.js`: unused (medium)
