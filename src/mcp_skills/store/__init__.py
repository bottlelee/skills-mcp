"""Store package: backend-abstract storage + domain helpers."""
from __future__ import annotations

from ..config import Config
from .base import StoreBackend


def make_backend(config: Config) -> StoreBackend:
    if config.store == "sqlite":
        from .sqlite import SQLiteBackend
        return SQLiteBackend(config)
    from .local import LocalFSBackend
    backend = LocalFSBackend(config)
    backend.init()
    return backend
