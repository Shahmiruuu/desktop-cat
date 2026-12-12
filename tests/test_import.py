"""Feeds the importer the kinds of imperfect sheets image makers produce.  Run: python -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import import_cat  # noqa: E402

rng = np.random.default_rng(7)


def sheet(size=(1024, 1536), bg=(255, 0, 255), jitter=0, recolour=None, crowd=1.0):
    """Lay the built-in poses out again: 4 across, 5 down."""
    W, H = size
    out = Image.new("RGBA", size, (*bg, 255) if bg else (0, 0, 0, 0))
    cw, ch = W / 4, H / 5
    for r, name in enumerate(import_cat.ROWS):
        for k in range(4):
            im = Image.open(ROOT / "default_cat" / f"{name}_{k}.png")
            im = im.crop(im.getbbox())
            s = min(cw / 340, ch / 270) * .94 * crowd
            im = im.resize((int(im.width * s), int(im.height * s)), Image.Resampling.LANCZOS)
            if recolour:
                a = np.array(im).astype(float)
                a[..., :3] = np.clip(a[..., :3] * recolour[0] + recolour[1], 0, 255)
                im = Image.fromarray(a.astype(np.uint8))
            dx, dy = (rng.integers(-jitter, jitter + 1, 2) if jitter else (0, 0))
            out.paste(im, (int(cw * (k + .5) - im.width / 2 + dx), int(ch * (r + 1) - im.height - 6 * s + dy)), im)
    return out


class ImportTest(unittest.TestCase):
    def run_sheet(self, im, fmt="PNG", sure=True, **kw):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / f"s.{fmt.lower()}"
            (im if fmt == "PNG" else im.convert("RGB")).save(p, fmt, **kw)
            got = import_cat.build(p, Path(t) / "out")
            if sure is not None:
                self.assertEqual(got, sure)
            frames = {f.stem: np.array(Image.open(f)) for f in (Path(t) / "out").glob("*_?.png")}
        self.assertEqual(len(frames), 20)
        for n, a in frames.items():
            on = a[..., 3] > 0
            self.assertGreater(on.mean(), .12, n)
            self.assertTrue(on[-2:].any(), f"{n} floats above the floor")
            c = a[on][:, :3].astype(int)
            pink = (np.minimum(c[:, 0], c[:, 2]) - c[:, 1] > 90).mean()
            self.assertLess(pink, .01, f"{n} kept background")
        self.assertGreater((frames["sit_0"][..., 3] > 0).any(1).sum(), (frames["sleep_0"][..., 3] > 0).any(1).sum())
        return frames

    def test_example(self):
        self.run_sheet(Image.open(ROOT / "docs" / "example_sheet.png"))

    def test_uneven_spacing(self):
        self.run_sheet(sheet(jitter=8, crowd=.85))

    def test_jpeg(self):
        self.run_sheet(sheet(), "JPEG", quality=70)

    def test_off_colour_noisy_magenta(self):
        a = np.array(sheet(bg=(236, 24, 226)).convert("RGB")).astype(int)
        self.run_sheet(Image.fromarray(np.clip(a + rng.integers(-9, 10, a.shape), 0, 255).astype(np.uint8)))

    def test_transparent(self):
        self.run_sheet(sheet(bg=None))

    def test_black_white_and_ginger_cats(self):
        for name, c in {"black": (.22, 8), "white": (.35, 165), "ginger": (np.array([1.5, 1, .55]), 0)}.items():
            with self.subTest(name):
                self.run_sheet(sheet(recolour=c))

    def test_green_background(self):
        self.run_sheet(sheet(bg=(0, 255, 0)))

    def test_landscape_and_square(self):
        for size in ((1536, 1024), (1024, 1024), (2048, 3072)):
            with self.subTest(size):
                self.run_sheet(sheet(size))

    def test_stray_hearts_and_dust(self):
        im = sheet()
        for x, y in rng.integers(20, 1000, (25, 2)):
            im.paste((230, 80, 100, 255), (int(x), int(y), int(x) + 5, int(y) + 5))
        self.run_sheet(im, sure=None)

    def test_touching_cats_fall_back_to_grid(self):
        im = sheet()
        im.paste((90, 70, 50, 255), (110, 205, 410, 222))
        self.run_sheet(im, sure=False)

    def test_bad_pictures_explain_themselves(self):
        yy, xx = np.mgrid[:1500, :1000]
        board = np.where(((xx // 20 + yy // 20) % 2)[..., None], 255, 190).astype(np.uint8) * np.ones(3, np.uint8)
        few = Image.new("RGB", (1000, 1500), (255, 0, 255))
        few.paste((90, 70, 50), (100, 100, 300, 300))
        for im in (Image.fromarray(board), few, Image.new("RGB", (1000, 1500), (255, 0, 255)), Image.new("RGB", (50, 50))):
            with self.assertRaises(import_cat.SheetError):
                self.run_sheet(im)
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "x.png"
            p.write_bytes(b"not a picture")
            with self.assertRaises(import_cat.SheetError):
                import_cat.build(p, Path(t) / "o")


if __name__ == "__main__":
    unittest.main()
