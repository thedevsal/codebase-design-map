import subprocess

from conftest import statuses

from cdmap import history

EXPECTED = {
    "app/__init__.py": "live",
    "app/billing.py": "live",
    "app/legacy_billing.py": "unused",
    "app/money.py": "live",
    "app/plugins/__init__.py": "live",
    "app/plugins/export_csv.py": "live",
    "app/plugins/export_pdf.py": "unclear",
    "app/routes.py": "live",
    "app/server.py": "live",
    "app/textfmt.py": "unclear",
    "jobs/cleanup.py": "live",
    "jobs/nightly_report.py": "live",
    "jobs/old_sync.py": "unused",
    "scripts/backup.sh": "live",
    "scripts/lib.sh": "live",
    "scripts/migrate_2023.sh": "unused",
    "tests/test_billing.py": "manual",
    "tools/seed_data.py": "manual",
    "web/static/app.js": "live",
    "web/static/old.js": "unused",
    "web/static/style.css": "live",
    "web/templates/index.html": "live",
    "web/templates/reports/summary.html": "live",
    "config/secrets.toml": "skipped",
}


def test_every_demo_file_gets_the_planted_status(demo_inv):
    assert statuses(demo_inv) == EXPECTED


def test_entry_points_come_from_each_launcher_channel(demo_inv):
    roots = {ev.target: ev.channel for ev in demo_inv.evidence if ev.kind == "root" and ev.target in demo_inv.project.source_set}
    assert roots == {"app/server.py": "systemd", "jobs/nightly_report.py": "cron", "scripts/backup.sh": "cron",
                     "jobs/cleanup.py": "scheduler"}


def test_a_scheduler_job_without_a_file_is_reported_missing(demo_inv):
    assert [m[0] for m in demo_inv.missing] == ["jobs/rebuild_index.py"]


def test_comments_and_commit_messages_are_never_evidence(demo_repo, demo_inv):
    # legacy_billing.py is named in a comment of a live file, and a commit message says it is "still used".
    log = subprocess.run(["git", "-C", str(demo_repo), "log", "--format=%s"], capture_output=True, text=True,
                         check=True).stdout
    assert "legacy_billing.py is still used" in log
    assert demo_inv.status("app/legacy_billing.py") == "unused"
    assert demo_inv.strength("app/legacy_billing.py") == "medium"
    assert "not evidence" in demo_inv.why("app/legacy_billing.py")
    # The history reader asks git for hash and time only.
    assert history.LOG_FORMAT == "--format=%x00%H %ct"
    for c in history.commits(demo_repo):
        assert all("legacy_billing.py is still" not in f for f in c.files)


def test_unused_strength_separates_no_trace_from_comment_only(demo_inv):
    assert demo_inv.strength("scripts/migrate_2023.sh") == "strong"
    assert demo_inv.strength("web/static/old.js") == "medium"
    assert demo_inv.strength("app/server.py") == ""


def test_used_only_by_dead_or_manual_files_is_unclear_with_the_reason(demo_inv):
    why = demo_inv.why("app/textfmt.py")
    assert "app/legacy_billing.py (unused)" in why and "tests/test_billing.py (manual)" in why


def test_tsv_has_one_column_per_channel_and_labels_comments(demo_inv, tmp_path):
    out = tmp_path / "inv.tsv"
    demo_inv.write_tsv(out)
    header = out.read_text(encoding="utf-8").splitlines()[0].split("\t")
    assert header[:4] == ["path", "status", "strength", "why"]
    assert "comments (not evidence)" in header
    assert set(demo_inv.channel_names) - {"comments"} <= set(header)
