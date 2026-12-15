"""Entry points: systemd units, cron files, scheduler configs, and files run by hand."""
import re

from cdmap.channels.base import Channel, register
from cdmap.channels.shell import _dir, command_targets
from cdmap.evidence import Evidence

EXEC = re.compile(r"^\s*(ExecStart|ExecStartPre|ExecStartPost|ExecReload|ExecStop)\s*=\s*[-@:+!]*(.*)$")
WORKDIR = re.compile(r"^\s*WorkingDirectory\s*=\s*-?(\S+)")
CRON_ENV = re.compile(r"^\s*[A-Za-z_][A-Za-z0-9_]*\s*=")


@register
class Systemd(Channel):
    name = "systemd"
    help = "ExecStart*/ExecStop lines of systemd unit files (project folders or absolute dirs in systemd_dirs)"

    def collect(self, project):
        pats = [d if any(c in d for c in "*?[") else d.rstrip("/") + "/*" for d in project.cfg.systemd_dirs]
        for label, text in project.launcher_files(pats):
            if not label.endswith((".service", ".timer", ".socket", ".conf", ".path")):
                continue
            workdir = None
            for line in text.splitlines():
                m = WORKDIR.match(line)
                if m:
                    workdir = _dir(project, m.group(1))
            for lineno, line in enumerate(text.splitlines(), 1):
                m = EXEC.match(line)
                if not m:
                    continue
                for _ln, t, tok in command_targets(project, m.group(2), label, workdir):
                    yield Evidence(t, self.name, "root", label, lineno, f"{m.group(1)}: {tok}")


@register
class Cron(Channel):
    name = "cron"
    help = "cron files (5 time fields, an optional user field, a command); comments and variable lines skipped"

    def collect(self, project):
        for label, text in project.launcher_files(project.cfg.cron_files):
            for lineno, raw in enumerate(text.splitlines(), 1):
                line = raw.strip()
                if not line or line.startswith("#") or CRON_ENV.match(line):
                    continue
                fields = line.split(None, 5) if not line.startswith("@") else ["@"] + line.split(None, 1)[1:]
                command = fields[-1] if fields else ""
                for _ln, t, tok in command_targets(project, command, label):
                    yield Evidence(t, self.name, "root", label, lineno, tok)


@register
class Scheduler(Channel):
    name = "scheduler"
    help = "jobs named in a scheduler config, turned into paths by a pattern (see [[scheduler]] in cdmap.toml)"

    def collect(self, project):
        for sch in project.cfg.scheduler:
            if sch.file not in project.all_files or project.is_secret(sch.file):
                continue
            text = project.read(sch.file)
            for m in re.finditer(sch.pattern, text, flags=re.M):
                groups = m.groups() or (m.group(0),)
                target = sch.target.format(*groups)
                lineno = text.count("\n", 0, m.start()) + 1
                yield Evidence(target, self.name, "root", sch.file, lineno, f"job {groups[0]!r} -> {target}")


@register
class Manual(Channel):
    name = "manual"
    help = "files a person runs by hand (manual_roots globs: tests, tools); they keep nothing else live"

    def collect(self, project):
        for rel in project.glob(project.cfg.manual_roots):
            if rel in project.source_set:
                yield Evidence(rel, self.name, "manual", "cdmap.toml", 0, "manual_roots")
