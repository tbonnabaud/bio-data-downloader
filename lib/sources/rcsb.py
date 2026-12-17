"""Download PDB files from RCSB."""

from __future__ import annotations

import gzip
import urllib.parse
from pathlib import Path

from ..errors import DownloadError
from ..files import write_atomic
from ..net import Http
from .base import ItemResult, Source


def rcsb_pdb_path(pdb_id: str, out_dir: Path) -> Path:
    return out_dir / f"{pdb_id}.pdb"


def download_pdb_rcsb(
    pdb_id: str, out_dir: Path, skip_existing: bool = True, http: Http | None = None
) -> ItemResult:
    http = http or Http()
    path = rcsb_pdb_path(pdb_id, out_dir)
    if skip_existing and path.exists():
        return ItemResult(pdb_id, skipped=True)

    url = f"https://files.rcsb.org/download/{urllib.parse.quote(pdb_id)}.pdb.gz"
    data = http.fetch(url)
    try:
        data = gzip.decompress(data)
    except (OSError, EOFError) as error:
        raise DownloadError(f"invalid gzip data - {url}") from error
    write_atomic(path, data)
    return ItemResult(pdb_id)


SOURCE = Source("rcsb", "RCSB", download_pdb_rcsb)
