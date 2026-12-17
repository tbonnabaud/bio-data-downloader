# Bio Data Downloader

Tool for downloading bio data, with a graphical interface and a command line.

Currently, only PDB files from [AlphaFold](https://alphafold.ebi.ac.uk/) or [RCSB](https://www.rcsb.org/).

## Requirements

Python 3.10 or later. Only the standard library is used: nothing to install.

## Graphical interface

```bash
python3 gui.py
```

Choose the data type and source, paste identifiers (or load them from a file,
or load the example), choose the output folder and click **Download**. Progress
and errors are shown in the window; a download can be cancelled, and the output
folder opened when it is done.

tkinter is part of the standard library, but some Linux distributions ship it
as a separate package (`python3-tkinter` on Fedora, `python3-tk` on Debian/Ubuntu).

## Command line

```bash
python3 cli.py {alphafold,rcsb} IDS_FILE [-o OUTPUT_DIR] [-j JOBS] [--delay SECONDS] [--overwrite]
```

- `IDS_FILE`: text file with one identifier per line. Commas and spaces are also
  accepted as separators, and `#` starts a comment.
  - RCSB: PDB identifiers (e.g. `1KMS`).
  - AlphaFold: UniProt accessions (e.g. `P69905`).
- `-o OUTPUT_DIR`: output directory (default: `./output/<source>_pdb_files`).
- `-j JOBS`: number of parallel downloads (default: 4).
- `--delay SECONDS`: minimum delay between two requests to the same server, all
  parallel downloads together (default: 0.5).
- `--overwrite`: download files again even if they already exist.

Files already present in the output directory are set aside before the download
starts: they cost no request and no delay, and are not counted in the progress.
An interrupted download can thus be resumed by running the same command again. A failed identifier
does not stop the others: failures are listed at the end and the exit code is 1.

When a server answers "429 Too Many Requests", every request to that server
pauses, for as long as its `Retry-After` header asks (2 minutes at most), or
else for a delay that doubles at each new attempt. Network errors and server
errors (5xx) are retried the same way, up to 6 attempts in all.
Each of these waits is shown in the log, with its duration and its cause.

### Examples

```bash
python3 cli.py rcsb examples/rcsb_ids.txt -o rcsb_files
python3 cli.py alphafold examples/alphafold_ids.txt -o alphafold_files
```

## Output

RCSB:

```
OUTPUT_DIR/
├── 1KMS.pdb
└── ...
```

AlphaFold:

```
OUTPUT_DIR/
├── pdb/
│   ├── P69905.pdb
│   └── ...
├── metadata/
│   ├── P69905.json   # prediction entry, as returned by the AlphaFold API
│   └── ...
└── proteins.csv      # uniprotAccession,isReviewed,globalMetricValue,sequenceLength
```

Each metadata file is saved as soon as its entry is fetched. A protein whose PDB
and metadata files are both present is skipped without any request; the metadata
of a PDB file without a metadata file is fetched again.

`proteins.csv` is rebuilt at the end of each run, even an interrupted one, from
the metadata files: it has one row for each PDB file in the directory, including
those from previous downloads.

## Use as a library

```python
import lib

ids = lib.read_ids("examples/rcsb_ids.txt")
report = lib.download_all("rcsb", ids, "rcsb_files")
print(report.downloaded, report.skipped, report.failed)
```
