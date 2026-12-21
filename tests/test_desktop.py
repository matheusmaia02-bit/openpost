import csv
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import build_mac
from openpost import media_tools as mt, __version__
from openpost.proxies import generate, proxy_jobs, summary, export_csv
from openpost.convert import conversion_jobs


class DesktopTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.src = self.root / "src"
        self.src.mkdir()
        self.dest = self.root / "out"
        self.clip = self.src / "test.mov"
        mt.choose()
        self.addCleanup(mt.choose)

    def test_symlink_temp_root(self):
        self.clip.touch()
        alias = self.root / "alias"
        try:
            alias.symlink_to(self.root, target_is_directory=True)
        except OSError:
            self.skipTest("Directory symlink unavailable")
        self.assertEqual(proxy_jobs(alias / "src", alias / "out"), [(self.clip, self.dest / "test.mov")])
        self.assertEqual(conversion_jobs(alias / "src", alias / "out", "h264"), [(self.clip, self.dest / "test.mp4")])

    def test_bundle_structure(self):
        archive = build_mac.build(self.root / "Mac.zip")
        with zipfile.ZipFile(archive) as z:
            self.assertIsNone(z.testzip())
            base = "OpenPost " + __version__ + "/OpenPost.app/Contents/"
            info = plistlib.loads(z.read(base + "Info.plist"))
            self.assertEqual(info["CFBundleShortVersionString"], __version__)
            self.assertTrue(z.getinfo(base + "MacOS/" + info["CFBundleExecutable"]).external_attr >> 16 & 0o111)
            self.assertEqual(z.read(base + "Resources/OpenPost.icns")[:4], b"icns")
            self.assertIn(base + "Resources/openpost/gui.py", z.namelist())
            self.assertFalse(any("__pycache__" in name for name in z.namelist()))

    def test_selection(self):
        self.clip.touch()
        (self.src / "other.mov").touch()
        self.assertEqual(proxy_jobs([self.clip], self.dest), [(self.clip, self.dest / "test.mov")])
        with self.assertRaises(ValueError):
            proxy_jobs([self.clip, self.clip], self.dest)
        with self.assertRaises(ValueError):
            proxy_jobs([self.clip], self.src / "nested")

    def test_csv_new_file_and_escaping(self):
        path = self.root / "export.csv"
        export_csv([{"error": "=unsafe"}], path)
        with path.open(encoding="utf-8-sig") as f:
            self.assertEqual(next(csv.DictReader(f))["error"], "'=unsafe")
        with self.assertRaises(FileExistsError):
            export_csv([], path)

    def test_invalid_tool_choice(self):
        with self.assertRaises(ValueError):
            mt.choose(self.src)

    @patch.object(mt, "candidates", return_value=[("old", "oldprobe"), ("new", "newprobe")])
    def test_avoid_original_70(self, _):
        with patch.object(mt, "version", side_effect=lambda p: "7.0" if p.startswith("old") else "7.1"):
            self.assertEqual(mt.tool("ffmpeg"), "new")
            self.assertEqual(mt.tool("ffprobe"), "newprobe")

    @patch.object(mt, "candidates", return_value=[("a", "aprobe"), ("b", "bprobe")])
    @patch.object(mt, "version", return_value="7.1")
    def test_retry_old_infe_and_switch_pair(self, *_):
        results = [subprocess.CompletedProcess([], 1, "", "infe: version < 2 not supported"),
                   subprocess.CompletedProcess([], 0, '{"streams":[]}', "")]
        with patch.object(subprocess, "run", side_effect=results) as run:
            self.assertEqual(mt.read_media(self.clip), {"streams": []})
            self.assertEqual(run.call_count, 2)
            self.assertEqual(mt.tool("ffmpeg"), "b")

    @patch.object(mt, "candidates", return_value=[("a", "aprobe"), ("b", "bprobe")])
    @patch.object(mt, "version", return_value="7.1")
    def test_show_stderr_and_no_unrelated_retry(self, *_):
        with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", "unreadable clip")) as run:
            with self.assertRaisesRegex(RuntimeError, "unreadable clip"):
                mt.read_media(self.clip)
            self.assertEqual(run.call_count, 1)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_partial_batch_progress_and_sizes(self):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=24",
                        "-t", "1", "-c:v", "mpeg4", str(self.clip)], check=True)
        (self.src / "bad.mov").write_bytes(b"invalid")
        (self.src / "skip.mov").touch()
        self.dest.mkdir()
        (self.dest / "skip.mov").write_bytes(b"keep")
        events = []
        results = generate(self.src, self.dest, on_update=events.append)
        data = summary(results)
        self.assertEqual([data[k] for k in ("created", "skipped", "failed")], [1, 1, 1])
        self.assertIn("ffprobe", results[0]["error"])
        self.assertEqual(data["source_bytes"], self.clip.stat().st_size)
        self.assertEqual(data["output_bytes"], (self.dest / "test.mov").stat().st_size)
        self.assertAlmostEqual(data["reduction_pct"], 100 * (1 - data["output_bytes"] / data["source_bytes"]))
        self.assertGreater(data["seconds"], 0)
        self.assertEqual(events[0]["percent"], 0)
        self.assertEqual(events[-1]["percent"], 100)
        self.assertTrue(any(e["speed"] and e["remaining"] is not None for e in events))
        self.assertEqual((self.dest / "skip.mov").read_bytes(), b"keep")

    @unittest.skipUnless(os.getenv("DISPLAY") and shutil.which("ffmpeg"), "Graphical display required")
    def test_failed_job_gui(self):
        import tkinter as tk
        from tkinter import ttk
        from openpost.gui import main
        import time
        self.clip.write_bytes(b"broken")
        def children(w):
            for child in w.winfo_children():
                yield child
                yield from children(child)
        def interact(root):
            try:
                root.update()
                buttons = {b.cget("text"): b for b in children(root) if isinstance(b, ttk.Button)}
                buttons["Gerar proxies"].invoke()
                deadline = time.monotonic() + 15
                while not buttons["Exportar CSV…"].instate(["!disabled"]) and time.monotonic() < deadline:
                    root.update()
                    time.sleep(.02)
                log = next(c for c in children(root) if isinstance(c, tk.Text)).get("1.0", "end")
                self.assertIn("1 falha", log)
                self.assertIn("ffprobe", log)
                self.assertNotIn("Concluído", log)
            finally:
                root.destroy()
        with patch.object(tk.Tk, "mainloop", interact):
            main([self.clip])
