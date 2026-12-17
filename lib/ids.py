"""Read identifiers from text or files."""

from __future__ import annotations

import os
import re
from pathlib import Path


def parse_ids(text: str) -> list[str]:
    """Extract identifiers from text.

    Identifiers may be separated by commas, whitespace or newlines.
    Anything after a ``#`` on a line is a comment. Duplicates are removed,
    keeping the first occurrence.
    """
    ids: list[str] = []
    seen = set()
    for line in text.splitlines():
        line = line.split("#", 1)[0]
        for token in re.split(r"[,\s]+", line):
            if token and token not in seen:
                seen.add(token)
                ids.append(token)
    return ids


def read_ids(path: os.PathLike | str) -> list[str]:
    """Read identifiers from a text file (see :func:`parse_ids`)."""
    return parse_ids(Path(path).read_text(encoding="utf-8"))
