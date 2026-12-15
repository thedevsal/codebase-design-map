"""cdmap: inventory, design-map draft and folder references for a codebase. Read-only on the project."""
import argparse
import sys
from pathlib import Path

from cdmap import __version__, channels, history, inventory, mapdraft, refs
from cdmap.project import Project


def _project(args):
    for spec in args.channel or []:
        channels.load_extra(spec)
    return Project(args.project)


def _inv(args, project):
    names = args.only.split(",") if args.only else None
    if names is None and args.channel:
        names = list(project.cfg.channels or channels.REGISTRY)
    return inventory.build(project, names)


def _warnings(project):
    for w in project.warnings:
        print(f"warning: {w}", file=sys.stderr)


def cmd_inventory(args):
    project = _project(args)
    inv = _inv(args, project)
    out = Path(args.out)
    inv.write_tsv(out)
    c = inv.counts()
    print(f"{sum(c.values())} files: " + ", ".join(f"{k} {c[k]}" for k in inventory.STATUSES if c[k]) + f" -> {out}")
    for target, channel, where in inv.missing:
        print(f"missing: {target} (named by {channel} at {where}, but there is no such file)")
    _warnings(project)
    return 0


def cmd_map(args):
    project = _project(args)
    inv = _inv(args, project)
    commits = history.commits(project.root, warn=project.warn)
    text = mapdraft.render(inv, commits, args.min_cochange)
    Path(args.out).write_text(text, encoding="utf-8")
    print(f"design map draft: {sum(1 for ln in text.splitlines() if ln.startswith('## Problem'))} problem(s) -> {args.out}")
    _warnings(project)
    return 0


def cmd_refs(args):
    project = _project(args)
    inv = _inv(args, project)
    if not (project.root / args.folder).is_dir():
        print(f"warning: {args.folder} is not a folder in the project; listing mentions anyway", file=sys.stderr)
    rows = refs.find(project, inv, args.folder)
    Path(args.out).write_text(refs.render(rows, args.folder, args.new), encoding="utf-8")
    if args.tsv:
        refs.write_tsv(rows, args.tsv)
    live = sum(1 for r in rows if refs.affected(r) and refs.counts_as_live(r))
    print(f"{len(rows)} mention(s) of {args.folder}/, {live} live reference(s) -> {args.out}")
    _warnings(project)
    return 1 if args.fail_on_live and live else 0


def cmd_channels(args):
    for spec in args.channel or []:
        channels.load_extra(spec)
    for name, cls in channels.REGISTRY.items():
        print(f"{name:13} {cls.help}")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="cdmap", description=__doc__)
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("project", help="project root (read-only)")
        sp.add_argument("--channel", action="append", metavar="MODULE:CLASS", help="load an extra channel")
        sp.add_argument("--only", metavar="A,B", help="use only these channels")

    s = sub.add_parser("inventory", help="every source file: live / manual / unclear / unused, with evidence per channel")
    common(s)
    s.add_argument("--out", default="inventory.tsv")
    s.set_defaults(func=cmd_inventory)

    s = sub.add_parser("map", help="a draft of the problems the code solves, in build order")
    common(s)
    s.add_argument("--out", default="design-map.md")
    s.add_argument("--min-cochange", type=int, default=2, help="commits that must touch two problems to merge them")
    s.set_defaults(func=cmd_map)

    s = sub.add_parser("refs", help="every reference to a folder you plan to move or merge, with an alias plan")
    common(s)
    s.add_argument("folder", help="folder path relative to the project root")
    s.add_argument("--new", help="where the folder will go (used in the plan)")
    s.add_argument("--out", default="refs.md")
    s.add_argument("--tsv", help="also write every mention as TSV")
    s.add_argument("--fail-on-live", action="store_true", help="exit 1 while live references remain (for CI)")
    s.set_defaults(func=cmd_refs)

    s = sub.add_parser("channels", help="list the evidence channels")
    s.add_argument("--channel", action="append", metavar="MODULE:CLASS")
    s.set_defaults(func=cmd_channels)

    args = p.parse_args(argv)
    return args.func(args)
