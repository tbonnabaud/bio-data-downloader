"""Download PDB files from RCSB."""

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


def find_existing_rcsb(out_dir: Path, ids: list[str]) -> dict[str, ItemResult]:
    """Return the identifiers whose PDB file is already in ``out_dir``."""
    return {
        pdb_id: ItemResult(pdb_id, skipped=True)
        for pdb_id in ids
        if rcsb_pdb_path(pdb_id, out_dir).exists()
    }


SOURCE = Source("rcsb", "RCSB", download_pdb_rcsb, find_existing_rcsb)
