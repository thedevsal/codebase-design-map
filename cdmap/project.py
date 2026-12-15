"""The files of a project, and the one gate every read goes through.

Secret-looking files (by name) are never opened: not by channels, not by the references report.
"""
import fnmatch
import glob as globmod
import os
import re
from collections import defaultdict
from pathlib import Path, PurePosixPath

from cdmap.config import Config, load

MAX_BYTES = 2_000_000


class SecretFileError(PermissionError):
    pass


class Project:
    def __init__(self, root, cfg: Config | None = None):
        self.root = Path(root).resolve()
        self.cfg = cfg or load(self.root)
        self._secret = [re.compile(p, re.I) for p in self.cfg.secret_patterns]
        self.all_files = self._walk()
        ext = tuple(self.cfg.source_ext)
        self.skipped_secret = sorted(f for f in self.all_files if self.is_secret(f))
        self.sources = sorted(f for f in self.all_files if f.endswith(ext) and not self.is_secret(f))
        self.source_set = set(self.sources)
        self.by_base = defaultdict(list)
        for f in self.sources:
            self.by_base[PurePosixPath(f).name].append(f)
        self._cache = {}
        self.warnings = []

    def warn(self, message):
        if message not in self.warnings:
            self.warnings.append(message)

    def _walk(self):
        out = []
        prune = set(self.cfg.prune)
        for dirpath, dirs, files in os.walk(self.root):
            dirs[:] = sorted(d for d in dirs if d not in prune)
            rel_dir = Path(dirpath).relative_to(self.root).as_posix()
            for name in files:
                rel = name if rel_dir == "." else f"{rel_dir}/{name}"
                out.append(rel)
        return sorted(out)

    def is_secret(self, rel):
        return any(p.search(rel) for p in self._secret)

    def read(self, rel):
        """Text of a project file. Refuses secret-looking names before touching the file."""
        if self.is_secret(rel):
            raise SecretFileError(f"refusing to read a secret-looking file: {rel}")
        if rel not in self._cache:
            path = self.root / rel
            if path.stat().st_size > MAX_BYTES:
                self._cache[rel] = ""
            else:
                self._cache[rel] = path.read_text(encoding="utf-8", errors="replace")
        return self._cache[rel]

    def read_external(self, path):
        """Text of a file outside the project (an /etc unit dir, a crontab copy), behind the same secret gate."""
        if self.is_secret(path):
            raise SecretFileError(f"refusing to read a secret-looking file: {path}")
        p = Path(path)
        if not p.is_file() or p.stat().st_size > MAX_BYTES:
            return ""
        return p.read_text(encoding="utf-8", errors="replace")

    def launcher_files(self, patterns):
        """(label, text) for launcher files: project globs, or absolute globs outside the project."""
        out = []
        for pat in patterns:
            if pat.startswith("/"):
                for path in sorted(globmod.glob(pat)):
                    if os.path.isfile(path) and not self.is_secret(path):
                        out.append((path, self.read_external(path)))
            else:
                pats = [pat] if any(c in pat for c in "*?[") else [pat, pat.rstrip("/") + "/*"]
                for rel in self.glob(pats):
                    out.append((rel, self.read(rel)))
        return out

    def glob(self, patterns):
        """Non-secret project files matching any glob (`**` spans folders)."""
        hits = []
        for f in self.all_files:
            if self.is_secret(f):
                continue
            if any(_match(f, p) for p in patterns):
                hits.append(f)
        return hits

    def from_install_path(self, path):
        """Map an installed absolute path (/opt/app/x.py) or a relative one back to a project file."""
        path = path.strip("'\"")
        for prefix in self.cfg.install_prefix:
            prefix = prefix.rstrip("/") + "/"
            if path.startswith(prefix):
                path = path[len(prefix):]
                break
        path = os.path.normpath(path).replace(os.sep, "/") if path else path
        if path.startswith(str(self.root) + "/"):
            path = path[len(str(self.root)) + 1:]
        return path if path in self.source_set else None

    def module_file(self, dotted, from_file=None, level=0):
        """The file of a Python module name, or None. Handles relative imports (level > 0)."""
        parts = [p for p in dotted.split(".") if p]
        if level:
            base = PurePosixPath(from_file).parent
            for _ in range(level - 1):
                base = base.parent
            bases = [base.as_posix()]
        else:
            bases = list(self.cfg.python_roots)
        for b in bases:
            stem = "/".join(([b] if b not in ("", ".") else []) + parts)
            for cand in (stem + ".py", (stem + "/" if stem else "") + "__init__.py"):
                if cand in self.source_set:
                    return cand
        return None

    def modules_with_prefix(self, dotted_prefix):
        """Every module file whose dotted name starts with dotted_prefix (for dynamic imports)."""
        out = []
        for f in self.sources:
            if not f.endswith(".py") or f.endswith("__init__.py"):
                continue
            for b in self.cfg.python_roots:
                rel = f if b in ("", ".") else (f[len(b) + 1:] if f.startswith(b + "/") else None)
                if rel is None:
                    continue
                dotted = rel[:-3].replace("/", ".")
                if dotted.startswith(dotted_prefix):
                    out.append((f, dotted))
                    break
        return out

    def name_targets(self, text_path, from_file=None):
        """Project files a path-like string names: exact relative path, a suffix of one, or a unique basename."""
        s = text_path.strip().strip("'\"").split("?")[0].split("#")[0]
        if not s or len(s) > 300 or "\n" in s:
            return []
        mapped = self.from_install_path(s) if s.startswith("/") else None
        if mapped:
            return [mapped]
        if from_file and not s.startswith("/"):
            joined = os.path.normpath(str(PurePosixPath(from_file).parent / s)).replace(os.sep, "/")
            if joined in self.source_set:
                return [joined]
        if s.startswith("./"):
            s = s[2:]
        if s in self.source_set:
            return [s]
        s2 = s.lstrip("/")
        if "/" in s2:
            hits = [f for f in self.sources if f == s2 or f.endswith("/" + s2)]
            return hits if len(hits) == 1 else []
        hits = self.by_base.get(s2, [])
        return list(hits) if len(hits) == 1 else []


def _match(rel, pattern):
    if pattern.endswith("/**"):
        return rel.startswith(pattern[:-3] + "/")
    if "**/" in pattern:
        head, tail = pattern.split("**/", 1)
        return rel.startswith(head) and (fnmatch.fnmatch(rel[len(head):], tail) or
                                          fnmatch.fnmatch(rel[len(head):], "*/" + tail))
    return fnmatch.fnmatch(rel, pattern) and rel.count("/") == pattern.count("/")
