"""The Grudgez face print (0.2.0): the flat artwork laid on the 3D box by tools/render_pedal.py.

    python tools/face_paint.py            writes tools/chassis/face.png (the texture)

Stone-washed raw aluminium with hand-stamped black capitals, after the maker's photo (briefs/Grudgez-ref, never
shipped): VOLUME / MIX / LpF under the knob column, FREQ under the big knob, SQ | SI and HI | LO beside the two toggles,
our model code bottom right. Our mark (Greasy.wtf) and our name sit where the maker's name sits on the real box. No
brand or product name of the real pedal. Everything is drawn from code with fixed seeds. MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_geom as G  # noqa: E402
import gc_mark  # noqa: E402

K = 4                                                # texture pixels per face unit
FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
ALU = (186, 187, 187)
INK = (22, 22, 24)


def stone_wash(w, h, seed=11):
    """A stone-washed finish like the photo: a fine mottled grain at four scales plus short brushed flecks."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    for radius, amp in ((0.8, 3.4), (2.5, 3.6), (9.0, 3.0), (30.0, 3.4)):
        n = Image.fromarray(np.clip(rng.normal(128, 50, (h, w)), 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(radius * K))
        a = np.asarray(n, dtype=np.float32)
        acc += amp * (a - a.mean()) / (a.std() + 1e-6)
    fl = np.zeros((h, w), dtype=np.float32)
    for _ in range(int(w * h / (200 * K * K))):
        x, y, ln = int(rng.integers(0, w)), int(rng.integers(0, h)), int(rng.integers(3 * K, 10 * K))
        fl[y, x:x + ln] += float(rng.choice((-4.0, 4.0)))
    lum = np.array(ALU, np.float32)[None, None, :] + (acc + fl)[:, :, None]
    return lum


class Ink:
    """The black print as an 8-bit mask at K pixels per face unit."""

    def __init__(self):
        self.m = Image.new("L", (G.FW * K, G.FH * K), 0)

    def stamp(self, xy, text, size, seed, track=2.0, jitter=1.0, gaps=None):
        """Hand-stamped capitals, centred on xy (face units): each letter struck on its own, a little off the baseline and
        the spacing, turned a degree or two, its strength varying."""
        rnd = random.Random(seed)
        fnt = ImageFont.truetype(FONT_SEMI, int(round(size * K * 2)))
        tmp = ImageDraw.Draw(Image.new("L", (4, 4)))
        widths = [tmp.textlength(ch, font=fnt) / 2.0 for ch in text]
        gaps = gaps or {}
        total = sum(widths) + track * K * (len(text) - 1) + sum(g * K for g in gaps.values())
        x = xy[0] * K - total / 2
        asc, desc = fnt.getmetrics()
        y0 = xy[1] * K - (asc + desc) / 4.0 + desc * 0.17
        for i, (ch, w_) in enumerate(zip(text, widths)):
            x += gaps.get(i, 0) * K
            if ch != " ":
                dx, dy = rnd.uniform(-1.0, 1.0) * jitter * K, rnd.uniform(-1.7, 1.7) * jitter * K
                pad = int(size * K * 0.6)
                lay = Image.new("L", (int(w_ * 2 + 4 * pad), int((asc + desc) + 4 * pad)), 0)
                ImageDraw.Draw(lay).text((2 * pad, 2 * pad), ch, font=fnt, fill=int(rnd.uniform(228, 255)))
                lay = lay.rotate(rnd.uniform(-2.6, 2.6) * jitter, resample=Image.BICUBIC)
                lay = lay.resize((lay.width // 2, lay.height // 2), Image.LANCZOS)
                px, py = int(round(x + dx - pad)), int(round(y0 + dy - pad))
                region = self.m.crop((px, py, px + lay.width, py + lay.height))
                self.m.paste(ImageChops.lighter(region, lay), (px, py))
            x += w_ + track * K + rnd.uniform(-0.8, 1.2) * jitter * K

    def mark(self, cx, cy, width):
        m = gc_mark.mask(int(width * K))
        px, py = int(cx * K - m.width / 2), int(cy * K - m.height / 2)
        region = self.m.crop((px, py, px + m.width, py + m.height))
        self.m.paste(ImageChops.lighter(region, m), (px, py))
        return m.height / K


def paint():
    """The whole top face as an RGB image, FW*K x FH*K."""
    w, h = G.FW * K, G.FH * K
    metal = stone_wash(w, h)
    ink = Ink()
    size = 26
    # knob names under the knobs (small, widely tracked: "VOLU ME" with a gap, "M I X", "L p F", "F R E Q")
    cx = G.SMALL["Level"][0]
    ink.stamp((cx, 188), "VOLUME", size, seed=101, track=5.0, gaps={4: 8})
    ink.stamp((cx, 377), "MIX", size, seed=102, track=11.0)
    ink.stamp((cx, 564), "LpF", size, seed=103, track=11.0)
    ink.stamp((G.BIG["Freq"][0], 358), "FREQ", size, seed=104, track=10.0)
    # toggle legends
    for nm, x, key, seed in (("SQ", 606, "Wave", 111), ("SI", 740, "Wave", 112), ("HI", 613, "Range", 113), ("LO", 742, "Range", 114)):
        ink.stamp((x, G.TOGGLES[key][1]), nm, size, seed=seed, track=10.0)
    # top: our mark, our name small under it; bottom right: the model code
    mh = ink.mark(556, 34, 138)
    ink.stamp((556, 34 + mh / 2 + 17), "GRUDGEZ", 18, seed=5, track=8.0)
    ink.stamp((712, 573), "GRDZ 1209", 21, seed=9, track=4.0, gaps={4: 5})
    m = np.asarray(ink.m.filter(ImageFilter.GaussianBlur(0.35 * K * 0.5)), np.float32)[..., None] / 255.0
    black = np.array(INK, np.float32)[None, None, :]
    col = metal * (1 - m * 0.97) + black * m * 0.97
    return Image.fromarray(np.clip(col, 0, 255).astype(np.uint8), "RGB")


if __name__ == "__main__":
    out_dir = os.path.join(HERE, "chassis")
    os.makedirs(out_dir, exist_ok=True)
    im = paint()
    im.save(os.path.join(out_dir, "face.png"), optimize=True)
    print("face_paint: %dx%d -> %s" % (im.width, im.height, os.path.join(out_dir, "face.png")))
