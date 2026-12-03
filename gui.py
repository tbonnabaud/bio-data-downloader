#!/usr/bin/env python3
"""Graphical interface (tkinter) for bio-data-downloader."""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import lib

APP_TITLE = "Bio Data Downloader"
EXAMPLES_DIR = Path(__file__).resolve().parent / "examples"

# Data type name -> ids of the sources (lib.SOURCES) that provide it.
DATA_TYPES = {"Protein Data Bank": ["alphafold", "rcsb"]}


def example_file(source_id: str) -> Path:
    return EXAMPLES_DIR / f"{source_id}_ids.txt"


def open_in_file_manager(path: Path) -> None:
    if sys.platform.startswith("win"):
        os.startfile(path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


class App(ttk.Frame):
    def __init__(self, master: tk.Tk) -> None:
        super().__init__(master, padding=12)
        self.master = master
        self.events: queue.Queue[tuple] = queue.Queue()
        self.cancel_event: threading.Event | None = None
        self.worker: threading.Thread | None = None
        self.output_chosen_by_user = False
        self.last_output: Path | None = None

        self.data_type = tk.StringVar(value=next(iter(DATA_TYPES)))
        self.source_name = tk.StringVar()
        self.output_dir = tk.StringVar()
        self.jobs = tk.IntVar(value=8)
        self.overwrite = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value="Enter identifiers, then click Download.")

        self._build()
        self._on_data_type_changed()
        self.grid(sticky="nsew")
        master.columnconfigure(0, weight=1)
        master.rowconfigure(0, weight=1)

    # ------------------------------------------------------------------ UI

    def _build(self) -> None:
        self.columnconfigure(0, weight=1)

        ttk.Label(
            self, text="🧬 Bio Data Downloader ⬇️", font=("TkDefaultFont", 16, "bold")
        ).grid(row=0, column=0, sticky="w", pady=(0, 10))

        # Data type / source selectors
        selectors = ttk.Frame(self)
        selectors.grid(row=1, column=0, sticky="ew")
        selectors.columnconfigure((1, 3), weight=1)
        ttk.Label(selectors, text="Data type:").grid(row=0, column=0, padx=(0, 6))
        type_box = ttk.Combobox(
            selectors,
            textvariable=self.data_type,
            values=list(DATA_TYPES),
            state="readonly",
        )
        type_box.grid(row=0, column=1, sticky="ew", padx=(0, 12))
        type_box.bind("<<ComboboxSelected>>", lambda _e: self._on_data_type_changed())
        ttk.Label(selectors, text="Data source:").grid(row=0, column=2, padx=(0, 6))
        self.source_box = ttk.Combobox(
            selectors, textvariable=self.source_name, state="readonly"
        )
        self.source_box.grid(row=0, column=3, sticky="ew")
        self.source_box.bind(
            "<<ComboboxSelected>>", lambda _e: self._on_source_changed()
        )

        # Identifiers
        self.form = ttk.LabelFrame(self, padding=8)
        self.form.grid(row=2, column=0, sticky="nsew", pady=10)
        self.form.columnconfigure(0, weight=1)
        self.form.rowconfigure(1, weight=1)
        self.rowconfigure(2, weight=1)

        ttk.Label(
            self.form, text="Enter IDs (one per line; commas and spaces also accepted):"
        ).grid(row=0, column=0, columnspan=2, sticky="w")
        self.ids_text = tk.Text(self.form, height=10, width=60, wrap="word", undo=True)
        self.ids_text.grid(row=1, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(self.form, command=self.ids_text.yview)
        scroll.grid(row=1, column=1, sticky="ns")
        self.ids_text.configure(yscrollcommand=scroll.set)
        self.ids_text.bind("<<Modified>>", self._on_ids_modified)

        ids_buttons = ttk.Frame(self.form)
        ids_buttons.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        ttk.Button(
            ids_buttons, text="Load from file…", command=self._load_ids_file
        ).pack(side="left")
        self.example_button = ttk.Button(
            ids_buttons, text="Load example", command=self._load_example
        )
        self.example_button.pack(side="left", padx=6)
        ttk.Button(
            ids_buttons,
            text="Clear",
            command=lambda: self.ids_text.delete("1.0", "end"),
        ).pack(side="left")
        self.count_label = ttk.Label(ids_buttons, text="0 ID")
        self.count_label.pack(side="right")

        # Output and options
        options = ttk.Frame(self)
        options.grid(row=3, column=0, sticky="ew")
        options.columnconfigure(1, weight=1)
        ttk.Label(options, text="Output folder:").grid(
            row=0, column=0, sticky="w", padx=(0, 6)
        )
        out_entry = ttk.Entry(options, textvariable=self.output_dir)
        out_entry.grid(row=0, column=1, sticky="ew")
        out_entry.bind("<Key>", lambda _e: setattr(self, "output_chosen_by_user", True))
        ttk.Button(options, text="Browse…", command=self._choose_output).grid(
            row=0, column=2, padx=(6, 0)
        )

        more = ttk.Frame(options)
        more.grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))
        ttk.Label(more, text="Parallel downloads:").pack(side="left")
        ttk.Spinbox(more, from_=1, to=32, width=4, textvariable=self.jobs).pack(
            side="left", padx=(6, 18)
        )
        ttk.Checkbutton(
            more, text="Overwrite existing files", variable=self.overwrite
        ).pack(side="left")

        # Action buttons
        actions = ttk.Frame(self)
        actions.grid(row=4, column=0, sticky="ew", pady=10)
        actions.columnconfigure(0, weight=1)
        self.download_button = ttk.Button(actions, text="Download", command=self._start)
        self.download_button.grid(row=0, column=0, sticky="ew")
        self.cancel_button = ttk.Button(
            actions, text="Cancel", command=self._cancel, state="disabled"
        )
        self.cancel_button.grid(row=0, column=1, padx=(6, 0))
        self.open_button = ttk.Button(
            actions, text="Open folder", command=self._open_output, state="disabled"
        )
        self.open_button.grid(row=0, column=2, padx=(6, 0))

        # Progress and log
        self.progress = ttk.Progressbar(self, mode="determinate")
        self.progress.grid(row=5, column=0, sticky="ew")
        ttk.Label(self, textvariable=self.status).grid(
            row=6, column=0, sticky="w", pady=(4, 4)
        )

        log_frame = ttk.Frame(self)
        log_frame.grid(row=7, column=0, sticky="nsew")
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        self.rowconfigure(7, weight=1)
        self.log = tk.Text(log_frame, height=8, state="disabled", wrap="none")
        self.log.grid(row=0, column=0, sticky="nsew")
        log_scroll = ttk.Scrollbar(log_frame, command=self.log.yview)
        log_scroll.grid(row=0, column=1, sticky="ns")
        self.log.configure(yscrollcommand=log_scroll.set)
        self.log.tag_configure("error", foreground="#a71f1f")
        self.log.tag_configure("skipped", foreground="#777777")
        self.log.tag_configure("summary", font=("TkDefaultFont", 10, "bold"))

        self._update_download_state()

    # ------------------------------------------------------------- helpers

    @property
    def source_id(self) -> str:
        names = {s.name: s.id for s in lib.SOURCES.values()}
        return names[self.source_name.get()]

    def _ids(self):
        return lib.parse_ids(self.ids_text.get("1.0", "end"))

    def _running(self) -> bool:
        return self.worker is not None and self.worker.is_alive()

    def _log(self, text: str, tag: str | None = None) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n", tag or ())
        self.log.see("end")
        self.log.configure(state="disabled")

    def _update_download_state(self) -> None:
        count = len(self._ids())
        self.count_label.configure(text=f"{count} ID" + ("s" if count > 1 else ""))
        enabled = count > 0 and not self._running()
        self.download_button.configure(state="normal" if enabled else "disabled")

    # -------------------------------------------------------------- events

    def _on_data_type_changed(self) -> None:
        sources = [lib.SOURCES[s].name for s in DATA_TYPES[self.data_type.get()]]
        self.source_box.configure(values=sources)
        if self.source_name.get() not in sources:
            self.source_name.set(sources[0])
        self._on_source_changed()

    def _on_source_changed(self) -> None:
        source = lib.SOURCES[self.source_id]
        self.form.configure(text=f" {self.data_type.get()} files from {source.name} ")
        if not self.output_chosen_by_user:
            self.output_dir.set(str(Path.cwd() / f"{source.id}_pdb_files"))
        has_example = example_file(source.id).is_file()
        self.example_button.configure(state="normal" if has_example else "disabled")

    def _on_ids_modified(self, _event=None) -> None:
        if self.ids_text.edit_modified():
            self._update_download_state()
            self.ids_text.edit_modified(False)

    def _set_ids_from_file(self, path: Path) -> None:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            messagebox.showerror(APP_TITLE, f"Cannot read {path}:\n{error}")
            return
        self.ids_text.delete("1.0", "end")
        self.ids_text.insert("1.0", "\n".join(lib.parse_ids(text)))

    def _load_ids_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Open a list of identifiers",
            initialdir=EXAMPLES_DIR if EXAMPLES_DIR.is_dir() else None,
            filetypes=[("Text files", "*.txt"), ("All files", "*")],
        )
        if path:
            self._set_ids_from_file(Path(path))

    def _load_example(self) -> None:
        self._set_ids_from_file(example_file(self.source_id))

    def _choose_output(self) -> None:
        path = filedialog.askdirectory(
            title="Choose the output folder", initialdir=Path.cwd()
        )
        if path:
            self.output_dir.set(path)
            self.output_chosen_by_user = True

    def _open_output(self) -> None:
        if self.last_output and self.last_output.is_dir():
            try:
                open_in_file_manager(self.last_output)
            except OSError as error:
                messagebox.showerror(
                    APP_TITLE, f"Cannot open {self.last_output}:\n{error}"
                )

    # ------------------------------------------------------------ download

    def _start(self) -> None:
        ids = self._ids()
        if not ids:
            return
        out = self.output_dir.get().strip()
        if not out:
            messagebox.showerror(APP_TITLE, "Choose an output folder.")
            return
        try:
            jobs = max(1, int(self.jobs.get()))
        except (tk.TclError, ValueError):
            messagebox.showerror(APP_TITLE, "Parallel downloads must be a number.")
            return

        self.last_output = Path(out).expanduser()
        out_dir = self.last_output
        source_id = self.source_id
        skip_existing = not self.overwrite.get()
        cancel_event = self.cancel_event = threading.Event()

        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")
        self.progress.configure(maximum=len(ids), value=0)
        self.status.set(
            f"Downloading {len(ids)} file(s) from {lib.SOURCES[source_id].name}…"
        )
        self.download_button.configure(state="disabled")
        self.cancel_button.configure(state="normal")
        self.open_button.configure(state="disabled")

        def on_progress(done, total, item_id, error, skipped):
            self.events.put(("progress", done, total, item_id, error, skipped))

        # The worker thread must not touch any Tk object: it only uses the
        # values captured above and talks to the UI through self.events.
        def run():
            try:
                report = lib.download_all(
                    source_id,
                    ids,
                    out_dir,
                    workers=jobs,
                    skip_existing=skip_existing,
                    on_progress=on_progress,
                    cancel=cancel_event,
                )
            except Exception as error:  # noqa: BLE001 - the UI must always be told the worker ended
                self.events.put(("fatal", str(error)))
            else:
                self.events.put(("done", report, len(ids)))

        self.worker = threading.Thread(target=run, daemon=True)
        self.worker.start()
        self.after(100, self._poll)

    def _cancel(self) -> None:
        if self.cancel_event:
            self.cancel_event.set()
            self.cancel_button.configure(state="disabled")
            self.status.set("Cancelling: waiting for the downloads in progress…")

    def _poll(self) -> None:
        finished = False
        while True:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break
            kind = event[0]
            if kind == "progress":
                _, done, total, item_id, error, skipped = event
                self.progress.configure(value=done)
                if not self.cancel_event.is_set():
                    self.status.set(f"{done}/{total} processed")
                if error:
                    self._log(f"{item_id}: ERROR {error}", "error")
                elif skipped:
                    self._log(f"{item_id}: skipped (already exists)", "skipped")
                else:
                    self._log(f"{item_id}: ok")
            elif kind == "done":
                _, report, total = event
                self._finish(report, total)
                finished = True
            elif kind == "fatal":
                self._log(f"ERROR: {event[1]}", "error")
                self.status.set("Download failed.")
                messagebox.showerror(APP_TITLE, event[1])
                finished = True
        if finished:
            self.cancel_button.configure(state="disabled")
            self.worker = None
            self._update_download_state()
        else:
            self.after(100, self._poll)

    def _finish(self, report: lib.DownloadReport, total: int) -> None:
        parts = [
            f"{len(report.downloaded)} downloaded",
            f"{len(report.skipped)} skipped",
        ]
        parts.append(f"{len(report.failed)} failed")
        if report.cancelled:
            parts.append(f"{len(report.cancelled)} cancelled")
        summary = "Done: " + ", ".join(parts) + "."
        self._log(summary, "summary")
        self.status.set(summary)
        if self.last_output and self.last_output.is_dir():
            self.open_button.configure(state="normal")
        if report.failed:
            messagebox.showwarning(
                APP_TITLE,
                f"{len(report.failed)} of {total} identifier(s) failed. See the log for details.",
            )

    def on_close(self) -> None:
        if self._running():
            if not messagebox.askokcancel(
                APP_TITLE, "A download is in progress. Stop it and quit?"
            ):
                return
            self.cancel_event.set()
        self.master.destroy()


def main() -> None:
    root = tk.Tk()
    root.title(APP_TITLE)
    root.minsize(560, 560)
    app = App(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    root.mainloop()


if __name__ == "__main__":
    main()
