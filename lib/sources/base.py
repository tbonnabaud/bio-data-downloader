"""Types shared by every data source."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ..net import Http


@dataclass
class ItemResult:
    id: str
    skipped: bool = False
    metadata: dict | None = None


@dataclass
class Source:
    id: str
    name: str
    # download_one(id, out_dir, skip_existing, http)
    download_one: Callable[[str, Path, bool, Http], ItemResult]
    # find_existing(out_dir, ids): results of the ids that need no request at all
    find_existing: Callable[[Path, list[str]], dict[str, ItemResult]]
    finalize: Callable[[Path, list[ItemResult]], None] | None = None
