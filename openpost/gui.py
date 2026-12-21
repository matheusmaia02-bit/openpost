"""Optional Tk desktop interface; all media processing stays on the local machine."""
from __future__ import annotations

import queue
import threading
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .core import create_project, inventory, write_inventory
from .proxies import generate
from .ingest import ingest, verify_manifest
from .convert import convert, CANVASES, SQUEEZES
from .nle import pack, verify as verify_nle, STATES


def main():
    root = tk.Tk()
    root.title("OpenPost · Media preparation")
    root.geometry("900x740")
    root.minsize(760, 640)
    root.configure(bg="#20242b")
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=("Arial", 11), background="#20242b", foreground="#e8edf2")
    style.configure("TFrame", background="#20242b")
    style.configure("TNotebook", background="#20242b", borderwidth=0)
    style.configure("TNotebook.Tab", padding=(9, 10), background="#333b45")
    style.map("TNotebook.Tab", background=[("selected", "#145c64")], foreground=[("selected", "#ffffff")])
    style.configure("TButton", padding=(12, 7), background="#32434e")
    style.map("TButton", background=[("active", "#187880"), ("disabled", "#353b42")])
    style.configure("TEntry", fieldbackground="#ffffff", foreground="#14191f")
    style.configure("TCombobox", fieldbackground="#ffffff", foreground="#14191f")
    style.configure("Title.TLabel", font=("Arial", 23, "bold"))
    style.configure("Sub.TLabel", foreground="#b6c1cb")
    frame = ttk.Frame(root, padding=20)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="OpenPost", style="Title.TLabel").pack(anchor="w")
    ttk.Label(frame, text="Local-first tools for editorial preparation", style="Sub.TLabel").pack(anchor="w", pady=(3, 20))
    tabs = ttk.Notebook(frame)
    tabs.pack(fill="x")
    scan, proxies, project, ingest_tab, verify_tab, convert_tab, nle_tab = (ttk.Frame(tabs, padding=16) for _ in range(7))
    tabs.add(ingest_tab, text="Ingest")
    tabs.add(scan, text="Inventory")
    tabs.add(proxies, text="Proxies")
    tabs.add(convert_tab, text="Convert / Desqueeze")
    tabs.add(project, text="Folders")
    tabs.add(verify_tab, text="Verify copy")
    tabs.add(nle_tab, text="NLE package")
    messages = queue.Queue()
    buttons = []
    running = False

    def picker(parent, label, variable, row, save=False, manifest=False, open_manifest=False, video=False, save_video=False):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=(9, 4), columnspan=2)
        ttk.Entry(parent, textvariable=variable).grid(row=row+1, column=0, sticky="ew")
        def browse():
            if video:
                path = filedialog.askopenfilename(filetypes=[("Video files", "*.mov *.mp4 *.mxf *.mkv *.avi *.mts *.webm"), ("All files", "*")])
            elif save_video:
                path = filedialog.asksaveasfilename(defaultextension=".mov", filetypes=[("ProRes MOV", "*.mov"), ("H.264 MP4", "*.mp4")])
            elif open_manifest:
                path = filedialog.askopenfilename(filetypes=[("JSON manifest", "*.json")])
            elif manifest:
                path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON manifest", "*.json")])
            elif save:
                path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV report", "*.csv"), ("JSON report", "*.json")])
            else:
                path = filedialog.askdirectory()
            if path:
                variable.set(path)
        btn = ttk.Button(parent, text="Browse…", command=browse)
        btn.grid(row=row+1, column=1, padx=(8, 0))
        buttons.append(btn)
        parent.columnconfigure(0, weight=1)

    def value(var):
        result = var.get().strip()
        if not result:
            raise ValueError("Select every required path.")
        return result

    def run(job):
        nonlocal running
        if running:
            return
        running = True
        for b in buttons:
            b.configure(state="disabled")
        bar.start(12)
        state.set("Working locally…")
        def worker():
            try:
                job(lambda message: messages.put(("log", message)))
                messages.put(("done", "Finished. Review the activity log."))
            except Exception as exc:
                messages.put(("error", str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def action(parent, text, fn):
        def click():
            try:
                fn()
            except ValueError as exc:
                messagebox.showerror("OpenPost", str(exc), parent=root)
        btn = ttk.Button(parent, text=text, command=click)
        btn.grid(column=0, sticky="w", pady=(13, 3))
        buttons.append(btn)

    i_src, i_dest, i_mirror, i_manifest = (tk.StringVar() for _ in range(4))
    picker(ingest_tab, "Source card or media folder", i_src, 0)
    picker(ingest_tab, "Primary destination", i_dest, 2)
    picker(ingest_tab, "Optional mirror (use a separate physical disk)", i_mirror, 4)
    picker(ingest_tab, "New JSON audit manifest", i_manifest, 6, manifest=True)
    def ingest_action():
        src, dest, report = value(i_src), value(i_dest), value(i_manifest)
        destinations = [dest] + ([i_mirror.get().strip()] if i_mirror.get().strip() else [])
        def task(log):
            result = ingest(src, destinations, report, progress=log)
            states = [s["state"] for f in result["files"] for s in f["status"]]
            log(", ".join(f"{states.count(status)} {status}" for status in ("copied_verified", "already_verified", "failed")))
            log(f"Manifest: {report}")
            if "failed" in states:
                raise RuntimeError("Some copies failed; inspect the manifest before proceeding.")
        run(task)
    action(ingest_tab, "Copy and verify media", ingest_action)
    v_manifest, v_dest = tk.StringVar(), tk.StringVar()
    picker(verify_tab, "Existing ingest manifest", v_manifest, 0, open_manifest=True)
    picker(verify_tab, "Folder to verify", v_dest, 2)
    def verify_action():
        report, dest = value(v_manifest), value(v_dest)
        def task(log):
            results = verify_manifest(report, dest, progress=log)
            failed = sum(r["state"] != "verified" for r in results)
            log(f"{len(results) - failed} verified · {failed} require review")
            if failed:
                raise RuntimeError("Verification found missing, mismatched or unreadable files.")
        run(task)
    action(verify_tab, "Verify against manifest", verify_action)
    s_src, s_out = tk.StringVar(), tk.StringVar()
    metadata = tk.BooleanVar(value=True)
    picker(scan, "Source media folder", s_src, 0)
    picker(scan, "New inventory report", s_out, 2, save=True)
    ttk.Checkbutton(scan, text="Extract codec, resolution, duration and timecode (FFprobe)", variable=metadata).grid(row=4, column=0, sticky="w", pady=(12, 0), columnspan=2)
    def scan_action():
        src, out, meta = value(s_src), value(s_out), metadata.get()
        def task(log):
            rows = inventory(src, metadata=meta, progress=log)
            report = write_inventory(rows, out)
            log(f"Report: {report}")
            log(f"{len(rows)} clips/assets · {len({r['duplicate_group'] for r in rows if r['duplicate_group']})} duplicate groups · {sum(bool(r['error']) for r in rows)} warnings")
        run(task)
    action(scan, "Generate inventory", scan_action)
    p_src, p_out = tk.StringVar(), tk.StringVar()
    preset, height = tk.StringVar(value="prores"), tk.StringVar(value="720")
    picker(proxies, "Source media folder", p_src, 0)
    picker(proxies, "Separate proxy output folder", p_out, 2)
    settings = ttk.Frame(proxies)
    settings.grid(row=4, column=0, columnspan=2, sticky="w", pady=(12, 0))
    ttk.Label(settings, text="Codec").pack(side="left", padx=(0, 5))
    ttk.Combobox(settings, textvariable=preset, values=("prores", "h264"), state="readonly", width=10).pack(side="left")
    ttk.Label(settings, text="Max height").pack(side="left", padx=(15, 5))
    ttk.Combobox(settings, textvariable=height, values=("540", "720", "1080"), state="readonly", width=7).pack(side="left")
    def proxy_action():
        src, out, codec, h = value(p_src), value(p_out), preset.get(), int(height.get())
        def task(log):
            results = generate(src, out, preset=codec, height=h, progress=log)
            log(", ".join(f"{sum(r['status'] == x for r in results)} {x}" for x in ("created", "skipped", "failed")))
        run(task)
    action(proxies, "Generate proxies", proxy_action)
    c_src, c_out = tk.StringVar(), tk.StringVar()
    c_squeeze, c_canvas, c_framing = tk.StringVar(value="1.33"), tk.StringVar(value="1080p"), tk.StringVar(value="fit")
    picker(convert_tab, "Source video", c_src, 0, video=True)
    picker(convert_tab, "New output video (.mov ProRes or .mp4 H.264)", c_out, 2, save_video=True)
    controls = ttk.Frame(convert_tab)
    controls.grid(row=4, column=0, columnspan=2, sticky="w", pady=(12, 0))
    for label, var, options, width in (("Desqueeze", c_squeeze, SQUEEZES, 6), ("Canvas", c_canvas, tuple(CANVASES), 12), ("Framing", c_framing, ("fit", "crop"), 8)):
        ttk.Label(controls, text=label).pack(side="left", padx=(10, 4))
        ttk.Combobox(controls, textvariable=var, values=options, state="readonly" if var is not c_squeeze else "normal", width=width).pack(side="left")
    ttk.Label(convert_tab, text="Fit preserves the whole image; crop may discard edges. Use 1× if the source is already desqueezed.", wraplength=650).grid(row=5, column=0, columnspan=2, sticky="w", pady=(10, 0))
    def convert_action(preview=False):
        src, out = value(c_src), value(c_out)
        ext = Path(out).suffix.lower()
        if ext not in {".mov", ".mp4"}:
            raise ValueError("Use .mov for ProRes or .mp4 for H.264.")
        codec = "prores" if ext == ".mov" else "h264"
        squeeze, canvas, framing = c_squeeze.get(), c_canvas.get(), c_framing.get()
        def task(log):
            results = convert(src, out, preset=codec, squeeze=squeeze, canvas=canvas, framing=framing, dry_run=preview, progress=log)
            if any(r["status"] == "failed" for r in results):
                raise RuntimeError("Conversion failed. See activity log.")
        run(task)
    action(convert_tab, "Preview geometry (no files written)", lambda: convert_action(True))
    action(convert_tab, "Convert video", convert_action)
    n_src, n_out, n_bundle = (tk.StringVar() for _ in range(3))
    n_preset, n_height = tk.StringVar(value="prores"), tk.StringVar(value="720")
    n_audit = tk.BooleanVar(value=False)
    picker(nle_tab, "Original media folder", n_src, 0)
    picker(nle_tab, "Separate proxy folder", n_out, 2)
    picker(nle_tab, "New handoff bundle path (must not exist)", n_bundle, 4)
    n_settings = ttk.Frame(nle_tab)
    n_settings.grid(row=6, column=0, columnspan=2, sticky="w", pady=(10, 0))
    ttk.Label(n_settings, text="Codec").pack(side="left")
    ttk.Combobox(n_settings, textvariable=n_preset, values=("prores", "h264"), state="readonly", width=10).pack(side="left", padx=6)
    ttk.Label(n_settings, text="Max height").pack(side="left")
    ttk.Combobox(n_settings, textvariable=n_height, values=("540","720","1080"), state="readonly", width=7).pack(side="left", padx=6)
    ttk.Checkbutton(n_settings, text="Audit existing only", variable=n_audit).pack(side="left", padx=6)
    def nle_action():
        src, out, bundle = value(n_src), value(n_out), value(n_bundle)
        codec, h, audit = n_preset.get(), int(n_height.get()), n_audit.get()
        def task(log):
            rows = pack(src, out, bundle, preset=codec, height=h, audit_only=audit, progress=log)
            log(", ".join(f"{sum(r['status'] == x for r in rows)} {x}" for x in STATES))
            log(f"Bundle: {bundle}; see EDITOR-GUIDE.md. Review non-eligible pairs manually.")
        run(task)
    action(nle_tab, "Prepare editor handoff", nle_action)
    def nle_verify_action():
        path = filedialog.askopenfilename(filetypes=[("JSON proxy map", "*.json")])
        if path:
            def task(log):
                rows = verify_nle(path, log)
                if not rows or any(r["status"] != "verified" for r in rows):
                    raise RuntimeError("No eligible pairs or verification failed. Review the log.")
                log(f"{len(rows)} eligible pairs verified.")
            run(task)
    action(nle_tab, "Verify existing proxy map", nle_verify_action)
    pr = tk.StringVar()
    picker(project, "Project root (existing folder or new path)", pr, 0)
    ttk.Label(project, text="Creates seven standard folders without moving media or deleting files.", wraplength=510).grid(row=2, column=0, columnspan=2, sticky="w", pady=12)
    def project_action():
        dest = value(pr)
        run(lambda log: log(f"Project folders ready: {create_project(dest)}"))
    action(project, "Create project folders", project_action)
    status_row = ttk.Frame(frame)
    status_row.pack(fill="x", pady=(18, 7))
    state = tk.StringVar(value="Ready")
    ttk.Label(status_row, textvariable=state).pack(side="left")
    bar = ttk.Progressbar(status_row, mode="indeterminate", length=115)
    bar.pack(side="right")
    log_wrap = ttk.Frame(frame)
    log_wrap.pack(fill="both", expand=True)
    log_view = tk.Text(log_wrap, height=8, bg="#14191f", fg="#cbd5df", insertbackground="white", relief="flat", font=("Menlo" if root.tk.call("tk", "windowingsystem") == "aqua" else "Courier", 10), padx=10, pady=10, wrap="word", state="disabled")
    scrollbar = ttk.Scrollbar(log_wrap, command=log_view.yview)
    log_view.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    log_view.pack(side="left", fill="both", expand=True)
    def append(msg):
        log_view.configure(state="normal")
        log_view.insert("end", msg + "\n")
        log_view.see("end")
        log_view.configure(state="disabled")
    def poll():
        nonlocal running
        while True:
            try:
                kind, message = messages.get_nowait()
            except queue.Empty:
                break
            append(message)
            if kind != "log":
                running = False
                bar.stop()
                state.set("Error" if kind == "error" else "Finished")
                for b in buttons:
                    b.configure(state="normal")
        root.after(100, poll)
    def close():
        if running:
            messagebox.showinfo("Processing", "Wait for the current operation to finish before closing.", parent=root)
        else:
            root.destroy()
    root.protocol("WM_DELETE_WINDOW", close)
    root.after(100, poll)
    root.mainloop()


if __name__ == "__main__":
    main()
