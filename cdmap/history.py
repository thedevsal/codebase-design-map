"""Git history: which files changed together, and when. Commit messages are never read.

The log format asks git for the commit hash and the commit time only (%H %ct), never for the
subject or body, so a misleading message cannot influence anything.
"""
import subprocess
from dataclasses import dataclass

LOG_FORMAT = "--format=%x00%H %ct"


@dataclass
class Commit:
    sha: str
    time: int
    files: list


def commits(root, warn=print):
    try:
        out = subprocess.run(["git", "-C", str(root), "log", "--no-merges", "--no-renames", LOG_FORMAT, "--name-only"],
                             capture_output=True, text=True, check=True).stdout
    except FileNotFoundError:
        warn("git is not installed: the map has no history")
        return []
    except subprocess.CalledProcessError as e:
        warn(f"no git history ({e.stderr.strip().splitlines()[-1] if e.stderr.strip() else 'git log failed'})")
        return []
    result = []
    for block in out.split("\x00")[1:]:
        lines = [ln for ln in block.splitlines() if ln.strip()]
        sha, ts = lines[0].split()
        result.append(Commit(sha, int(ts), lines[1:]))
    return result


def first_seen(commit_list):
    first = {}
    for c in commit_list:
        for f in c.files:
            first[f] = min(first.get(f, c.time), c.time)
    return first
