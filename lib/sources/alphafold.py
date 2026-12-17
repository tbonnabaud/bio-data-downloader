"""Download predicted structures from the AlphaFold database."""

import csv
import io
import json
import urllib.parse
from pathlib import Path

from ..errors import DownloadError
from ..files import write_atomic
from ..net import Http
from .base import ItemResult, Source

ALPHAFOLD_CSV_NAME = "proteins.csv"
ALPHAFOLD_CSV_HEADER = [
    "uniprotAccession",
    "isReviewed",
    "globalMetricValue",
    "sequenceLength",
]


def alphafold_pdb_path(uniprot_id: str, out_dir: Path) -> Path:
    return out_dir / "pdb" / f"{uniprot_id}.pdb"


def alphafold_metadata_path(uniprot_id: str, out_dir: Path) -> Path:
    return out_dir / "metadata" / f"{uniprot_id}.json"


def get_prediction(uniprot_id: str, http: Http | None = None) -> dict:
    """Return the AlphaFold prediction entry for ``uniprot_id``."""
    url = f"https://alphafold.ebi.ac.uk/api/prediction/{urllib.parse.quote(uniprot_id)}"
    data = (http or Http()).fetch_json(url)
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


def write_metadata(uniprot_id: str, out_dir: Path, entry: dict) -> None:
    """Save the prediction entry as returned by the API."""
    data = json.dumps(entry, indent=2, ensure_ascii=False) + "\n"
    write_atomic(alphafold_metadata_path(uniprot_id, out_dir), data.encode("utf-8"))


def read_metadata(path: Path) -> dict | None:
    """Return the prediction entry saved in ``path``, or None if unusable."""
    try:
        entry = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return entry if isinstance(entry, dict) else None


def download_pdb_alphafold(
    uniprot_id: str, out_dir: Path, skip_existing: bool = True, http: Http | None = None
) -> ItemResult:
    http = http or Http()
    # The prediction entry is fetched even when the PDB file is already on disk:
    # find_existing_alphafold() leaves such a file to us only when its metadata
    # file is missing or unusable.
    entry = get_prediction(uniprot_id, http)
    write_metadata(uniprot_id, out_dir, entry)
    path = alphafold_pdb_path(uniprot_id, out_dir)
    if skip_existing and path.exists():
        return ItemResult(uniprot_id, skipped=True)

    pdb_url = entry.get("pdbUrl")
    if not pdb_url:
        raise DownloadError(f"PDB URL not found for ID: {uniprot_id}")
    write_atomic(path, http.fetch(pdb_url))
    return ItemResult(uniprot_id)


def find_existing_alphafold(out_dir: Path, ids: list[str]) -> dict[str, ItemResult]:
    """Return the identifiers with both a PDB file and a usable metadata file."""
    return {
        uniprot_id: ItemResult(uniprot_id, skipped=True)
        for uniprot_id in ids
        if alphafold_pdb_path(uniprot_id, out_dir).exists()
        and read_metadata(alphafold_metadata_path(uniprot_id, out_dir)) is not None
    }


def write_alphafold_csv(out_dir: Path) -> Path | None:
    """Rebuild proteins.csv from the metadata files.

    Only the proteins whose PDB file is on disk get a row. Nothing is written
    when there is no such protein.
    """
    rows = []
    for meta_path in sorted((out_dir / "metadata").glob("*.json")):
        uniprot_id = meta_path.stem
        if not alphafold_pdb_path(uniprot_id, out_dir).exists():
            continue
        entry = read_metadata(meta_path)
        if entry is not None:
            rows.append(prediction_metadata(entry))
    if not rows:
        return None

    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=ALPHAFOLD_CSV_HEADER)
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {
                key: str(value).lower() if isinstance(value, bool) else value
                for key, value in row.items()
            }
        )
    path = out_dir / ALPHAFOLD_CSV_NAME
    write_atomic(path, buffer.getvalue().encode("utf-8"))
    return path


def _finalize_alphafold(out_dir: Path, results: list[ItemResult]) -> None:
    write_alphafold_csv(out_dir)


SOURCE = Source(
    "alphafold",
    "AlphaFold",
    download_pdb_alphafold,
    find_existing_alphafold,
    _finalize_alphafold,
)
