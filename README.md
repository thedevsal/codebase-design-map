# codebase-design-map

[![ci](https://github.com/thedevsal/codebase-design-map/actions/workflows/ci.yml/badge.svg)](https://github.com/thedevsal/codebase-design-map/actions/workflows/ci.yml)

Reverse-engineer a codebase into three things you can act on:

1. **An inventory**: every source file marked `live`, `manual`, `unclear` or `unused`, with the
   evidence for that answer from every channel a file can be used through.
2. **A design-map draft**: the problems the code solves, in the order they were built, from the
   import graph and git dates. The tool fills in the file lists; you write the narrative.
3. **A references report** for a folder you plan to move or merge: every live reference, what
   does *not* point at it, and an alias plan.

It was built for a system that grew fast with AI help: about a thousand files, several ways
to start code (systemd, cron, an in-app scheduler, web routes, shell scripts), and folders
that had been copied, renamed and half-merged. Before deleting anything or merging folders,
I needed to know why each file exists. Grep could not answer that.

## The rule: comments and commit messages are never evidence

A comment saying "replaced by billing.py" or a commit message saying "legacy_billing.py is
still used" is a claim, not a use. Claims go stale; code that loads a file does not. So:

- comments and docstrings are recorded in their own column, labelled *not evidence*, and never
  change a file's status;
- the git reader asks for the commit hash and time only (`--format=%x00%H %ct`). Commit
  messages are not read at all, so a wrong one cannot influence the result.

The bundled demo plants exactly that trap, and a test checks the tool does not fall for it.

## Statuses

| status | meaning |
|---|---|
| `live` | reachable from an entry point (a unit, a cron line, a scheduler job) through loads and runs; the `why` column shows the chain |
| `manual` | run by hand (`manual_roots`, by default `tests/**` and `tools/**`). It keeps nothing else live: a module used only by tests is not production code |
| `unclear` | there is some evidence, but no path from an entry point. The reason says which: used only by non-live files, may be loaded by a computed name, or only named in a list or config |
| `unused` | no channel has any evidence. **strong**: no trace at all; **medium**: only comments mention it |
| `skipped` | a secret-looking name (`.env`, `*.key`, `*secret*`, `*token*`...). Never opened, by any part of the tool |

`unclear` is a real answer, not a failure. It is the list a person has to look at before
anything is deleted.

## Channels

Each channel looks at one way a file can be used. They are pluggable (see below).

| channel | evidence | kind |
|---|---|---|
| `imports` | `import`, `from ... import` (absolute, relative, `src/` layouts), `importlib.import_module("x")`, `__import__` | edge |
| | `import_module("pkg." + name)`, f-strings, `.format`: every module under the prefix | dynamic: live only if a config also names it |
| `code_strings` | file paths and dotted module names written as strings in Python (`open`, `subprocess.run([...])`, `spec_from_file_location`) | edge; inside a list, set or comparison: listed |
| `shell` | `python x.py`, `bash y.sh`, `./z.sh`, `. lib.sh`, with `cd` followed | edge |
| `web` | HTML `src`/`href`/`action`, JS imports and URL strings, CSS `url()`; a URL that matches a decorated route (`@app.get("/api/x/<id>")`) links to its handler | edge |
| `systemd` | `ExecStart*`/`ExecStop` lines, with `WorkingDirectory` and install prefixes mapped back to the tree | root |
| `cron` | cron files, `@reboot` style lines, user fields, variable lines skipped | root |
| `scheduler` | job names in your scheduler's config, turned into paths by a pattern you write | root |
| `manual` | `manual_roots` globs | manual |
| `configs` | config files that name a file, a module or a plugin name | listed: never makes a file live on its own |
| `comments` | file names in comments and docstrings | comment: shown, never counted |

A file that reads other files as data (a linter, an integrity scanner) names everything and
uses nothing. List such files in `text_readers` and their mentions count as *listed*.

## Demo

`demo/fakeproject/` is a small app with an API, a dashboard, a nightly job, a backup script,
a scheduled cleanup and plugins. Planted in it:

- four dead files: one mentioned only in a code comment and a misleading commit message, one
  only in a docstring, one only in an HTML comment, and one with no trace at all;
- a helper used only by a dead file and a test;
- a **decoy dynamic import**: `importlib.import_module("app.plugins." + name)`. A plain grep says
  both plugins are dead. One of them is enabled in `config/plugins.toml`;
- a scheduler job whose file no longer exists;
- a folder (`reports/`) to move, plus a different folder with the same name;
- a secret-looking config file that must never be opened.

```sh
pip install -e ".[dev]"
bash demo/run_demo.sh out          # builds the fake project with a dated git history, then runs all three
```

```text
$ cdmap inventory fakeproject --out inventory.tsv
24 files: live 15, manual 2, unclear 2, unused 4, skipped 1 -> inventory.tsv
missing: jobs/rebuild_index.py (named by scheduler at config/scheduler.toml:6, but there is no such file)

$ cdmap map fakeproject --out design-map.md
design map draft: 4 problem(s) -> design-map.md

$ cdmap refs fakeproject reports --new var/reports --out refs-reports.md
7 mention(s) of reports/, 5 live reference(s) -> refs-reports.md
```

The full outputs are in [`docs/sample/`](docs/sample/). CI rebuilds them and fails if they differ.

### Inventory (first four columns; the TSV has one more column per channel)

`a <- b` reads "a is reached from b".

| path | status | strength | why |
|---|---|---|---|
| `app/legacy_billing.py` | unused | medium | no evidence on any channel; only comments mention it (app/server.py:9), which is not evidence |
| `app/plugins/export_csv.py` | live | | app/plugins/\_\_init\_\_.py <- app/server.py <- [entry point: systemd deploy/systemd/fakeapp.service:6]; loaded by a computed name in app/plugins/\_\_init\_\_.py and named in config |
| `app/plugins/export_pdf.py` | unclear | | a live file may load it by a computed name (app/plugins/\_\_init\_\_.py:13) but no config names it |
| `app/textfmt.py` | unclear | | used only by files that are not live: app/legacy_billing.py (unused), tests/test_billing.py (manual) |
| `app/money.py` | live | | jobs/nightly_report.py <- [entry point: cron deploy/cron/fakeapp:3] |
| `scripts/lib.sh` | live | | scripts/backup.sh <- [entry point: cron deploy/cron/fakeapp:4] |
| `scripts/migrate_2023.sh` | unused | strong | no evidence on any channel |
| `web/static/app.js` | live | | web/templates/index.html <- app/server.py <- [entry point: systemd deploy/systemd/fakeapp.service:6] |
| `web/static/old.js` | unused | medium | no evidence on any channel; only comments mention it (web/templates/index.html:5), which is not evidence |
| `tests/test_billing.py` | manual | | run by hand (manual_roots) |
| `config/secrets.toml` | skipped | | secret-looking name: never opened |

### Design-map draft (excerpt)

A *problem* is an entry point plus the files only it reaches. Files reached by two or more
entry points form the shared foundation. Entry points whose files changed together in at least
`--min-cochange` commits (default 2) are merged into one problem. Problems are ordered by the
first commit of any of their files.

```markdown
## Problem 1: TODO name the problem this solves

First seen 2025-01-10; changed in 5 commit(s); last change 2025-06-10.

- Entry point `app/server.py`: systemd deploy/systemd/fakeapp.service:6
- Files (9): `app/billing.py`, `app/plugins/__init__.py`, `app/plugins/export_csv.py`, `app/routes.py`, ...
- Uses the shared foundation: `app/__init__.py`, `app/money.py`
- Nearby, not live: `app/plugins/export_pdf.py` (unclear: a live file may load it by a computed name ...)
- Changes together with the group listed after it ("jobs/nightly_report.py") in 1 commit(s), below the merge threshold of 2
- TODO constraints: what must stay true here
- TODO design: how it actually works, in two lines
```

The draft is honest about what it is: the file lists are derived, the names and reasons are
`TODO`. Writing them is where a person learns what the system is for.

### References report (excerpt)

| file:line | type | file status | text |
|---|---|---|---|
| `config/app.toml:1` | bare name: joined to a base at run time | config or other text | `report_dir = "reports"` |
| `jobs/nightly_report.py:5` | bare name: joined to a base at run time | live | `OUT = Path("reports")` |
| `scripts/backup.sh:4` | absolute or prefixed path | live | `archive "/opt/fakeapp/reports" ...` |
| `app/server.py:12` | different folder with the same name: web/templates/reports | live | *(no change needed)* |
| `scripts/backup.sh:3` | comment (not a reference) | live | *(no change needed)* |

It also finds URLs that serve files from the folder (`/static/app.js` for `web/static/`),
Python imports and dotted names of a package folder, and names that differ only by case, which
collide on macOS and Windows. The plan it writes: move the folder and leave a compatibility
alias, update the live references in one package, rerun `cdmap refs ... --fail-on-live` until it
exits 0, then remove the alias.

## Use it on your project

```sh
cdmap inventory /path/to/project --out inventory.tsv
cdmap map /path/to/project --out design-map.md
cdmap refs /path/to/project old/folder --new new/folder --out refs.md --fail-on-live
cdmap channels                       # what each channel looks at
```

The tool only reads the project. Settings go in an optional `cdmap.toml` at its root:

```toml
install_prefix = ["/opt/myapp"]            # map /opt/myapp/x.py in units and cron back to x.py
systemd_dirs   = ["deploy/systemd", "/etc/systemd/system"]   # absolute dirs work too
cron_files     = ["deploy/cron/*", "/etc/cron.d/*"]
manual_roots   = ["tests/**", "tools/**", "scripts/oneoff/**"]
text_readers   = ["tools/integrity_scan.py"]
python_roots   = ["", "src"]

[[scheduler]]
file    = "config/scheduler.toml"           # where your scheduler lists its jobs
pattern = 'name\s*=\s*"([\w-]+)"'           # one match per job
target  = "jobs/{0}.py"                     # how a job name becomes a file
```

### Add a channel

```python
from cdmap.channels import Channel
from cdmap.evidence import Evidence

class Procfile(Channel):
    name = "procfile"
    help = "Procfile process lines"

    def collect(self, project):
        if "Procfile" in project.all_files:
            for n, line in enumerate(project.read("Procfile").splitlines(), 1):
                for tok in line.partition(":")[2].split():
                    if tok in project.source_set:
                        yield Evidence(tok, self.name, "root", "Procfile", n, line.strip())
```

```sh
cdmap inventory . --channel mypkg.channels:Procfile
```

`project.read()` refuses secret-looking names, so a channel cannot open them by accident.

## What I learned using the real version of this

On the production system it was built for (about a thousand files), the first pass marked
roughly half the files live, a fifth unused and the rest unclear. A second pass over more
channels (running processes, the live crontabs, rows in the database that name files; those
need the live machine, so they are not in this tool) resolved all but 4 of 296 unclear files: 237 turned out to be live and 55 unused. Then:

- **"Unused" needs a strength.** Only the files with no trace at all were moved out, in one
  reviewed package with a probe; files with only comment mentions waited for a second look.
- **Scanners name everything.** Integrity and vulnerability scanners mention every file. Counting
  them as users made dead code look alive. Hence `text_readers`.
- **Same name is not same folder.** A folder name also appeared as a per-account subfolder and
  as the name of other subfolders. A global text replace would have broken them. Hence the
  homonym check.
- **Case matters until it doesn't.** Two folders differed only by case. Fine on Linux, a
  collision anywhere else.
- **Copies are not code.** Old copies of live files in staging folders looked like duplicates
  of live code. The inventory shows which copy the launchers actually run.

## Limits

Static analysis only: code is parsed, never imported or run. A file loaded by a name built
entirely at run time (no literal prefix) is invisible; that is what `unclear` and the
`manual`/`text_readers` settings are for. Languages: Python, shell, HTML, JavaScript and CSS,
plus systemd, cron and config files. Others need a channel.

## License

MIT
