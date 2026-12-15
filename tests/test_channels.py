from conftest import statuses

from cdmap import channels, inventory


def evidence(proj, channel):
    return sorted((ev.target, ev.kind, ev.source) for ev in channels.REGISTRY[channel]().collect(proj))


def test_relative_and_from_imports(make_project):
    proj = make_project({"pkg/__init__.py": "", "pkg/a.py": "from . import b\nfrom .c import f\n", "pkg/b.py": "",
                         "pkg/c.py": "def f(): pass\n"})
    got = {t for t, _k, s in evidence(proj, "imports") if s == "pkg/a.py"}
    assert {"pkg/b.py", "pkg/c.py"} <= got


def test_src_layout_is_resolved(make_project):
    proj = make_project({"src/lib/__init__.py": "", "src/lib/core.py": "", "run.py": "import lib.core\n"})
    assert ("src/lib/core.py", "edge", "run.py") in evidence(proj, "imports")


def test_a_list_is_not_a_call_but_a_call_argument_list_is(make_project):
    proj = make_project({
        "a.py": 'import subprocess\nsubprocess.run(["python3", "jobs/x.py"])\nWATCH = ["jobs/y.py"]\n',
        "jobs/x.py": "", "jobs/y.py": ""})
    got = evidence(proj, "code_strings")
    assert ("jobs/x.py", "edge", "a.py") in got
    assert ("jobs/y.py", "listed", "a.py") in got


def test_docstrings_are_not_code_strings(make_project):
    proj = make_project({"a.py": '"""Replaces b.py."""\nX = 1\n', "b.py": ""})
    assert evidence(proj, "code_strings") == []
    assert [t for t, k, _s in evidence(proj, "comments")] == ["b.py"]


def test_shell_skips_comments_and_follows_cd(make_project):
    proj = make_project({
        "run.sh": "#!/bin/sh\n# old: bash legacy.sh\ncd /srv/app && python3 jobs/x.py # not y.py\n. ./lib.sh\n",
        "jobs/x.py": "", "jobs/y.py": "", "legacy.sh": "", "lib.sh": ""}, toml='install_prefix = ["/srv/app"]\n')
    got = {t for t, _k, _s in evidence(proj, "shell")}
    assert got == {"jobs/x.py", "lib.sh"}


def test_systemd_working_directory_and_prefix(make_project):
    unit = "[Service]\nWorkingDirectory=/opt/w\nExecStart=-/opt/w/venv/bin/python worker.py\n"
    proj = make_project({"deploy/systemd/w.service": unit, "worker.py": ""}, toml='install_prefix = ["/opt/w"]\n')
    assert evidence(proj, "systemd") == [("worker.py", "root", "deploy/systemd/w.service")]


def test_cron_handles_specials_variables_and_comments(make_project):
    cron = "PATH=/usr/bin\n# 0 1 * * * old.sh\n@reboot /opt/c/boot.sh\n*/5 * * * * cd /opt/c && ./tick.sh\n"
    proj = make_project({"deploy/cron/c": cron, "boot.sh": "", "tick.sh": "", "old.sh": ""}, toml='install_prefix = ["/opt/c"]\n')
    assert {t for t, _k, _s in evidence(proj, "cron")} == {"boot.sh", "tick.sh"}


def test_web_routes_with_parameters_and_template_literals(make_project):
    proj = make_project({
        "api.py": '@app.get("/api/items/<item_id>")\ndef item(item_id):\n    pass\n',
        "static/page.js": "// fetch('/api/old')\nfetch(`/api/items/${id}`)\n",
        "index.html": '<script src="static/page.js"></script><!-- <script src="static/gone.js"> -->',
        "static/gone.js": "",
    })
    got = evidence(proj, "web")
    assert ("api.py", "edge", "static/page.js") in got
    assert ("static/page.js", "edge", "index.html") in got
    assert not any(t == "static/gone.js" for t, _k, _s in got)


def test_configs_name_files_and_modules_as_listed(make_project):
    proj = make_project({"config/a.toml": 'job = "jobs/x.py"\nmodule = "jobs.y"\n# z.py\n', "jobs/__init__.py": "",
                         "jobs/x.py": "", "jobs/y.py": "", "z.py": ""})
    got = evidence(proj, "configs")
    assert ("jobs/x.py", "listed", "config/a.toml") in got
    assert ("jobs/y.py", "listed", "config/a.toml") in got
    assert not any(t == "z.py" for t, _k, _s in got)


def test_only_selected_channels_run(make_project):
    proj = make_project({"a.py": "import b\n", "b.py": "", "deploy/cron/c": "* * * * * python3 a.py\n"})
    inv = inventory.build(proj, ["cron"])
    assert inv.channel_names == ["cron"]
    assert statuses(inv)["b.py"] == "unused"
    assert statuses(inventory.build(proj))["b.py"] == "live"


def test_a_scanner_that_names_every_file_does_not_make_them_live(make_project):
    files = {"scan.py": 'TARGETS = None\nopen("app.py")\nopen("old.py")\n', "app.py": "", "old.py": "",
             "deploy/cron/c": "* * * * * python3 scan.py\n* * * * * python3 app.py\n"}
    assert statuses(inventory.build(make_project(files)))["old.py"] == "live"
    proj = make_project(files, toml='text_readers = ["scan.py"]\n')
    st = statuses(inventory.build(proj))
    assert st["old.py"] == "unclear" and st["app.py"] == "live"
