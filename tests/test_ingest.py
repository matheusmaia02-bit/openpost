import json
import tempfile
import unittest
from pathlib import Path

from openpost.cli import main
from openpost.ingest import ingest, verify_manifest


class IngestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.card = self.root / "card"
        self.card.mkdir()
        self.primary = self.root / "primary"
        self.mirror = self.root / "mirror"
        self.report = self.root / "manifest.json"
        self.add("PRIVATE/M4ROOT/CLIP/C0001.MP4", b"video bytes")
        self.add("PRIVATE/M4ROOT/CLIP/C0001.XML", b"<sidecar/>")
        self.add(".metadata", b"card metadata")

    def tearDown(self):
        self.temp.cleanup()

    def add(self, relative, data):
        path = self.card / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def test_dual_ingest_preserves_complete_tree(self):
        original = {p.relative_to(self.card): p.read_bytes() for p in self.card.rglob("*") if p.is_file()}
        result = ingest(self.card, [self.primary, self.mirror], self.report)
        self.assertTrue(result["complete"])
        self.assertEqual(len(result["files"]), 3)
        for dest in (self.primary, self.mirror):
            for p, contents in original.items():
                self.assertEqual((dest / p).read_bytes(), contents)
                self.assertEqual((self.card / p).read_bytes(), contents)
            self.assertTrue(all(r["state"] == "verified" for r in verify_manifest(self.report, dest)))
        self.assertTrue(all(s["state"] == "copied_verified" for item in result["files"] for s in item["status"]))
        self.assertEqual(json.loads(self.report.read_text()), result)

    def test_resume_only_skips_verified_files(self):
        ingest(self.card, [self.primary], self.report)
        report2 = self.root / "second.json"
        result = ingest(self.card, [self.primary], report2)
        self.assertTrue(all(r["status"][0]["state"] == "already_verified" for r in result["files"]))

    def test_different_existing_file_not_overwritten(self):
        self.primary.mkdir()
        (self.primary / ".metadata").write_bytes(b"different")
        result = ingest(self.card, [self.primary, self.mirror], self.report)
        row = next(f for f in result["files"] if f["path"] == ".metadata")
        self.assertEqual(row["status"][0]["state"], "failed")
        self.assertEqual(row["status"][1]["state"], "copied_verified")
        self.assertEqual((self.primary / ".metadata").read_bytes(), b"different")

    def test_verify_modified_and_missing(self):
        ingest(self.card, [self.primary], self.report)
        (self.primary / ".metadata").write_bytes(b"card metadatb")
        (self.primary / "PRIVATE/M4ROOT/CLIP/C0001.XML").unlink()
        states = {r["path"]: r["state"] for r in verify_manifest(self.report, self.primary)}
        self.assertEqual(states[".metadata"], "mismatch")
        self.assertEqual(states["PRIVATE/M4ROOT/CLIP/C0001.XML"], "missing")
        self.assertEqual(states["PRIVATE/M4ROOT/CLIP/C0001.MP4"], "verified")

    def test_no_report_overwrite(self):
        self.report.write_text("existing")
        with self.assertRaises(FileExistsError):
            ingest(self.card, [self.primary], self.report)
        self.assertEqual(self.report.read_text(), "existing")
        self.assertFalse(self.primary.exists())

    def test_disallow_nested_and_duplicate_destinations(self):
        for dests in ([self.card / "bad"], [self.primary, self.primary], [self.primary, self.primary / "bad"]):
            with self.assertRaises(ValueError):
                ingest(self.card, dests, self.report)
        self.assertFalse(self.report.exists())

    def test_incomplete_manifest_rejected(self):
        ingest(self.card, [self.primary], self.report)
        data = json.loads(self.report.read_text())
        data["complete"] = False
        self.report.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            verify_manifest(self.report, self.primary)

    def test_manifest_path_traversal(self):
        ingest(self.card, [self.primary], self.report)
        data = json.loads(self.report.read_text())
        data["files"][0]["path"] = "../outside"
        self.report.write_text(json.dumps(data))
        results = verify_manifest(self.report, self.primary)
        self.assertEqual(results[0]["state"], "failed")
        self.assertIn("Invalid manifest path", results[0]["error"])

    def test_symlink_source_rejected(self):
        try:
            (self.card / "link").symlink_to(self.root, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable")
        with self.assertRaises(ValueError):
            ingest(self.card, [self.primary], self.report)

    def test_symlink_destination_rejected(self):
        self.primary.mkdir()
        try:
            (self.primary / "PRIVATE").symlink_to(self.card, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable")
        with self.assertRaises(ValueError):
            ingest(self.card, [self.primary], self.report)

    def test_cli_exit_status(self):
        self.assertEqual(main(["ingest", str(self.card), str(self.primary), "--report", str(self.report)]), 0)
        self.assertEqual(main(["verify", str(self.report), str(self.primary)]), 0)
        (self.primary / ".metadata").unlink()
        self.assertEqual(main(["verify", str(self.report), str(self.primary)]), 1)

    def test_case_collision_rejected(self):
        self.add("A.MOV", b"A")
        self.add("a.mov", b"B")
        if len([p for p in self.card.iterdir() if p.name.lower()=="a.mov"]) < 2:
            self.skipTest("Case-insensitive source filesystem")
        with self.assertRaises(ValueError):
            ingest(self.card, [self.primary], self.report)
