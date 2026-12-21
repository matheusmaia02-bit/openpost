# OpenPost

Local-first media preparation for independent filmmakers, editors and small production teams.

OpenPost is an early-stage open-source toolkit that addresses a recurring problem in post-production: preparing media for editing takes time, especially when footage arrives from multiple cameras, cards and collaborators. It helps editors copy camera cards with checksum verification, organize project folders, inspect footage, find byte-identical duplicates, and generate lightweight editorial proxies without transferring footage to a cloud service.

[Guia em português](README.pt-BR.md) · [Mac installation](MAC.md) · [Field test with DaVinci Resolve](FIELD-TEST.md)

## Desktop preview · 0.5.0

On a Mac with Python 3.12, Tk and FFmpeg already installed, download the
**macOS ZIP** from [Releases](https://github.com/matheusmaia02-bit/openpost/releases),
unzip it and move OpenPost.app to Applications. This unsigned preview uses
local dependencies. It has not been launched on macOS during packaging.
If macOS blocks it, read the [Mac guide](MAC.md) before deciding how to proceed.

![OpenPost proxy screen after a two-clip test](proxies.png)

The Portuguese interface shows progress, speed and an estimated time left
for the current clip when FFmpeg provides enough timing information.
Batch progress gives each file equal weight. The size comparison counts
only newly created proxies. Export the per-file CSV after a batch. Its
paths may be private. These screenshots use synthetic test media on Linux.
The original field test was a separate run with 0.4.0 on a Mac.

<details><summary>Conversion and desqueeze screen</summary>

![OpenPost conversion settings](conversion.png)

</details>

## Features

| Tool | What it does |
| --- | --- |
| Verified ingest | Copies all regular files, including camera sidecars and hidden files, to one or two destinations; verifies SHA-256 and writes a JSON audit manifest |
| Verify copy | Re-checks a copied folder against an existing manifest to find changed or missing files |
| Media inventory | Scans video, audio and still images in a folder; exports CSV or JSON |
| Metadata | Reads codec, resolution, duration, frame rate, audio codec and available timecode using FFprobe |
| Duplicate detection | Groups byte-identical files using SHA-256; never deletes originals |
| Proxy generation | Batch-encodes ProRes Proxy (MOV) or H.264 (MP4), preserving relative directories and avoiding existing outputs |
| Project folders | Creates a repeatable seven-folder project template |
| Convert / Desqueeze | Converts a clip or folder to ProRes 422 or H.264 with a custom horizontal stretch, square pixels, fit or crop framing and output canvases |
| NLE handoff (experimental) | Create a checksum-backed original/proxy map, technical audit, manual linking guide, and opt-in Premiere/Resolve adapter prototypes |
| Desktop app | Optional graphical interface with folder pickers and a live activity log |

The application runs entirely on your machine. It does not send footage, names, metadata or analytics to a remote server.

## Quick start

Requirements: Python 3.10+ and FFmpeg/FFprobe on PATH. The desktop app also requires Tkinter. OpenPost's Python code has no third-party runtime dependencies.

On macOS, if Homebrew is installed, install the tools with:

```sh
brew install python@3.12 python-tk@3.12 ffmpeg
```

If the desktop interface reports that Tkinter is missing, install the Tk package matching your Python installation (for example, Homebrew's Python Tk package for that version), or use the CLI. Python from python.org generally has Tk support on macOS and Windows.

For source installs, open a terminal inside the extracted repository. Substitute python3.12 for python3 when using Homebrew Python 3.12.

```sh
python3 -m openpost --help
python3 -m openpost gui
```

Optional package installation in a virtual environment:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
openpost --help
openpost-gui
```

On Windows use `.venv\Scripts\activate` and the `py` launcher if `python3` is unavailable.

## Desktop tips

Choose **Arquivos** for selected clips from a single directory or **Pasta**
to process a whole tree. A separate sibling output directory is suggested.
Finder document opening / dropping media onto the app icon is experimental.
Dropping onto the input field requires optional Tcl/Tk extension tkdnd.
**Ajustes** lets you inspect or choose a tool directory for this session.
The app seeks paired FFmpeg and FFprobe executables, prioritizes Homebrew
on macOS, deprioritizes 7.0 and retries other installations for the known
old infe header error. Manual selection disables that retry.
Use `python3.12 build_mac.py` to assemble the unsigned ZIP in dist/ from source.
The build refuses to overwrite an existing archive.

## Example workflow

Create a project folder structure:

```sh
python3 -m openpost init "/Volumes/SSD/Commercial_01"
```

Copy a complete card into a dedicated ingest folder, optionally with a second copy on a separate physical SSD. Use a new manifest path for each run:

```sh
python3 -m openpost ingest "/Volumes/CARD_A" \
  "/Volumes/SSD/Commercial_01/01_Footage/CARD_A" \
  --mirror "/Volumes/BACKUP/Commercial_01/CARD_A" \
  --report "/Volumes/SSD/Commercial_01/07_Documents/card_a.json"
```

OpenPost hashes the source, verifies each staged copy and reads the destination back against SHA-256. Matching existing files are checked and skipped; differing existing files are reported and not overwritten. All regular files and their relative paths are included, even camera sidecars and hidden files. Empty folders and filesystem metadata such as permissions, timestamps, extended attributes and resource forks are not replicated.

Later, re-check a destination (even after relocating the folder):

```sh
python3 -m openpost verify "/Volumes/SSD/Commercial_01/07_Documents/card_a.json" \
  "/Volumes/BACKUP/Commercial_01/CARD_A"
```

A manifest is complete when every source file has been processed, **not** when every copy has succeeded; review each file status and the exit code. The verification command checks listed files only and does not reject extra files in a destination. Keep two verified independent physical copies and validate your workflow before erasing camera media. A checksum result does not guarantee future disk integrity.

After ingesting your original media into the Footage folder, inventory it:

```sh
python3 -m openpost scan "/Volumes/SSD/Commercial_01/01_Footage" \
  --metadata --output "/Volumes/SSD/Commercial_01/07_Documents/inventory.csv"
```

The CSV can be opened in a spreadsheet. Duplicate groups are exact content matches, not visual similarity. Different-size files cannot be exact duplicates, so only files sharing a size need to be hashed. A blank hash is normal for a file with a unique size.

Preview a proxy conversion without writing files:

```sh
python3 -m openpost proxy "/Volumes/SSD/Commercial_01/01_Footage" \
  "/Volumes/SSD/Commercial_01/03_Proxies" --preset prores --height 720 --dry-run
```

Remove `--dry-run` to run the conversion. Use `--preset h264` for smaller MP4 files or `--height 540` / `--height 1080` for different resolutions.

### Anamorphic and format conversion (0.3)

Convert a squeezed source into a square-pixel 16:9 video without cropping:

```sh
python3 -m openpost convert "C0001.MP4" "C0001_desqueezed.mov" \
  --squeeze 1.5 --canvas 1080p --framing fit --preset prores
```

- `--squeeze` is an **additional** horizontal multiplier relative to the source's display aspect ratio, including any encoded sample-aspect-ratio metadata. Set it to `1` for standard format conversion or if the footage already displays correctly through metadata. Use the actual lens squeeze ratio for square-pixel squeezed footage. Incorrect settings will distort geometry.
- Canvas presets: `native` (desqueezed raster), `1080p` (1920×1080), `2160p` (3840×2160), `scope-hd` (1920×804), `scope-uhd` (3840×1608), `vertical-hd` (1080×1920).
- `fit` preserves the image and adds black bars when needed. `crop` fills the selected canvas and discards edges with a centered crop. Neither changes the corrected aspect ratio except for minor even-pixel rounding.
- ProRes 422 writes MOV, H.264 writes MP4. The conversion produces new editorial/delivery files, not linked proxies.
- Use `--dry-run` to inspect the planned scaled and output raster without writing files.
- Pass a source directory and separate destination directory for batch conversion (CLI); original subfolders are preserved. In the desktop app, use **Conversão** for individual clips and preview geometry before converting.

Examples:

```sh
# Full desqueezed raster; no fixed frame dimensions
python3 -m openpost convert "squeezed.mov" "corrected.mov" --squeeze 2 --canvas native
# 16:9 H.264, centered crop to fill the frame
python3 -m openpost convert "squeezed.mov" "delivery.mp4" --squeeze 1.33 --canvas 1080p --framing crop --preset h264
# Batch conversion with no extra desqueeze
python3 -m openpost convert "01_Footage" "06_Exports" --squeeze 1 --preset h264 --canvas 2160p --dry-run
```

Conversion targets progressive, non-rotated, supported SDR footage. HDR sources tagged PQ or HLG, rotated sources and known interlaced sources are rejected; no HDR tone mapping, deinterlacing, LUT application or color-management pipeline is provided. Log-encoded footage needs manual color interpretation and grading. Audio is transcoded; source timecode is carried when detected, and metadata preservation is best effort. Always compare real output to the source before using it in production.

### Premiere Pro and DaVinci Resolve

Version 0.4 generates an editor handoff package:

```sh
python3 -m openpost nle-pack "01_Footage" "03_Proxies" --bundle "07_Documents/nle-handoff"
python3 -m openpost nle-verify "07_Documents/nle-handoff/proxy-map.json"
```

Use three separate, non-nested folders. The bundle directory must be new. `--audit-only` checks existing proxies without encoding; existing proxies always require review because their provenance is unknown. The GUI includes an NLE package panel. The package includes a JSON map, spreadsheet-friendly CSV, manual linking guide, a Premiere Pro UXP development panel prototype (25.6+), and a Resolve scripting prototype. Neither adapter has been tested inside its real editor host; use manual linking until validated.

Statuses: **eligible** (newly generated, matching selected technical properties and fingerprints), **review** (uncertain provenance or metadata), **incompatible** (detected mismatch), **missing**, **failed**. An eligible row is not certification of frame-by-frame correspondence or correct color. Missing timecode, possible variable frame rate, rotation, interlacing, and HDR require review. A nonzero exit status means not all rows were eligible; verification returns nonzero if no eligible pair was verified or any eligible pair failed. Hashing large footage requires additional disk reads. Use a duplicate project, inspect the package and verify fresh hashes immediately before linking; never share real manifests publicly. The adapters skip existing proxies and do not explicitly save projects. No native project file generation is provided. See the generated EDITOR-GUIDE.md for development setup and fallbacks.

## Safety and limitations

- This is an early-stage toolkit, not a production-certified ingest or backup system.
- Verified ingest copies regular files and does not format or erase source media. It rejects symlinks, overlapping source/destination trees, and case-insensitive name collisions. Do not modify either tree while copying.
- An interrupted manifest may be incomplete or unreadable; repeat ingest with a new manifest to re-check existing copies. On filesystems without hard-link support (such as exFAT), staging may temporarily need space for two copies of the current file.
- No filesystem-level independence of mirror drives is proven automatically. Choose physically separate disks yourself. Report paths can reveal your local file and folder names; do not upload real production manifests publicly.
- Source media is not renamed, moved, altered or deleted. Existing proxy outputs and reports are never intentionally overwritten. A skipped proxy is not verified to match the current original: delete or move it manually only after review if regeneration is needed.
- Source and proxy folder trees must not overlap. Same-name clips that would collide are rejected. Original relative folder paths are preserved.
- FFmpeg capabilities vary by build; proprietary camera RAW formats such as BRAW and R3D may be listed by the inventory but may not be decodable. Unsupported files produce errors.
- The proxy settings are intended for editorial viewing; they are not a color-managed dailies pipeline. HDR, interlaced, anamorphic, variable-frame-rate and multichannel camera media need workflow-specific validation. Metadata/timecode preservation is best effort.
- Do not scan while ingesting or changing files. Duplicate detection is not a deletion or deduplication guarantee.
- GUI requires a desktop with Tk; CLI can be used headlessly. The initial automated tests run on Linux. The 0.4 field test covers manual Resolve linking on one Mac. The Finder bundle and native drag events still require macOS testing. Windows and automated NLE adapters are unvalidated.
- No download, active-user or external-dependency claims have been established at this stage.

## Testing

```sh
python3 -m unittest discover -v
```

The tests create synthetic media with FFmpeg and check actual codecs, frame rates, timecode, original-file integrity, collision rejection, report formats, and duplicate detection. Ingest tests also exercise mirrored copies, complete card layouts, conflicts, recovery, tampering, missing files, path traversal, and symlink rejection. Conversion tests verify desqueeze geometry, framing, real codecs, timecode, letterbox pixels, safe batch paths and output protection. NLE package tests cover actual encoded files, mismatch detection, tampering, existing proxies, path separation and adapter syntax. FFmpeg integration tests are skipped if FFmpeg/FFprobe is unavailable.

## Roadmap and contribution

See [ROADMAP.md](ROADMAP.md) and [CONTRIBUTING.md](CONTRIBUTING.md). Feedback from real-world post-production teams is especially welcome.

## License

MIT. See [LICENSE](LICENSE). FFmpeg is installed separately and distributed under its own applicable licenses.

Initial implementation developed with AI assistance; human review and real-world testing are welcome.
