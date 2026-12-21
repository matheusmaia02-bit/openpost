import csv
import json
import tempfile
import unittest
from pathlib import Path

from openpost.core import create_project, discover, inventory, write_inventory, FOLDERS
from openpost.proxies import proxy_jobs


class MediaTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.source = self.root / "footage"
        self.source.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def add(self, name, data):
        p = self.source / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return p

    def test_content_duplicates(self):
        self.add("a.mov", b"same data")
        self.add("sub/b.MOV", b"same data")
        self.add("different.mp4", b"not alike")
        self.add("audio.wav", b"solo")
        self.add(".hidden.mov", b"same data")
        self.add("notes.txt", b"same data")
        rows = inventory(self.source)
        by_name = {r["path"]: r for r in rows}
        self.assertEqual(len(rows), 4)
        self.assertTrue(by_name["a.mov"]["duplicate_group"])
        self.assertEqual(by_name["a.mov"]["duplicate_group"], by_name["sub/b.MOV"]["duplicate_group"])
        self.assertEqual(by_name["different.mp4"]["duplicate_group"], "")
        self.assertEqual(by_name["audio.wav"]["sha256"], "")

    def test_report_formats_and_overwrite(self):
        self.add("=formula.mov", b"data")
        rows = inventory(self.source)
        out = write_inventory(rows, self.root / "report.csv")
        with out.open() as f:
            self.assertEqual(next(csv.DictReader(f))["path"], "'=formula.mov")
        j = write_inventory(rows, self.root / "report.json")
        self.assertEqual(json.loads(j.read_text())[0]["path"], "=formula.mov")
        with self.assertRaises(FileExistsError):
            write_inventory(rows, j)

    def test_project_creation_is_idempotent(self):
        project = create_project(self.root / "project")
        file = project / FOLDERS[0] / "original.mov"
        file.write_bytes(b"original")
        create_project(project)
        self.assertEqual(file.read_bytes(), b"original")
        self.assertEqual(len(list(project.iterdir())), len(FOLDERS))

    def test_hidden_and_symlinks(self):
        file = self.add("visible.mov", b"clip")
        self.add(".x/hidden.mov", b"clip")
        try:
            (self.source / "link.mov").symlink_to(file)
        except (OSError, NotImplementedError):
            pass
        self.assertEqual(discover(self.source), [file])

    def test_proxy_mapping_preserves_subdirs(self):
        original = self.add("A/camera.mov", b"clip")
        self.add("B/camera.mov", b"clip")
        self.add("audio.wav", b"audio")
        target = self.root / "proxies"
        jobs = proxy_jobs(self.source, target)
        self.assertEqual(jobs[0], (original, target / "A/camera.mov"))
        self.assertEqual(len(jobs), 2)

    def test_rejects_nested_output(self):
        with self.assertRaises(ValueError):
            proxy_jobs(self.source, self.source / "output")

    def test_rejects_collisions(self):
        self.add("clip.mxf", b"clip")
        self.add("clip.mp4", b"clip")
        with self.assertRaises(ValueError):
            proxy_jobs(self.source, self.root / "proxy")

    def test_invalid_report_extension(self):
        with self.assertRaises(ValueError):
            write_inventory([], self.root / "report.txt")
