"""Cut a 4-column x 5-row cat pose sheet into animation frames.

usage: py import_cat.py my_cat_sheet.png
Rows, top to bottom: walk, run, sit, happy, sleep. The cat faces RIGHT in walk/run.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROWS, COLS = ["walk", "run", "sit", "happy", "sleep"], 4
HERE = Path(__file__).resolve().parent
class SheetError(Exception):
    """The picture can't be used; the message says what to do."""


SIT_HEIGHT = 256  # stored size of the sitting cat; the pet scales down from this


def cut_background(img):
    """Return an RGBA array with the background made transparent."""
    a = np.array(img.convert("RGBA"))
    if (a[..., 3] < 20).mean() > 0.15:
        return a
    rgb = a[..., :3].astype(int)
    border = np.concatenate([rgb[:4].reshape(-1, 3), rgb[-4:].reshape(-1, 3),
                             rgb[:, :4].reshape(-1, 3), rgb[:, -4:].reshape(-1, 3)])
    bg = np.median(border, axis=0)
    spread = np.abs(border - bg).max(axis=1)
    if (spread > 45).mean() > 0.25:
        raise SheetError("The background isn't one flat colour.\n\n"
                         "Ask the image maker for the same sheet on a solid magenta #FF00FF background.")
    near = np.sqrt(((rgb - bg) ** 2).sum(axis=2)) < 90
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    if bg[0] > 180 and bg[2] > 180 and bg[1] < 110:
        # magenta: no cat is this colour, so clear it everywhere, gaps included
        near |= (np.minimum(r, b) - g > 70)
    else:
        # other colours may also be in the fur: clear only what touches the edge
        lab, _ = ndimage.label(near)
        edge = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
        near = np.isin(lab, edge[edge > 0])
    near = ndimage.binary_dilation(near)  # shave the 1px colour fringe
    a[near] = 0
    return a


def find_cats(a):
    """Return 20 boolean masks in reading order."""
    solid = a[..., 3] > 100
    h, w = solid.shape
    lab, n = ndimage.label(ndimage.binary_dilation(solid, iterations=2))
    want = len(ROWS) * COLS
    if n:
        area = ndimage.sum(solid, lab, range(1, n + 1))
        big = [i + 1 for i in np.argsort(area)[::-1] if area[i] > 0.2 * np.median(np.sort(area)[-want:])]
        if len(big) == want:
            c = {i: ndimage.center_of_mass(lab == i) for i in big}
            by_y = sorted(big, key=lambda i: c[i][0])
            order = [i for r in range(len(ROWS))
                     for i in sorted(by_y[r * COLS:(r + 1) * COLS], key=lambda i: c[i][1])]
            return [solid & (lab == i) for i in order], True
    # touching or missing cats: fall back to an even grid, biggest blob per cell
    out = []
    for r in range(len(ROWS)):
        for k in range(COLS):
            m = np.zeros_like(solid)
            s = np.s_[r * h // len(ROWS):(r + 1) * h // len(ROWS), k * w // COLS:(k + 1) * w // COLS]
            l2, n2 = ndimage.label(solid[s])
            if not n2:
                raise SheetError(f"No cat found in row {r + 1}, column {k + 1}.\n\n"
                                 "The picture needs 20 cats: 4 across and 5 down.")
            m[s] = l2 == 1 + np.argmax(ndimage.sum(solid[s], l2, range(1, n2 + 1)))
            out.append(m)
    return out, False


def build(path, out_dir=HERE / "my_cat"):
    """Save the 20 frames. Returns True if every pose was cleanly separate."""
    try:
        img = Image.open(path)
        img.load()
    except OSError:
        raise SheetError("That file isn't a picture I can open. Save it as a PNG and try again.")
    if min(img.size) < 300:
        raise SheetError("That picture is too small. Download the full-size version.")
    img.thumbnail((2400, 3000))
    a = cut_background(img)
    masks, sure = find_cats(a)
    crops = []
    for m in masks:
        ys, xs = np.where(m)
        s = np.s_[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        c = a[s].copy()
        c[~m[s]] = 0
        crops.append(Image.fromarray(c))
    sit = ROWS.index("sit") * COLS
    scale = SIT_HEIGHT / np.median([c.height for c in crops[sit:sit + COLS]])
    pixelated = Image.Resampling.NEAREST if scale >= 2 else Image.Resampling.LANCZOS
    crops = [c.resize((max(1, round(c.width * scale)), max(1, round(c.height * scale))), pixelated)
             for c in crops]
    W, H = max(c.width for c in crops), max(c.height for c in crops)
    out_dir.mkdir(exist_ok=True)
    preview = Image.new("RGB", (W * COLS, H * len(ROWS)), (70, 90, 140))
    for n, c in enumerate(crops):
        r, k = divmod(n, COLS)
        f = Image.new("RGBA", (W, H))
        f.paste(c, ((W - c.width) // 2, H - c.height))  # feet on the bottom edge
        f.save(out_dir / f"{ROWS[r]}_{k}.png")
        preview.paste(f, (k * W, r * H), f)
    preview.thumbnail((1200, 1200))
    preview.save(out_dir / "preview.png")
    return sure


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        ok = build(sys.argv[1])
    except SheetError as e:
        sys.exit(str(e))
    print("Found all 20 poses." if ok else "Split evenly; check my_cat/preview.png.")
