"""Core of bio-data-downloader: download PDB files from RCSB or AlphaFold.

Only the Python standard library is used.
"""

from __future__ import annotations

import csv
import gzip
import json
import os
import re
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional

USER_AGENT = "bio-data-downloader"
TIMEOUT = 60  # seconds
RETRIES = 3
RETRY_DELAY = 2  # seconds, multiplied by the attempt number

ALPHAFOLD_CSV_NAME = "proteins.csv"
ALPHAFOLD_CSV_HEADER = [
    "uniprotAccession",
    "isReviewed",
    "globalMetricValue",
    "sequenceLength",
]


class DownloadError(Exception):
    """Raised when a single identifier cannot be downloaded."""


# --------------------------------------------------------------------------
# Input
# --------------------------------------------------------------------------


def parse_ids(text: str) -> List[str]:
    """Extract identifiers from text.

    Identifiers may be separated by commas, whitespace or newlines.
    Anything after a ``#`` on a line is a comment. Duplicates are removed,
    keeping the first occurrence.
    """
    ids: List[str] = []
    seen = set()
    for line in text.splitlines():
        line = line.split("#", 1)[0]
        for token in re.split(r"[,\s]+", line):
            if token and token not in seen:
                seen.add(token)
                ids.append(token)
    return ids


def read_ids(path: os.PathLike | str) -> List[str]:
    """Read identifiers from a text file (see :func:`parse_ids`)."""
    return parse_ids(Path(path).read_text(encoding="utf-8"))


# --------------------------------------------------------------------------
# HTTP helpers
# --------------------------------------------------------------------------


