"""Shell scripts: commands that run or source project files. Comments are skipped."""
import re

from cdmap.channels.base import Channel, register
from cdmap.evidence import Evidence

SPLIT = re.compile(r"[\s;|&()<>`=]+")
VAR_PREFIX = re.compile(r"^\$\{?\w+\}?/")


def strip_comment(line):
    """Drop a trailing # comment that is not inside quotes or part of a word ($#, a#b)."""
    quote = None
    for i, ch in enumerate(line):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t;"):
            return line[:i]
    return line


def command_targets(project, text, source, base_dir=None):
    """(line, target, token) for every project file a command line names."""
    cwd = base_dir
    for lineno, raw in enumerate(text.splitlines(), 1):
        if lineno == 1 and raw.startswith("#!"):
            continue
        line = strip_comment(raw).strip()
        if not line:
            continue
        tokens = [t.strip("'\"") for t in SPLIT.split(line) if t.strip("'\"")]
        for i, tok in enumerate(tokens):
            if i and tokens[i - 1] == "cd":
                mapped = _dir(project, tok)
                if mapped is not None:
                    cwd = mapped
                continue
            tok = VAR_PREFIX.sub("", tok)
            hits = []
            if cwd is not None and not tok.startswith("/"):
                cand = f"{cwd}/{tok}" if cwd else tok
                cand = cand[2:] if cand.startswith("./") else cand.replace("/./", "/")
                if cand in project.source_set:
                    hits = [cand]
            if not hits and ("/" in tok or tok.endswith(tuple(project.cfg.source_ext))):
                hits = project.name_targets(tok, source if source in project.source_set else None)
            for t in hits:
                if t != source:
                    yield lineno, t, tok


def _dir(project, path):
    path = path.rstrip("/")
    for prefix in project.cfg.install_prefix:
        prefix = prefix.rstrip("/")
        if path == prefix:
            return ""
        if path.startswith(prefix + "/"):
            return path[len(prefix) + 1:]
    if path == str(project.root):
        return ""
    return None


@register
class ShellScripts(Channel):
    name = "shell"
    help = "shell scripts that run (python x.py, bash y.sh, ./z.sh) or source (. lib.sh) project files"

    def collect(self, project):
        for rel in project.sources:
            if rel.endswith(".sh"):
                for line, t, tok in command_targets(project, project.read(rel), rel):
                    yield Evidence(t, self.name, "edge", rel, line, tok)
