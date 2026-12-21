# Changelog

## 0.5.0 — Mac desktop preview

- Included the macOS path and FFmpeg compatibility fixes originally planned for 0.4.1.
- Select a paired FFmpeg/FFprobe installation and surface stderr on failed probes.
- Added the Portuguese desktop, multi-file selection, macOS document hooks, optional tkdnd,
  current clip ETA and speed, progress, size comparison, elapsed time and CSV export.
- Added a build script for the unsigned macOS launcher using existing local dependencies.
- Documented manual Resolve linking with two clips in 0.4.0, and included new Linux screenshots.
- Added ten tests including a graphical failure case. Finder launch and drag events await Mac validation.

## 0.4.0 — Experimental NLE proxy handoff

- Added source/proxy SHA-256 maps, metadata checks, JSON/CSV handoff and re-verification.
- Added generate and audit-only modes, with conservative eligibility and no overwrite.
- Added NLE package desktop panel, manual linking guide, experimental Premiere UXP and Resolve scripting adapters.
- Added eight automated tests (40 total); real NLE host testing remains outstanding.

## 0.3.0 — Anamorphic and format conversion

- Added square-pixel desqueeze with configurable horizontal multiplier.
- Added native, HD, UHD, scope and vertical canvases with fit/crop framing.
- Added single-clip and CLI batch conversion to ProRes 422 or H.264, and a no-write geometry preview.
- Added desktop conversion panel and 11 automated geometry and FFmpeg tests (32 total).
- Updated documentation and explicitly limited the initial conversion to supported progressive SDR/non-rotated inputs.

## 0.2.0 — Verified card ingest

- Added validated copies to one or two destinations, including camera sidecar files.
- Added SHA-256 verification and a persistent JSON manifest.
- Added safe re-run behavior for already verified files, conflict reporting, and later verification.
- Added GUI panels and twelve ingest tests, bringing the total suite to 21 tests.
- Updated the English and Portuguese guides and documented limitations.

## 0.1.0 — Initial MVP

- Added local media inventory and exact duplicate groups.
- Added FFprobe metadata extraction and CSV/JSON export.
- Added ProRes Proxy and H.264 encoding with a dry-run option.
- Added standard project folders and an optional Tk desktop interface.
- Added automated tests, CI configuration, contribution guidelines and MIT license.
