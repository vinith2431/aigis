"""Request-scoped layer flags with backwards-compatible global configuration."""

import contextvars
import os
from collections.abc import MutableMapping
from contextlib import contextmanager
from pathlib import Path

import yaml

DEFAULT = {
    "J": True,
    "LINE1": True,
    "QGATE": True,
    "CLASSICAL": False,
    "D": True,
    "T": True,
    "H": True,
    "M": True,
}

_GLOBAL = dict(DEFAULT)
_OVERRIDE = contextvars.ContextVar("aegis_cfg", default=None)


class _Cfg(MutableMapping):
    """Dictionary-like configuration view."""

    def _d(self):
        override = _OVERRIDE.get()
        return override if override is not None else _GLOBAL

    def __getitem__(self, key):
        return self._d()[key]

    def __setitem__(self, key, value):
        self._d()[key] = value

    def __delitem__(self, key):
        del self._d()[key]

    def __iter__(self):
        return iter(self._d())

    def __len__(self):
        return len(self._d())


CFG = _Cfg()


def _load(path_or_dict):
    """Load configuration from a dictionary or YAML file."""
    flags = dict(DEFAULT)

    if isinstance(path_or_dict, dict):
        loaded = path_or_dict
    else:
        loaded = yaml.safe_load(Path(path_or_dict).read_text()) or {}

    if not isinstance(loaded, dict):
        raise TypeError("Configuration must contain a YAML mapping")

    flags.update(loaded)
    return flags


def use(path_or_dict):
    """Set the legacy process-wide configuration."""
    _GLOBAL.clear()
    _GLOBAL.update(_load(path_or_dict))


@contextmanager
def scoped(path_or_dict):
    """Temporarily apply configuration to the current context."""
    token = _OVERRIDE.set(_load(path_or_dict))
    try:
        yield CFG
    finally:
        _OVERRIDE.reset(token)


if os.environ.get("AEGIS_CONFIG"):
    use(os.environ["AEGIS_CONFIG"])
