"""Hardware drawing helpers for Grudgez (numpy height-map lighting; after plugins/Tallyz/tools/make_skin.py, copied)."""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SS = 4
NICKEL = np.array([1.0, 0.975, 0.93], np.float32)


def down(im, w, h):
    """Downsample an RGBA render; premultiplied, so transparent pixels do not bleed their colour into the edge."""
    if im.mode == "RGBA":
        return im.convert("RGBa").resize((w, h), Image.LANCZOS).convert("RGBA")
    return im.resize((w, h), Image.LANCZOS)



    im.alpha_composite(layer.crop((sx, sy, ex, ey)), (x + sx, y + sy))


# ------------------------------------------------------------------------------------------------------------------
# Relief shading: a height map under one top-left light (after plugins/Skullcrushz/tools/fs_art.py, numpy only)
# ------------------------------------------------------------------------------------------------------------------
_L = np.array([-0.46, -0.62, 0.64])
_L /= np.linalg.norm(_L)
_HV = _L + np.array([0.0, 0.0, 1.0])
_HV /= np.linalg.norm(_HV)


def gblur(a, sigma):
    """Gaussian blur of a float array (three box blurs by cumulative sums, edges repeated)."""
    if sigma <= 0.3:
        return a.astype(np.float32)
    w = max(1, int(round(math.sqrt(4.0 * sigma * sigma + 1.0))))
    if w % 2 == 0:
        w += 1
    r = w // 2
    out = a.astype(np.float32)
    for _ in range(3):
        for ax in (0, 1):
            pad = [(r + 1, r) if i == ax else (0, 0) for i in range(2)]
            cs = np.cumsum(np.pad(out, pad, mode="edge"), axis=ax, dtype=np.float64)
            n = out.shape[ax]
            out = ((np.take(cs, np.arange(w, w + n), axis=ax) - np.take(cs, np.arange(0, n), axis=ax)) / w).astype(np.float32)
    return out


def normals(Hm):
    gy, gx = np.gradient(Hm.astype(np.float32))
    inv = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
    return -gx * inv, -gy * inv, inv


def shade(Hm, amb=0.55, gloss=0.12, shin=16):
    """(diffuse factor, specular add) of height map Hm; a flat surface gets (1, 0)."""
    nx, ny, nz = normals(Hm)
    diff = np.clip(nx * _L[0] + ny * _L[1] + nz * _L[2], 0.0, None)
    sh = (amb + (1.0 - amb) * diff) / (amb + (1.0 - amb) * _L[2])
    sp = np.clip(nx * _HV[0] + ny * _HV[1] + nz * _HV[2], 0.0, 1.0) ** shin - _HV[2] ** shin
    return sh.astype(np.float32), (255.0 * gloss * np.clip(sp, 0.0, None)).astype(np.float32)


def lit(A, Hm, amb=0.55, gloss=0.12, shin=16):
    """Shade albedo A (a colour or an (h, w, 3) array) by height map Hm; float RGB 0..255."""
    sh, sp = shade(Hm, amb, gloss, shin)
    A = np.asarray(A, np.float32)
    if A.ndim == 1:
        A = A[None, None, :]
    return np.clip(A * sh[..., None] + sp[..., None], 0, 255)


_ENV_S = [-1.0, -0.55, -0.22, -0.06, 0.12, 0.38, 0.64, 0.84, 0.95, 1.0]
_ENV_V = [168, 150, 96, 54, 76, 150, 208, 238, 252, 255]


def chrome(Hm, tint=NICKEL, gain=1.0):
    """Polished metal: the surface mirrors a studio (bright key at the top left, a dark band at the horizon, a soft
    bounce from below). A flat top reads light silver; a bevel turns through white, the dark band and the bounce."""
    nx, ny, nz = normals(Hm)
    rx, ry, rz = 2.0 * nz * nx, 2.0 * nz * ny, 2.0 * nz * nz - 1.0
    s = rx * _L[0] + ry * _L[1] + rz * _L[2]
    v = np.interp(s, _ENV_S, _ENV_V).astype(np.float32) * gain
    return np.clip(v[..., None] * np.asarray(tint, np.float32)[None, None, :], 0, 255)


