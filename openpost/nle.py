"""Conservative proxy pairing, compatibility audit and editor handoff."""
from __future__ import annotations

import csv
import json
import subprocess
from fractions import Fraction
from pathlib import Path

from .core import directory, sha256, tool
from .proxies import generate, proxy_jobs
from .nle_helpers import write_helpers

KIND = "openpost-proxy-map"
STATES = ("eligible", "review", "incompatible", "missing", "failed")


def _number(value):
    try:
        return Fraction(str(value))
    except (ValueError, ZeroDivisionError):
        return None


def metadata(path):
    data = json.loads(subprocess.run(
        [tool("ffprobe"), "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        capture_output=True, text=True, check=True, timeout=60).stdout)
    streams = data.get("streams", [])
    videos = [s for s in streams if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")]
    if len(videos) != 1:
        raise ValueError("Exactly one real video stream is required")
    v = videos[0]
    tags = {k.lower(): x for k, x in data.get("format", {}).get("tags", {}).items()}
    for s in streams:
        for k, x in s.get("tags", {}).items():
            tags.setdefault(k.lower(), x)
    sar = _number(str(v.get("sample_aspect_ratio", "")).replace(":", "/"))
    aspect = v["width"] * sar / v["height"] if sar and v.get("height") and v.get("width") else None
    return {
        "fps": v.get("avg_frame_rate"), "nominal_fps": v.get("r_frame_rate"),
        "frames": v.get("nb_frames"), "duration": v.get("duration"),
        "timecode": tags.get("timecode"), "display_aspect": str(aspect) if aspect else None,
        "codec": v.get("codec_name"), "width": v.get("width"), "height": v.get("height"),
        "field_order": v.get("field_order"), "transfer": v.get("color_transfer"),
        "rotation": any(s.get("rotation", 0) for s in v.get("side_data_list", [])) or bool(v.get("tags", {}).get("rotate")),
        "audio": [{k: s.get(k) for k in ("channels", "channel_layout", "sample_rate")} for s in streams if s.get("codec_type") == "audio"],
    }


def compare(source, proxy):
    """Technical checks, not a proof of visual correspondence or NLE support."""
    errors, review = [], []
    for key in ("fps", "frames"):
        a, b = _number(source[key]), _number(proxy[key])
        if not a or not b:
            review.append(f"Missing {key}")
        elif a != b:
            errors.append(f"Different {key}")
    fps = _number(source["fps"])
    a, b = _number(source["duration"]), _number(proxy["duration"])
    if not a or not b or not fps:
        review.append("Missing video duration or frame rate")
    elif abs(a - b) > 1 / fps:
        errors.append("Video duration differs by more than one frame")
    if source["timecode"] != proxy["timecode"]:
        errors.append("Different or lost timecode")
    elif not source["timecode"]:
        review.append("No source timecode recorded")
    a, b = _number(source["display_aspect"]), _number(proxy["display_aspect"])
    if not a or not b:
        review.append("Unknown display aspect ratio")
    elif abs(a / b - 1) > Fraction(1, 100):
        errors.append("Display aspect ratio differs")
    if len(source["audio"]) != len(proxy["audio"]):
        errors.append("Different audio track count")
    for a, b in zip(source["audio"], proxy["audio"]):
        for key in ("channels", "sample_rate"):
            if not a[key] or not b[key]:
                review.append(f"Missing audio {key}")
            elif a[key] != b[key]:
                errors.append(f"Different audio {key}")
        if a["channel_layout"] and b["channel_layout"]:
            if a["channel_layout"] != b["channel_layout"]:
                errors.append("Different audio channel layout")
        elif max(a["channels"] or 0, b["channels"] or 0) > 2:
            review.append("Unknown multichannel layout")
    for m in (source, proxy):
        if m["rotation"] or m["field_order"] not in ("progressive", None, "unknown"):
            review.append("Rotated or interlaced media requires manual review")
        if m["transfer"] in ("smpte2084", "arib-std-b67"):
            review.append("HDR color interpretation requires manual review")
        if _number(m["fps"]) != _number(m["nominal_fps"]):
            review.append("Possible variable frame rate")
    return list(dict.fromkeys(errors)), list(dict.fromkeys(review))


def fingerprint(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Not a regular media file: {path}")
    before = path.stat()
    digest = sha256(path)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns, before.st_ino) != (after.st_size, after.st_mtime_ns, after.st_ino):
        raise ValueError(f"File changed during hashing: {path}")
    return {"bytes": after.st_size, "sha256": digest}


def pack(source, output, bundle, *, preset="prores", height=720, audit_only=False, progress=print):
    root = directory(source)
    dest, bundle = (Path(p).expanduser().resolve() for p in (output, bundle))
    for p in (root, dest):
        if bundle == p or bundle in p.parents or p in bundle.parents:
            raise ValueError("Bundle must be a separate, non-nested folder")
    jobs = proxy_jobs(root, dest, preset)
    if not jobs:
        raise ValueError("No video files found")
    tool("ffprobe")
    if not audit_only:
        tool("ffmpeg")
    if height not in (540, 720, 1080):
        raise ValueError("Invalid proxy height")
    bundle.mkdir(parents=True, exist_ok=False)
    snapshots, failures = {}, {}
    for src, _ in jobs:
        try:
            snapshots[src] = fingerprint(src)
        except (OSError, ValueError) as exc:
            failures[src] = str(exc)
    produced = {} if audit_only else {r["source"]: r for r in generate(root, dest, preset=preset, height=height, progress=progress)}
    rows = []
    for src, target in jobs:
        row = {"source": str(src), "proxy": str(target), "status": "failed", "reasons": [], "source_fingerprint": None, "proxy_fingerprint": None}
        result = produced.get(str(src), {})
        try:
            if src in failures:
                raise ValueError(failures[src])
            if result.get("status") == "failed":
                raise ValueError(result["error"])
            if not target.exists():
                row.update(status="missing", reasons=["Proxy file does not exist"])
            else:
                if dest not in target.resolve().parents:
                    raise ValueError("Proxy path escapes output folder")
                row["source_fingerprint"] = fingerprint(src)
                row["proxy_fingerprint"] = fingerprint(target)
                if snapshots[src] != row["source_fingerprint"]:
                    raise ValueError("Source changed during proxy generation")
                row["source_metadata"], row["proxy_metadata"] = metadata(src), metadata(target)
                if fingerprint(src) != row["source_fingerprint"] or fingerprint(target) != row["proxy_fingerprint"]:
                    raise ValueError("Media changed during technical audit")
                errors, review = compare(row["source_metadata"], row["proxy_metadata"])
                if result.get("status") != "created":
                    review.append("Existing proxy: provenance not established by this run")
                row.update(status="incompatible" if errors else "review" if review else "eligible", reasons=errors + review)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            row.update(status="failed", reasons=[str(exc)])
        rows.append(row)
        progress(f"{row['status'].upper()}: {src.name} — {'; '.join(row['reasons']) or 'technical checks passed'}")
    manifest = {"kind": KIND, "schema": 1, "preset": preset, "rows": rows}
    with (bundle / "proxy-map.json").open("x", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    with (bundle / "proxy-map.csv").open("x", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(("source", "proxy", "status", "reasons"))
        def cell(s):
            return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) or s.startswith(("\t", "\r", "\n")) else s
        for row in rows:
            w.writerow([cell(row["source"]), cell(row["proxy"]), row["status"], cell("; ".join(row["reasons"]))])
    write_helpers(bundle)
    return rows


def verify(path, progress=print):
    manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    if manifest.get("kind") != KIND or manifest.get("schema") != 1 or not isinstance(manifest.get("rows"), list):
        raise ValueError("Unsupported proxy-map format")
    results = []
    for row in manifest["rows"]:
        if row.get("status") != "eligible":
            continue
        try:
            for key in ("source", "proxy"):
                if not Path(row[key]).is_absolute() or fingerprint(row[key]) != row[key + "_fingerprint"]:
                    raise ValueError(f"{key} does not match recorded fingerprint")
            result = {"source": row["source"], "status": "verified"}
        except (OSError, KeyError, TypeError, ValueError) as exc:
            result = {"source": row.get("source", "?"), "status": "failed", "error": str(exc)}
        results.append(result)
        progress(f"{result['status'].upper()}: {result['source']} {result.get('error', '')}")
    return results
