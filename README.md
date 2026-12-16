# codebase-design-map

[![ci](https://github.com/thedevsal/codebase-design-map/actions/workflows/ci.yml/badge.svg)](https://github.com/thedevsal/codebase-design-map/actions/workflows/ci.yml)

A command-line tool, `cdmap`, that reverse-engineers a codebase into a file inventory with
evidence, a design-map draft and a folder-move report, for anyone about to delete or merge code
in a system they did not fully design.

## Why it matters

Systems that grow fast with AI help collect copied, renamed and half-merged folders, and many
ways to start code: systemd, cron, an in-app scheduler, web routes, shell scripts. Grep cannot say
why a file exists. `cdmap` answers from every channel a file can be used through, and only reads.

## Quick start

```sh
pip install -e ".[dev]"
bash demo/run_demo.sh out          # builds a fake project with a dated git history, runs all three
cdmap inventory /path/to/project --out inventory.tsv
cdmap map /path/to/project --out design-map.md
cdmap refs /path/to/project old/folder --new new/folder --out refs.md --fail-on-live
cdmap channels                     # what each channel looks at
```

Settings go in an optional `cdmap.toml` at the project root: install prefixes, systemd and cron
locations, `manual_roots`, `text_readers` and how scheduler job names map to files. A new
channel is a small `Channel` subclass, loaded with `--channel mypkg.channels:Name`.

## How it works

Each channel looks at one way a file can be used: `imports` (including `importlib` with a
literal prefix), `code_strings`, `shell`, `web` (HTML, JS, CSS, URLs matched to decorated
routes), `systemd`, `cron`, `scheduler`, `configs` and `comments`. Every file then gets a status:

| status | meaning |
|---|---|
| `live` | reachable from an entry point (unit, cron line, scheduler job); the `why` column shows the chain |
| `manual` | run by hand (`tests/**`, `tools/**` by default); keeps nothing else live |
| `unclear` | some evidence, but no path from an entry point; the reason says which. This is the list a person must review |
| `unused` | no evidence. **strong**: no trace at all; **medium**: only comments mention it |
| `skipped` | a secret-looking name (`.env`, `*.key`, `*secret*`); never opened by any part of the tool |

Comments and commit messages are never evidence. Comments are shown in their own column and
never change a status. The git reader asks for commit hashes and times only, so a wrong commit
message cannot influence the result.

The design map groups files by the entry point that reaches them, merges entry points whose
files change together, and orders the groups by first commit. File lists are derived; names and
reasons are left as `TODO` for a person to write.

## Results

The bundled demo project plants four dead files, a helper used only by dead code and a test, a
decoy dynamic import (`import_module("app.plugins." + name)`, with one of two plugins enabled in
config), a scheduler job whose file is gone, a folder to move plus a different folder with the
same name, and a secret-looking file. Full outputs: [`docs/sample/`](docs/sample/); CI rebuilds
them and fails if they differ.

| command | result |
|---|---|
| `inventory` | 24 files: live 15, manual 2, unclear 2, unused 4, skipped 1; 1 missing scheduler target |
| `map` | 4 problems |
| `refs reports --new var/reports` | 7 mentions, 5 live references; the same-name folder and a comment marked "no change needed" |

| file | status | why |
|---|---|---|
| `app/legacy_billing.py` | unused (medium) | only a comment mentions it; a misleading commit message says it is used |
| `app/plugins/export_csv.py` | live | loaded by a computed name and named in config |
| `app/plugins/export_pdf.py` | unclear | may be loaded by a computed name, but no config names it |
| `app/textfmt.py` | unclear | used only by an unused file and a test |
| `config/secrets.toml` | skipped | secret-looking name: never opened |

Tests: 30 pass, including one that checks the misleading commit message changes nothing.

## What I learned

- "Unused" needs a strength. Only files with no trace at all were removed first, in one reviewed
  package with a probe; files mentioned only in comments waited for a second look.
- Scanners name everything. Integrity and vulnerability scanners mention every file, and counting
  them as users made dead code look alive. Hence `text_readers`.
- Same name is not same folder. A global text replace would have broken a same-named subfolder.
  Hence the homonym check.
- Two folders that differ only by case work on Linux and collide on macOS and Windows.

## Limits

Static analysis only: code is parsed, never imported or run. A file loaded by a name built
entirely at run time is invisible; that is what `unclear` and the `manual_roots` and
`text_readers` settings are for. Languages: Python, shell, HTML, JavaScript and CSS, plus
systemd, cron and config files. Running processes, live crontabs and database rows that name
files are not read.

## License

MIT
