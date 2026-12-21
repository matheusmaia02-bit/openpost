"""Choose a matched local FFmpeg toolchain; never install anything or edit PATH."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

_override = None
_working = None


def candidates():
    if _override:
        return [_override]
    folders = []
    if sys.platform == "darwin":
        folders.extend(("/opt/homebrew/bin", "/usr/local/bin"))
    folders.extend(os.get_exec_path())
    pairs = []
    for folder in folders:
        path = Path(folder)
        if not path.is_absolute():
            continue
        pair = tuple(shutil.which(name, path=str(path)) for name in ("ffmpeg", "ffprobe"))
        if all(pair) and pair not in pairs:
            pairs.append(pair)
    return pairs


@lru_cache(maxsize=32)
def version(exe):
    try:
        p = subprocess.run([exe, "-version"], capture_output=True, text=True,
                           errors="replace", timeout=5, check=True)
        return p.stdout.splitlines()[0].split()[2]
    except (OSError, IndexError, subprocess.SubprocessError):
        return ""


def available():
    pairs = [p for p in candidates() if version(p[0]) and version(p[1])]
    # The original 7.0 release can abort on MP4 files with old infe boxes.
    return sorted(pairs, key=lambda p: any(version(x).split("-")[0] == "7.0" for x in p))


def choose(folder=None):
    """Set a session-only preference, or reset to automatic selection."""
    global _override, _working
    pair = None
    if folder:
        directory = str(Path(folder).expanduser().resolve())
        pair = tuple(shutil.which(name, path=directory) for name in ("ffmpeg", "ffprobe"))
        if not all(pair) or not all(version(x) for x in pair):
            raise ValueError("Selecione uma pasta com ffmpeg e ffprobe executáveis.")
    _override, _working = pair, None


def tool(name):
    global _working
    if not _working:
        pairs = available()
        if not pairs:
            raise RuntimeError("FFmpeg e FFprobe não encontrados juntos. Escolha a pasta dos executáveis em Ajustes.")
        _working = pairs[0]
    return _working[("ffmpeg", "ffprobe").index(name)]


def read_media(path):
    """Read metadata; retry other installed pairs for the known infe regression."""
    global _working
    first = tool("ffprobe")
    pairs = [_working] + [p for p in candidates() if p[1] != first]
    failures = []
    for pair in pairs:
        if not all(version(x) for x in pair):
            continue
        result = subprocess.run([pair[1], "-v", "error", "-show_format", "-show_streams",
                                 "-of", "json", str(path)], capture_output=True, text=True,
                                errors="replace", timeout=60)
        if result.returncode == 0:
            data = json.loads(result.stdout)
            _working = pair
            return data
        detail = result.stderr.strip()[-1600:] or f"saída {result.returncode}"
        failures.append(f"{pair[1]} ({version(pair[1])}) · {detail}")
        if "infe" not in detail.lower() or "version" not in detail.lower():
            break
    if any("infe" in reason.lower() for reason in failures):
        failures.append("Cabeçalho MP4 incompatível. Escolha outra instalação em Ajustes ou atualize o FFmpeg.")
    raise RuntimeError("\n".join(failures))
