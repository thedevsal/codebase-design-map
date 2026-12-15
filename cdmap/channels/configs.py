"""Config files that name project files, and comments everywhere (recorded, never counted)."""
import ast
import io
import re
import tokenize
from collections import defaultdict
from pathlib import PurePosixPath

from cdmap.channels.base import Channel, register
from cdmap.channels.python import docstring_ids, parse
from cdmap.evidence import Evidence

QUOTED = re.compile(r"""["']([^"'\n]{2,200})["']""")
BARE_PATH = re.compile(r"(?<![\w./-])([\w.-]+(?:/[\w.-]+)+|[\w-]+\.(?:py|sh|js|mjs|html|css))(?![\w/])")
FILE_WORD = re.compile(r"[\w./-]+\.(?:py|sh|js|mjs|html|css)\b")


def stems(project):
    by_stem = defaultdict(list)
    for f in project.sources:
        by_stem[PurePosixPath(f).stem].append(f)
    return by_stem


@register
class ConfigLists(Channel):
    name = "configs"
    help = "config files (config_globs) that name a project file or module; a list is not a call, so this is 'listed'"

    def collect(self, project):
        by_stem = stems(project)
        files = [f for f in project.glob(project.cfg.config_globs) if f not in project.source_set and f != "cdmap.toml"]
        for rel in files:
            for lineno, line in enumerate(project.read(rel).splitlines(), 1):
                if line.lstrip().startswith(("#", ";", "//")):
                    continue
                seen = set()
                for m in list(QUOTED.finditer(line)) + list(BARE_PATH.finditer(line)):
                    value = m.group(1)
                    targets = project.name_targets(value)
                    if not targets and "." in value:
                        mod = project.module_file(value)
                        targets = [mod] if mod else []
                    if not targets and len(value) >= 4 and 0 < len(by_stem.get(value, [])) <= 3:
                        targets = by_stem[value]
                    for t in targets:
                        if (t, lineno) not in seen:
                            seen.add((t, lineno))
                            yield Evidence(t, self.name, "listed", rel, lineno, f"config names {value!r}")


@register
class Comments(Channel):
    name = "comments"
    help = "file names in comments and docstrings: shown in the inventory, never counted as evidence"

    def collect(self, project):
        for rel in project.sources:
            for lineno, text in self._comments(project, rel):
                for word in FILE_WORD.findall(text):
                    for t in project.name_targets(word, rel):
                        if t != rel:
                            yield Evidence(t, self.name, "comment", rel, lineno, text.strip()[:120])

    def _comments(self, project, rel):
        text = project.read(rel)
        if rel.endswith(".py"):
            try:
                for tok in tokenize.generate_tokens(io.StringIO(text).readline):
                    if tok.type == tokenize.COMMENT:
                        yield tok.start[0], tok.string
            except (tokenize.TokenError, SyntaxError) as e:
                project.warn(f"{rel}: comments not read ({e.__class__.__name__}: {e})")
            tree = parse(project, rel)
            if tree is not None:
                ids = docstring_ids(tree)
                for node in ast.walk(tree):
                    if isinstance(node, ast.Constant) and id(node) in ids:
                        yield node.lineno, node.value
        elif rel.endswith(".sh"):
            for i, line in enumerate(text.splitlines(), 1):
                if "#" in line and not line.startswith("#!"):
                    yield i, line[line.index("#"):]
        else:
            for m in re.finditer(r"<!--.*?-->|/\*.*?\*/|(?<![:\"'\\])//[^\n]*", text, re.S):
                yield text.count("\n", 0, m.start()) + 1, m.group(0)
