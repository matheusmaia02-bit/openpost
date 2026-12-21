"""Generate opt-in, experimental editor adapters; no network access."""
import json
from pathlib import Path

RESOLVE = r'''"""Experimental: run in Resolve's Python environment, preview by default."""
import argparse
import hashlib
import json
from pathlib import Path


def fingerprint(path):
    p = Path(path)
    if not p.is_absolute() or p.is_symlink() or not p.is_file():
        raise ValueError("Not a regular absolute path")
    before = p.stat()
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    after = p.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError("File changed")
    return {"bytes": after.st_size, "sha256": h.hexdigest()}


def clips(folder):
    yield from folder.GetClipList() or []
    for child in folder.GetSubFolderList() or []:
        yield from clips(child)


def run(resolve, manifest, apply=False, project_name=None):
    data = json.loads(Path(manifest).read_text(encoding="utf-8"))
    if data.get("kind") != "openpost-proxy-map" or data.get("schema") != 1:
        raise ValueError("Unsupported manifest")
    rows = {}
    for row in data["rows"]:
        if row["status"] == "eligible":
            if row["source"] in rows:
                raise ValueError("Duplicate source path")
            rows[row["source"]] = row
    project = resolve.GetProjectManager().GetCurrentProject()
    if not project:
        raise RuntimeError("No open project")
    name = project.GetName()
    if apply and project_name != name:
        raise ValueError("Pass --project-name with the exact open project name")
    print("Project:", name, "|", "APPLY" if apply else "PREVIEW")
    for clip in clips(project.GetMediaPool().GetRootFolder()):
        props = clip.GetClipProperty() or {}
        path = props.get("File Path")
        if path not in rows:
            continue
        row = rows[path]
        try:
            # Property availability varies by Resolve release. Fail closed.
            if props.get("Proxy Media Path") != "":
                print("SKIP: existing or unknown proxy state:", path)
                continue
            if any(fingerprint(row[k]) != row[k + "_fingerprint"] for k in ("source", "proxy")):
                print("SKIP: changed media:", path)
                continue
            if not apply:
                print("READY:", path, "->", row["proxy"])
            else:
                fresh = clip.GetClipProperty() or {}
                if fresh.get("File Path") != path or fresh.get("Proxy Media Path") != "":
                    print("SKIP: clip changed:", path)
                elif clip.LinkProxyMedia(row["proxy"]):
                    print("LINKED:", path)
                else:
                    print("FAILED:", path)
        except (OSError, ValueError, KeyError, TypeError) as e:
            print("SKIP:", path, e)
    print("No project save requested. Review playback and toggle proxies manually.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--project-name")
    a = p.parse_args()
    import DaVinciResolveScript as dvr
    resolve = dvr.scriptapp("Resolve")
    if not resolve:
        raise RuntimeError("Resolve scripting connection unavailable")
    run(resolve, a.manifest, a.apply, a.project_name)
'''

HTML = '''<!doctype html>
<html><head><meta charset="utf-8"><title>OpenPost Proxy Map</title></head>
<body>
<h2>OpenPost · Proxy Map</h2>
<p>Experimental panel. Use a duplicate project and run nle-verify first.
Only exact path matches without an existing proxy are considered.
Check the results manually. Attachment may not be undoable.</p>
<button id="load">Choose proxy-map.json / preview</button>
<p id="status">No manifest loaded.</p>
<div id="results"></div>
<label><input type="checkbox" id="consent"> I verified the files and am using a project copy.</label>
<button id="apply" disabled>Attach eligible proxies</button>
<script src="index.js"></script></body></html>
'''

