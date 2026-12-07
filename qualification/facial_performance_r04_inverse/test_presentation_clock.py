"""Original synthetic fixed-clock source admission; no protected media."""
import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest
from observe_video import extract_video, infer, FRAME_BYTES, FRAMES


class PresentationClock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)
        # Original coloured rectangles exercise the observer's fixed synthetic ROIs.
        frames = bytearray()
        for i in range(FRAMES):
            image = bytearray([40, 40, 40]) * (256 * 256)
            def rect(x, y, w, h, rgb):
                for yy in range(y, y+h):
                    off = (yy*256+x)*3
                    image[off:off+w*3] = bytes(rgb)*w
            rect(180-i, 156, 32, 32, (30, 100, 210))
            rect(90, 100, 16, 5+i%12, (30, 100, 210))
            rect(80, 140, 50, 5+i%12, (220, 30, 40))
            frames.extend(image)
        for label, offset in (("cfr", "0"), ("offset", "0.125")):
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", "256x256", "-r", "24", "-i", "pipe:0", "-frames:v", "48",
                            "-c:v", "libx264", "-threads", "1", "-pix_fmt", "yuv420p",
                            "-output_ts_offset", offset, str(cls.root/(label+".mp4"))],
                           input=frames, check=True, timeout=30)

    def test_exact_zero_origin_positive(self):
        path = self.root/"cfr.mp4"
        raw = extract_video(path)
        self.assertEqual(len(raw), FRAME_BYTES*FRAMES)
        report = infer(raw, hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual(report["status"], "IMAGE_VIDEO_DERIVED_UNCALIBRATED")
        self.assertEqual([x["sample_48khz"] for x in report["observations"]], list(range(0, 96000, 2000)))

    def test_nonzero_presentation_origin_rejected(self):
        with self.assertRaisesRegex(ValueError, "SOURCE_PRESENTATION_CLOCK_UNSUPPORTED"):
            extract_video(self.root/"offset.mp4")


if __name__ == "__main__":
    unittest.main()
