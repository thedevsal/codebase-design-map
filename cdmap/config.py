"""Project settings, read from an optional cdmap.toml at the project root."""
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_SECRET_PATTERNS = [
    r"(^|/)\.env(\.|$)", r"\.pem$", r"\.key$", r"\.p12$", r"\.pfx$", r"(^|/)id_(rsa|ed25519|ecdsa)",
    r"secret", r"credential", r"token", r"passw", r"\.netrc$", r"(^|/)\.git-credentials$",
]


@dataclass
class Scheduler:
    """A scheduler configuration: every regex match in `file` names a job, `target` turns it into a path."""
    file: str
    pattern: str
    target: str


@dataclass
class Config:
    source_ext: list[str] = field(default_factory=lambda: [".py", ".sh", ".html", ".js", ".mjs", ".css"])
    prune: list[str] = field(default_factory=lambda: [
        ".git", "__pycache__", "node_modules", ".venv", "venv", ".pytest_cache", ".ruff_cache", ".mypy_cache",
        "dist", "build", "site-packages"])
    secret_patterns: list[str] = field(default_factory=lambda: list(DEFAULT_SECRET_PATTERNS))
    install_prefix: list[str] = field(default_factory=list)
    python_roots: list[str] = field(default_factory=lambda: ["", "src"])
    manual_roots: list[str] = field(default_factory=lambda: ["tests/**", "tools/**"])
    # files that read other files as data (linters, integrity or security scanners): naming a file is not using it
    text_readers: list[str] = field(default_factory=list)
    systemd_dirs: list[str] = field(default_factory=lambda: ["deploy/systemd", "systemd"])
    cron_files: list[str] = field(default_factory=lambda: ["deploy/cron/*", "cron/*", "crontab"])
    config_globs: list[str] = field(default_factory=lambda: [
        "config/**/*.toml", "config/**/*.json", "config/**/*.yaml", "config/**/*.yml", "config/**/*.ini",
        "config/**/*.conf", "*.toml", "*.ini", "*.cfg"])
    scheduler: list[Scheduler] = field(default_factory=list)
    channels: list[str] = field(default_factory=list)  # empty = every registered channel
    max_commit_files: int = 30


def load(root: Path) -> Config:
    path = Path(root) / "cdmap.toml"
    if not path.is_file():
        return Config()
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    known = set(Config.__dataclass_fields__)
    unknown = set(data) - known
    if unknown:
        raise ValueError(f"cdmap.toml: unknown keys: {', '.join(sorted(unknown))}")
    cfg = Config(**{k: v for k, v in data.items() if k != "scheduler"})
    cfg.scheduler = [Scheduler(**s) for s in data.get("scheduler", [])]
    return cfg
