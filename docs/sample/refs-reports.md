# References to `reports/`

7 mention(s): 5 live reference(s) to update, 0 in files that are not live, 2 that do not point at this folder.

## Live references (update these)

| file:line | type | file status | text |
|---|---|---|---|
| `config/app.toml:1` | bare name: joined to a base at run time | config or other text | `report_dir = "reports"` |
| `jobs/cleanup.py:6` | bare name: joined to a base at run time | live | `for name in os.listdir("reports"):` |
| `jobs/cleanup.py:8` | bare name: joined to a base at run time | live | `os.remove(os.path.join("reports", name))` |
| `jobs/nightly_report.py:5` | bare name: joined to a base at run time | live | `OUT = Path("reports")` |
| `scripts/backup.sh:4` | absolute or prefixed path | live | `archive "/opt/fakeapp/reports" "/var/backups/fakeapp-$(date +%F).tar.gz"` |

## In files that are not live (update or archive with their file)

None.

## Not this folder (no change needed)

| file:line | type | file status | text |
|---|---|---|---|
| `app/server.py:12` | different folder with the same name: web/templates/reports | live | `SUMMARY = HERE / "web/templates/reports/summary.html"` |
| `scripts/backup.sh:3` | comment (not a reference) | live | `# writes into reports/ next to the app` |

## Alias plan

1. Move `reports/` to `var/reports/` and, in the same package, leave a compatibility alias `reports` -> `var/reports` (a symlink), so nothing breaks between steps.
2. Update the 5 live reference(s) above in one package; rehearse it; install it.
3. Run `cdmap refs <project> reports` again. When it shows 0 live references, remove the alias in its own package.
4. A bare name depends on what it is joined to at run time: read each one before step 2.
