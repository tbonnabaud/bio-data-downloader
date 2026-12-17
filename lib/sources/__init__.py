"""Registry of the data sources, by identifier."""

from . import alphafold, rcsb
from .base import ItemResult, Source

SOURCES: dict[str, Source] = {
    source.id: source for source in (alphafold.SOURCE, rcsb.SOURCE)
}

__all__ = ["SOURCES", "ItemResult", "Source"]
