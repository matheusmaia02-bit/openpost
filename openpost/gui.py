"""Desktop workstation. All Tk interactions stay on the main thread."""
from __future__ import annotations

import queue
import sys
import threading
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import __version__, media_tools
from .core import create_project, inventory, write_inventory, media_kind
from .proxies import generate, summary, export_csv
from .ingest import ingest, verify_manifest
from .convert import convert, CANVASES, SQUEEZES
from .nle import pack, verify as verify_nle, STATES

BG, NAV, PANEL = "#12161d", "#0b1016", "#1c232d"
INK, MUTED, MINT = "#f0f5fa", "#a4b2c3", "#66e4c3"
EDGE, FIELD, WARN = "#303b49", "#10161d", "#ffad87"


def size(n):
    if not n:
        return "—"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB":
            return f"{n:.1f} {unit}".replace(".", ",")
        n /= 1000


def main(paths=()):
    root = tk.Tk()
    root.title("OpenPost")
    root.geometry(f"{min(1080, root.winfo_screenwidth())}x{min(770, root.winfo_screenheight()-60)}")
    root.minsize(910, 705)
    root.configure(bg=BG)
    aqua = root.tk.call("tk", "windowingsystem") == "aqua"
    face = "Helvetica Neue" if aqua else "Open Sans"
    def font(px=14, bold=False):
        return (face, -px, "bold" if bold else "normal")
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=font(), background=PANEL, foreground=INK, borderwidth=0)
    style.configure("TFrame", background=PANEL)
    style.configure("TButton", padding=(14, 9), background=EDGE, relief="flat", font=font(13, True))
    style.map("TButton", background=[("disabled", FIELD), ("active", "#405268")],
              foreground=[("disabled", "#8997a7")])
    style.configure("Primary.TButton", background=MINT, foreground=NAV, font=font(14, True), padding=(20, 10))
    style.map("Primary.TButton", background=[("disabled", EDGE), ("active", "#a0f4df")],
              foreground=[("disabled", MUTED), ("!disabled", NAV)])
    style.configure("TEntry", padding=9, fieldbackground=FIELD, foreground=INK, insertcolor=MINT,
                    bordercolor=EDGE, lightcolor=EDGE, darkcolor=EDGE)
    style.map("TEntry", fieldbackground=[("readonly", FIELD)], foreground=[("readonly", INK)])
    style.configure("TCombobox", padding=7, arrowcolor=MINT, bordercolor=EDGE,
                    fieldbackground=FIELD, background=EDGE, lightcolor=EDGE, darkcolor=EDGE)
    style.map("TCombobox", fieldbackground=[("readonly", FIELD)], foreground=[("readonly", INK)],
              selectbackground=[("readonly", FIELD)], selectforeground=[("readonly", INK)])
    style.map("TCheckbutton", background=[("active", PANEL)])
    style.configure("Horizontal.TProgressbar", troughcolor=EDGE, background=MINT,
                    bordercolor=EDGE, lightcolor=MINT, darkcolor=MINT, thickness=6)
    style.configure("Vertical.TScrollbar", troughcolor=FIELD, background=EDGE, arrowcolor=MUTED)
    root.option_add("*TCombobox*Listbox.background", FIELD)
    root.option_add("*TCombobox*Listbox.foreground", INK)

    def label(parent, text="", px=14, color=INK, bold=False, **kwargs):
        bg = PANEL if isinstance(parent, ttk.Frame) else parent.cget("bg")
        return tk.Label(parent, text=text, font=font(px, bold), fg=color, bg=bg,
                        padx=0, pady=0, anchor="w", **kwargs)

    side = tk.Frame(root, bg=NAV, width=206)
    side.pack(side="left", fill="y")
    side.pack_propagate(False)
    logo = tk.Frame(side, bg=NAV)
    logo.pack(fill="x", padx=19, pady=(28, 39))
    mark = tk.Canvas(logo, width=32, height=32, bg=NAV, highlightthickness=0)
    mark.pack(side="left", padx=(0, 10))
    mark.create_polygon(1, 1, 20, 1, 14, 8, 8, 8, 8, 24, 16, 24, 10, 31, 1, 31, fill=MINT)
    mark.create_polygon(31, 31, 13, 31, 19, 24, 24, 24, 24, 8, 16, 8, 22, 1, 31, 1, fill=MINT)
    mark.create_polygon(13, 10, 21, 16, 13, 22, fill=INK)
    label(logo, "OpenPost", 23, bold=True).pack(side="left")
    label(side, "Versão " + __version__, 12, MUTED).pack(side="bottom", anchor="w", padx=25, pady=24)
    frame = tk.Frame(root, bg=BG)
    frame.pack(fill="both", expand=True, padx=28, pady=(24, 22))
    title = label(frame, px=27, bold=True)
    title.pack(anchor="w")
    help_line = label(frame, px=14, color=MUTED)
    help_line.pack(anchor="w", pady=(4, 19))
    messages, buttons, navigation = queue.Queue(), [], {}
    running = False
    reports = []
    selected = []
    def show(page):
        if running:
            return
        for other, (button, heading, tip) in navigation.items():
            active = page is other
            button.configure(bg="#18352f" if active else NAV, fg=MINT if active else MUTED)
            other.pack_forget()
            if active:
                title.configure(text=heading)
                help_line.configure(text=tip)
        page.pack(fill="x", before=activity)
        stats.pack_forget()
        if page is proxies:
            stats.pack(fill="x", before=info)

    def section(name):
        label(side, name, 11, "#8392a5", True).pack(anchor="w", padx=24, pady=(0, 8))
    def panel(name, heading, tip):
        page = ttk.Frame(frame, padding=(21, 15, 21, 19))
        b = tk.Label(side, text=name, anchor="w", font=font(14, True), bg=NAV, fg=MUTED,
                     padx=14, pady=11, cursor="hand2", takefocus=1, highlightthickness=1,
                     highlightbackground=NAV, highlightcolor=MINT)
        b.pack(fill="x", padx=10, pady=1)
        for event in ("<Button-1>", "<Return>", "<space>"):
            b.bind(event, lambda e: show(page))
        navigation[page] = b, heading, tip
        return page

    section("EDIÇÃO")
    proxies = panel("Proxies", "Gerar proxies", "Crie cópias leves para editar e mantenha os originais intactos.")
    convert_tab = panel("Conversão", "Conversão e desqueeze", "Corrija a proporção da imagem e defina o enquadramento.")
    nle_tab = panel("Premiere e Resolve", "Pacote para edição", "Compare originais e proxies e exporte o mapa de vinculação.")
    label(side, "", 18).pack()
    section("ORGANIZAÇÃO")
    ingest_tab = panel("Copiar cartão", "Cópia verificada", "Confira o conteúdo de cada cópia com SHA-256.")
    verify_tab = panel("Verificar cópia", "Verificar cópia", "Compare o destino com o manifesto de uma cópia anterior.")
    scan = panel("Inventário", "Inventário de mídia", "Encontre arquivos idênticos e salve um relatório em CSV ou JSON.")
    project = panel("Criar pastas", "Pastas do projeto", "Organize um novo trabalho em sete pastas.")
    label(side, "", 18).pack()
    prefs = panel("Ajustes", "Ferramentas de vídeo", "Escolha uma instalação para esta sessão ou use a seleção automática.")
    activity = tk.Frame(frame, bg=BG)
    activity.pack(fill="both", expand=True, pady=(21, 0))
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
                if variable is n_bundle:
                    path = str(Path(path) / "OpenPost - NLE")
                variable.set(path)
        btn = ttk.Button(parent, text="Escolher…", command=browse)
        btn.grid(row=row+1, column=1, padx=(8, 0))
        buttons.append(btn)
        parent.columnconfigure(0, weight=1)

    def value(var):
        result = var.get().strip()
        if not result:
            raise ValueError("Selecione todos os caminhos obrigatórios.")
        return result

    def run(job):
        nonlocal running
        if running:
            return
        running = True
        for b in buttons:
            b.configure(state="disabled")
        reports.clear()
        save_report.configure(state="disabled")
        log_view.configure(state="normal")
        log_view.delete("1.0", "end")
        log_view.configure(state="disabled")
        for var in metrics:
            var.set("—")
        state_label.config(fg=MINT)
        timing.set("")
        bar.configure(mode="indeterminate", value=0)
        bar.start(12)
        state.set("Processando…")
        def worker():
            try:
                status = job(lambda message: messages.put(("log", message)))
                messages.put(("done", status or "Concluído"))
            except Exception as exc:
                messages.put(("error", str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def action(parent, text, fn):
        def click():
            try:
                fn()
            except ValueError as exc:
                messagebox.showerror("OpenPost", str(exc), parent=root)
        btn = ttk.Button(parent, text=text, command=click, style="Primary.TButton")
        btn.grid(column=0, sticky="w", pady=(13, 3))
        buttons.append(btn)

    i_src, i_dest, i_mirror, i_manifest = (tk.StringVar() for _ in range(4))
    picker(ingest_tab, "Cartão ou pasta de origem", i_src, 0)
    picker(ingest_tab, "Destino principal", i_dest, 2)
    picker(ingest_tab, "Segunda cópia opcional em outro disco", i_mirror, 4)
    picker(ingest_tab, "Novo manifesto JSON", i_manifest, 6, manifest=True)
    def ingest_action():
        src, dest, report = value(i_src), value(i_dest), value(i_manifest)
        destinations = [dest] + ([i_mirror.get().strip()] if i_mirror.get().strip() else [])
        def task(log):
            result = ingest(src, destinations, report, progress=log)
            states = [s["state"] for f in result["files"] for s in f["status"]]
            log(", ".join(f"{states.count(status)} {status}" for status in ("copied_verified", "already_verified", "failed")))
            log(f"Manifest: {report}")
            if "failed" in states:
                raise RuntimeError("Falha de cópia. Confira o manifesto antes de continuar.")
        run(task)
    action(ingest_tab, "Copiar e verificar", ingest_action)
    v_manifest, v_dest = tk.StringVar(), tk.StringVar()
    picker(verify_tab, "Manifesto da cópia (JSON)", v_manifest, 0, open_manifest=True)
    picker(verify_tab, "Pasta a verificar", v_dest, 2)
    def verify_action():
        report, dest = value(v_manifest), value(v_dest)
        def task(log):
            results = verify_manifest(report, dest, progress=log)
            failed = sum(r["state"] != "verified" for r in results)
            log(f"{len(results) - failed} verified · {failed} require review")
            if failed:
                raise RuntimeError("Alguns arquivos estão ausentes, diferentes ou ilegíveis.")
        run(task)
    action(verify_tab, "Conferir arquivos", verify_action)
    s_src, s_out = tk.StringVar(), tk.StringVar()
    metadata = tk.BooleanVar(value=True)
    picker(scan, "Pasta de mídia", s_src, 0)
    picker(scan, "Novo relatório de inventário", s_out, 2, save=True)
    ttk.Checkbutton(scan, text="Ler codec, resolução, duração e timecode com FFprobe", variable=metadata).grid(row=4, column=0, sticky="w", pady=(12, 0), columnspan=2)
    def scan_action():
        src, out, meta = value(s_src), value(s_out), metadata.get()
        def task(log):
            rows = inventory(src, metadata=meta, progress=log)
            report = write_inventory(rows, out)
            log(f"Relatório: {report}")
            log(f"{len(rows)} clips/assets · {len({r['duplicate_group'] for r in rows if r['duplicate_group']})} duplicate groups · {sum(bool(r['error']) for r in rows)} warnings")
            if any(r["error"] for r in rows):
                return "Inventário com avisos"
        run(task)
    action(scan, "Gerar inventário", scan_action)
    p_src, p_out = tk.StringVar(), tk.StringVar()
    preset, height = tk.StringVar(value="ProRes Proxy"), tk.StringVar(value="720")
    proxies.columnconfigure(0, weight=1)
    source_head = ttk.Frame(proxies)
    source_head.grid(row=0, column=0, sticky="ew", pady=(3, 7))
    label(source_head, "Mídia original", 14, bold=True).pack(side="left")
    current = label(source_head, "Escolha uma pasta ou vídeos individuais", 12, MUTED)
    current.pack(side="right")
    row = ttk.Frame(proxies)
    row.grid(row=1, column=0, sticky="ew")
    ttk.Entry(row, textvariable=p_src, state="readonly").pack(side="left", fill="x", expand=True)
    def select_media(items):
        if running or not items:
            return
        files = [Path(p).expanduser().absolute() for p in items]
        if len(files) == 1 and files[0].is_dir():
            src = files[0]
            folder = True
        elif all(p.is_file() and not p.is_symlink() and media_kind(p) == "video"
                 and p.parent == files[0].parent for p in files):
            src = files[0].parent
            folder = False
        else:
            messagebox.showerror("Seleção inválida", "Escolha uma pasta ou vídeos da mesma pasta.", parent=root)
            return
        show(proxies)
        selected[:] = [] if folder else files
        p_src.set(str(src) if folder else "  ·  ".join(f.name for f in files))
        current.configure(text="Inclui subpastas" if folder else f"{len(files)} {'vídeo' if len(files)==1 else 'vídeos'} em {src.name}"[:45])
        p_out.set(str(src.parent / (src.name + " - Proxies")))

    def browse_source(folder):
        if folder:
            value = filedialog.askdirectory(parent=root)
            if value:
                select_media([value])
        else:
            select_media(filedialog.askopenfilenames(parent=root, title="Selecione os vídeos"))
    for name, folder in (("Arquivos…", False), ("Pasta…", True)):
        b = ttk.Button(row, text=name, command=lambda f=folder: browse_source(f))
        b.pack(side="left", padx=(8, 0))
        buttons.append(b)
    label(proxies, "Destino dos proxies", 14, bold=True).grid(row=2, column=0, sticky="w", pady=(17, 7))
    dest_row = ttk.Frame(proxies)
    dest_row.grid(row=3, column=0, sticky="ew")
    ttk.Entry(dest_row, textvariable=p_out).pack(side="left", fill="x", expand=True)
    def choose_dest():
        target = filedialog.askdirectory(parent=root)
        if target:
            p_out.set(target)
    b = ttk.Button(dest_row, text="Escolher…", command=choose_dest)
    b.pack(side="right", padx=(8, 0))
    buttons.append(b)
    settings = ttk.Frame(proxies)
    settings.grid(row=4, column=0, sticky="ew", pady=(19, 0))
    for text, variable, options, width in (("Formato", preset, ("ProRes Proxy", "H.264"), 16),
                                            ("Altura máxima (px)", height, ("540", "720", "1080"), 8)):
        group = ttk.Frame(settings)
        group.pack(side="left", padx=(0, 17))
        label(group, text, 13, MUTED).pack(anchor="w", pady=(0, 6))
        ttk.Combobox(group, textvariable=variable, values=options, state="readonly", width=width).pack()
    def proxy_action():
        try:
            src = list(selected) or value(p_src)
            out = value(p_out)
        except ValueError:
            messagebox.showinfo("Gerar proxies", "Escolha a origem e a pasta de destino.")
            return
        codec, h = ("prores" if preset.get() == "ProRes Proxy" else "h264"), int(height.get())
        def task(log):
            rows = generate(src, out, preset=codec, height=h, progress=log,
                            on_update=lambda d: messages.put(("progress", d)))
            messages.put(("report", rows))
            total = summary(rows)
            def count(key, word):
                n = total[key]
                return f"{n} {word}" + ("" if n == 1 else "s")
            result = "  ·  ".join([count("created", "criado"), count("skipped", "existente"), count("failed", "falha")])
            if total["failed"]:
                raise RuntimeError(result)
            return result
        run(task)

    b = ttk.Button(settings, text="Gerar proxies", style="Primary.TButton", command=proxy_action)
    b.pack(side="right", anchor="s")
    buttons.append(b)
    if aqua:
        root.createcommand("::tk::mac::OpenDocument", lambda *items: root.after_idle(select_media, items))
        label(proxies, "No Finder, você também pode soltar vídeos sobre o ícone do OpenPost.", 12, MUTED).grid(
            row=5, column=0, sticky="w", pady=(14, 0))
    try:
        root.tk.call("package", "require", "tkdnd")
    except tk.TclError:
        pass
    else:
        def dropped(data):
            select_media(root.tk.splitlist(data))
            return "copy"
        drop = root.register(dropped)
        for widget in (proxies, row, *row.winfo_children()):
            root.tk.call("tkdnd::drop_target", "register", widget._w, "DND_Files")
            root.tk.call("bind", widget._w, "<<Drop:DND_Files>>", drop + " %D")
        current.configure(text="Solte uma pasta ou vídeos aqui")
    if paths:
        root.after_idle(select_media, paths)
    c_src, c_out = tk.StringVar(), tk.StringVar()
    c_squeeze, c_canvas, c_framing = tk.StringVar(value="1.33"), tk.StringVar(value="1080p"), tk.StringVar(value="fit")
    picker(convert_tab, "Vídeo original", c_src, 0, video=True)
    picker(convert_tab, "Novo vídeo (.mov para ProRes ou .mp4 para H.264)", c_out, 2, save_video=True)
    controls = ttk.Frame(convert_tab)
    controls.grid(row=4, column=0, columnspan=2, sticky="w", pady=(12, 0))
    for caption, var, options, width in (("Desqueeze", c_squeeze, SQUEEZES, 6), ("Tela", c_canvas, tuple(CANVASES), 12), ("Enquadramento", c_framing, ("fit", "crop"), 8)):
        ttk.Label(controls, text=caption).pack(side="left", padx=(10, 4))
        ttk.Combobox(controls, textvariable=var, values=options, state="readonly" if var is not c_squeeze else "normal", width=width).pack(side="left")
    ttk.Label(convert_tab, text="Fit mantém a imagem inteira. Crop corta as bordas. Use 1× para vídeos já corrigidos.", wraplength=650).grid(row=5, column=0, columnspan=2, sticky="w", pady=(10, 0))
    def convert_action(preview=False):
        src, out = value(c_src), value(c_out)
        ext = Path(out).suffix.lower()
        if ext not in {".mov", ".mp4"}:
            raise ValueError("Use .mov para ProRes ou .mp4 para H.264.")
        codec = "prores" if ext == ".mov" else "h264"
        squeeze, canvas, framing = c_squeeze.get(), c_canvas.get(), c_framing.get()
        def task(log):
            results = convert(src, out, preset=codec, squeeze=squeeze, canvas=canvas, framing=framing, dry_run=preview, progress=log)
            if any(r["status"] == "failed" for r in results):
                raise RuntimeError("A conversão falhou. Veja a atividade.")
        run(task)
    action(convert_tab, "Prévia das dimensões", lambda: convert_action(True))
    action(convert_tab, "Converter vídeo", convert_action)
    n_src, n_out, n_bundle = (tk.StringVar() for _ in range(3))
    n_preset, n_height = tk.StringVar(value="prores"), tk.StringVar(value="720")
    n_audit = tk.BooleanVar(value=False)
    picker(nle_tab, "Pasta de originais", n_src, 0)
    picker(nle_tab, "Pasta dos proxies", n_out, 2)
    picker(nle_tab, "Destino do novo pacote (selecione a pasta que vai recebê-lo)", n_bundle, 4)
    n_settings = ttk.Frame(nle_tab)
    n_settings.grid(row=6, column=0, columnspan=2, sticky="w", pady=(10, 0))
    ttk.Label(n_settings, text="Codec").pack(side="left")
    ttk.Combobox(n_settings, textvariable=n_preset, values=("prores", "h264"), state="readonly", width=10).pack(side="left", padx=6)
    ttk.Label(n_settings, text="Altura máxima").pack(side="left")
    ttk.Combobox(n_settings, textvariable=n_height, values=("540","720","1080"), state="readonly", width=7).pack(side="left", padx=6)
    ttk.Checkbutton(n_settings, text="Só analisar existentes", variable=n_audit).pack(side="left", padx=6)
    def nle_action():
        src, out, bundle = value(n_src), value(n_out), value(n_bundle)
        codec, h, audit = n_preset.get(), int(n_height.get()), n_audit.get()
        def task(log):
            rows = pack(src, out, bundle, preset=codec, height=h, audit_only=audit, progress=log)
            log(", ".join(f"{sum(r['status'] == x for r in rows)} {x}" for x in STATES))
            log(f"Pacote: {bundle} · Veja EDITOR-GUIDE.md.")
            if any(r["status"] in ("missing", "incompatible", "failed") for r in rows):
                raise RuntimeError("Há arquivos ausentes, incompatíveis ou com erro. Confira o relatório.")
            if any(r["status"] == "review" for r in rows):
                return "Revisão manual necessária"
        run(task)
    action(nle_tab, "Preparar pacote", nle_action)
    def nle_verify_action():
        path = filedialog.askopenfilename(filetypes=[("JSON proxy map", "*.json")])
        if path:
            def task(log):
                rows = verify_nle(path, log)
                if not rows or any(r["status"] != "verified" for r in rows):
                    raise RuntimeError("Não há pares elegíveis ou a verificação falhou. Confira a atividade.")
                log(f"{len(rows)} eligible pairs verified.")
            run(task)
    action(nle_tab, "Conferir mapa de proxies", nle_verify_action)
    pr = tk.StringVar()
    picker(project, "Pasta principal do projeto", pr, 0)
    ttk.Label(project, text="Os arquivos existentes permanecem no lugar.", wraplength=510).grid(row=2, column=0, columnspan=2, sticky="w", pady=12)
    def project_action():
        dest = value(pr)
        run(lambda log: log(f"Pastas criadas: {create_project(dest)}"))
    action(project, "Criar estrutura", project_action)
    engine = tk.StringVar()
    def set_engine(mode=None):
        try:
            if mode == "manual":
                filename = filedialog.askopenfilename(parent=root, title="Selecione o executável ffmpeg")
                if not filename:
                    return
                media_tools.choose(Path(filename).parent)
            elif mode == "auto":
                media_tools.choose()
            ff = media_tools.tool("ffmpeg")
            fp = media_tools.tool("ffprobe")
            engine.set(f"FFmpeg {media_tools.version(ff)}   ·   {ff}\nFFprobe {media_tools.version(fp)}   ·   {fp}")
        except (ValueError, RuntimeError) as e:
            engine.set(str(e))
    label(prefs, textvariable=engine, wraplength=620, justify="left").pack(anchor="w", pady=10)
    for caption, mode in (("Detectar automaticamente", "auto"), ("Escolher FFmpeg…", "manual")):
        b = ttk.Button(prefs, text=caption, command=lambda m=mode: set_engine(m))
        b.pack(anchor="w", pady=5)
        buttons.append(b)
    def save_csv():
        filename = filedialog.asksaveasfilename(parent=root, defaultextension=".csv",
                                               filetypes=[("CSV", "*.csv")], initialfile="OpenPost.csv")
        if filename:
            try:
                export_csv(reports, filename)
                append(f"CSV salvo em {filename}")
            except FileExistsError:
                messagebox.showerror("Relatório", "Esse arquivo já existe. Escolha outro nome.")
            except OSError as e:
                messagebox.showerror("Relatório", str(e))
    top = tk.Frame(activity, bg=BG)
    top.pack(fill="x")
    state = tk.StringVar(value="Pronto")
    timing = tk.StringVar()
    state_label = label(top, px=14, color=MINT, bold=True, textvariable=state)
    state_label.pack(side="left")
    label(top, px=13, color=MUTED, textvariable=timing).pack(side="right")
    bar = ttk.Progressbar(activity, mode="determinate", maximum=100)
    bar.pack(fill="x", pady=(10, 17))
    stats = tk.Frame(activity, bg=PANEL)
    metrics = []
    for i, caption in enumerate(("Originais", "Proxies", "Redução", "Tempo total")):
        stats.columnconfigure(i, weight=1, uniform="metrics")
        var = tk.StringVar(value="—")
        metrics.append(var)
        col = tk.Frame(stats, bg=PANEL)
        col.grid(row=0, column=i, sticky="ew", padx=18, pady=11)
        label(col, caption, 12, MUTED).pack(anchor="w")
        label(col, px=21, color=MINT if i == 2 else INK, bold=True, textvariable=var).pack(anchor="w")
    info = tk.Frame(activity, bg=BG)
    info.pack(fill="x", pady=(14, 7))
    label(info, "Atividade", 15, bold=True).pack(side="left")
    save_report = ttk.Button(info, text="Exportar CSV…", state="disabled", command=save_csv)
    save_report.pack(side="right")
    log_wrap = tk.Frame(activity, bg=FIELD)
    log_wrap.pack(fill="both", expand=True)
    log_view = tk.Text(log_wrap, height=4, bg=FIELD, fg="#c8d5e2", relief="flat", highlightthickness=0,
                       font=("Menlo" if aqua else "DejaVu Sans Mono", -12), padx=14, pady=11,
                       spacing1=2, spacing3=2, wrap="word", state="disabled")
    scrollbar = ttk.Scrollbar(log_wrap, command=log_view.yview)
    log_view.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    log_view.pack(fill="both", expand=True)
    log_view.tag_configure("bad", foreground=WARN)
    log_view.tag_configure("ok", foreground=MINT)
    def append(msg):
        msg = msg.replace("CREATED: ", "Criado · ").replace("SKIPPED: ", "Já existe · ").replace("FAILED: ", "Falha · ")
        tag = "bad" if msg.startswith("Falha") else "ok" if msg.startswith("Criado") else ""
        log_view.configure(state="normal")
        log_view.insert("end", msg + "\n", tag)
        log_view.see("end")
        log_view.configure(state="disabled")
    def poll():
        nonlocal running
        for _ in range(150):
            try:
                kind, msg = messages.get_nowait()
            except queue.Empty:
                break
            if kind == "progress":
                if str(bar["mode"]) == "indeterminate":
                    bar.stop()
                    bar.configure(mode="determinate")
                bar["value"] = msg["percent"]
                state.set(f"Vídeo {msg['index']} de {msg['total']}   ·   {int(msg['percent'])}%")
                eta = msg["remaining"]
                timing.set("   ·   ".join(filter(None, (msg["speed"],
                    f"~{eta:.0f} s neste vídeo" if eta is not None else "", f"{msg['elapsed']:.1f} s decorridos"))))
            elif kind == "report":
                reports[:] = msg
                data = summary(msg)
                saved = data["reduction_pct"]
                values = [size(data["source_bytes"]), size(data["output_bytes"]),
                          f"{saved:.1f}%".replace(".", ",") if saved is not None else "—",
                          f"{data['seconds']:.2f} s".replace(".", ",")]
                for var, text in zip(metrics, values):
                    var.set(text)
                save_report.configure(state="normal")
                set_engine()
            elif kind == "log":
                append(msg)
            else:
                running = False
                bar.stop()
                bar.configure(mode="determinate", value=100 if kind=="done" else 0)
                timing.set("")
                state.set(msg if len(msg) < 68 and "\n" not in msg else "Confira a atividade")
                state_label.config(fg=WARN if kind=="error" else MINT)
                append(msg)
                for b in buttons:
                    b.configure(state="normal")
        root.after(90, poll)

    def close():
        if running:
            messagebox.showinfo("Processando", "Aguarde a operação terminar antes de fechar.", parent=root)
        else:
            root.destroy()
    root.protocol("WM_DELETE_WINDOW", close)
    if aqua:
        root.createcommand("::tk::mac::Quit", close)
    show(proxies)
    set_engine()
    append(engine.get().splitlines()[0])
    root.after(90, poll)
    root.mainloop()


if __name__ == "__main__":
    main()
