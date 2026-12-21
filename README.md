# OpenPost

Local-first media preparation for independent filmmakers, editors and small production teams.

OpenPost is an early-stage open-source toolkit that addresses a recurring problem in post-production: preparing media for editing takes time, especially when footage arrives from multiple cameras, cards and collaborators. It helps editors organize project folders, inspect footage, find byte-identical duplicates, and generate lightweight editorial proxies without transferring footage to a cloud service.

## Features

| Tool | What it does |
| --- | --- |
| Media inventory | Scans video, audio and still images in a folder; exports CSV or JSON |
| Metadata | Reads codec, resolution, duration, frame rate, audio codec and available timecode using FFprobe |
| Duplicate detection | Groups byte-identical files using SHA-256; never deletes originals |
| Proxy generation | Batch-encodes ProRes Proxy (MOV) or H.264 (MP4), preserving relative directories and avoiding existing outputs |
| Project folders | Creates a repeatable seven-folder project template |
| Desktop app | Optional graphical interface with folder pickers and a live activity log |

The application runs entirely on your machine. It does not send footage, names, metadata or analytics to a remote server.

## Quick start

Requirements: Python 3.10+ and FFmpeg/FFprobe on PATH. The desktop app also requires Tkinter. OpenPost's Python code has no third-party runtime dependencies.

On macOS, if Homebrew is installed, install the tools with:

```sh
brew install python ffmpeg
```

If the desktop interface reports that Tkinter is missing, install the Tk package matching your Python installation (for example, Homebrew's Python Tk package for that version), or use the CLI. Python from python.org generally has Tk support on macOS and Windows.

Download or clone this repository, open a terminal inside its folder, and run:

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

## Example workflow

Create a project folder structure:

```sh
python3 -m openpost init "/Volumes/SSD/Commercial_01"
```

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

### Premiere Pro and DaVinci Resolve

OpenPost creates proxy files, not NLE project files or plugins. In your editing application's proxy linking workflow, point the NLE to the corresponding proxy folder, then verify source-to-proxy matching, frame counts, audio channel layouts, color interpretation and timecode before starting an edit. Keep the original media backed up.

## Safety and limitations

- This is an initial MVP, not a production-certified ingest or backup system.
- Source media is not renamed, moved, altered or deleted. Existing proxy outputs and reports are never intentionally overwritten. A skipped proxy is not verified to match the current original: delete or move it manually only after review if regeneration is needed.
- Source and proxy folder trees must not overlap. Same-name clips that would collide are rejected. Original relative folder paths are preserved.
- FFmpeg capabilities vary by build; proprietary camera RAW formats such as BRAW and R3D may be listed by the inventory but may not be decodable. Unsupported files produce errors.
- The proxy settings are intended for editorial viewing; they are not a color-managed dailies pipeline. HDR, interlaced, anamorphic, variable-frame-rate and multichannel camera media need workflow-specific validation. Metadata/timecode preservation is best effort.
- Do not scan while ingesting or changing files. Duplicate detection is not a deletion or deduplication guarantee.
- GUI requires a desktop with Tk; CLI can be used headlessly. The initial automated tests run on Linux. Native macOS/Windows and NLE relinking have not yet been validated.
- No download, active-user or external-dependency claims have been established at this stage.

## Testing

```sh
python3 -m unittest discover -v
```

The tests create synthetic media with FFmpeg and check actual codecs, frame rates, timecode, original-file integrity, collision rejection, report formats, and duplicate detection. The integration test is skipped if FFmpeg/FFprobe is unavailable.

## Roadmap and contribution

See [ROADMAP.md](ROADMAP.md) and [CONTRIBUTING.md](CONTRIBUTING.md). Feedback from real-world post-production teams is especially welcome.

## License

MIT. See [LICENSE](LICENSE). FFmpeg is installed separately and distributed under its own applicable licenses.

Initial implementation developed with AI assistance; human review and real-world testing are welcome.
