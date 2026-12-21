"""Non-destructive FFmpeg proxy generation."""
from __future__ import annotations

import csv
import errno
import math
import time
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Callable

from .core import directory, discover, probe, tool, media_kind

PRESETS = {"prores": ".mov", "h264": ".mp4"}


def proxy_jobs(source: str | Path | list | tuple, output: str | Path, preset: str = "prores") -> list[tuple[Path, Path]]:
    files = None
    if isinstance(source, (tuple, list)):
        if not source:
            raise ValueError("Escolha pelo menos um vídeo.")
        files = [Path(p).expanduser().absolute() for p in source]
        root = directory(files[0].parent)
        if any(p.is_symlink() or not p.is_file() or media_kind(p) != "video"
               or p.parent.resolve() != root for p in files):
            raise ValueError("Selecione vídeos de uma mesma pasta, sem links simbólicos.")
        files = [p.resolve() for p in files]
    else:
        root = directory(source)
    dest = Path(output).expanduser().resolve()
    if preset not in PRESETS:
        raise ValueError(f"Unknown preset: {preset}")
    if dest == root or root in dest.parents or dest in root.parents:
        raise ValueError("Source and output folders must be separate, non-nested directories")
    paths = files or discover(root, videos_only=True)
    jobs = [(p, dest / p.relative_to(root).with_suffix(PRESETS[preset])) for p in paths]
    # Detect case-insensitive collisions (common on macOS and Windows).
    keys = [str(target).casefold() for _, target in jobs]
    if len(set(keys)) != len(keys):
        raise ValueError("Proxy filename collision: two source extensions/names map to the same output. Separate the clips into different source folders.")
    for _, target in jobs:
        if dest not in target.resolve().parents:
            raise ValueError(f"Proxy path escapes output folder: {target}")
    return jobs


