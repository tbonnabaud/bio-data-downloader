"""Download a batch of identifiers from one source, in parallel."""

import os
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path

from .errors import Cancelled
from .net import MIN_INTERVAL, Http, WaitCallback
from .sources import SOURCES, ItemResult

DEFAULT_WORKERS = 4


@dataclass
class DownloadReport:
    downloaded: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)
    cancelled: list[str] = field(default_factory=list)
    elapsed: float = 0.0  # seconds, for the whole batch

    @property
    def ok(self) -> bool:
        return not self.failed


def format_duration(seconds: float) -> str:
    """Return a duration such as ``8.4 s``, ``3 min 12 s`` or ``1 h 05 min 09 s``."""
    if round(seconds, 1) < 60:
        return f"{seconds:.1f} s"
    minutes, secs = divmod(round(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours} h {minutes:02d} min {secs:02d} s"
    return f"{minutes} min {secs:02d} s"


# on_start(number_of_ids_to_download, number_of_ids_skipped)
StartCallback = Callable[[int, int], None]

# on_progress(done, total, id, error_message_or_None, skipped)
ProgressCallback = Callable[[int, int, str, str | None, bool], None]


def download_all(
    source_id: str,
    ids: list[str],
    out_dir: os.PathLike | str,
    workers: int = DEFAULT_WORKERS,
    skip_existing: bool = True,
    on_progress: ProgressCallback | None = None,
    cancel: threading.Event | None = None,
    min_interval: float = MIN_INTERVAL,
    on_start: StartCallback | None = None,
    on_wait: WaitCallback | None = None,
) -> DownloadReport:
    """Download every identifier in ``ids`` from ``source_id`` into ``out_dir``.

    With ``skip_existing``, files already present are set aside first: they
    cost no request and no delay, and are listed in ``report.skipped`` without
    being counted in the progress. ``on_start`` is then called once, before
    the first download.

    Failures do not stop the batch: they are collected in the report.
    Setting ``cancel`` stops starting new downloads; downloads in progress
    finish, except those waiting to retry, and the identifiers not finished
    are listed in ``report.cancelled``. ``on_progress`` is not called for
    those.

    Requests to one host are spaced by at least ``min_interval`` seconds,
    across all ``workers``; an HTTP 429 pauses every request to that host.
    ``on_wait`` is called before each wait for a retry, from the thread that
    waits, but never at the same time as ``on_progress``.
    """
    started = time.monotonic()
    if source_id not in SOURCES:
        raise ValueError(f"Invalid data source: {source_id}")
    source = SOURCES[source_id]
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if cancel is None:
        cancel = threading.Event()
    callback_lock = threading.Lock()

    def notify_wait(seconds: float, reason: str) -> None:
        if on_wait:
            with callback_lock:
                on_wait(seconds, reason)

    http = Http(min_interval, cancel, notify_wait)

    report = DownloadReport()
    results: dict[str, ItemResult] = {}
    if skip_existing:
        results.update(source.find_existing(out_dir, ids))
        report.skipped.extend(i for i in ids if i in results)
    pending = [i for i in ids if i not in results]
    total = len(pending)
    if on_start:
        on_start(total, len(report.skipped))

    def task(item_id: str) -> ItemResult:
        if cancel.is_set():
            raise Cancelled()
        return source.download_one(item_id, out_dir, skip_existing, http)

    try:
        done = 0
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            futures = {pool.submit(task, item_id): item_id for item_id in pending}
            try:
                for future in as_completed(futures):
                    item_id = futures[future]
                    error: str | None = None
                    skipped = False
                    try:
                        result = future.result()
                    except Cancelled:
                        report.cancelled.append(item_id)
                        continue
                    except Exception as exc:  # noqa: BLE001 - one failure must not stop the batch
                        error = str(exc) or exc.__class__.__name__
                        report.failed[item_id] = error
                    else:
                        results[item_id] = result
                        skipped = result.skipped
                        (report.skipped if skipped else report.downloaded).append(
                            item_id
                        )
                    done += 1
                    if on_progress:
                        with callback_lock:
                            on_progress(done, total, item_id, error, skipped)
            except BaseException:
                # KeyboardInterrupt, for instance: wake up the threads waiting to
                # retry, so that leaving the pool does not wait for them.
                cancel.set()
                raise
    finally:
        # Also when interrupted, so that the next run can reuse the summary files.
        if source.finalize:
            # Keep the input order in summary files.
            source.finalize(out_dir, [results[i] for i in ids if i in results])

    report.elapsed = time.monotonic() - started
    return report
