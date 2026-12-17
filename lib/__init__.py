"""Core of bio-data-downloader: download PDB files from RCSB or AlphaFold.

Only the Python standard library is used.
"""

from .batch import (
    DEFAULT_WORKERS,
    DownloadReport,
    ProgressCallback,
    StartCallback,
    download_all,
    format_duration,
)
from .errors import Cancelled, DownloadError
from .ids import parse_ids, read_ids
from .net import MIN_INTERVAL, Http, WaitCallback, fetch, fetch_json
from .sources import SOURCES, ItemResult, Source

__all__ = [
    "DEFAULT_WORKERS",
    "MIN_INTERVAL",
    "SOURCES",
    "Cancelled",
    "DownloadError",
    "DownloadReport",
    "Http",
    "ItemResult",
    "ProgressCallback",
    "Source",
    "StartCallback",
    "WaitCallback",
    "download_all",
    "fetch",
    "fetch_json",
    "format_duration",
    "parse_ids",
    "read_ids",
]
