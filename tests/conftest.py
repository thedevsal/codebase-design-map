import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "demo"))

import make_demo_repo  # noqa: E402

from cdmap import inventory  # noqa: E402
from cdmap.project import Project  # noqa: E402


@pytest.fixture(scope="session")
def demo_repo(tmp_path_factory):
    return make_demo_repo.build(tmp_path_factory.mktemp("demo") / "fakeproject")


@pytest.fixture
def demo_inv(demo_repo):
    return inventory.build(Project(demo_repo))


@pytest.fixture
def make_project(tmp_path):
    """Write {path: text} into a fresh folder and return a Project for it."""
    def make(files, toml=None):
        root = tmp_path / "proj"
        for rel, text in files.items():
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        if toml is not None:
            (root / "cdmap.toml").write_text(toml, encoding="utf-8")
        root.mkdir(exist_ok=True)
        return Project(root)
    return make


def statuses(inv):
    return {r["path"]: r["status"] for r in inv.rows()}
