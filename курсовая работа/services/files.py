"""Filesystem primitives shared by CLI adapters."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4


@contextmanager
def atomic_file(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid4().hex}")
    # Create with the caller's umask so published assets are readable by the web service.
    with temporary.open("xb"):
        pass
    try:
        yield temporary
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
