#!/usr/bin/env python3
"""Graphical interface (tkinter) for bio-data-downloader."""

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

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


# Colour palette (light theme, teal accent).
BG = "#f3f5f7"
CARD = "#ffffff"
BORDER = "#d9dee4"
TEXT = "#1f2933"
MUTED = "#677585"
ACCENT = "#0f766e"
ACCENT_HOVER = "#115e59"
ACCENT_PRESSED = "#134e4a"
ACCENT_SOFT = "#d5f2ee"
DISABLED_BG = "#e7ebef"
DISABLED_FG = "#9aa5b1"
ERROR = "#b42318"
SUCCESS = "#067647"

PREFERRED_FONTS = (
    "Inter",
    "Segoe UI",
    "SF Pro Text",
    "Helvetica Neue",
    "Cantarell",
    "Noto Sans",
    "Ubuntu",
    "DejaVu Sans",
)


def setup_style(root: tk.Tk) -> None:
    """Configure a flat, modern ttk theme built on top of 'clam'."""
    families = set(tkfont.families(root))
    family = next((f for f in PREFERRED_FONTS if f in families), None)
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
        font = tkfont.nametofont(name)
        if family:
            font.configure(family=family)
        font.configure(size=10)
    tkfont.nametofont("TkFixedFont").configure(size=10)
    base = tkfont.nametofont("TkDefaultFont").actual()["family"]

    root.configure(background=BG)
    root.option_add("*TCombobox*Listbox.background", CARD)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
    root.option_add("*TCombobox*Listbox.selectForeground", "white")
    root.option_add("*TCombobox*Listbox.font", "TkDefaultFont")

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(
        ".",
        background=BG,
        foreground=TEXT,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
        troughcolor=DISABLED_BG,
        focuscolor=ACCENT,
        selectbackground=ACCENT,
        selectforeground="white",
        fieldbackground=CARD,
        font="TkDefaultFont",
    )
    style.map(".", foreground=[("disabled", DISABLED_FG)])

    # Frames and labels
    style.configure("Card.TFrame", background=CARD, relief="solid", borderwidth=1)
    style.configure("Card.TLabel", background=CARD)
    style.configure("CardTitle.TLabel", background=CARD, font=(base, 11, "bold"))
    style.configure("CardMuted.TLabel", background=CARD, foreground=MUTED)
    style.configure("Title.TLabel", font=(base, 18, "bold"))
    style.configure("Subtitle.TLabel", foreground=MUTED)
    style.configure("Status.TLabel", foreground=MUTED)
    style.configure(
        "Badge.TLabel",
        background=ACCENT_SOFT,
        foreground=ACCENT_PRESSED,
        padding=(8, 2),
        font=(base, 9, "bold"),
    )

    # Buttons
    style.configure(
        "TButton", background=CARD, padding=(12, 5), relief="solid", borderwidth=1
    )
    style.map(
        "TButton",
        background=[
            ("disabled", DISABLED_BG),
            ("pressed", "#e3e8ed"),
            ("active", "#eef1f4"),
        ],
        bordercolor=[("focus", ACCENT)],
        lightcolor=[("focus", ACCENT)],
        darkcolor=[("focus", ACCENT)],
    )
    style.configure(
        "Accent.TButton",
        background=ACCENT,
        foreground="white",
        bordercolor=ACCENT,
        lightcolor=ACCENT,
        darkcolor=ACCENT,
        padding=(16, 8),
        font=(base, 10, "bold"),
    )
    style.map(
        "Accent.TButton",
        background=[
            ("disabled", DISABLED_BG),
            ("pressed", ACCENT_PRESSED),
            ("active", ACCENT_HOVER),
        ],
        foreground=[("disabled", DISABLED_FG)],
        bordercolor=[("disabled", DISABLED_BG), ("focus", ACCENT_PRESSED)],
        lightcolor=[
            ("disabled", DISABLED_BG),
            ("pressed", ACCENT_PRESSED),
            ("active", ACCENT_HOVER),
        ],
        darkcolor=[
            ("disabled", DISABLED_BG),
            ("pressed", ACCENT_PRESSED),
            ("active", ACCENT_HOVER),
        ],
    )

    # Inputs
    field = {
        "padding": (8, 5),
        "arrowcolor": MUTED,
        "background": CARD,
        "insertcolor": TEXT,
    }
    for name in ("TEntry", "TCombobox", "TSpinbox"):
        style.configure(name, **field)
        style.map(
            name,
            fieldbackground=[("readonly", CARD), ("disabled", DISABLED_BG)],
            bordercolor=[("focus", ACCENT)],
            lightcolor=[("focus", ACCENT)],
            darkcolor=[("focus", ACCENT)],
            selectbackground=[("readonly", CARD)],
            selectforeground=[("readonly", TEXT)],
        )
    style.configure(
        "TCheckbutton",
        background=CARD,
        indicatorbackground=CARD,
        indicatorforeground="white",
        indicatormargin=(0, 0, 6, 0),
    )
    style.map(
        "TCheckbutton",
        background=[("active", CARD)],
        indicatorbackground=[("selected", ACCENT), ("pressed", ACCENT_SOFT)],
    )

    # Progress bar and scrollbars
    style.configure(
        "Accent.Horizontal.TProgressbar",
        background=ACCENT,
        troughcolor=DISABLED_BG,
        bordercolor=DISABLED_BG,
        lightcolor=ACCENT,
        darkcolor=ACCENT,
        thickness=8,
    )
    for orient in ("Vertical", "Horizontal"):
        style.configure(
            f"{orient}.TScrollbar",
            background="#cfd6dd",
            troughcolor=CARD,
            bordercolor=CARD,
            lightcolor="#cfd6dd",
            darkcolor="#cfd6dd",
            arrowcolor=MUTED,
            gripcount=0,
            arrowsize=12,
        )
        style.map(f"{orient}.TScrollbar", background=[("active", "#b3bec9")])


