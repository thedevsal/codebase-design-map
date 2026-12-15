import importlib
import tomllib
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[2] / "config/plugins.toml"


def enabled():
    return tomllib.loads(CONFIG.read_text())["enabled"]


def load(name):
    return importlib.import_module("app.plugins." + name)
