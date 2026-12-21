import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from openpost.convert import conversion_jobs, convert, geometry
from openpost.core import probe


class GeometryTests(unittest.TestCase):
    def test_native_desqueeze(self):
        plan = geometry(1920, 1080, squeeze="1.5", canvas="native")
        self.assertEqual((plan["output_width"], plan["output_height"]), (2880, 1080))
        self.assertEqual(plan["filter"], "scale=2880:1080:flags=lanczos,setsar=1,setsar=1")

    def test_fit_preserves_image_in_16x9(self):
        plan = geometry(1920, 1080, squeeze="2", canvas="1080p", framing="fit")
        self.assertEqual((plan["scaled_width"], plan["scaled_height"]), (1920, 540))
        self.assertIn("pad=1920:1080", plan["filter"])

    def test_crop_fills_16x9(self):
        plan = geometry(1920, 1080, squeeze="1.5", canvas="1080p", framing="crop")
        self.assertEqual((plan["scaled_width"], plan["scaled_height"]), (2880, 1080))
        self.assertIn("crop=1920:1080", plan["filter"])

    def test_non_square_pixels_and_vertical(self):
        plan = geometry(1440, 1080, sar="4:3", squeeze="1", canvas="native")
        self.assertEqual((plan["output_width"], plan["output_height"]), (1920, 1080))
        vertical = geometry(1080, 1920, squeeze="1", canvas="1080p", framing="fit")
        self.assertEqual((vertical["scaled_width"], vertical["scaled_height"]), (608, 1080))

    def test_scope_canvas_and_even_dimensions(self):
        plan = geometry(4096, 2160, squeeze="1.33", canvas="scope-uhd")
        self.assertEqual((plan["output_width"], plan["output_height"]), (3840, 1608))
        self.assertEqual(plan["scaled_height"] % 2, 0)
        self.assertLessEqual(plan["scaled_height"], 1608)

    def test_invalid_inputs(self):
        for opts in ({"squeeze":"0"}, {"squeeze":"5"}, {"sar":"0:1"}, {"canvas":"unsupported"}, {"framing":"warp"}):
            with self.assertRaises(ValueError):
                geometry(1920, 1080, **opts)
        with self.assertRaises(ValueError):
            geometry(0, 1080)

    def test_safe_batch_mapping(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            source = root / "src"
            (source / "card").mkdir(parents=True)
            clip = source / "card" / "clip.mov"
            clip.touch()
            jobs = conversion_jobs(source, root/"output", "h264")
            self.assertEqual(jobs, [(clip,root/"output"/"card"/"clip.mp4")])
            with self.assertRaises(ValueError):
                conversion_jobs(source, source/"nested", "h264")
            (source / "card" / "clip.mp4").touch()
            with self.assertRaises(ValueError):
                conversion_jobs(source, root/"output", "h264")

    def test_rejects_original_as_output(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"clip.mov"
            path.touch()
            with self.assertRaises(ValueError):
                conversion_jobs(path, path, "prores")


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class ConversionIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.source = self.root/"source.mov"
        # A white test pattern makes the central image and letterbox empirically testable.
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=c=white:s=320x180:r=24",
                        "-f","lavfi","-i","sine=frequency=440:sample_rate=48000","-t","0.2",
                        "-c:v","mpeg4","-c:a","pcm_s16le","-timecode","01:00:00:00",str(self.source)],check=True)
        self.original = self.source.read_bytes()

    def tearDown(self):
        self.temp.cleanup()

    def test_prores_native_with_timecode(self):
        target = self.root/"desqueezed.mov"
        result = convert(self.source,target,squeeze="1.5",canvas="native")
        self.assertEqual(result[0]["status"],"created",result)
        info = probe(target)
        self.assertEqual((info["width"],info["height"]),(480,180))
        self.assertEqual(info["video_codec"],"prores")
        self.assertEqual(info["timecode"],"01:00:00:00")
        self.assertEqual(info["fps"],"24/1")
        self.assertTrue(info["audio_codec"])
        self.assertEqual(self.source.read_bytes(),self.original)

    def test_h264_fit_has_black_bars_and_protects_output(self):
        target = self.root/"delivery.mp4"
        result = convert(self.source,target,preset="h264",squeeze="1.5",canvas="1080p")
        self.assertEqual(result[0]["status"],"created",result)
        info = probe(target)
        self.assertEqual((info["width"],info["height"]),(1920,1080))
        self.assertEqual(info["video_codec"],"h264")
        raw = subprocess.run(["ffmpeg","-v","error","-i",str(target),"-frames:v","1","-f","rawvideo","-pix_fmt","gray","-"],check=True,capture_output=True).stdout
        self.assertLess(raw[960],20)
        self.assertGreater(raw[540*1920+960],225)
        previous = target.read_bytes()
        self.assertEqual(convert(self.source,target,preset="h264",squeeze="2")[0]["status"],"skipped")
        self.assertEqual(target.read_bytes(),previous)
        self.assertEqual(self.source.read_bytes(),self.original)

    def test_dry_run_does_not_create_output(self):
        target = self.root/"dry"/"preview.mov"
        result = convert(self.source,target,dry_run=True,squeeze="2")
        self.assertEqual(result[0]["status"],"planned",result)
        self.assertEqual(result[0]["plan"]["scaled_height"],540)
        self.assertFalse(target.parent.exists())