def grid(w, h=None):
    h = w if h is None else h
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    return xx + 0.5, yy + 0.5


def aa(d):
    """Coverage from a signed distance in pixels (positive inside)."""
    return np.clip(d + 0.5, 0.0, 1.0)


def bev(d, width, height, rounded=True):
    """Height of a raised shape from its inside distance d: 0 at the edge, `height` once `width` pixels inside."""
    t = np.clip(d / max(width, 1e-6), 0.0, 1.0)
    return (height * (np.sqrt(1.0 - (1.0 - t) ** 2) if rounded else t)).astype(np.float32)


def hexd(x, y, rf, rot_deg):
    """Inside distance of a hexagon with flat radius rf."""
    m = None
    for k in range(3):
        a = math.radians(rot_deg + 60.0 * k)
        v = np.abs(x * math.cos(a) + y * math.sin(a))
        m = v if m is None else np.maximum(m, v)
    return rf - m


def rrectd(x, y, hw, hh, r):
    """Inside distance of a rounded rectangle centred on the origin (half sizes hw, hh; corner radius r)."""
    qx, qy = np.abs(x) - (hw - r), np.abs(y) - (hh - r)
    return r - (np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0))


class Layers:
    """A float RGBA canvas that parts are stacked on."""

    def __init__(self, w, h=None):
        h = w if h is None else h
        self.rgb = np.zeros((h, w, 3), np.float32)
        self.a = np.zeros((h, w), np.float32)

    def put(self, rgb, a):
        a = np.clip(a, 0.0, 1.0).astype(np.float32)
        rgb = np.asarray(rgb, np.float32)
        if rgb.ndim == 1:
            rgb = np.broadcast_to(rgb[None, None, :], self.rgb.shape)
        oa = a + self.a * (1.0 - a)
        self.rgb = (rgb * a[..., None] + self.rgb * (self.a * (1.0 - a))[..., None]) / np.maximum(oa, 1e-6)[..., None]
        self.a = oa

    def darken(self, amount):
        """Shade what is already there (a contact shadow cast by the next part)."""
        self.rgb = self.rgb * (1.0 - np.clip(amount, 0.0, 1.0))[..., None]

    def image(self):
        arr = np.dstack([np.clip(self.rgb, 0, 255), np.clip(self.a, 0, 1) * 255.0]).astype(np.uint8)
        return Image.fromarray(arr, "RGBA")


def noise(shape, seed, sigma):
    """Smooth noise in -1..1 (fixed seed)."""
    n = gblur(np.random.default_rng(seed).standard_normal(shape).astype(np.float32), sigma)
    return n / max(1e-6, float(np.abs(n).max()))


# ------------------------------------------------------------------------------------------------------------------
# Lettering: the fat rounded hand-cut letter (Montserrat squeezed, stroked, then softened so every corner rounds),

def nut_height(x, y, rho, rf, hn, rot, edge):
    """A hex nut: flat top, vertical flats, the six corners cut by a cone (the turned chamfer every nut has)."""
    rc = rf / math.cos(math.radians(30.0))
    dh = hexd(x, y, rf, rot)
    cone = np.clip((rc * 0.93 - rho) * (hn / (0.105 * rc)), 0.0, None)
    return np.minimum(hn * np.clip(dh / edge, 0.0, 1.0), cone).astype(np.float32), aa(dh)


