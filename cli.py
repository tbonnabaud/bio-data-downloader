#!/usr/bin/env python3
"""Command-line interface for bio-data-downloader."""

import argparse
import sys
from pathlib import Path

import lib


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Download PDB files from AlphaFold or RCSB into a directory.",
    )
    parser.add_argument(
        "source",
        choices=sorted(lib.SOURCES),
        help="data source",
    )
    parser.add_argument(
        "ids_file",
        type=Path,
        help="text file with one identifier per line (commas and spaces also accepted, "
        "'#' starts a comment)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="output directory (default: ./output/<source>_pdb_files)",
    )
    parser.add_argument(
        "-j",
        "--jobs",
        type=int,
        default=lib.DEFAULT_WORKERS,
        help=f"number of parallel downloads (default: {lib.DEFAULT_WORKERS})",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=lib.MIN_INTERVAL,
        metavar="SECONDS",
        help="minimum delay between two requests to the same server, all "
        f"downloads together (default: {lib.MIN_INTERVAL})",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="download files again even if they already exist",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.jobs < 1:
        parser.error("--jobs must be at least 1")
    if args.delay < 0:
        parser.error("--delay must not be negative")

    try:
        ids = lib.read_ids(args.ids_file)
    except OSError as error:
        parser.error(f"cannot read {args.ids_file}: {error.strerror or error}")
    if not ids:
        parser.error(f"no identifier found in {args.ids_file}")

    source = lib.SOURCES[args.source]
    out_dir = args.output or Path("output") / f"{source.id}_pdb_files"

    def on_start(total: int, skipped: int) -> None:
        if skipped:
            print(f"{skipped} file(s) already present, skipped.", file=sys.stderr)
        if total:
            print(
                f"Downloading {total} PDB file(s) from {source.name} into {out_dir}/",
                file=sys.stderr,
            )

    def on_progress(
        done: int, total: int, item_id: str, error: str | None, skipped: bool
    ) -> None:
        status = (
            f"ERROR: {error}"
            if error
            else ("skipped (already exists)" if skipped else "ok")
        )
        width = len(str(total))
        print(f"[{done:>{width}}/{total}] {item_id} {status}", file=sys.stderr)

    def on_wait(seconds: float, reason: str) -> None:
        print(f"Waiting {seconds:.1f} s before retrying: {reason}", file=sys.stderr)

    try:
        report = lib.download_all(
            args.source,
            ids,
            out_dir,
            workers=args.jobs,
            skip_existing=not args.overwrite,
            on_start=on_start,
            on_progress=on_progress,
            on_wait=on_wait,
            min_interval=args.delay,
        )
    except KeyboardInterrupt:
        print("\nInterrupted. Run the same command again to resume.", file=sys.stderr)
        return 130

    print(
        f"\nDone in {lib.format_duration(report.elapsed)}: "
        f"{len(report.downloaded)} downloaded, "
        f"{len(report.skipped)} skipped, {len(report.failed)} failed.",
        file=sys.stderr,
    )
    if report.failed:
        print("Failed identifiers:", file=sys.stderr)
        for item_id in ids:
            if item_id in report.failed:
                print(f"  {item_id}: {report.failed[item_id]}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
