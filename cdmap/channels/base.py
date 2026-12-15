REGISTRY = {}


class Channel:
    """One way a file can be used. `collect(project)` yields Evidence objects."""

    name = ""
    help = ""

    def collect(self, project):
        raise NotImplementedError


def register(cls):
    if not cls.name:
        raise ValueError(f"{cls.__name__} needs a name")
    REGISTRY[cls.name] = cls
    return cls
