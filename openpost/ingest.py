"""Verified card ingest and manifest re-verification, without modifying sources."""
from __future__ import annotations

import errno
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Callable, Iterable

from .core import directory, sha256

CHUNK = 1024 * 1024
SCHEMA = 1


def _nonoverlap(roots: list[Path]) -> None:
    for i, first in enumerate(roots):
        for second in roots[i + 1:]:
            if first == second or first in second.parents or second in first.parents:
                raise ValueError(f"Folder trees must be separate: {first} and {second}")


def _regular_tree(root: Path) -> list[Path]:
    """Inventory all regular files, including camera sidecars and hidden files."""
    files = []
    def raise_error(exc: OSError):
        raise exc
    for parent, dirs, names in os.walk(root, followlinks=False, onerror=raise_error):
        base = Path(parent)
        for name in sorted(dirs + names):
            path = base / name
            if path.is_symlink():
                raise ValueError(f"Symlink not supported for verified ingest: {path}")
            if name in names:
                if not path.is_file():
                    raise ValueError(f"Not a regular file: {path}")
                files.append(path)
    return sorted(files, key=lambda p: p.relative_to(root).as_posix())


def _safe_target(root: Path, relative: str) -> Path:
    path = PurePosixPath(relative)
    if not path.parts or path.is_absolute() or ".." in path.parts or "\\" in relative:
        raise ValueError(f"Invalid manifest path: {relative}")
    current = root
    for index, part in enumerate(path.parts):
        if ":" in part or part in {"", "."}:
            raise ValueError(f"Unsupported path component: {part}")
        current = current / part
        if current.is_symlink():
            raise ValueError(f"Symlink in destination: {current}")
        if index < len(path.parts) - 1 and current.exists() and not current.is_dir():
            raise ValueError(f"Destination parent is not a directory: {current}")
    if root not in current.resolve().parents:
        raise ValueError(f"Destination path escapes root: {current}")
    return current


def _signature(path: Path) -> tuple:
    stat = path.stat()
    return (stat.st_size, stat.st_mtime_ns, stat.st_ino, stat.st_dev)


def _publish_verified(temp: Path, target: Path) -> None:
    """Publish a staged copy without replacing an existing file, including exFAT."""
    try:
        os.link(temp, target)
        return
    except OSError as exc:
        if exc.errno not in {errno.EXDEV, errno.EPERM, errno.EACCES, errno.EOPNOTSUPP, errno.ENOSYS}:
            raise
    with temp.open("rb") as source:
        # Exclusivity is the important property; it also works on external disks
        # whose filesystems do not support hard links.
        with target.open("xb") as out:
            try:
                shutil.copyfileobj(source, out, length=CHUNK)
                out.flush()
                os.fsync(out.fileno())
            except BaseException:
                out.close()
                target.unlink(missing_ok=True)
                raise


def _verify_signature(path: Path, expected: str, size: int) -> bool:
    if path.is_symlink() or not path.is_file():
        return False
    before = _signature(path)
    if before[0] != size:
        return False
    digest = sha256(path)
    after = _signature(path)
    return digest == expected and before == after


