"""Status of every source file from the evidence of every channel.

live     reachable from an entry point (unit, cron, scheduler job) through edges
manual   run by hand (tests, tools); it keeps nothing else live
unused   no channel has any evidence for it (comments do not count)
unclear  some evidence, but not a path from an entry point: the reason says which
skipped  a secret-looking name: never opened
"""
import csv
from collections import Counter, defaultdict, deque
from dataclasses import replace

from cdmap import channels as channels_mod

STATUSES = ("live", "manual", "unclear", "unused", "skipped")


class Inventory:
    def __init__(self, project, evidence, channel_names):
        self.project = project
        self.evidence = evidence
        self.channel_names = channel_names
        self.by_target = defaultdict(list)
        for ev in evidence:
            self.by_target[ev.target].append(ev)
        self.missing = sorted({(ev.target, ev.channel, ev.where()) for ev in evidence
                               if ev.kind in ("root", "edge") and ev.target not in project.source_set})
        self._classify()

    def _classify(self):
        src = self.project.source_set
        roots = {ev.target for ev in self.evidence if ev.kind == "root" and ev.target in src}
        manual = {ev.target for ev in self.evidence if ev.kind == "manual"} - roots
        config_named = {ev.target for ev in self.evidence if ev.kind == "listed" and ev.channel == "configs"}
        adj = defaultdict(set)
        for ev in self.evidence:
            if ev.kind == "edge" and ev.source in src and ev.target in src:
                adj[ev.source].add(ev.target)
        self.confirmed_dynamic = set()
        while True:
            parent = self._reach(roots, adj)
            new = {(ev.source, ev.target) for ev in self.evidence
                   if ev.kind == "dynamic" and ev.source in parent and ev.target in config_named
                   and ev.target not in adj[ev.source]}
            if not new:
                break
            for s, t in new:
                adj[s].add(t)
                self.confirmed_dynamic.add((s, t))
        self.parent = parent
        self.roots = roots
        self.manual = manual
        self.adj = adj

    @staticmethod
    def _reach(starts, adj):
        parent = {s: None for s in starts}
        q = deque(sorted(starts))
        while q:
            s = q.popleft()
            for t in sorted(adj[s]):
                if t not in parent:
                    parent[t] = s
                    q.append(t)
        return parent

    def status(self, rel):
        if rel in self.parent:
            return "live"
        if rel in self.manual:
            return "manual"
        counted = [ev for ev in self.by_target.get(rel, []) if ev.kind in ("edge", "listed", "dynamic")]
        return "unclear" if counted else "unused"

    def chain(self, rel):
        hops = [rel]
        while self.parent.get(hops[-1]) is not None and len(hops) < 6:
            hops.append(self.parent[hops[-1]])
        start = hops[-1]
        how = sorted({f"{ev.channel} {ev.where()}" for ev in self.by_target[start] if ev.kind == "root"})
        return " <- ".join(hops[1:] + [f"[entry point: {'; '.join(how)}]"]) if len(hops) > 1 else \
            f"entry point: {'; '.join(how)}"

    def why(self, rel):
        st = self.status(rel)
        evs = self.by_target.get(rel, [])
        if st == "live":
            dyn = [s for s, t in self.confirmed_dynamic if t == rel]
            extra = f"; loaded by a computed name in {', '.join(sorted(dyn))} and named in config" if dyn else ""
            return self.chain(rel) + extra
        if st == "manual":
            return "run by hand (manual_roots)"
        if st == "unused":
            comments = [ev for ev in evs if ev.kind == "comment"]
            note = f"; only comments mention it ({', '.join(sorted({ev.where() for ev in comments}))}), which is not evidence" \
                if comments else ""
            return "no evidence on any channel" + note
        parts = []
        users = sorted({ev.source for ev in evs if ev.kind == "edge"})
        if users:
            labels = [f"{u} ({self.status(u) if u in self.project.source_set else 'outside'})" for u in users]
            if all(u in self.manual for u in users):
                parts.append("used only by files run by hand: " + ", ".join(users))
            else:
                parts.append("used only by files that are not live: " + ", ".join(labels))
        dyn = sorted({ev.where() for ev in evs if ev.kind == "dynamic" and ev.source in self.parent})
        if dyn:
            parts.append("a live file may load it by a computed name (" + ", ".join(dyn) + ") but no config names it")
        listed = sorted({ev.where() for ev in evs if ev.kind == "listed"})
        if listed:
            parts.append("named in a list or config, which is not a call: " + ", ".join(listed[:4]))
        dyn_dead = sorted({ev.where() for ev in evs if ev.kind == "dynamic" and ev.source not in self.parent})
        if dyn_dead:
            parts.append("a file that is not live may load it by a computed name: " + ", ".join(dyn_dead))
        return "; ".join(parts)

    def strength(self, rel):
        st = self.status(rel)
        if st != "unused":
            return ""
        return "medium" if any(ev.kind == "comment" for ev in self.by_target.get(rel, [])) else "strong"

    def rows(self):
        for rel in self.project.sources:
            row = {"path": rel, "status": self.status(rel), "strength": self.strength(rel), "why": self.why(rel)}
            for name in self.channel_names:
                evs = sorted(ev for ev in self.by_target.get(rel, []) if ev.channel == name)
                cells = [f"{ev.where()} {ev.kind}" if ev.kind not in ("edge", "comment") else ev.where() for ev in evs]
                row[name] = "; ".join(cells[:5]) + (f" (+{len(cells) - 5})" if len(cells) > 5 else "")
            yield row
        for rel in self.project.skipped_secret:
            row = {"path": rel, "status": "skipped", "strength": "", "why": "secret-looking name: never opened"}
            row.update({name: "" for name in self.channel_names})
            yield row

    def counts(self):
        return Counter(r["status"] for r in self.rows())

    def write_tsv(self, path):
        fields = ["path", "status", "strength", "why"] + [
            f"{n} (not evidence)" if n == "comments" else n for n in self.channel_names]
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t", lineterminator="\n")
            w.writerow(fields)
            for row in self.rows():
                w.writerow([str(v).replace("\t", " ").replace("\n", " ") for v in row.values()])


def build(project, channel_names=None):
    chans = channels_mod.selected(channel_names or project.cfg.channels or None)
    readers = set(project.glob(project.cfg.text_readers)) if project.cfg.text_readers else set()
    evidence = set()
    for ch in chans:
        for ev in ch.collect(project):
            if ev.kind == "edge" and ev.source in readers:
                ev = replace(ev, kind="listed", detail="read as text by a scanner (text_readers): " + ev.detail)
            evidence.add(ev)
    return Inventory(project, sorted(evidence), [c.name for c in chans])
