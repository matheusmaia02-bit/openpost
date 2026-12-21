"""Command line interface."""
import argparse
import sys
from pathlib import Path

from . import __version__
from .core import create_project, inventory, write_inventory
from .proxies import generate, proxy_jobs
from .ingest import ingest, verify_manifest
from .convert import convert, CANVASES
from .nle import pack, verify as verify_nle, STATES


def main(argv=None):
    parser = argparse.ArgumentParser(prog="openpost", description="Local-first media preparation for editors.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="action", required=True)
    scan = commands.add_parser("scan", help="Inventory media and find exact duplicates")
    scan.add_argument("source", type=Path)
    scan.add_argument("--output", "-o", type=Path, required=True)
    scan.add_argument("--metadata", action="store_true", help="Extract metadata with ffprobe")
    init = commands.add_parser("init", help="Create a standard project folder structure")
    init.add_argument("destination", type=Path)
    proxy = commands.add_parser("proxy", help="Generate editorial proxies without modifying originals")
    proxy.add_argument("source", type=Path)
    proxy.add_argument("output", type=Path)
    proxy.add_argument("--preset", choices=["prores", "h264"], default="prores")
    proxy.add_argument("--height", type=int, choices=[540, 720, 1080], default=720)
    proxy.add_argument("--dry-run", action="store_true")
    copy = commands.add_parser("ingest", help="Copy a media card and verify SHA-256 checksums")
    copy.add_argument("source", type=Path)
    copy.add_argument("destination", type=Path)
    copy.add_argument("--mirror", type=Path, help="Optional second destination (separate physical disk recommended)")
    copy.add_argument("--report", type=Path, required=True, help="New JSON audit manifest")
    verify = commands.add_parser("verify", help="Verify a copied folder against an ingest manifest")
    verify.add_argument("report", type=Path)
    verify.add_argument("destination", type=Path)
    transcode = commands.add_parser("convert", help="Desqueeze and reframe video, or convert formats")
    transcode.add_argument("source", type=Path, help="Source video or folder")
    transcode.add_argument("output", type=Path, help="New output video or separate batch folder")
    transcode.add_argument("--preset", choices=["prores", "h264"], default="prores")
    transcode.add_argument("--squeeze", default="1", help="Additional horizontal stretch, e.g. 1.33, 1.5, 2")
    transcode.add_argument("--canvas", choices=CANVASES, default="1080p")
    transcode.add_argument("--framing", choices=["fit", "crop"], default="fit", help="Fit preserves the whole image; crop fills the frame")
    transcode.add_argument("--dry-run", action="store_true")
    nle = commands.add_parser("nle-pack", help="Audit/generate proxies and export editor handoff")
    nle.add_argument("source", type=Path)
    nle.add_argument("output", type=Path)
    nle.add_argument("--bundle", type=Path, required=True)
    nle.add_argument("--preset", choices=["prores", "h264"], default="prores")
    nle.add_argument("--height", type=int, choices=[540, 720, 1080], default=720)
    nle.add_argument("--audit-only", action="store_true")
    nv = commands.add_parser("nle-verify", help="Recheck eligible proxy/source hashes")
    nv.add_argument("manifest", type=Path)
    commands.add_parser("gui", help="Launch desktop interface (requires Tk)")
    args = parser.parse_args(argv)
    try:
        if args.action == "init":
            print(f"Project ready: {create_project(args.destination)}")
        elif args.action == "scan":
            rows = inventory(args.source, metadata=args.metadata, progress=print)
            output = write_inventory(rows, args.output)
            duplicates = {r["duplicate_group"] for r in rows if r["duplicate_group"]}
            errors = sum(bool(r["error"]) for r in rows)
            print(f"{len(rows)} media files, {len(duplicates)} duplicate groups, {errors} warnings. Report: {output}")
            return 1 if errors else 0
        elif args.action == "proxy":
            if args.dry_run:
                for src, dst in proxy_jobs(args.source, args.output, args.preset):
                    print(f"{src} -> {dst}")
                return 0
            results = generate(args.source, args.output, preset=args.preset, height=args.height, progress=print)
            print(", ".join(f"{sum(r['status'] == status for r in results)} {status}" for status in ("created", "skipped", "failed")))
            return 1 if any(r["status"] == "failed" for r in results) else 0
        elif args.action == "ingest":
            dests = [args.destination] + ([args.mirror] if args.mirror else [])
            result = ingest(args.source, dests, args.report, progress=print)
            states = [r["state"] for file in result["files"] for r in file["status"]]
            print(", ".join(f"{states.count(status)} {status}" for status in ("copied_verified", "already_verified", "failed")))
            print(f"Manifest: {args.report}")
            return 1 if "failed" in states else 0
        elif args.action == "verify":
            results = verify_manifest(args.report, args.destination, progress=print)
            bad = sum(r["state"] != "verified" for r in results)
            print(f"{len(results) - bad} verified; {bad} missing, mismatched or failed")
            return 1 if bad else 0
        elif args.action == "convert":
            results = convert(args.source, args.output, preset=args.preset, squeeze=args.squeeze,
                              canvas=args.canvas, framing=args.framing, dry_run=args.dry_run, progress=print)
            states = ("planned", "created", "skipped", "failed")
            print(", ".join(f"{sum(r['status'] == status for r in results)} {status}" for status in states))
            return 1 if any(r["status"] == "failed" for r in results) else 0
        elif args.action == "nle-pack":
            rows = pack(args.source, args.output, args.bundle, preset=args.preset, height=args.height, audit_only=args.audit_only)
            print(", ".join(f"{sum(r['status'] == x for r in rows)} {x}" for x in STATES))
            print(f"Bundle: {args.bundle}")
            return 1 if any(r["status"] != "eligible" for r in rows) else 0
        elif args.action == "nle-verify":
            rows = verify_nle(args.manifest)
            print(f"{sum(r['status'] == 'verified' for r in rows)} verified eligible pairs")
            return 0 if rows and all(r["status"] == "verified" for r in rows) else 1
        else:
            from .gui import main as gui_main
            gui_main()
        return 0
    except (OSError, ValueError, RuntimeError, ImportError) as exc:
        print(f"OpenPost: {exc}", file=sys.stderr)
        return 1
