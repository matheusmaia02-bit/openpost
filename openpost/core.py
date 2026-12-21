"""Media discovery, metadata, exact duplicate detection and safe project setup."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path
from typing import Callable

VIDEO = {".mp4", ".mov", ".mxf", ".mkv", ".avi", ".mts", ".m2ts", ".webm", ".r3d", ".braw"}
AUDIO = {".wav", ".aif", ".aiff", ".mp3", ".m4a", ".flac", ".aac"}
IMAGE = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".dng", ".exr", ".heic", ".arw", ".cr2", ".nef"}
FOLDERS = ("01_Footage", "02_Audio", "03_Proxies", "04_Project_Files", "05_Graphics", "06_Exports", "07_Documents")
FIELDS = ("path", "kind", "size_bytes", "duration_seconds", "width", "height", "fps", "video_codec", "audio_codec", "timecode", "sha256", "duplicate_group", "error")


def directory(path: str | Path) -> Path:
    root = Path(path).expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"Not a directory: {root}")
    return root


def media_kind(path: Path) -> str | None:
    ext = path.suffix.lower()
    return "video" if ext in VIDEO else "audio" if ext in AUDIO else "image" if ext in IMAGE else None


def discover(root: Path, *, videos_only: bool = False) -> list[Path]:
    """Return regular media files; do not follow symbolic links or hidden directories."""
    def fail(exc: OSError) -> None:
        raise exc
    found = []
    for parent, dirs, files in os.walk(root, followlinks=False, onerror=fail):
        base = Path(parent)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not (base / d).is_symlink())
        for name in sorted(files):
            path = base / name
            kind = media_kind(path)
            if not name.startswith(".") and not path.is_symlink() and path.is_file() and kind and (not videos_only or kind == "video"):
                found.append(path)
    return sorted(found, key=lambda p: p.relative_to(root).as_posix())


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def tool(name: str) -> str:
    result = shutil.which(name)
    if not result:
        raise RuntimeError(f"{name} was not found on PATH. Install FFmpeg or use scan without metadata.")
    return result


def probe(path: Path) -> dict:
    result = subprocess.run(
        [tool("ffprobe"), "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
        capture_output=True, text=True, check=True, timeout=60,
    )
    data = json.loads(result.stdout)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")), {})
    audio = next((s for s in streams if s.get("codec_type") == "audio"), {})
    fmt = data.get("format", {})
    tags = {k.lower(): v for k, v in fmt.get("tags", {}).items()}
    for stream in streams:
        for key, value in stream.get("tags", {}).items():
            tags.setdefault(key.lower(), value)
    fps = video.get("avg_frame_rate") or video.get("r_frame_rate", "")
    return {
        "duration_seconds": fmt.get("duration", ""), "width": video.get("width", ""),
        "height": video.get("height", ""), "fps": "" if fps in ("0/0", "0/1") else fps,
        "video_codec": video.get("codec_name", ""), "audio_codec": audio.get("codec_name", ""),
        "timecode": tags.get("timecode", ""),
    }


def inventory(source: str | Path, *, metadata: bool = False, progress: Callable[[str], None] = lambda _: None) -> list[dict]:
    root = directory(source)
    if metadata:
        tool("ffprobe")
    rows = []
    sizes = defaultdict(list)
    for path in discover(root):
        row = dict.fromkeys(FIELDS, "")
        row.update(path=path.relative_to(root).as_posix(), kind=media_kind(path))
        try:
            row["size_bytes"] = path.stat().st_size
            sizes[row["size_bytes"]].append((path, row))
        except OSError as exc:
            row["error"] = str(exc)
        if metadata:
            try:
                row.update(probe(path))
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                row["error"] = "; ".join(filter(None, (row["error"], f"Metadata: {exc}")))
        rows.append(row)
        progress(f"Scanned {row['path']}")
    # A different file size proves two files cannot be byte-identical.
    hashes = defaultdict(list)
    for candidates in sizes.values():
        if len(candidates) < 2:
            continue
        for path, row in candidates:
            try:
                before = path.stat()
                digest = sha256(path)
                after = path.stat()
                if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns) or before.st_size != row["size_bytes"]:
                    raise OSError("File changed during scan; rescan when ingest is complete")
                row["sha256"] = digest
                hashes[digest].append(row)
            except OSError as exc:
                row["error"] = "; ".join(filter(None, (row["error"], f"Hash: {exc}")))
    for digest, group in sorted(hashes.items()):
        if len(group) > 1:
            for row in group:
                row["duplicate_group"] = digest
    return rows


def write_inventory(rows: list[dict], output: str | Path) -> Path:
    path = Path(output).expanduser().resolve()
    ext = path.suffix.lower()
    if ext not in {".csv", ".json"}:
        raise ValueError("Report must end with .csv or .json")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="") as out:
        if ext == ".csv":
            writer = csv.DictWriter(out, fieldnames=FIELDS)
            writer.writeheader()
            # Prevent spreadsheet formula execution for user-controlled filenames / metadata.
            writer.writerows({k: ("'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@", "\t", "\r", "\n")) else v) for k, v in row.items()} for row in rows)
        else:
            json.dump(rows, out, ensure_ascii=False, indent=2)
            out.write("\n")
    return path


def create_project(destination: str | Path) -> Path:
    root = Path(destination).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    for name in FOLDERS:
        child = root / name
        if child.is_symlink() or (child.exists() and not child.is_dir()):
            raise ValueError(f"Cannot create project folder: {child}")
    for name in FOLDERS:
        (root / name).mkdir(exist_ok=True)
    return root
