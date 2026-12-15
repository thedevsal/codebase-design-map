"""Copy the fake project to DEST and give it a git history with fixed dates.

Some commit messages are wrong on purpose (one says legacy_billing.py is still used). cdmap never
reads commit messages, so they cannot change its answer.
Usage: python demo/make_demo_repo.py DEST
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent / "fakeproject"


def without(*needles):
    return lambda text: "".join(ln for ln in text.splitlines(True) if not any(n in ln for n in needles))


# (date, message, [(path, transform or None for the final version)])
HISTORY = [
    ("2025-01-10", "Billing core", [
        ("cdmap.toml", None), ("config/secrets.toml", None), ("app/__init__.py", None), ("app/money.py", None),
        ("app/billing.py", without("def total_due", "return sum(")), ("app/legacy_billing.py", None),
        ("app/textfmt.py", None), ("tests/test_billing.py", None)]),
    ("2025-02-03", "Web dashboard", [
        ("app/server.py", without("plugins", "SUMMARY", "/summary", "summary")), ("app/routes.py", None),
        ("web/templates/index.html", None), ("web/static/app.js", None), ("web/static/style.css", None),
        ("web/static/old.js", None), ("deploy/systemd/fakeapp.service", None)]),
    ("2025-03-05", "Nightly report", [
        ("jobs/nightly_report.py", without("mkdir")), ("deploy/cron/fakeapp", without("backup.sh")),
        ("config/app.toml", None), ("reports/.keep", None)]),
    ("2025-03-20", "Backups", [
        ("scripts/backup.sh", None), ("scripts/lib.sh", None), ("scripts/migrate_2023.sh", None),
        ("deploy/cron/fakeapp", None)]),
    ("2025-04-02", "Scheduler jobs", [
        ("jobs/cleanup.py", None), ("jobs/old_sync.py", None), ("config/scheduler.toml", None)]),
    ("2025-05-15", "Plugins", [
        ("app/plugins/__init__.py", None), ("app/plugins/export_csv.py", None), ("app/plugins/export_pdf.py", None),
        ("config/plugins.toml", None), ("app/server.py", without("SUMMARY", "/summary", "summary"))]),
    ("2025-06-01", "Switch to billing.py; legacy_billing.py is still used by the nightly report", [
        ("app/billing.py", None), ("jobs/nightly_report.py", None)]),
    ("2025-06-10", "Summary page", [
        ("web/templates/reports/summary.html", None), ("app/server.py", None), ("tools/seed_data.py", None)]),
]


def git(dest, *args, date=None):
    # Only what git needs: no user or system git config, so the history is the same on every machine.
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "Demo", "GIT_AUTHOR_EMAIL": "demo@example.invalid",
           "GIT_COMMITTER_NAME": "Demo", "GIT_COMMITTER_EMAIL": "demo@example.invalid"}
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = f"{date}T12:00:00+0000"
    subprocess.run(["git", "-C", str(dest), "-c", "commit.gpgsign=false", *args], check=True, env=env,
                   stdout=subprocess.DEVNULL)


def build(dest):
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    git(dest, "init", "-q", "-b", "main")
    listed = set()
    for date, message, files in HISTORY:
        for rel, transform in files:
            text = (SRC / rel).read_text(encoding="utf-8")
            out = dest / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(transform(text) if transform else text, encoding="utf-8")
            listed.add(rel)
        git(dest, "add", "-A")
        git(dest, "commit", "-q", "-m", message, date=date)
    every = {p.relative_to(SRC).as_posix() for p in SRC.rglob("*") if p.is_file()}
    missing = sorted(every - listed)
    if missing:
        raise SystemExit(f"files not in HISTORY: {missing}")
    return dest


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print(build(sys.argv[1]))