def command(source: Path, output: Path, preset: str, height: int, timecode: str = "") -> list[str]:
    if height not in {540, 720, 1080}:
        raise ValueError("Height must be 540, 720 or 1080")
    if preset not in PRESETS:
        raise ValueError(f"Unknown preset: {preset}")
    # No upscale, no frame-rate conversion, preserve source aspect ratio.
    args = [tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin", "-n", "-i", str(source),
            "-map", "0:v:0", "-map", "0:a?", "-map_metadata", "0",
            "-vf", f"scale=-2:trunc(min(ih\\,{height})/2)*2", "-fps_mode", "passthrough"]
    if preset == "prores":
        args += ["-c:v", "prores_ks", "-profile:v", "0", "-pix_fmt", "yuv422p10le", "-c:a", "pcm_s16le"]
    else:
        args += ["-c:v", "libx264", "-preset", "fast", "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]
    if timecode:
        args += ["-timecode", timecode]
    return args + [str(output)]


def _publish(temp: Path, target: Path) -> None:
    """Never replace a user's existing file; fallback for disks without hard links."""
    try:
        os.link(temp, target)
    except OSError as exc:
        if exc.errno not in {errno.EXDEV, errno.EPERM, errno.EACCES, errno.EOPNOTSUPP, errno.ENOSYS}:
            raise
        with temp.open("rb") as src:
            with target.open("xb") as dst:
                try:
                    shutil.copyfileobj(src, dst)
                except BaseException:
                    dst.close()
                    target.unlink(missing_ok=True)
                    raise


def generate(source: str | Path | list | tuple, output: str | Path, *, preset: str = "prores", height: int = 720,
             progress: Callable[[str], None] = lambda _: None, on_update=None) -> list[dict]:
    tool("ffmpeg")
    tool("ffprobe")
    if height not in {540, 720, 1080}:
        raise ValueError("Height must be 540, 720 or 1080")
    jobs = proxy_jobs(source, output, preset)
    results = []
    if not jobs:
        raise ValueError("Nenhum vídeo encontrado na pasta de origem.")
    started = time.monotonic()
    for index, (src, target) in enumerate(jobs):
        item_start = time.monotonic()
        def update(fraction, speed="", remaining=None):
            if on_update:
                on_update(dict(percent=100 * (index + fraction) / len(jobs),
                               index=index + 1, total=len(jobs), name=src.name,
                               speed=speed, remaining=remaining, elapsed=time.monotonic() - started))
        update(0)
        result = {"source": str(src), "output": str(target), "status": "", "error": ""}
        result.update(source_bytes=0, output_bytes=0, reduction_pct=None, seconds=0)
        progress(f"[{index + 1}/{len(jobs)}] {src.name}")
        try:
            if target.exists() or target.is_symlink():
                result["status"] = "skipped"
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                result["source_bytes"] = src.stat().st_size
                info = probe(src)
                result["encoder"] = tool("ffmpeg")
                with tempfile.TemporaryDirectory(prefix=".openpost-", dir=target.parent) as staging:
                    temp = Path(staging) / target.name
                    args = command(src, temp, preset, height, info.get("timecode", ""))
                    encode(args, info.get("duration_seconds"), update)
                    result["output_bytes"] = temp.stat().st_size
                    if not temp.is_file() or temp.stat().st_size == 0:
                        raise RuntimeError("FFmpeg did not produce a valid output")
                    _publish(temp, target)
                result["status"] = "created"
                if result["source_bytes"]:
                    result["reduction_pct"] = 100 * (1 - result["output_bytes"] / result["source_bytes"])
        except FileExistsError:
            result["status"] = "skipped"
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
            result.update(status="failed", error=str(exc))
        result["seconds"] = round(time.monotonic() - item_start, 3)
        results.append(result)
        update(1)
        progress(f"{result['status'].upper()}: {target.name}" + (f" — {result['error']}" if result["error"] else ""))
    return results


def encode(args, duration, update):
    """Parse FFmpeg's machine-readable progress without buffering the movie."""
    try:
        length = float(duration)
    except (ValueError, TypeError):
        length = 0
    fields = {}
    cmd = [args[0], "-nostats", "-progress", "pipe:1", *args[1:]]
    with tempfile.TemporaryFile() as log, subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=log, text=True, errors="replace") as proc:
        for line in proc.stdout:
            key, _, value = line.strip().partition("=")
            fields[key] = value.strip()
            if key != "progress":
                continue
            try:
                elapsed = max(0, float(fields.get("out_time_us", "0")) / 1e6)
                speed = float(fields.get("speed", "0").rstrip("x"))
            except ValueError:
                continue
            if not math.isfinite(speed) or speed <= 0:
                speed = 0
            known = length > 0 and math.isfinite(length)
            eta = max(0, (length - elapsed) / speed) if known and speed else None
            update(min(.995, elapsed / length) if known else 0, f"{speed:.2f}×" if speed else "", eta)
        if proc.wait():
            log.seek(max(0, log.tell() - 2400))
            raise RuntimeError(log.read().decode(errors="replace").strip() or f"FFmpeg exit {proc.returncode}")


def summary(results):
    created = [r for r in results if r["status"] == "created"]
    source = sum(r["source_bytes"] for r in created)
    output = sum(r["output_bytes"] for r in created)
    return dict(created=len(created), skipped=sum(r["status"] == "skipped" for r in results),
                failed=sum(r["status"] == "failed" for r in results),
                source_bytes=source, output_bytes=output,
                reduction_pct=100 * (1 - output / source) if source else None,
                seconds=sum(r["seconds"] for r in results))


def export_csv(results, path):
    fields = ("source", "output", "status", "source_bytes", "output_bytes", "reduction_pct",
              "seconds", "encoder", "error")
    def safe(value):
        if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + value
        return value
    with Path(path).open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(fields)
        for row in results:
            writer.writerow([safe(row.get(key, "")) for key in fields])
