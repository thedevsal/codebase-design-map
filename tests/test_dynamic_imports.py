from conftest import statuses

from cdmap import inventory

LOADER = 'import importlib\n\ndef load(name):\n    return importlib.import_module("app.plugins." + name)\n'
FILES = {
    "app/__init__.py": "",
    "app/main.py": "from app import plugins\nplugins.load('a')\n",
    "app/plugins/__init__.py": LOADER,
    "app/plugins/alpha.py": "X = 1\n",
    "app/plugins/beta.py": "X = 2\n",
    "deploy/systemd/app.service": "[Service]\nExecStart=/usr/bin/python3 app/main.py\n",
}


def test_decoy_plugin_is_unclear_not_unused_and_config_confirms_the_other(make_project):
    proj = make_project({**FILES, "config/plugins.toml": 'enabled = ["alpha"]\n'})
    st = statuses(inventory.build(proj))
    assert st["app/plugins/alpha.py"] == "live"
    assert st["app/plugins/beta.py"] == "unclear"


def test_without_config_both_plugins_are_only_possible(make_project):
    st = statuses(inventory.build(make_project(FILES)))
    assert st["app/plugins/alpha.py"] == st["app/plugins/beta.py"] == "unclear"


def test_fstring_and_format_prefixes_are_dynamic_too(make_project):
    files = dict(FILES)
    files["app/plugins/__init__.py"] = ('import importlib\n\ndef load(n):\n    importlib.import_module(f"app.plugins.{n}")\n'
                                        '    __import__("app.plugins.{}".format(n))\n')
    inv = inventory.build(make_project(files))
    kinds = {ev.kind for ev in inv.evidence if ev.target == "app/plugins/beta.py" and ev.channel == "imports"}
    assert kinds == {"dynamic"}
    assert sum(1 for ev in inv.evidence if ev.target == "app/plugins/beta.py" and ev.kind == "dynamic") == 2


def test_literal_importlib_is_a_plain_edge(make_project):
    files = dict(FILES)
    files["app/plugins/__init__.py"] = 'import importlib\n\ndef load(n):\n    importlib.import_module("app.plugins.beta")\n'
    st = statuses(inventory.build(make_project(files)))
    assert st["app/plugins/beta.py"] == "live"
    assert st["app/plugins/alpha.py"] == "unused"