def fetch(url: str) -> bytes:
    """GET ``url`` and return the body, raising DownloadError on failure.

    Transient failures (network errors, HTTP 429 and 5xx) are retried.
    """
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(1, RETRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code != 429 and error.code < 500 or attempt == RETRIES:
                raise DownloadError(f"{error.code} - {url}") from error
        except (urllib.error.URLError, OSError) as error:
            if attempt == RETRIES:
                reason = getattr(error, "reason", error)
                raise DownloadError(f"{reason} - {url}") from error
        time.sleep(RETRY_DELAY * attempt)
    raise AssertionError("unreachable")


def fetch_json(url: str):
    try:
        return json.loads(fetch(url))
    except json.JSONDecodeError as error:
        raise DownloadError(f"invalid JSON - {url}") from error


def write_atomic(path: Path, data: bytes) -> None:
    """Write ``data`` to ``path`` without ever leaving a truncated file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".part")
    try:
        with os.fdopen(fd, "wb") as tmp:
            tmp.write(data)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except FileNotFoundError:
            pass
        raise


# --------------------------------------------------------------------------
# RCSB
# --------------------------------------------------------------------------


def rcsb_pdb_path(pdb_id: str, out_dir: Path) -> Path:
    return out_dir / f"{pdb_id}.pdb"


def download_pdb_rcsb(pdb_id: str, out_dir: Path, skip_existing: bool = True) -> "ItemResult":
    path = rcsb_pdb_path(pdb_id, out_dir)
    if skip_existing and path.exists():
        return ItemResult(pdb_id, skipped=True)

    url = f"https://files.rcsb.org/download/{urllib.parse.quote(pdb_id)}.pdb.gz"
    data = fetch(url)
    try:
        data = gzip.decompress(data)
    except (OSError, EOFError) as error:
        raise DownloadError(f"invalid gzip data - {url}") from error
    write_atomic(path, data)
    return ItemResult(pdb_id)


# --------------------------------------------------------------------------
# AlphaFold
# --------------------------------------------------------------------------


def alphafold_pdb_path(uniprot_id: str, out_dir: Path) -> Path:
    return out_dir / "pdb" / f"{uniprot_id}.pdb"


def get_prediction(uniprot_id: str) -> dict:
    """Return the AlphaFold prediction entry for ``uniprot_id``."""
    url = f"https://alphafold.ebi.ac.uk/api/prediction/{urllib.parse.quote(uniprot_id)}"
    data = fetch_json(url)
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        raise DownloadError(f"Protein data not found for ID: {uniprot_id}")
    return data[0]


def prediction_metadata(entry: dict) -> dict:
    """Extract the proteins.csv columns from a prediction entry."""
    try:
        sequence_length = entry["uniprotEnd"] - entry["uniprotStart"] + 1
    except (KeyError, TypeError):
        sequence_length = ""
    return {
        "uniprotAccession": entry.get("uniprotAccession", ""),
        "isReviewed": entry.get("isReviewed", ""),
        "globalMetricValue": entry.get("globalMetricValue", ""),
        "sequenceLength": sequence_length,
    }


def download_pdb_alphafold(uniprot_id: str, out_dir: Path, skip_existing: bool = True) -> "ItemResult":
    # The prediction entry is always fetched so that proteins.csv is complete,
    # even when the PDB file itself is already on disk.
    entry = get_prediction(uniprot_id)
    metadata = prediction_metadata(entry)
    path = alphafold_pdb_path(uniprot_id, out_dir)
    if skip_existing and path.exists():
        return ItemResult(uniprot_id, skipped=True, metadata=metadata)

    pdb_url = entry.get("pdbUrl")
    if not pdb_url:
        raise DownloadError(f"PDB URL not found for ID: {uniprot_id}")
    write_atomic(path, fetch(pdb_url))
    return ItemResult(uniprot_id, metadata=metadata)


def write_alphafold_csv(out_dir: Path, rows: List[dict]) -> Path:
    path = out_dir / ALPHAFOLD_CSV_NAME
    out_dir.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=ALPHAFOLD_CSV_HEADER)
        writer.writeheader()
        for row in rows:
            writer.writerow({
                key: str(value).lower() if isinstance(value, bool) else value
                for key, value in row.items()
            })
    return path


# --------------------------------------------------------------------------
# Registry and batch download
# --------------------------------------------------------------------------


@dataclass
class ItemResult:
    id: str
    skipped: bool = False
    metadata: Optional[dict] = None


@dataclass
class Source:
    id: str
    name: str
    download_one: Callable[[str, Path, bool], ItemResult]
    finalize: Optional[Callable[[Path, List[ItemResult]], None]] = None


def _finalize_alphafold(out_dir: Path, results: List[ItemResult]) -> None:
    rows = [r.metadata for r in results if r.metadata is not None]
    if rows:
        write_alphafold_csv(out_dir, rows)


SOURCES: Dict[str, Source] = {
    "alphafold": Source("alphafold", "AlphaFold", download_pdb_alphafold, _finalize_alphafold),
    "rcsb": Source("rcsb", "RCSB", download_pdb_rcsb),
}


@dataclass
class DownloadReport:
    downloaded: List[str] = field(default_factory=list)
    skipped: List[str] = field(default_factory=list)
    failed: Dict[str, str] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.failed


# on_progress(done, total, id, error_message_or_None, skipped)
ProgressCallback = Callable[[int, int, str, Optional[str], bool], None]


def download_all(
    source_id: str,
    ids: List[str],
    out_dir: os.PathLike | str,
    workers: int = 8,
    skip_existing: bool = True,
    on_progress: Optional[ProgressCallback] = None,
) -> DownloadReport:
    """Download every identifier in ``ids`` from ``source_id`` into ``out_dir``.

    Failures do not stop the batch: they are collected in the report.
    """
    if source_id not in SOURCES:
        raise ValueError(f"Invalid data source: {source_id}")
    source = SOURCES[source_id]
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    report = DownloadReport()
    results: Dict[str, ItemResult] = {}
    total = len(ids)

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futures = {
            pool.submit(source.download_one, item_id, out_dir, skip_existing): item_id
            for item_id in ids
        }
        for done, future in enumerate(as_completed(futures), start=1):
            item_id = futures[future]
            error: Optional[str] = None
            skipped = False
            try:
                result = future.result()
            except Exception as exc:  # one failure must not stop the batch
                error = str(exc) or exc.__class__.__name__
                report.failed[item_id] = error
            else:
                results[item_id] = result
                skipped = result.skipped
                (report.skipped if skipped else report.downloaded).append(item_id)
            if on_progress:
                on_progress(done, total, item_id, error, skipped)

    if source.finalize:
        # Keep the input order in summary files.
        source.finalize(out_dir, [results[i] for i in ids if i in results])

    return report
