"""Atomic JSON storage for the standalone TPAC service."""
from __future__ import annotations

import json
import logging
import os
import tempfile
from pathlib import Path

LOG = logging.getLogger("tpac.storage")


def load_json(path: Path) -> dict | None:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("not a JSON object")
        return raw
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        kept = path.with_name(f"{path.name}.corrupt")
        LOG.error("cannot read %s (%s); keeping it as %s and starting empty", path, error, kept.name)
        try:
            os.replace(path, kept)
        except OSError:
            LOG.exception("cannot preserve damaged state file %s", path)
        return None


def save_json(path: Path, raw: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(raw, stream, indent=2, ensure_ascii=False)
            stream.write("\\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