JS = r'''"use strict";
const ppro = require("premierepro");
const { entrypoints, storage } = require("uxp");
const byId = id => document.getElementById(id);
let active = null, busy = false, ready = [];
function log(value) {
    const p = document.createElement("p");
    p.textContent = String(value);
    byId("results").appendChild(p);
}
function sync() {
    byId("load").disabled = busy;
    byId("apply").disabled = busy || !ready.length || !byId("consent").checked;
}
function absolute(path) {
    return typeof path === "string" && (/^\//.test(path) || /^[A-Za-z]:[\\/]/.test(path));
}
async function available(clip, row) {
    return (await clip.getMediaFilePath()) === row.source &&
        await clip.canProxy() && !(await clip.hasProxy()) &&
        !(await clip.isOffline()) && !(await clip.isSequence()) &&
        !(await clip.isMergedClip()) && !(await clip.isMulticamClip());
}
async function walk(folder, rows) {
    for (const item of await folder.getItems()) {
        let child = null;
        try { child = await ppro.FolderItem.cast(item); } catch (_) {}
        if (child) {
            let children = false;
            try { children = Array.isArray(await child.getItems()); } catch (_) {}
            if (children) { await walk(child, rows); continue; }
        }
        try {
            const clip = await ppro.ClipProjectItem.cast(item);
            if (!clip) continue;
            const row = rows.get(await clip.getMediaFilePath());
            if (!row) continue;
            if (await available(clip, row)) {
                ready.push({clip, row});
                log("READY: " + row.source + " -> " + row.proxy);
            } else log("SKIP (ineligible or already linked): " + row.source);
        } catch (e) { log("Skipped item: " + String(e)); }
    }
}
async function preview() {
    if (busy) return;
    busy = true; ready = []; active = null; byId("consent").checked = false;
    byId("results").textContent = ""; sync();
    try {
        const file = await storage.localFileSystem.getFileForOpening({types:["json"]});
        if (!file) return;
        const data = JSON.parse(await file.read());
        if (data.kind !== "openpost-proxy-map" || data.schema !== 1 || !Array.isArray(data.rows))
            throw Error("Unsupported manifest");
        const rows = new Map();
        for (const row of data.rows) {
            if (row.status !== "eligible") continue;
            if (!absolute(row.source) || !absolute(row.proxy) || rows.has(row.source))
                throw Error("Invalid or duplicate path");
            rows.set(row.source, row);
        }
        active = await ppro.Project.getActiveProject();
        if (!active) throw Error("No active project");
        await walk(await active.getRootItem(), rows);
        byId("status").textContent = ready.length + " potential matches; review before attaching.";
    } catch (e) { ready = []; active = null; byId("status").textContent = String(e); }
    finally { busy = false; sync(); }
}
async function apply() {
    if (busy || !ready.length || !byId("consent").checked) return;
    busy = true; sync();
    try {
        // Object identity may vary by host build. Fail closed if unconfirmed.
        if (await ppro.Project.getActiveProject() !== active)
            throw Error("Cannot confirm the original project is still active. Preview again.");
        for (const {clip, row} of ready) {
            try {
                if (await available(clip, row)) {
                    const ok = await clip.attachProxy(row.proxy, false, false);
                    log((ok ? "LINKED: " : "FAILED: ") + row.source);
                } else log("SKIP: " + row.source);
            } catch (e) { log("FAILED: " + row.source + " — " + String(e)); }
        }
        byId("status").textContent = "Finished. Review each result; project not explicitly saved.";
    } catch (e) { byId("status").textContent = String(e); }
    finally { ready = []; active = null; byId("consent").checked = false; busy = false; sync(); }
}
entrypoints.setup({panels:{openpostProxy:{show(){ sync(); }}}});
byId("load").addEventListener("click", preview);
byId("apply").addEventListener("click", apply);
byId("consent").addEventListener("change", sync);
'''

GUIDE = """# OpenPost · Experimental editor handoff

Your proxy-map.json and proxy-map.csv contain private absolute local paths.
Do not share them publicly. Eligible means newly encoded in this run,
source/proxy fingerprints recorded and selected metadata checks passed;
it does not certify visual matching, color, constant frame rate or editor compatibility.
Review other statuses manually. Existing proxies are never auto-eligible.
Run `python3 -m openpost nle-verify "/path/to/proxy-map.json"` immediately
before linking. Keep originals untouched and work in a duplicate project.
If paths move, regenerate a bundle or link manually; no basename guessing.

## Manual workflow (recommended)

Open the CSV, match each full source path to its full proxy path in the
editor's own linking dialog, and confirm start/end frames, sync, timecode,
audio layout, aspect and color. No need to install an adapter.

## Premiere Pro (experimental, UXP 25.6+)

Use Adobe's UXP Developer Tool to load the premiere-uxp/manifest.json
as a development plugin (developer mode may be required). Open the panel,
choose proxy-map.json, preview, and explicitly confirm before attaching.
Existing proxies and unsupported items are skipped. The panel cannot
independently hash media; use nle-verify immediately beforehand. It does
not explicitly save the project. Adobe's attach operation may not be undoable.
Some host versions may not return stable project object identity; the
panel refuses to attach in that case and manual linking is the fallback.
See https://developer.adobe.com/premiere-pro/uxp/

## DaVinci Resolve (experimental)

Read the local Resolve Developer/Scripting README for your installed version
and supported scripting environment. Requires the official DaVinciResolveScript
module and a running Resolve project. From that environment:

    python resolve_attach.py /path/to/proxy-map.json
    python resolve_attach.py /path/to/proxy-map.json --apply --project-name "Exact project name"

Preview is default; apply requires the exact project name. Unknown or existing
proxy state is skipped; a version that does not expose an empty Proxy Media Path
property must use manual linking. The script rechecks hashes before attachment,
does not unlink existing proxies or explicitly save the project.

Both adapters are prototypes, not certified integrations. They have not
been exercised inside installed Premiere Pro or Resolve. Test on copies.
"""


def write_helpers(bundle: Path):
    plugin = bundle / "premiere-uxp"
    plugin.mkdir()
    manifest = {
        "manifestVersion": 5, "id": "org.openpost.proxy-map", "name": "OpenPost Proxy Map",
        "version": "0.4.0", "main": "index.html",
        "host": {"app": "premierepro", "minVersion": "25.6.0"},
        "requiredPermissions": {"localFileSystem": "request"},
        "entrypoints": [{"type": "panel", "id": "openpostProxy", "label": {"default": "OpenPost Proxy Map"},
                         "minimumSize": {"width": 300, "height": 300},
                         "preferredDockedSize": {"width": 400, "height": 550}}],
    }
    for path, content in ((plugin / "manifest.json", json.dumps(manifest, indent=2)),
                          (plugin / "index.html", HTML), (plugin / "index.js", JS),
                          (bundle / "resolve_attach.py", RESOLVE), (bundle / "EDITOR-GUIDE.md", GUIDE)):
        with path.open("x", encoding="utf-8") as f:
            f.write(content)
