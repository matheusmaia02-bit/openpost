import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from openpost.core import inventory
from openpost.proxies import generate


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class IntegrationTests(unittest.TestCase):
    def test_real_media_scan_and_both_proxy_presets(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            source = root / "source"
            source.mkdir()
            original = source / "clip.mov"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=640x480:rate=24",
                            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000", "-t", "0.5",
                            "-c:v", "mpeg4", "-c:a", "pcm_s16le", "-timecode", "01:00:00:00", str(original)], check=True)
            before = original.read_bytes()
            row = inventory(source, metadata=True)[0]
            self.assertEqual(row["width"], 640)
            self.assertEqual(row["timecode"], "01:00:00:00")
            self.assertEqual(row["fps"], "24/1")
            for preset, codec in (("prores", "prores"), ("h264", "h264")):
                target = root / preset
                results = generate(source, target, preset=preset, height=540)
                self.assertEqual(results[0]["status"], "created", results)
                output = Path(results[0]["output"])
                media = inventory(target, metadata=True)[0]
                self.assertEqual(media["video_codec"], codec)
                self.assertEqual(media["height"], 480)
                self.assertEqual(media["fps"], "24/1")
                self.assertTrue(media["audio_codec"])
                self.assertEqual(media["timecode"], "01:00:00:00")
                snapshot = output.read_bytes()
                self.assertEqual(generate(source, target, preset=preset)[0]["status"], "skipped")
                self.assertEqual(output.read_bytes(), snapshot)
            self.assertEqual(original.read_bytes(), before)
