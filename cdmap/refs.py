"""Every reference to a folder you plan to move or merge, and an alias plan.

Reads every non-secret text file in the project (code, configs, units, cron files), plus the
launcher files named in cdmap.toml. Comments are listed apart and never counted as references.
"""
import csv
import re
from pathlib import PurePosixPath

TEXT_EXT = (".py", ".sh", ".html", ".js", ".mjs", ".css", ".toml", ".json", ".yaml", ".yml", ".ini", ".cfg", ".conf",
            ".service", ".timer", ".txt", ".md", ".tsv", ".env.example")
TOKEN_CHARS = r"[\w./${}~-]"
COMMENT_START = ("#", "//", "*", "/*", "<!--", ";")


def _comment(line, pos, path):
    head = line[:pos]
    if line.lstrip().startswith(COMMENT_START) and not line.lstrip().startswith("#!"):
        return True
    if path.endswith((".py", ".sh", ".toml", ".yaml", ".yml", ".conf", ".service")) or "/cron" in path:
        return "#" in head and head.count('"') % 2 == 0 and head.count("'") % 2 == 0 and re.search(r"(^|\s)#", head)
    if path.endswith((".js", ".mjs", ".css", ".html")):
        if "<!--" in head and "-->" not in head[head.index("<!--"):]:
            return True
        return "//" in head and not re.search(r":\s*//|['\"]//", head)
    return False


def find(project, inv, folder):
    folder = folder.strip("/")
    name = PurePosixPath(folder).name
    parent = str(PurePosixPath(folder).parent)
    parent = "" if parent == "." else parent
    exact = re.compile(r"(?<![\w.-])" + re.escape(name) + r"(?=[/'\"\s,)\]}:;]|$)")
    loose = re.compile(r"(?<![\w.-])" + re.escape(name) + r"(?=[/'\"\s,)\]}:;]|$)", re.I)
    files = [f for f in project.all_files
             if not project.is_secret(f) and (f.endswith(TEXT_EXT) or "/cron" in f or "." not in PurePosixPath(f).name)]
    files += [label for label, _ in project.launcher_files(
        [p for p in project.cfg.systemd_dirs + project.cfg.cron_files if p.startswith("/")])]
    dotted = _dotted(project, folder)
    dotted_rx = re.compile(r"(?<![\w.])" + re.escape(dotted) + r"(?![\w])") if dotted else None
    imports = {(ev.source, ev.line): ev for ev in inv.evidence
               if ev.channel == "imports" and ev.target.startswith(folder + "/") and not ev.source.startswith(folder + "/")}
    rows = [{"file": src, "line": line, "type": "Python module path", "file_status": _status(project, inv, src),
             "text": ev.detail[:200]} for (src, line), ev in sorted(imports.items())]
    for f in sorted(set(files)):
        text = project.read(f) if not f.startswith("/") else project.read_external(f)
        if "\x00" in text[:2000]:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            if (f, lineno) in imports:
                continue
            for m in loose.finditer(line):
                kind = _kind(project, f, line, m, name, parent, folder, exact)
                rows.append({"file": f, "line": lineno, "type": kind, "file_status": _status(project, inv, f),
                             "text": line.strip()[:200]})
            for m in dotted_rx.finditer(line) if dotted_rx else ():
                if f == folder or f.startswith(folder + "/"):
                    kind = "inside the folder (moves with it)"
                elif _comment(line, m.start(), f):
                    kind = "comment (not a reference)"
                else:
                    kind = "Python module path"
                rows.append({"file": f, "line": lineno, "type": kind, "file_status": _status(project, inv, f),
                             "text": line.strip()[:200]})
    rows.sort(key=lambda r: (r["file"], r["line"]))
    return rows


def _dotted(project, folder):
    """The dotted module name of a folder that holds Python modules (app/plugins -> app.plugins), else None."""
    if not any(f.startswith(folder + "/") and f.endswith(".py") for f in project.sources):
        return None
    for b in sorted(project.cfg.python_roots, key=len, reverse=True):
        if b in ("", "."):
            return folder.replace("/", ".")
        if folder.startswith(b + "/"):
            return folder[len(b) + 1:].replace("/", ".")
    return None