def _copy_one(source: Path, target: Path, digest: str, size: int, signature: tuple) -> str:
    if target.exists():
        if _verify_signature(target, digest, size):
            return "already_verified"
        raise FileExistsError(f"Destination exists but does not match source: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".openpost-ingest-", dir=target.parent) as staging:
        temp = Path(staging) / "payload"
        with source.open("rb") as src, temp.open("xb") as out:
            shutil.copyfileobj(src, out, length=CHUNK)
            out.flush()
            os.fsync(out.fileno())
        if _signature(source) != signature:
            raise OSError("Source changed during ingest. Stop recording/ingesting and retry.")
        if not _verify_signature(temp, digest, size):
            raise OSError("Staged copy failed SHA-256 verification")
        # Check the final destination again; never overwrite an existing file.
        try:
            _publish_verified(temp, target)
        except FileExistsError:
            if _verify_signature(target, digest, size):
                return "already_verified"
            raise
        if not _verify_signature(target, digest, size):
            # Keep the questionable output for human review, never delete it silently.
            raise OSError(f"Final destination failed read-back verification: {target}")
    return "copied_verified"


def ingest(source: str | Path, destinations: Iterable[str | Path], report: str | Path, *,
           progress: Callable[[str], None] = lambda _: None) -> dict:
    """Copy a complete card tree to one or two folders and write a JSON audit report.

    Existing matching files are validated instead of overwritten; conflicts are
    recorded and other files continue. The report is reserved before media writes
    and flushed for each entry. Never format a card based on this report alone.
    """
    root = directory(source)
    dests = [Path(p).expanduser().resolve() for p in destinations]
    if not 1 <= len(dests) <= 2:
        raise ValueError("Choose one or two destinations")
    _nonoverlap([root, *dests])
    output = Path(report).expanduser().resolve()
    if output.suffix.lower() != ".json":
        raise ValueError("Ingest report must end with .json")
    if output == root or root in output.parents:
        raise ValueError("Report cannot be written inside source media")
    paths = _regular_tree(root)
    if not paths:
        raise ValueError("Source folder contains no files")
    pairs = [(p, p.relative_to(root).as_posix()) for p in paths]
    target_paths = [relative.casefold() for _, relative in pairs]
    if len(target_paths) != len(set(target_paths)):
        raise ValueError("Case-insensitive filename collision in source tree")
    for dest in dests:
        if dest.exists() and not dest.is_dir():
            raise ValueError(f"Destination is not a folder: {dest}")
        for _, relative in pairs:
            target = _safe_target(dest, relative)
            if output == target or target in output.parents or output in target.parents:
                raise ValueError("Report path overlaps a destination media file")
    output.parent.mkdir(parents=True, exist_ok=True)
    result = {"schema": SCHEMA, "algorithm": "sha256", "source": str(root),
              "destinations": [str(d) for d in dests], "started_at": datetime.now(timezone.utc).isoformat(),
              "complete": False, "files": []}
    def write_checkpoint(out):
        # Same file is exclusively reserved; fsync after each record. Interrupted
        # reports are intentionally marked incomplete and must not be trusted.
        out.seek(0)
        json.dump(result, out, ensure_ascii=False, indent=2)
        out.write("\n")
        out.truncate()
        out.flush()
        os.fsync(out.fileno())
    with output.open("x+", encoding="utf-8") as out:
        write_checkpoint(out)
        for dest in dests:
            dest.mkdir(parents=True, exist_ok=True)
        for path, relative in pairs:
            record = {"path": relative, "size_bytes": None, "sha256": "", "status": [], "source_error": ""}
            try:
                sig = _signature(path)
                digest = sha256(path)
                if _signature(path) != sig:
                    raise OSError("Source changed while hashing")
                record.update(size_bytes=sig[0], sha256=digest)
            except OSError as exc:
                record["source_error"] = str(exc)
            for dest in dests:
                item = {"destination": str(dest), "state": "failed", "error": ""}
                try:
                    if record["source_error"]:
                        raise OSError(record["source_error"])
                    if _signature(path) != sig:
                        raise OSError("Source changed before copying")
                    target = _safe_target(dest, relative)
                    item["state"] = _copy_one(path, target, digest, sig[0], sig)
                except (OSError, ValueError) as exc:
                    item["error"] = str(exc)
                record["status"].append(item)
                progress(f"{item['state'].upper()}: {relative} → {dest}" + (f" — {item['error']}" if item["error"] else ""))
            result["files"].append(record)
            write_checkpoint(out)
        result.update(complete=True, finished_at=datetime.now(timezone.utc).isoformat())
        write_checkpoint(out)
    return result


def verify_manifest(report: str | Path, destination: str | Path, *,
                    progress: Callable[[str], None] = lambda _: None) -> list[dict]:
    """Compare each manifest file with a selected folder, independent of original card."""
    root = directory(destination)
    data = json.loads(Path(report).expanduser().read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or data.get("algorithm") != "sha256" or data.get("complete") is not True:
        raise ValueError("Unsupported or incomplete ingest manifest")
    records = data.get("files")
    if not isinstance(records, list) or not records:
        raise ValueError("Manifest contains no file records")
    results = []
    seen = set()
    for item in records:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            raise ValueError("Invalid file record")
        relative = item["path"]
        if relative.casefold() in seen:
            raise ValueError("Manifest contains duplicate paths")
        seen.add(relative.casefold())
        digest, size = item.get("sha256"), item.get("size_bytes")
        state, error = "failed", ""
        try:
            path = _safe_target(root, relative)
            if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest) or type(size) is not int or size < 0:
                raise ValueError("Manifest record has no valid source checksum")
            if not path.exists():
                state = "missing"
            elif _verify_signature(path, digest, size):
                state = "verified"
            else:
                state = "mismatch"
        except (OSError, ValueError) as exc:
            error = str(exc)
        results.append({"path": relative, "state": state, "error": error})
        progress(f"{state.upper()}: {relative}" + (f" — {error}" if error else ""))
    return results