def lamp_frames(size, states, off_col, r_bezel=0.43, r_lens=0.295):
    """A small ringed panel lamp: a dull nickel bezel and a domed lens; states = None (dark) or the lit colour."""
    big = size * SS
    c = big / 2.0
    xx, yy = grid(big)
    x, y = xx - c, yy - c
    rho = np.hypot(x, y)
    out = []
    rb, rl = big * r_bezel, big * r_lens
    mid, hw = (rb + rl) / 2.0, (rb - rl) / 2.0 + SS
    Hbz = 1.25 * np.sqrt(np.clip(hw * hw - (rho - mid) ** 2, 0.0, None))
    Hl = 0.62 * np.sqrt(np.clip(rl * rl - rho * rho, 0.0, None))
    for col in states:
        lay = Layers(big)
        if col:
            lay.put(col, 0.62 * np.exp(-(rho / (big * 0.40)) ** 4 * 1.4) * np.clip((big * 0.5 - rho) / (big * 0.10), 0.0, 1.0))
        lay.put(chrome(Hbz, tint=(0.80, 0.78, 0.72), gain=0.92), aa(rb - rho))
        if col:
            core = np.clip(1.0 - rho / (rl * 0.95), 0.0, 1.0) ** 1.4
            cc = np.asarray(col, np.float32)
            body = cc[None, None, :] * (0.86 + 0.14 * core[..., None]) + (255.0 - cc[None, None, :]) * (0.80 * core[..., None])
            _, sp = shade(Hl, gloss=0.5, shin=30)
            lay.put(np.clip(body + sp[..., None], 0, 255), aa(rl - rho))
        else:
            lay.put(lit(off_col, Hl, amb=0.62, gloss=0.9, shin=34), aa(rl - rho))
        lay.put((26, 26, 24), aa(rl + SS * 0.9 - rho) * aa(rho - rl + SS * 0.2) * 0.75)       # the seam round the lens
        out.append(down(lay.image(), size, size))
    return out



def jack_side(w, h, nut_w, nut_h, black=False):
    """A jack on the top edge seen from the front: the threaded barrel standing up and its hex nut on the box."""
    ss = SS
    im = Image.new("RGBA", (nut_w * ss, (h + nut_h) * ss), (0, 0, 0, 0))
    xx, yy = grid(nut_w * ss, (h + nut_h) * ss)
    lay = Layers(nut_w * ss, (h + nut_h) * ss)
    # barrel: a cylinder (shade across) with threads (ripple down)
    bx = (xx - nut_w * ss / 2.0) / (w * ss / 2.0)
    cyl = np.sqrt(np.clip(1.0 - bx * bx, 0.0, 1.0))
    thread = 0.5 + 0.5 * np.cos(yy * 2.0 * math.pi / (ss * 2.6))
    if black:
        v = 20.0 + 46.0 * cyl * (0.45 + 0.55 * thread) + 60.0 * np.exp(-((bx + 0.35) / 0.16) ** 2) * thread
        rgb = v[..., None] * np.array([1.0, 1.0, 1.0], np.float32)
    else:
        v = 70.0 + 150.0 * cyl * (0.55 + 0.45 * thread) + 50.0 * np.exp(-((bx + 0.35) / 0.18) ** 2)
        rgb = np.clip(v, 0, 255)[..., None] * NICKEL
    top = aa(yy - ss * 1.0) * aa(h * ss + ss - yy)
    lay.put(rgb, aa((1.0 - np.abs(bx)) * w * ss / 2.0) * top)
    # nut: three faces
    nx = (xx - nut_w * ss / 2.0) / (nut_w * ss / 2.0)
    face = np.where(np.abs(nx) < 0.46, 226.0, np.where(nx < 0, 176.0, 128.0))
    face = face * (0.86 + 0.14 * np.cos((yy - (h + nut_h / 2.0) * ss) / (nut_h * ss) * math.pi * 0.9))
    edge = np.exp(-((np.abs(nx) - 0.46) / 0.02) ** 2)
    nrgb = np.clip(face - 70.0 * edge, 0, 255)[..., None] * NICKEL
    cut = np.clip((1.0 - np.abs(nx)) * nut_w * ss / 2.0 - np.abs(yy - (h + nut_h / 2.0) * ss) * 0.55 + nut_h * ss * 0.20, 0.0, 1.0)
    lay.put(nrgb, aa(yy - h * ss) * cut)
    return down(lay.image(), nut_w, h + nut_h)




