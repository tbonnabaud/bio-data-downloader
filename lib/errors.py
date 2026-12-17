"""Exceptions raised while downloading."""


class DownloadError(Exception):
    """Raised when a single identifier cannot be downloaded."""


class Cancelled(Exception):
    """Raised for identifiers not started before the batch was cancelled."""
