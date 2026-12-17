"""Download predicted structures from the AlphaFold database."""

import csv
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


def download_pdb_alphafold(
    uniprot_id: str, out_dir: Path, skip_existing: bool = True, http: Http | None = None
) -> ItemResult:
    http = http or Http()
    # The prediction entry is fetched even when the PDB file is already on disk:
    # find_existing_alphafold() leaves such a file to us only when proteins.csv
    # has no row for it.
    entry = get_prediction(uniprot_id, http)
    metadata = prediction_metadata(entry)
    path = alphafold_pdb_path(uniprot_id, out_dir)
    if skip_existing and path.exists():
        return ItemResult(uniprot_id, skipped=True, metadata=metadata)

    pdb_url = entry.get("pdbUrl")
    if not pdb_url:
        raise DownloadError(f"PDB URL not found for ID: {uniprot_id}")
    write_atomic(path, http.fetch(pdb_url))
    return ItemResult(uniprot_id, metadata=metadata)


def read_alphafold_csv(out_dir: Path) -> dict[str, dict]:
    """Return the rows of proteins.csv by accession.

    The file only saves requests: if it is missing or unusable, the result is
    empty and the metadata is fetched again.
    """
    path = out_dir / ALPHAFOLD_CSV_NAME
    try:
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames != ALPHAFOLD_CSV_HEADER:
                return {}
            return {
                row["uniprotAccession"]: row
                for row in reader
                # Columns are missing (None) or in excess (None key) in a
                # damaged row.
                if row["uniprotAccession"]
                and None not in row
                and None not in row.values()
            }
    except (OSError, UnicodeDecodeError, csv.Error):
        return {}


def find_existing_alphafold(out_dir: Path, ids: list[str]) -> dict[str, ItemResult]:
    """Return the identifiers with both a PDB file and a row in proteins.csv."""
    rows = read_alphafold_csv(out_dir)
    return {
        uniprot_id: ItemResult(uniprot_id, skipped=True, metadata=rows[uniprot_id])
        for uniprot_id in ids
        if uniprot_id in rows and alphafold_pdb_path(uniprot_id, out_dir).exists()
    }


def write_alphafold_csv(out_dir: Path, rows: list[dict]) -> Path:
    path = out_dir / ALPHAFOLD_CSV_NAME
    out_dir.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=ALPHAFOLD_CSV_HEADER)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    key: str(value).lower() if isinstance(value, bool) else value
                    for key, value in row.items()
                }
            )
    return path


def _finalize_alphafold(out_dir: Path, results: list[ItemResult]) -> None:
    rows = [r.metadata for r in results if r.metadata is not None]
    if rows:
        # Keep the rows of files downloaded by previous runs.
        written = {row["uniprotAccession"] for row in rows}
        previous = read_alphafold_csv(out_dir)
        rows += [row for key, row in previous.items() if key not in written]
        write_alphafold_csv(out_dir, rows)


SOURCE = Source(
    "alphafold",
    "AlphaFold",
    download_pdb_alphafold,
    find_existing_alphafold,
    _finalize_alphafold,
)