def stomp_img(size, rot=0.0, pressed=False):
    """The pedal's footswitch from above: a chrome hex nut with a turned chamfer, a polished ring and a bright flat
    button (as in the maker's photo)."""
    big = size * SS
    c = big / 2.0
    xx, yy = grid(big)
    x, y = xx - c, yy - c
    rho = np.hypot(x, y)
    lay = Layers(big)
    rf = big * 0.470
    Hn, an = nut_height(x, y, rho, rf, big * 0.05, rot, SS * 1.8)
    lay.darken(0.34 * gblur(aa(hexd(x - SS * 1.4, y - SS * 2.4, rf + SS, rot)), SS * 2.2))
    lay.put(chrome(Hn - 0.00028 * rho * rho, gain=0.95), an)
    rc0, rc1 = big * 0.290, big * 0.385
    dc = rc1 - rho
    Hc = bev(dc, big * 0.03, big * 0.04)
    lay.darken(0.40 * gblur(aa(rc1 + SS * 1.5 - np.hypot(x - SS * 1.0, y - SS * 2.0)), SS * 1.8) * (1.0 - aa(dc)))
    lay.put(chrome(Hc, gain=1.0), aa(dc))
    lay.put((60, 60, 62), aa(rc0 + SS * 0.8 - rho) * (1.0 - aa(rc0 - SS * 0.4 - rho)))
    rb = big * (0.275 if not pressed else 0.268)
    oy = SS * (1.6 if pressed else 0.0)
    db = rb - np.hypot(x, y - oy)
    Hbt = bev(db, big * 0.05, big * 0.030) + bev(db, rb, big * 0.022)
    top = lit((226, 226, 224), Hbt, amb=0.70, gloss=0.6, shin=9) * 0.80 + chrome(Hbt, gain=1.05) * 0.20
    top = top * (0.94 if pressed else 1.0)
    lay.put(np.clip(top, 0, 255), aa(db))
    return down(lay.image(), size, size)


def toggle_h(size, positions, rot=8.0):
    """A chrome mini toggle seen from above, the bat leaning left (-1) or right (+1) across the face (0 = at the
    viewer): a black washer, a nickel hex nut, the bushing and the bat."""
    big = size * SS
    c = big / 2.0
    xx, yy = grid(big)
    x, y = xx - c, yy - c
    rho = np.hypot(x, y)
    base = Layers(big)
    rf = big * 0.40
    Hn, an = nut_height(x, y, rho, rf, big * 0.055, rot, SS * 1.6)
    base.put((20, 20, 20), 0.55 * gblur(aa(hexd(x - SS * 1.0, y - SS * 1.8, rf + SS * 1.5, rot)), SS * 1.6) * (1.0 - aa(hexd(x, y, rf, rot))))
    base.put(chrome(Hn - 0.00045 * rho * rho), an)
    rb0, rb1 = big * 0.150, big * 0.245
    mid, hw = (rb0 + rb1) / 2.0, (rb1 - rb0) / 2.0
    Hb = 1.15 * np.sqrt(np.clip(hw * hw - (rho - mid) ** 2, 0.0, None))
    base.darken(0.35 * gblur(aa(rb1 + SS * 1.2 - np.hypot(x - SS * 0.6, y - SS * 1.2)), SS * 1.2) * (1.0 - aa(rb1 - rho)))
    base.put(chrome(Hb, gain=0.96), aa(rb1 - rho) * aa(rho - rb0))
    base.put((20, 20, 19), aa(rb0 - rho))
    out = []
    for pos in positions:
        lay = Layers(big)
        lay.rgb, lay.a = base.rgb.copy(), base.a.copy()
        tx = pos * big * 0.215
        r0, r1 = big * 0.088, big * 0.112
        seg = max(abs(tx), 1e-3)
        t = np.clip((x * (1.0 if tx >= 0 else -1.0)) / seg, 0.0, 1.0)
        dist = np.hypot(x - t * tx, y)
        rad = r0 + (r1 - r0) * t
        inside = rad - dist
        Hbat = big * 0.10 * t * abs(pos) + np.sqrt(np.clip(rad * rad - dist * dist, 0.0, None)) * (0.75 + 0.25 * t)
        sdist = np.hypot(x - t * tx - SS * 1.6, y - SS * 2.2)
        lay.darken(0.42 * gblur(aa(rad + SS - sdist), SS * 1.8))
        lay.put(chrome(Hbat, tint=(1.0, 0.99, 0.97), gain=1.04), aa(inside))
        out.append(down(lay.image(), size, size))
    return out
