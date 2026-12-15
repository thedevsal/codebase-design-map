"""Evidence channels. Each one looks at one way a file can be used and yields Evidence.

Add your own: subclass Channel, decorate it with @register, or pass --channel module:Class.
"""
import importlib

from cdmap.channels import configs, launchers, python, shell, web  # noqa: F401  (importing registers the built-ins)
from cdmap.channels.base import REGISTRY, Channel, register


def load_extra(spec):
    """Load a channel class from 'package.module:ClassName' and register it."""
    mod_name, _, cls_name = spec.partition(":")
    if not cls_name:
        raise ValueError(f"--channel wants module:Class, got {spec!r}")
    cls = getattr(importlib.import_module(mod_name), cls_name)
    if not (isinstance(cls, type) and issubclass(cls, Channel)):
        raise TypeError(f"{spec} is not a Channel subclass")
    return register(cls)


def selected(names=None):
    names = list(names or REGISTRY)
    missing = [n for n in names if n not in REGISTRY]
    if missing:
        raise ValueError(f"unknown channel(s): {', '.join(missing)}; known: {', '.join(REGISTRY)}")
    return [REGISTRY[n]() for n in names]


__all__ = ["Channel", "REGISTRY", "register", "load_extra", "selected"]
