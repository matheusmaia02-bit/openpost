"""Anamorphic desqueeze and square-pixel editorial format conversion."""
from __future__ import annotations

import json
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path
from typing import Callable

from .core import discover, directory, media_kind, tool
from .proxies import _publish

CANVASES = {"native": None, "1080p": (1920, 1080), "2160p": (3840, 2160),
            "scope-hd": (1920, 804), "scope-uhd": (3840, 1608), "vertical-hd": (1080, 1920)}
FORMATS = {"prores": ".mov", "h264": ".mp4"}
SQUEEZES = ("1", "1.25", "1.33", "1.5", "1.6", "1.8", "2")


def _fraction(value: str | float | Fraction, name: str) -> Fraction:
    try:
        result = Fraction(str(value))
    except (ValueError, ZeroDivisionError, TypeError) as exc:
        raise ValueError(f"Invalid {name}: {value}") from exc
    if result <= 0:
        raise ValueError(f"{name} must be positive")
    return result


def _even(value: Fraction) -> int:
    """Round exact rational to the nearest even dimension; halves round up."""
    return max(2, 2 * ((value + 1) // 2))


def geometry(width: int, height: int, *, sar: str = "1:1", squeeze: str = "1",
             canvas: str = "1080p", framing: str = "fit") -> dict:
    if type(width) is not int or type(height) is not int or min(width, height) < 2 or max(width, height) > 16384:
        raise ValueError("Invalid source dimensions")
    if canvas not in CANVASES or framing not in {"fit", "crop"}:
        raise ValueError("Invalid canvas or framing")
    ratio = _fraction(sar.replace(":", "/"), "sample aspect ratio")
    factor = _fraction(squeeze, "desqueeze")
    if not Fraction(1) <= factor <= Fraction(4):
        raise ValueError("Desqueeze factor must be between 1 and 4")
    dar = Fraction(width, height) * ratio * factor
    target = CANVASES[canvas]
    if target is None:
        sw, sh = _even(Fraction(width) * ratio * factor), _even(Fraction(height))
        ow, oh = sw, sh
        framing_note = "native"
    else:
        ow, oh = target
        wider = dar >= Fraction(ow, oh)
        if (wider and framing == "fit") or (not wider and framing == "crop"):
            sw, sh = ow, _even(Fraction(ow) / dar)
        else:
            sw, sh = _even(Fraction(oh) * dar), oh
        if framing == "fit":
            sw, sh = min(sw, ow), min(sh, oh)
        else:
            sw, sh = max(sw, ow), max(sh, oh)
        framing_note = framing
    if max(sw, sh, ow, oh) > 16384:
        raise ValueError("Intermediate or output dimensions exceed 16384 pixels")
    filters = [f"scale={sw}:{sh}:flags=lanczos", "setsar=1"]
    if framing_note == "fit" and (sw, sh) != (ow, oh):
        filters.append(f"pad={ow}:{oh}:(ow-iw)/2:(oh-ih)/2:color=black")
    if framing_note == "crop" and (sw, sh) != (ow, oh):
        filters.append(f"crop={ow}:{oh}:(iw-ow)/2:(ih-oh)/2")
    # Force a square-pixel display aspect even after pad/crop.
    filters.append("setsar=1")
    return {"source_width": width, "source_height": height, "source_sar": str(ratio),
            "desqueeze": str(factor), "desqueezed_aspect_ratio": float(dar),
            "scaled_width": sw, "scaled_height": sh, "output_width": ow, "output_height": oh,
            "framing": framing_note, "filter": ",".join(filters)}


def inspect_video(source: Path) -> dict:
    result = subprocess.run([tool("ffprobe"), "-v", "error", "-show_streams", "-show_format", "-of", "json", str(source)],
                            capture_output=True, text=True, check=True, timeout=60)
    data = json.loads(result.stdout)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    if video is None:
        raise ValueError(f"No video stream: {source}")
    rotations = [s.get("rotation", 0) for s in video.get("side_data_list", [])]
    rotations.append(video.get("tags", {}).get("rotate", 0))
    if any(float(rotation or 0) % 360 for rotation in rotations):
        raise ValueError("Rotated source needs explicit orientation correction before conversion")
    if video.get("field_order") not in (None, "unknown", "progressive"):
        raise ValueError("Interlaced source needs explicit deinterlacing before conversion")
    sar = video.get("sample_aspect_ratio", "1:1")
    if sar in ("N/A", "0:1", "0:0", "", None):
        sar = "1:1"
    tags = {k.lower(): v for k, v in data.get("format", {}).get("tags", {}).items()}
    for stream in streams:
        for key, value in stream.get("tags", {}).items():
            tags.setdefault(key.lower(), value)
    return {"width": int(video["width"]), "height": int(video["height"]), "sar": sar,
            "index": int(video["index"]), "timecode": tags.get("timecode", ""),
            "transfer": video.get("color_transfer", "")}


def plan_clip(source: Path, *, squeeze: str, canvas: str, framing: str) -> dict:
    info = inspect_video(source)
    if info["transfer"] in {"smpte2084", "arib-std-b67"}:
        raise ValueError("HDR source needs a color-managed conversion. OpenPost 0.3 does not tone-map HDR.")
    return {**geometry(info["width"], info["height"], sar=info["sar"], squeeze=squeeze, canvas=canvas, framing=framing),
            "video_index": info["index"], "timecode": info["timecode"]}


def conversion_jobs(source: str | Path, output: str | Path, preset: str) -> list[tuple[Path, Path]]:
    if preset not in FORMATS:
        raise ValueError("Invalid output codec")
    src, dst = Path(source).expanduser().resolve(), Path(output).expanduser().resolve()
    ext = FORMATS[preset]
    if src.is_file():
        if media_kind(src) != "video" or dst.suffix.lower() != ext:
            raise ValueError(f"Select a supported video and a destination ending in {ext}")
        if src == dst:
            raise ValueError("Output cannot be the original file")
        return [(src, dst)]
    src = directory(src)
    if src == dst or src in dst.parents or dst in src.parents:
        raise ValueError("Batch source and destination directories must be non-overlapping")
    jobs = [(p, dst / p.relative_to(src).with_suffix(ext)) for p in discover(src, videos_only=True)]
    if not jobs:
        raise ValueError("No supported video files found")
    if len({str(t).casefold() for _, t in jobs}) != len(jobs):
        raise ValueError("Output filename collision — separate clips with matching stems")
    if any(dst not in t.resolve().parents for _, t in jobs):
        raise ValueError("Output path escapes destination folder")
    return jobs


def encode_command(source: Path, output: Path, plan: dict, preset: str) -> list[str]:
    args = [tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin", "-n", "-noautorotate",
            "-i", str(source), "-map", f"0:{plan['video_index']}", "-map", "0:a?", "-map_metadata", "0",
            "-vf", plan["filter"], "-fps_mode", "passthrough"]
    if preset == "prores":
        args += ["-c:v", "prores_ks", "-profile:v", "2", "-pix_fmt", "yuv422p10le", "-c:a", "pcm_s24le"]
    elif preset == "h264":
        args += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]
    else:
        raise ValueError("Invalid output codec")
    if plan["timecode"]:
        args += ["-timecode", plan["timecode"]]
    return args + [str(output)]


def convert(source: str | Path, output: str | Path, *, preset: str = "prores", squeeze: str = "1",
            canvas: str = "1080p", framing: str = "fit", dry_run: bool = False,
            progress: Callable[[str], None] = lambda _: None) -> list[dict]:
    tool("ffprobe")
    if not dry_run:
        tool("ffmpeg")
    jobs = conversion_jobs(source, output, preset)
    results = []
    for src, dst in jobs:
        result = {"source": str(src), "output": str(dst), "status": "", "error": "", "plan": None}
        try:
            plan = plan_clip(src, squeeze=squeeze, canvas=canvas, framing=framing)
            result["plan"] = plan
            progress(f"{src.name}: {plan['source_width']}×{plan['source_height']} → {plan['scaled_width']}×{plan['scaled_height']} → {plan['output_width']}×{plan['output_height']} ({plan['framing']}, {preset})")
            if dry_run:
                result["status"] = "planned"
            elif dst.exists() or dst.is_symlink():
                result["status"] = "skipped"
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.TemporaryDirectory(prefix=".openpost-convert-", dir=dst.parent) as staging:
                    temp = Path(staging) / dst.name
                    proc = subprocess.run(encode_command(src, temp, plan, preset), capture_output=True, text=True)
                    if proc.returncode:
                        raise RuntimeError(proc.stderr.strip() or f"FFmpeg exited with code {proc.returncode}")
                    output_info = inspect_video(temp)
                    if (output_info["width"], output_info["height"]) != (plan["output_width"], plan["output_height"]) or output_info["sar"] != "1:1":
                        raise RuntimeError("Output geometry verification failed")
                    _publish(temp, dst)
                result["status"] = "created"
        except FileExistsError:
            result["status"] = "skipped"
        except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as exc:
            result.update(status="failed", error=str(exc))
        results.append(result)
        progress(f"{result['status'].upper()}: {dst.name}" + (f" — {result['error']}" if result["error"] else ""))
    return results
