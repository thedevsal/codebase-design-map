"""A draft of the design map: the problems the code solves, in the order they were built.

A problem is an entry point plus the files only it reaches. Entry points whose files keep
changing together in git are merged. Files reached by two or more entry points are the shared
foundation. Problems are ordered by the first commit of any of their files.
Names and narrative are left to the human: the tool writes TODO where judgement is needed.
"""
import time
from collections import defaultdict

from cdmap import inventory
from cdmap.history import first_seen


def _day(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts)) if ts is not None else "not in git history"


class _Union:
    def __init__(self, items):
        self.p = {i: i for i in items}

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def join(self, a, b):
        a, b = self.find(a), self.find(b)
        if a != b:
            lo, hi = sorted((a, b))
            self.p[hi] = lo


def clusters(inv, commit_list, min_cochange=2, max_commit_files=30):
    roots = sorted(inv.roots)
    reach = {r: set(inv._reach({r}, inv.adj)) for r in roots}
    owners = defaultdict(set)
    for r, files in reach.items():
        for f in files:
            owners[f].add(r)
    own = {r: {f for f in reach[r] if owners[f] == {r}} for r in roots}
    shared = {f for f, rs in owners.items() if len(rs) > 1}
    file_root = {f: r for r in roots for f in own[r]}
    pair = defaultdict(int)
    for c in commit_list:
        if len(c.files) > max_commit_files:
            continue
        touched = sorted({file_root[f] for f in c.files if f in file_root})
        for i, a in enumerate(touched):
            for b in touched[i + 1:]:
                pair[(a, b)] += 1
    uf = _Union(roots)
    for (a, b), n in pair.items():
        if n >= min_cochange:
            uf.join(a, b)
    groups = defaultdict(list)
    for r in roots:
        groups[uf.find(r)].append(r)
    first = first_seen(commit_list)
    out = []
    for rs in groups.values():
        files = set().union(*(own[r] for r in rs))
        times = [first[f] for f in files if f in first]
        touching = [c for c in commit_list if files.intersection(c.files)]
        out.append({
            "roots": rs, "files": sorted(files), "first": min(times) if times else None,
            "last": max(c.time for c in touching) if touching else None, "commits": len(touching),
            "shared": sorted(set().union(*(reach[r] for r in rs)) & shared),
        })
    if shared:
        times = [first[f] for f in shared if f in first]
        touching = [c for c in commit_list if shared.intersection(c.files)]
        out.append({"roots": [], "files": sorted(shared), "first": min(times) if times else None,
                    "last": max(c.time for c in touching) if touching else None, "commits": len(touching),
                    "shared": []})
    out.sort(key=lambda g: (g["first"] is None, g["first"] or 0, g["files"]))
    links = defaultdict(int)
    index = {}
    for i, g in enumerate(out):
        for r in g["roots"]:
            index[r] = i
    for (a, b), n in pair.items():
        ia, ib = index[a], index[b]
        if ia != ib:
            links[(min(ia, ib), max(ia, ib))] += n
    return out, dict(links)


def render(inv, commit_list, min_cochange=2):
    groups, links = clusters(inv, commit_list, min_cochange, inv.project.cfg.max_commit_files)
    counts = inv.counts()
    lines = [
        "# Design map (draft)",
        "",
        "> Generated from code links (every channel in the inventory) and git dates.",
        "> Comments and commit messages are never evidence: commit messages are not even read.",
        "> The file lists are the tool's. Every TODO is yours: name each problem, write its constraints and why it exists.",
        "",
        f"Files: {sum(counts.values())} ({', '.join(f'{k} {counts[k]}' for k in inventory.STATUSES if counts[k])}). "
        f"Problems: {sum(1 for g in groups if g['roots'])}, plus a shared foundation of "
        f"{sum(len(g['files']) for g in groups if not g['roots'])} file(s). Git commits read: {len(commit_list)}.",
        "",
    ]
    n = 0
    for i, g in enumerate(groups):
        if g["roots"]:
            n += 1
            title = f"## Problem {n}: TODO name the problem this solves"
        else:
            title = "## Shared foundation: TODO name what these files provide to every problem"
        dates = f"First seen {_day(g['first'])}; changed in {g['commits']} commit(s); last change {_day(g['last'])}."
        lines += [title, "", dates, ""]
        for r in g["roots"]:
            lines.append(f"- Entry point `{r}`: {inv.chain(r).removeprefix('entry point: ')}")
        lines.append(f"- Files ({len(g['files'])}): " + ", ".join(f"`{f}`" for f in g["files"]))
        if g["shared"]:
            lines.append("- Uses the shared foundation: " + ", ".join(f"`{f}`" for f in g["shared"]))
        near = _nearby(inv, set(g["files"]))
        for f in near:
            lines.append(f"- Nearby, not live: `{f}` ({inv.status(f)}: {inv.why(f)})")
        for (a, b), c in sorted(links.items()):
            if i in (a, b):
                other = b if i == a else a
                lines.append(f"- Changes together with the group listed {'after' if other > i else 'before'} it "
                             f"(\"{_short(groups[other])}\") in {c} commit(s), below the merge threshold of {min_cochange}")
        lines += ["- TODO constraints: what must stay true here", "- TODO design: how it actually works, in two lines", ""]
    loose = [r["path"] for r in inv.rows() if r["status"] in ("unclear", "unused")]
    attached = {f for g in groups for f in _nearby(inv, set(g["files"]))}
    rest = [f for f in loose if f not in attached]
    if rest:
        lines += ["## Not attached to any problem", "",
                  "Review these in the inventory before moving or deleting anything:", ""]
        lines += [f"- `{f}`: {inv.status(f)}" + (f" ({inv.strength(f)})" if inv.strength(f) else "") for f in rest]
        lines.append("")
    return "\n".join(lines)


def _short(g):
    return g["roots"][0] if g["roots"] else "shared foundation"


def _nearby(inv, files):
    near = []
    for rel in inv.project.sources:
        if inv.status(rel) not in ("unclear", "unused") or rel in files:
            continue
        if any(ev.source in files for ev in inv.by_target.get(rel, []) if ev.kind != "comment"):
            near.append(rel)
    return near
