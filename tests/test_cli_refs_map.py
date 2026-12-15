import builtins
import pathlib

import pytest

from cdmap import channels, cli, history, inventory, mapdraft, refs
from cdmap.project import Project, SecretFileError


def test_refs_on_demo(demo_repo, demo_inv):
    rows = refs.find(demo_inv.project, demo_inv, "reports")
    live = sorted((r["file"], r["line"]) for r in rows if refs.affected(r) and refs.counts_as_live(r))
    assert live == [("config/app.toml", 1), ("jobs/cleanup.py", 6), ("jobs/cleanup.py", 8),
                    ("jobs/nightly_report.py", 5), ("scripts/backup.sh", 4)]
    types = {(r["file"], r["line"]): r["type"] for r in rows}
    assert types[("app/server.py", 12)].startswith("different folder with the same name: web/templates/reports")
    assert types[("scripts/backup.sh", 3)] == "comment (not a reference)"
    text = refs.render(rows, "reports", "var/reports")
    assert "5 live reference(s)" in text and "`reports` -> `var/reports`" in text


def test_refs_flags_case_only_differences_and_non_live_files(make_project):
    proj = make_project({"app.py": 'OUT = "data/out"\n', "old.py": 'X = "data/x"\n', "tool.py": 'Y = "Data/y"\n',
                         "deploy/cron/c": "* * * * * python3 app.py\n", "data/.keep": ""})
    inv = inventory.build(proj)
    rows = refs.find(proj, inv, "data")
    by_file = {r["file"]: r for r in rows}
    assert refs.counts_as_live(by_file["app.py"]) and refs.affected(by_file["app.py"])
    assert not refs.counts_as_live(by_file["old.py"])
    assert by_file["tool.py"]["type"].startswith("case differs")
    assert "differ only by case" in refs.render(rows, "data")


def test_fail_on_live_exits_1_until_references_are_gone(demo_repo, make_project, tmp_path):
    out = tmp_path / "r.md"
    assert cli.main(["refs", str(demo_repo), "reports", "--out", str(out), "--fail-on-live"]) == 1
    # URLs (/static/app.js) and dotted module names (app.plugins.) point into a folder too.
    assert cli.main(["refs", str(demo_repo), "web/static", "--out", str(out), "--fail-on-live"]) == 1
    assert cli.main(["refs", str(demo_repo), "app/plugins", "--out", str(out), "--fail-on-live"]) == 1
    assert "Python module path" in out.read_text(encoding="utf-8")
    # The tool's own config names tools/ (manual_roots), so moving it needs an update there too.
    assert cli.main(["refs", str(demo_repo), "tools", "--out", str(out), "--fail-on-live"]) == 1
    proj = make_project({"a.py": "print(1)\n", "archive/old.txt": "x\n"})
    assert cli.main(["refs", str(proj.root), "archive", "--out", str(out), "--fail-on-live"]) == 0


def test_map_orders_problems_by_first_commit_and_merges_on_cochange(demo_repo, demo_inv):
    commits = history.commits(demo_repo)
    assert len(commits) == 8
    groups, links = mapdraft.clusters(demo_inv, commits)
    with_roots = [g["roots"] for g in groups if g["roots"]]
    assert with_roots == [["app/server.py"], ["jobs/nightly_report.py"], ["scripts/backup.sh"], ["jobs/cleanup.py"]]
    assert [g["files"] for g in groups if not g["roots"]] == [["app/__init__.py", "app/money.py"]]
    assert list(links.values()) == [1]
    merged, _ = mapdraft.clusters(demo_inv, commits, min_cochange=1)
    assert sum(1 for g in merged if g["roots"]) == 3
    text = mapdraft.render(demo_inv, commits)
    assert text.count("## Problem") == 4 and "TODO" in text
    assert "commit messages are not even read" in text


def test_map_without_git_still_works(make_project):
    proj = make_project({"a.py": "", "deploy/cron/c": "* * * * * python3 a.py\n"})
    text = mapdraft.render(inventory.build(proj), history.commits(proj.root, warn=proj.warn))
    assert "## Problem 1" in text and "not in git history" in text
    assert any("no git history" in w for w in proj.warnings)


def test_secret_files_are_never_opened(demo_repo, monkeypatch, tmp_path):
    opened = []
    real_read_text = pathlib.Path.read_text
    real_open = builtins.open

    def spy_read_text(self, *a, **k):
        opened.append(str(self))
        return real_read_text(self, *a, **k)

    def spy_open(file, *a, **k):
        opened.append(str(file))
        return real_open(file, *a, **k)

    monkeypatch.setattr(pathlib.Path, "read_text", spy_read_text)
    monkeypatch.setattr(builtins, "open", spy_open)
    for cmd in (["inventory", str(demo_repo), "--out", str(tmp_path / "i.tsv")],
                ["map", str(demo_repo), "--out", str(tmp_path / "m.md")],
                ["refs", str(demo_repo), "config", "--out", str(tmp_path / "r.md")]):
        assert cli.main(cmd) == 0
    assert any(p.endswith("config/plugins.toml") for p in opened)
    assert not any("secrets" in p for p in opened)
    with pytest.raises(SecretFileError):
        Project(demo_repo).read("config/secrets.toml")
    for f in tmp_path.iterdir():
        assert "never-in-output" not in real_read_text(f)


def test_extra_channel_plugs_in(make_project, tmp_path, capsys):
    proj = make_project({"web.py": "", "Procfile": "web: web.py\n"})
    assert cli.main(["inventory", str(proj.root), "--channel", "tests.extra_channel:Procfile",
                     "--out", str(tmp_path / "i.tsv")]) == 0
    assert "live 1" in capsys.readouterr().out
    assert "procfile" in channels.REGISTRY
    with pytest.raises(TypeError):
        channels.load_extra("cdmap.project:Project")


def test_channels_command_lists_every_builtin(capsys):
    assert cli.main(["channels"]) == 0
    out = capsys.readouterr().out
    for name in ("imports", "code_strings", "shell", "web", "systemd", "cron", "scheduler", "manual", "configs", "comments"):
        assert name in out
