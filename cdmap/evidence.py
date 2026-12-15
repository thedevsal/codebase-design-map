from dataclasses import dataclass

# How a piece of evidence counts:
#   root     the target is an entry point (a unit, a cron line, a scheduler job): live on its own
#   manual   the target is run by hand (tests, tools): it does not make anything else live
#   edge     the source loads or runs the target: the target is live if the source is
#   dynamic  the source may load the target by a computed name: live only if a config also names it
#   listed   the target is named in a list or config, which is not a call: makes it "unclear", never "live"
#   comment  a comment or docstring mentions it: shown, never counted
KINDS = ("root", "manual", "edge", "dynamic", "listed", "comment")


@dataclass(frozen=True, order=True)
class Evidence:
    target: str
    channel: str
    kind: str
    source: str
    line: int = 0
    detail: str = ""

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError(f"unknown evidence kind {self.kind!r}")

    def where(self):
        return f"{self.source}:{self.line}" if self.line else self.source
