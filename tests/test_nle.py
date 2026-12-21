import contextlib
import importlib.util
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from openpost.nle import compare, pack, verify
from openpost.nle_helpers import write_helpers

quiet = lambda _: None


class HelpersTest(unittest.TestCase):
    def test_exported_helpers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_helpers(root)
            compile((root / "resolve_attach.py").read_text(), "resolve_attach.py", "exec")
            manifest = json.loads((root / "premiere-uxp/manifest.json").read_text())
            self.assertEqual(manifest["host"]["app"], "premierepro")
            if shutil.which("node"):
                subprocess.run(["node", "--check", str(root / "premiere-uxp/index.js")], check=True)

    def test_audio_mismatch(self):
        meta = dict(fps="24/1", frames="24", duration="1", timecode="01:00:00:00",
                    display_aspect="16/9", field_order="progressive", rotation=False,
                    transfer=None, nominal_fps="24/1", audio=[dict(channels=2, channel_layout="stereo", sample_rate="48000")])
        other = dict(meta, audio=[])
        errors, _ = compare(meta, other)
        self.assertIn("Different audio track count", errors)
        self.assertEqual(compare(meta, meta), ([], []))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class PackTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.src = self.root / "originals"
        self.src.mkdir()
        self.dst = self.root / "proxies"
        self.bundle = self.root / "bundle"
        self.clip = self.src / "camera.mov"

    def create(self, path, fps=24, tc=True):
        path.parent.mkdir(parents=True, exist_ok=True)
        cmd = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=size=320x180:rate={fps}",
               "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000", "-t", "1",
               "-c:v", "mpeg4", "-c:a", "pcm_s16le"]
        if tc:
            cmd += ["-timecode", "01:00:00:00"]
        subprocess.run(cmd + [str(path)], check=True)

    def test_new_pair_and_tampering(self):
        self.create(self.clip)
        original = self.clip.read_bytes()
        rows = pack(self.src, self.dst, self.bundle, progress=quiet)
        self.assertEqual(rows[0]["status"], "eligible", rows)
        self.assertEqual(self.clip.read_bytes(), original)
        self.assertEqual(verify(self.bundle / "proxy-map.json", quiet)[0]["status"], "verified")
        with (self.dst / "camera.mov").open("ab") as f:
            f.write(b"changed")
        self.assertEqual(verify(self.bundle / "proxy-map.json", quiet)[0]["status"], "failed")

    def test_existing_matching_metadata_not_eligible(self):
        self.create(self.clip)
        self.create(self.dst / "camera.mov")
        rows = pack(self.src, self.dst, self.bundle, audit_only=True, progress=quiet)
        self.assertEqual(rows[0]["status"], "review")
        self.assertEqual(verify(self.bundle / "proxy-map.json", quiet), [])

    def test_wrong_fps_rejected(self):
        self.create(self.clip)
        self.create(self.dst / "camera.mov", fps=25)
        rows = pack(self.src, self.dst, self.bundle, audit_only=True, progress=quiet)
        self.assertEqual(rows[0]["status"], "incompatible")

    def test_no_timecode_review(self):
        self.create(self.clip, tc=False)
        rows = pack(self.src, self.dst, self.bundle, progress=quiet)
        self.assertEqual(rows[0]["status"], "review", rows)

    def test_missing_and_no_overwrite(self):
        self.create(self.clip)
        rows = pack(self.src, self.dst, self.bundle, audit_only=True, progress=quiet)
        self.assertEqual(rows[0]["status"], "missing")
        with self.assertRaises(FileExistsError):
            pack(self.src, self.dst, self.bundle, audit_only=True, progress=quiet)

    def test_nested_bundle_rejected(self):
        self.create(self.clip)
        with self.assertRaises(ValueError):
            pack(self.src, self.dst, self.src / "bundle", progress=quiet)
