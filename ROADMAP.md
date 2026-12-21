# Roadmap

## 0.1 — Initial MVP

- [x] Project folder scaffolding
- [x] CSV/JSON media inventory
- [x] SHA-256 duplicate detection
- [x] ProRes Proxy and H.264 batch generation
- [x] Optional desktop UI
- [x] Automated tests using synthetic clips
- [ ] Native macOS and Windows validation
- [ ] Editor feedback using real-world workflows

## 0.2 — Verified ingest

- [x] Copy complete regular-file card trees, including sidecars
- [x] One or two non-overlapping output folders
- [x] SHA-256 staged and final read-back verification
- [x] JSON audit manifest, resume by checksum, and separate verification command
- [x] Desktop ingest and verify panels
- [x] Automated tests for conflicts, altered/missing files, and path safety
- [ ] Validate real camera cards and external SSDs (including exFAT) on macOS

## 0.3 — Anamorphic and format conversion

- [x] Rational square-pixel desqueeze geometry
- [x] native, 16:9 HD/UHD, scope and vertical canvas presets
- [x] Fit and crop framing, geometry preview without writing
- [x] ProRes 422 and H.264 transcoding with audio
- [x] Individual clip and CLI batch conversion, with non-overwriting outputs
- [x] Desktop conversion panel
- [x] Synthetic clip integration tests
- [ ] Validate real anamorphic camera clips and color/timecode behavior in NLEs

## 0.4 — Proxy audit and editor handoff

- [x] Source/proxy fingerprints and technical checks
- [x] JSON/CSV handoff, verification and GUI
- [x] Experimental Premiere UXP panel and Resolve script exports
- [x] Synthetic media and adapter syntax tests
- [ ] Validate proxy attachment in real Premiere and Resolve sessions
- [ ] Validate real camera formats, timing and multichannel layout

## 0.5 — Desktop preview

- [x] Automatic FFmpeg pair discovery, alternate probe on old infe headers and session picker
- [x] Resolved temporary path tests and failure diagnostics
- [x] Portuguese desktop, per-clip ETA, batch progress, reduction and CSV
- [x] Unsigned macOS launcher, document event hooks and setup guide
- [x] Document the 0.4 Mac test and manual Resolve link
- [ ] Confirm Finder launch, drag-and-drop and a fresh proxy batch on Apple Silicon
- [ ] Package a standalone, signed and notarized release

## Next iterations (proposed)

- Verify camera timecode, multi-channel audio, and proxy relinking in Premiere Pro and DaVinci Resolve.
- Add resumable jobs for long proxy batches.
- Add an explicit cancellation mechanism.
- Document color-managed and anamorphic workflows.
- Evaluate optional preservation of filesystem metadata and better large-card checkpoint performance.
- Harden experimental adapters after real-host validation.

Priorities will be adjusted based on actual user feedback. No release dates are promised.
