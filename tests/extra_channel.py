from cdmap.channels import Channel
from cdmap.evidence import Evidence


class Procfile(Channel):
    """Example of a pluggable channel: every 'name: command' line of a Procfile is an entry point."""

    name = "procfile"
    help = "Procfile process lines"

    def collect(self, project):
        if "Procfile" not in project.all_files:
            return
        for lineno, line in enumerate(project.read("Procfile").splitlines(), 1):
            for tok in line.partition(":")[2].split():
                if tok in project.source_set:
                    yield Evidence(tok, self.name, "root", "Procfile", lineno, line.strip())