def style_text(widget: tk.Text, *, mono: bool = False) -> None:
    """Make a classic tk.Text widget match the ttk theme."""
    widget.configure(
        background=CARD,
        foreground=TEXT,
        insertbackground=TEXT,
        selectbackground=ACCENT_SOFT,
        selectforeground=TEXT,
        relief="flat",
        borderwidth=0,
        highlightthickness=1,
        highlightbackground=BORDER,
        highlightcolor=ACCENT,
        padx=8,
        pady=6,
        font="TkFixedFont" if mono else "TkTextFont",
    )


class App(ttk.Frame):
    def __init__(self, master: tk.Tk) -> None:
        super().__init__(master, padding=(18, 16))
        self.master = master
        self.events: queue.Queue[tuple] = queue.Queue()
        self.cancel_event: threading.Event | None = None
        self.worker: threading.Thread | None = None
        self.output_chosen_by_user = False
        self.current_source_id: str | None = None
        self.last_output: Path | None = None

        self.data_type = tk.StringVar(value=next(iter(DATA_TYPES)))
        self.source_name = tk.StringVar()
        self.output_dir = tk.StringVar()
        self.delay = tk.DoubleVar(value=lib.MIN_INTERVAL)
        self.overwrite = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value="Enter identifiers, then click Download.")

        self._build()
        self._on_data_type_changed()
        self.grid(sticky="nsew")
        master.columnconfigure(0, weight=1)
        master.rowconfigure(0, weight=1)

    # ------------------------------------------------------------------ UI

    def _card(self, row: int, title: str = "", *, expand: bool = False):
        """A white bordered panel with a bold title; returns (panel, title label)."""
        card = ttk.Frame(self, style="Card.TFrame", padding=(14, 10, 14, 14))
        card.grid(row=row, column=0, sticky="nsew", pady=(0, 10))
        card.columnconfigure(0, weight=1)
        if expand:
            self.rowconfigure(row, weight=1)
        heading = ttk.Label(card, text=title, style="CardTitle.TLabel")
        heading.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))
        return card, heading

    def _build(self) -> None:
        self.columnconfigure(0, weight=1)

        # Header
        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        ttk.Label(header, text="🧬 Bio Data Downloader", style="Title.TLabel").pack(
            anchor="w"
        )
        ttk.Label(
            header,
            text="Batch-download structure files from public databases.",
            style="Subtitle.TLabel",
        ).pack(anchor="w")

        # Data type / source selectors
        selectors, _ = self._card(1, "Source")
        selectors.columnconfigure((0, 1), weight=1, uniform="sel")
        ttk.Label(selectors, text="Data type", style="CardMuted.TLabel").grid(
            row=1, column=0, sticky="w", padx=(0, 12)
        )
        ttk.Label(selectors, text="Data source", style="CardMuted.TLabel").grid(
            row=1, column=1, sticky="w"
        )
        type_box = ttk.Combobox(
            selectors,
            textvariable=self.data_type,
            values=list(DATA_TYPES),
            state="readonly",
        )
        type_box.grid(row=2, column=0, sticky="ew", padx=(0, 12), pady=(2, 0))
        type_box.bind("<<ComboboxSelected>>", lambda _e: self._on_data_type_changed())
        self.source_box = ttk.Combobox(
            selectors, textvariable=self.source_name, state="readonly"
        )
        self.source_box.grid(row=2, column=1, sticky="ew", pady=(2, 0))
        self.source_box.bind(
            "<<ComboboxSelected>>", lambda _e: self._on_source_changed()
        )

        # Identifiers
        self.form, self.form_title = self._card(2, expand=True)
        self.form.rowconfigure(2, weight=1)
        self.count_label = ttk.Label(self.form, text="0 ID", style="Badge.TLabel")
        self.count_label.grid(row=0, column=1, sticky="e", pady=(0, 8))
        ttk.Label(
            self.form,
            text="One identifier per line — commas and spaces also accepted.",
            style="CardMuted.TLabel",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 6))
        self.ids_text = tk.Text(self.form, height=6, width=60, wrap="word", undo=True)
        style_text(self.ids_text, mono=True)
        self.ids_text.grid(row=2, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(self.form, command=self.ids_text.yview)
        scroll.grid(row=2, column=1, sticky="ns", padx=(4, 0))
        self.ids_text.configure(yscrollcommand=scroll.set)
        self.ids_text.bind("<<Modified>>", self._on_ids_modified)

        ids_buttons = ttk.Frame(self.form, style="Card.TFrame", borderwidth=0)
        ids_buttons.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        ttk.Button(
            ids_buttons, text="📂 Load from file…", command=self._load_ids_file
        ).pack(side="left")
        self.example_button = ttk.Button(
            ids_buttons, text="✨ Load example", command=self._load_example
        )
        self.example_button.pack(side="left", padx=6)
        ttk.Button(
            ids_buttons,
            text="Clear",
            command=lambda: self.ids_text.delete("1.0", "end"),
        ).pack(side="right")

        # Output and options
        options, _ = self._card(3, "Output")
        options.columnconfigure(0, weight=1)
        out_entry = ttk.Entry(options, textvariable=self.output_dir)
        out_entry.grid(row=1, column=0, sticky="ew")
        out_entry.bind("<Key>", lambda _e: setattr(self, "output_chosen_by_user", True))
        ttk.Button(options, text="Browse…", command=self._choose_output).grid(
            row=1, column=1, padx=(6, 0)
        )

        more = ttk.Frame(options, style="Card.TFrame", borderwidth=0)
        more.grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Label(more, text="Delay between requests (s)", style="Card.TLabel").pack(
            side="left"
        )
        ttk.Spinbox(
            more,
            from_=0,
            to=10,
            increment=0.1,
            format="%.1f",
            width=5,
            textvariable=self.delay,
        ).pack(side="left", padx=(8, 24))
        ttk.Checkbutton(
            more, text="Overwrite existing files", variable=self.overwrite
        ).pack(side="left")

        # Action buttons
        actions = ttk.Frame(self)
        actions.grid(row=4, column=0, sticky="ew", pady=(0, 12))
        actions.columnconfigure(0, weight=1)
        self.download_button = ttk.Button(
            actions, text="⬇  Download", command=self._start, style="Accent.TButton"
        )
        self.download_button.grid(row=0, column=0, sticky="ew")
        self.cancel_button = ttk.Button(
            actions, text="Cancel", command=self._cancel, state="disabled"
        )
        self.cancel_button.grid(row=0, column=1, sticky="ns", padx=(8, 0))
        self.open_button = ttk.Button(
            actions, text="Open folder", command=self._open_output, state="disabled"
        )
        self.open_button.grid(row=0, column=2, sticky="ns", padx=(8, 0))

        # Progress and log
        log_card, _ = self._card(5, "Activity", expand=True)
        log_card.rowconfigure(3, weight=1)
        self.progress = ttk.Progressbar(
            log_card, mode="determinate", style="Accent.Horizontal.TProgressbar"
        )
        self.progress.grid(row=1, column=0, columnspan=2, sticky="ew")
        ttk.Label(log_card, textvariable=self.status, style="CardMuted.TLabel").grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(6, 8)
        )
        self.log = tk.Text(log_card, height=6, state="disabled", wrap="none")
        style_text(self.log, mono=True)
        self.log.configure(background="#f8fafb")
        self.log.grid(row=3, column=0, sticky="nsew")
        log_scroll = ttk.Scrollbar(log_card, command=self.log.yview)
        log_scroll.grid(row=3, column=1, sticky="ns", padx=(4, 0))
        self.log.configure(yscrollcommand=log_scroll.set)
        self.log.tag_configure("ok", foreground=SUCCESS)
        self.log.tag_configure("error", foreground=ERROR)
        self.log.tag_configure("skipped", foreground=MUTED)
        self.log.tag_configure("wait", foreground=MUTED)
        bold = tkfont.nametofont("TkFixedFont").actual()
        self.log.tag_configure(
            "summary", font=(bold["family"], bold["size"], "bold"), spacing1=4
        )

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
        if self.current_source_id not in (None, source.id):
            self.ids_text.delete("1.0", "end")
        self.current_source_id = source.id
        self.form_title.configure(
            text=f"{self.data_type.get()} files from {source.name}"
        )
        if not self.output_chosen_by_user:
            self.output_dir.set(str(Path.cwd() / "output" / f"{source.id}_pdb_files"))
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
            delay = float(self.delay.get())
        except (tk.TclError, ValueError):
            delay = -1.0
        if not delay >= 0:
            messagebox.showerror(
                APP_TITLE, "The delay between requests must be a number, 0 or more."
            )
            return

        self.last_output = Path(out).expanduser()
        out_dir = self.last_output
        source_id = self.source_id
        source_name = lib.SOURCES[source_id].name
        skip_existing = not self.overwrite.get()
        cancel_event = self.cancel_event = threading.Event()

        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")
        self.progress.configure(maximum=len(ids), value=0)
        self.status.set("Checking existing files…")
        self.download_button.configure(state="disabled")
        self.cancel_button.configure(state="normal")
        self.open_button.configure(state="disabled")

        def on_start(total, skipped):
            self.events.put(("start", total, skipped, source_name))

        def on_progress(done, total, item_id, error, skipped):
            self.events.put(("progress", done, total, item_id, error, skipped))

        def on_wait(seconds, reason):
            self.events.put(("wait", seconds, reason))

        # The worker thread must not touch any Tk object: it only uses the
        # values captured above and talks to the UI through self.events.
        def run():
            try:
                report = lib.download_all(
                    source_id,
                    ids,
                    out_dir,
                    min_interval=delay,
                    skip_existing=skip_existing,
                    on_start=on_start,
                    on_progress=on_progress,
                    on_wait=on_wait,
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
            if kind == "start":
                _, total, skipped, source_name = event
                # With nothing to download, show a full bar.
                self.progress.configure(maximum=total or 1, value=0 if total else 1)
                if skipped:
                    self._log(f"{skipped} file(s) already present, skipped.", "skipped")
                if total and not self.cancel_event.is_set():
                    self.status.set(f"Downloading {total} file(s) from {source_name}…")
            elif kind == "progress":
                _, done, total, item_id, error, skipped = event
                self.progress.configure(value=done)
                if not self.cancel_event.is_set():
                    self.status.set(f"{done}/{total} processed")
                if error:
                    self._log(f"{item_id}: ERROR {error}", "error")
                elif skipped:
                    self._log(f"{item_id}: skipped (already exists)", "skipped")
                else:
                    self._log(f"{item_id}: ok", "ok")
            elif kind == "wait":
                _, seconds, reason = event
                self._log(f"Waiting {seconds:.1f} s before retrying: {reason}", "wait")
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
        duration = lib.format_duration(report.elapsed)
        summary = f"Done in {duration}: " + ", ".join(parts) + "."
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
    setup_style(root)
    root.update_idletasks()
    root.minsize(root.winfo_reqwidth(), root.winfo_reqheight())
    app = App(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    root.mainloop()


if __name__ == "__main__":
    main()