def _kind(project, f, line, m, name, parent, folder, exact):
    if f == folder or f.startswith(folder + "/"):
        return "inside the folder (moves with it)"
    if not exact.fullmatch(m.group(0)):
        return f"case differs ({m.group(0)!r}): a different folder on a case-sensitive system"
    if _comment(line, m.start(), f):
        return "comment (not a reference)"
    start = m.start()
    while start > 0 and re.match(TOKEN_CHARS, line[start - 1]):
        start -= 1
    lead = line[start:m.start()]
    for prefix in project.cfg.install_prefix:
        prefix = prefix.rstrip("/") + "/"
        if lead.startswith(prefix):
            lead = lead[len(prefix):]
            break
    lead = re.sub(r"^(\$\{?\w+\}?|\{\w*\}|~)/", "", lead)
    lead = lead[2:] if lead.startswith("./") else lead
    lead = lead.rstrip("/")
    raw = line[start:m.start()]
    follows_slash = line[m.end():m.end() + 1] == "/"
    if lead == parent or (parent and lead.endswith("/" + parent)):
        if raw.startswith(("/", "$", "{", "~")) or (parent and lead != parent):
            return "absolute or prefixed path"
        if raw or follows_slash:
            return "relative path from the project root"
        return "bare name: joined to a base at run time"
    end = m.end()
    while end < len(line) and re.match(TOKEN_CHARS, line[end]):
        end += 1
    token = line[start:end].strip("'\"")
    hits = project.name_targets(token, f if f in project.source_set else None) if "." in token.rsplit("/", 1)[-1] else []
    if hits and all(h.startswith(folder + "/") for h in hits):
        return "names a file inside it (URL or partial path)"
    return f"different folder with the same name: {lead}/{name}"


def _status(project, inv, f):
    if f.startswith("/"):
        return "launcher (outside the project)"
    if f in project.source_set:
        return inv.status(f)
    return "config or other text"


AFFECTED = ("absolute or prefixed path", "relative path from the project root", "bare name: joined to a base at run time",
            "names a file inside it (URL or partial path)", "Python module path")


def affected(row):
    return row["type"] in AFFECTED


def counts_as_live(row):
    return row["file_status"] in ("live", "config or other text", "launcher (outside the project)")


def write_tsv(rows, path):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["file", "line", "type", "file_status", "text"], delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def render(rows, folder, new=None):
    folder = folder.strip("/")
    live = [r for r in rows if affected(r) and counts_as_live(r)]
    other = [r for r in rows if affected(r) and not counts_as_live(r)]
    ignored = [r for r in rows if not affected(r)]
    target = new or "<new path>"
    out = [f"# References to `{folder}/`", "",
           f"{len(rows)} mention(s): {len(live)} live reference(s) to update, {len(other)} in files that are not live, "
           f"{len(ignored)} that do not point at this folder.", "",
           "## Live references (update these)", ""]
    out += _table(live) if live else ["None."]
    out += ["", "## In files that are not live (update or archive with their file)", ""]
    out += _table(other) if other else ["None."]
    out += ["", "## Not this folder (no change needed)", ""]
    out += _table(ignored) if ignored else ["None."]
    out += ["", "## Alias plan", "",
            f"1. Move `{folder}/` to `{target}/` and, in the same package, leave a compatibility alias "
            f"`{folder}` -> `{target}` (a symlink), so nothing breaks between steps.",
            f"2. Update the {len(live)} live reference(s) above in one package; rehearse it; install it.",
            f"3. Run `cdmap refs <project> {folder}` again. When it shows 0 live references, "
            "remove the alias in its own package.",
            "4. A bare name depends on what it is joined to at run time: read each one before step 2.",
            ""]
    cases = sorted({r["type"] for r in rows if r["type"].startswith("case differs")})
    if cases:
        out += ["Warning: names that differ only by case were found. On a case-insensitive file system "
                "(macOS, Windows) a merge would collide.", ""]
    return "\n".join(out)


def _table(rows):
    lines = ["| file:line | type | file status | text |", "|---|---|---|---|"]
    for r in rows:
        text = r["text"].replace("|", "\\|").replace("`", "'")
        lines.append(f"| `{r['file']}:{r['line']}` | {r['type']} | {r['file_status']} | `{text}` |")
    return lines
