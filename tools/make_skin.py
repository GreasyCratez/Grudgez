#!/usr/bin/env python3
"""Grudgez skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

The PEDAL page is the pedal as it sits on the floor, drawn from the maker's photo (briefs/Grudgez-ref/photo_front.jpg,
reference only): a landscape stone-washed aluminium box, a column of three black pointer-tip knobs (VOLUME / MIX / LPF),
one large FREQ knob in the middle, two chrome mini toggles (SQ | SI, HI | LO), a domed LED and a chrome footswitch, all
lettering hand-stamped. No brand, logo or product name of the real pedal anywhere: our name, GreasyCratez and our model
code sit where theirs sit. Things the pedal does not have (tempo sync, stereo width, bleedthrough, the expression idea,
the Self carrier, the filter-only mode) go on an outboard panel on the right, labelled as ours.

Two tabs (function keys):
  PEDAL   Q-Link column A = the knob strip (VOLUME, MIX, LPF), B = FREQ, C = SQ|SI, HI|LO, the footswitch,
          D = the outboard knobs (WIDTH, BLEED, EXP, EXP RANGE). The legends under SQ / SI / HI / LO are touch targets,
          the outboard buttons are touch only.
  BENT    the circuit-bent multiplier board (tools/bent_board.py, shared by the family; tools/bent_spec.py), two Q-Link
          columns: Drift, Jab, Overload, Leak | Stair, Detune, Gen, BEND.

One layout table drives both the TUI.json and the preview renders, so the previews show exactly the geometry the MPC
gets (text is approximate: the MPC draws values in Titillium Web).

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>]
"""
import argparse
import json
import math
import os
import random
import shutil
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, menu_overlay_data, overlay_component)
import bent_board  # noqa: E402  the BENT page, shared look across the GreasyCratez family
import bent_spec   # noqa: E402
import hw          # noqa: E402  lit hardware: chrome, nuts, toggles, lamps, jacks

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")

# ------------------------------------------------------------------------------------------------------------------
# Parameters: a mirror of src/grudge_params.h (checked against build/params.json)
# ------------------------------------------------------------------------------------------------------------------
PARAMS = ["Level", "Freq", "LPF", "Mix", "Wave", "Range", "Engage", "Sync", "Width", "Bleed", "EXP", "EXP Target", "EXP Range",
          "Carrier", "Filter Only", "Drift", "Jab", "Overload", "Leak", "Stair", "Detune", "Gen", "Bend"]
P = {n: i for i, n in enumerate(PARAMS)}
CHOICES = {"Wave": ["SQ", "SI"], "Range": ["HI", "LO"], "EXP Target": ["Osc", "Filter", "Both"], "Carrier": ["Osc", "Self"],
           "Gen": ["Sine", "Tri", "Saw"]}
BOOLS = ["Engage", "Sync", "Filter Only", "Bend"]


def H(name):
    return "Parameter %d" % P[name]


# ------------------------------------------------------------------------------------------------------------------
# Palette: sampled from the photo (neutral grey aluminium, black knobs, black stamped print); rust as the one accent
# ------------------------------------------------------------------------------------------------------------------
BODY_HI = (187, 187, 186)
BODY_LO = (163, 163, 162)
PRINT = (24, 24, 26)
PRINT_SOFT = (70, 70, 72)
RUST = (232, 150, 92)         # the outboard panel's lines, the buttons
LED_ON = (255, 150, 52)
OUT_TOP, OUT_BOT = (58, 40, 30), (30, 21, 16)
OUT_LINE = RUST
OUT_TEXT = (252, 240, 230)
BG_TOP, BG_BOT = (38, 30, 26), (15, 12, 10)
W, HT = 1280, 628
SS = 4

PED_X, PED_Y, PED_W, PED_H = 10, 22, 800, 596        # landscape 1.34 : 1, as the photo (jacks stand above the top edge)
OUT_X, OUT_W = 830, 440                               # the outboard panel


def fx(f):
    return int(round(PED_X + f * PED_W))


def fy(f):
    return int(round(PED_Y + f * PED_H))


KNOB = 136                                  # small knob film-strip frame (skirt = 82 % of it)
BIGK = 200                                  # FREQ's frame
BIG_FRAMES = 80
VAL_H = 22
PW = 86                                     # value pill width
COL_A_X = fx(0.14)
ROWS_A = (fy(0.151), fy(0.457), fy(0.796))
LBL_A = (fy(0.316), fy(0.633), fy(0.946))   # stamped label centres under the knobs (photo)
FREQ_CX, FREQ_CY = fx(0.502), fy(0.395)
FREQ_LBL = fy(0.600)
TOG = 50
TOG_X = fx(0.859)
TOG_Y = (fy(0.241), fy(0.401))
LEG_X = {"SQ": fx(0.758), "SI": fx(0.925), "HI": fx(0.766), "LO": fx(0.928)}
LEG_W, LEG_H = 74, 44
LED_CX, LED_CY, LED = fx(0.602), fy(0.823), 54
FS_CX, FS_CY, FS = fx(0.867), fy(0.823), 116
OB_KNOB = 64
OB_CX = OUT_X + 70
OB_CY = (100, 218, 336, 454)
OB_NOTE_X = OUT_X + 220


def font(path, size):
    return ImageFont.truetype(path, size)


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm"):
    """Text with letter spacing. anchor 'mm' = centred on xy."""
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2 + desc * 0.35 if anchor[1] == "m" else xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += w_ + track
    return total


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def radial(size, inner, outer, centre=(0.5, 0.5), power=1.0):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    t = np.minimum(1.0, np.hypot(xx - centre[0] * size, yy - centre[1] * size) / (size / 2)) ** power
    t = t[..., None]
    a, b = np.array(inner, np.float32), np.array(outer, np.float32)
    return Image.fromarray(np.clip(a + (b - a) * t, 0, 255).astype(np.uint8), "RGB")


def linear(w, h, c1, c2, angle_deg=90):
    """Linear gradient; angle 90 = top to bottom, 0 = left to right."""
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    proj = xx * dx + yy * dy
    corners = [0.0, w * dx, h * dy, w * dx + h * dy]
    lo, hi = min(corners), max(corners)
    t = ((proj - lo) / (hi - lo))[..., None]
    c1a, c2a = np.array(c1, np.float32), np.array(c2, np.float32)
    return Image.fromarray(np.clip(c1a + (c2a - c1a) * t, 0, 255).astype(np.uint8), "RGB")


def circle_mask(size, r, cx=None, cy=None):
    m = Image.new("L", (size, size), 0)
    cx = size / 2 if cx is None else cx
    cy = size / 2 if cy is None else cy
    ImageDraw.Draw(m).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    return m


# ------------------------------------------------------------------------------------------------------------------
# Hardware
# ------------------------------------------------------------------------------------------------------------------
def knob_strip(size, frames=127, sweep=300.0, skirt=0.41, white=False, tip=0.50):
    """The pedal's knob: a black skirt with fine knurling, a glossy black dome and a pointed tip that sticks out of the
    rim at the pointer (a spike, not a painted line); the big FREQ knob also has a white line on the dome's edge.
    Fixed top-left lighting."""
    big = size * SS
    c, cy = big / 2, big / 2
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([big * (0.5 - skirt), big * (0.5 - skirt * 0.86), big * (0.5 + skirt * 1.08),
                                big * (0.5 + skirt * 1.12)], fill=(0, 0, 0, 120))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(big * 0.025)))
    skirt_r = big * skirt
    sk = linear(big, big, (58, 58, 62), (12, 12, 14), 55)
    base.paste(sk, (0, 0), circle_mask(big, skirt_r, c, cy))
    d = ImageDraw.Draw(base)
    nk = 96
    for k in range(nk):
        a = 2 * math.pi * k / nk
        r0, r1 = skirt_r * 0.84, skirt_r * 0.99
        col = (128, 128, 134, 80) if math.cos(a + 0.8) > 0 else (0, 0, 0, 100)
        d.line([(c + math.cos(a) * r0, cy + math.sin(a) * r0), (c + math.cos(a) * r1, cy + math.sin(a) * r1)], fill=col, width=SS)
    d.ellipse([c - skirt_r, cy - skirt_r, c + skirt_r, cy + skirt_r], outline=(96, 96, 102, 210), width=int(SS * 1.2))
    top_r = skirt_r * 0.90
    top = radial(big, (50, 50, 54), (8, 8, 10), centre=(0.42, 0.36), power=0.8)
    base.paste(top, (0, 0), circle_mask(big, top_r, c, cy))
    d = ImageDraw.Draw(base)
    d.ellipse([c - top_r, cy - top_r, c + top_r, cy + top_r], outline=(78, 78, 84, 210), width=int(SS * 1.0))
    d.arc([c - top_r + SS * 3, cy - top_r + SS * 3, c + top_r - SS * 3, cy + top_r - SS * 3], 200, 300, fill=(255, 255, 255, 80), width=SS * 2)
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / (frames - 1)
        ang = math.radians(-90 - sweep / 2 + sweep * v)
        im = base.copy()
        dd = ImageDraw.Draw(im)
        ux, uy = math.cos(ang), math.sin(ang)
        nx, ny = -uy, ux

        def pt(r, w):
            return (c + ux * r + nx * w, cy + uy * r + ny * w)

        s0 = skirt
        spike = [pt(big * s0 * 0.50, big * 0.064), pt(big * s0 * 0.98, big * 0.050), pt(big * tip, big * 0.011), pt(big * tip, -big * 0.011),
                 pt(big * s0 * 0.98, -big * 0.050), pt(big * s0 * 0.50, -big * 0.064)]
        dd.polygon(spike, fill=(16, 16, 18, 255), outline=(98, 98, 104, 235))
        dd.line([pt(big * s0 * 0.62, -big * 0.016), pt(big * (tip - 0.02), -big * 0.005)], fill=(130, 130, 138, 210), width=int(SS * 1.3))
        if white:
            dd.line([pt(big * s0 * 0.30, 0), pt(big * s0 * 0.92, 0)], fill=(238, 238, 236, 245), width=int(SS * 1.8))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def pill_button(text, on, w, h, colour):
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=h * SS / 2 - SS,
                        fill=rgba(colour) if on else (255, 255, 255, 40), outline=rgba(colour), width=int(SS * 2))
    tracked(d, (w * SS / 2, h * SS / 2), text, font(FONT_SEMI, int(h * SS * 0.44)),
            (44, 24, 12, 255) if on else rgba(colour), track=SS * 1.2)
    return downsample(big, w, h)


FONT_NAME = "Titillium Web"


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold", text=None, handle="Data"):
    pairs = [("version", 1),
             ("textStyle", obj(("version", 1),
                               ("font", obj(("version", 1), ("name", FONT_NAME), ("style", style), ("height", float(height)))),
                               ("colour", colour), ("justification", just), ("case", "Original"))),
             ("type", kind), ("handleName", handle)]
    if text is not None:
        pairs.append(("text", text))
    return Obj(pairs)


def focus_child(w, h, accent=(255, 255, 255)):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(accent)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def acts(overlay, qlink=True, double_click=True):
    a = []
    if qlink:
        a.append(action("Mouse Down", "Q-Link", "Data", ""))
    if double_click:
        a.append(action("Double Click", "Show Overlay", "Data", overlay))
    a.append(action("Enter Pressed", "Show Overlay", "Data", overlay))
    return a


def knob_cell_def(wd):
    """Knob + value readout in one cell (the printed name is in the background)."""
    cw, chh = wd["cw"], wd["ch"]
    children = [focus_child(cw, chh),
                entry("knob", "Knob", knob_filmstrip_data(wd["strip"], wd["frames"]), "%d %d %d %d" % (wd["kx"], wd["ky"], wd["size"], wd["size"]),
                      "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(wd["vcol"]), 21.0), "%d %d %d %d" % (wd["vx"], wd["vy"], wd["pw"], VAL_H),
                      "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000")


def lever_def(strip, size, frames):
    children = [focus_child(size, size),
                entry("lever", "Knob", knob_filmstrip_data(strip, frames, drag="Horizontal"), "0 0 %d %d" % (size, size),
                      "No", "Show", "Always")]
    return component_definition(acts("knob overlay", double_click=False), children, "00000000")


def cell_name(wd):
    return "knob_%s_%d_%d_%d_%s" % (wd["strip"].split(".")[0], wd["size"], wd["cw"], wd["ch"], wd["mode"])


# ------------------------------------------------------------------------------------------------------------------
# The enclosure and the stamped lettering
# ------------------------------------------------------------------------------------------------------------------
def stone_wash(img, seed=11):
    """A stone-washed aluminium finish like the photo: a fine mottled grain at three scales plus short brushed flecks."""
    rng = np.random.default_rng(seed)
    w, h = img.size
    base = np.asarray(img.convert("RGB"), dtype=np.float32)
    acc = np.zeros((h, w), dtype=np.float32)
    for radius, amp in ((0.8, 3.4), (2.5, 3.6), (9.0, 3.0), (30.0, 3.4)):
        n = Image.fromarray(np.clip(rng.normal(128, 50, (h, w)), 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(radius))
        a = np.asarray(n, dtype=np.float32)
        acc += amp * (a - a.mean()) / (a.std() + 1e-6)
    fl = np.zeros((h, w), dtype=np.float32)
    for _ in range(int(w * h / 200)):
        x, y, ln = int(rng.integers(0, w)), int(rng.integers(0, h)), int(rng.integers(3, 10))
        fl[y, x:x + ln] += float(rng.choice((-4.0, 4.0)))
    out = base + (acc + fl)[:, :, None]
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


def rounded_box(im, x0, y0, w, h, top, bot, outline, radius=26, shadow=True, grain=False):
    if shadow:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([x0 + 3, y0 + 6, x0 + w + 3, y0 + h + 6], radius=radius, fill=(0, 0, 0, 130))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)))
    body = linear(w, h, top, bot, 90).convert("RGBA")
    if grain:
        body = stone_wash(body)
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    im.paste(body, (x0, y0), m)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x0, y0, x0 + w - 1, y0 + h - 1], radius=radius, outline=rgba(outline, 220), width=2)
    d.rounded_rectangle([x0 + 3, y0 + 3, x0 + w - 4, y0 + h - 4], radius=radius - 3, outline=(255, 255, 255, 60), width=1)


def stamped(im, xy, text, fnt, fill, seed, track=2.0, jitter=1.0, gaps=None):
    """Hand-stamped capitals: each letter struck on its own, a little off the baseline, the spacing and the vertical, and
    turned a degree or two, as on the real pedal. gaps = {index: extra space before that letter}."""
    rnd = random.Random(seed)
    tmp = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    widths = [tmp.textlength(ch, font=fnt) for ch in text]
    gaps = gaps or {}
    total = sum(widths) + track * (len(text) - 1) + sum(gaps.values())
    x = xy[0] - total / 2
    asc, desc = fnt.getmetrics()
    y0 = xy[1] - (asc + desc) / 2 + desc * 0.35
    fb = ImageFont.truetype(fnt.path, fnt.size * 2)
    for i, (ch, w_) in enumerate(zip(text, widths)):
        x += gaps.get(i, 0)
        if ch != " ":
            dx, dy = rnd.uniform(-1.0, 1.0) * jitter, rnd.uniform(-1.7, 1.7) * jitter
            pad = int(fnt.size * 0.6)
            sz = int(w_ + 2 * pad)
            hh = asc + desc + 2 * pad
            lay = Image.new("RGBA", (sz * 2, hh * 2), (0, 0, 0, 0))
            ld = ImageDraw.Draw(lay)
            ld.text((pad * 2 + 1.5, pad * 2 + 1.5), ch, font=fb, fill=(255, 255, 255, 80))
            ld.text((pad * 2, pad * 2), ch, font=fb, fill=rgba(fill, int(rnd.uniform(215, 255))))
            lay = lay.rotate(rnd.uniform(-2.6, 2.6) * jitter, resample=Image.BICUBIC)
            lay = lay.resize((sz, hh), Image.LANCZOS)
            im.alpha_composite(lay, (int(round(x + dx - pad)), int(round(y0 + dy - pad))))
        x += w_ + track + rnd.uniform(-0.8, 1.2) * jitter


def blank_btn(w, h):
    return Image.new("RGBA", (w, h), (0, 0, 0, 0))


def draw_pedal(im):
    # the jacks on the top edge, behind the box: three chrome, then the black DC socket (positions from the photo)
    for jx, black in ((fx(0.308), False), (fx(0.504), False), (fx(0.694), False), (fx(0.827), True)):
        jk = hw.jack_side(44, 8, 74, 14, black=black)
        im.alpha_composite(jk, (jx - 37, PED_Y - 21))
    rounded_box(im, PED_X, PED_Y, PED_W, PED_H, BODY_HI, BODY_LO, (110, 112, 116), radius=14, grain=True)
    lab = font(FONT_SEMI, 26)
    # knob labels (photo: small, widely tracked: "VOLU ME" with a gap, "M I X", "L p F", "F R E Q")
    stamped(im, (COL_A_X, LBL_A[0]), "VOLUME", lab, PRINT, seed=101, track=5.0, gaps={4: 8})
    stamped(im, (COL_A_X, LBL_A[1]), "MIX", lab, PRINT, seed=102, track=11.0)
    stamped(im, (COL_A_X, LBL_A[2]), "LpF", lab, PRINT, seed=103, track=11.0)
    stamped(im, (FREQ_CX, FREQ_LBL), "FREQ", lab, PRINT, seed=104, track=10.0)
    # toggle legends
    for nm, seed in (("SQ", 111), ("SI", 112), ("HI", 113), ("LO", 114)):
        y = TOG_Y[0] if nm in ("SQ", "SI") else TOG_Y[1]
        stamped(im, (LEG_X[nm], y), nm, lab, PRINT, seed=seed, track=10.0)
    # top: our maker line, then our name small under it; bottom right: the model code
    stamped(im, (fx(0.695), fy(0.043)), "GREASYCRATEZ", font(FONT_SEMI, 25), PRINT, seed=3, track=9.0)
    stamped(im, (fx(0.695), fy(0.043) + 33), "GRUDGEZ", font(FONT_SEMI, 18), PRINT_SOFT, seed=5, track=8.0)
    stamped(im, (fx(0.89), fy(0.962)), "GRDZ 1209", font(FONT_SEMI, 21), PRINT, seed=9, track=4.0, gaps={4: 5})


NOTES = (("WIDTH", ("Right oscillator phase,", "0 to 180 degrees. At 0 the", "two sides are identical.")),
         ("BLEED", ("How much carrier and input", "leak through the multiplier.", "Default: about -40 dB.")),
         ("EXP", ("The CV jack's expression", "idea: moves the target.", "")),
         ("EXP RANGE", ("How far EXP can push,", "0 to 4 octaves.", "")))
PILL_Y = 574
PILLS = (("Sync", 0, 1, 852, 104, "SYNC MPC", "pill_sync"),
         ("Carrier", 0, 2, 974, 64, "OSC", "pill_car0"), ("Carrier", 1, 2, 1042, 64, "SELF", "pill_car1"),
         ("Filter Only", 0, 1, 1130, 128, "FILTER ONLY", "pill_fonly"))
TGT = (("EXP Target", 0, 3, OB_NOTE_X, 62, "OSC", "pill_tgt0"), ("EXP Target", 1, 3, OB_NOTE_X + 68, 72, "FILTER", "pill_tgt1"),
       ("EXP Target", 2, 3, OB_NOTE_X + 146, 62, "BOTH", "pill_tgt2"))
TGT_Y = OB_CY[2] + 30


def draw_outboard(im):
    rounded_box(im, OUT_X, PED_Y, OUT_W, PED_H, OUT_TOP, OUT_BOT, OUT_LINE, radius=22)
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (OUT_X + OUT_W / 2, 40), "OURS: OUTSIDE THE BOX", font(FONT_SEMI, 17), rgba(OUT_LINE), track=4)
    d.line([(OUT_X + 30, 58), (OUT_X + OUT_W - 30, 58)], fill=rgba(OUT_LINE, 90), width=1)
    lab = font(FONT_SEMI, 21)
    tiny = font(FONT_MED, 14)
    for cy, (nm, lines) in zip(OB_CY, NOTES):
        tracked(d, (OB_CX, cy + OB_KNOB // 2 + 12), nm, lab, rgba(OUT_TEXT), track=2)
        for j, t in enumerate(lines):
            if cy == OB_CY[2] and j >= 2:
                continue
            d.text((OB_NOTE_X, cy - 28 + j * 19), t, font=tiny, fill=rgba(OUT_LINE, 200))
    d.line([(OB_NOTE_X - 14, 80), (OB_NOTE_X - 14, 540)], fill=rgba(OUT_LINE, 50), width=1)
    tracked(d, (OB_NOTE_X + 104, TGT_Y - 10), "EXP TARGET", tiny, rgba(OUT_LINE, 200), track=2)
    d.line([(OUT_X + 30, 548), (OUT_X + OUT_W - 30, 548)], fill=rgba(OUT_LINE, 60), width=1)
    tracked(d, (904, PILL_Y - 10), "LO RANGE: NOTES", tiny, rgba(OUT_LINE, 200), track=1.4)
    tracked(d, (1040, PILL_Y - 10), "CARRIER", tiny, rgba(OUT_LINE, 200), track=2)
    tracked(d, (1194, PILL_Y - 10), "NO MULTIPLIER", tiny, rgba(OUT_LINE, 200), track=1.4)


def draw_pedal_tab():
    im = Image.new("RGBA", (W, HT), BG_BOT + (255,))
    im.alpha_composite(linear(W, HT, BG_TOP, BG_BOT, 90).convert("RGBA"))
    draw_pedal(im)
    draw_outboard(im)
    return im


# ------------------------------------------------------------------------------------------------------------------
# Layout table: every live control, shared by TUI.json and the previews
# ------------------------------------------------------------------------------------------------------------------
def knob_w(param, cx, cy, size, strip, frames, mode, col, vcol):
    """mode: right = value pill right of the knob (face strip), face = pill under the label (FREQ), below = pill under the knob."""
    wd = dict(kind="knob", param=param, cx=cx, cy=cy, size=size, strip=strip, frames=frames, mode=mode, col=col, vcol=vcol, pw=PW)
    ox, oy = cx - size // 2, cy - size // 2
    if mode == "right":
        wd.update(kx=0, ky=0, vx=size + 6, vy=size // 2 - VAL_H // 2, cw=size + 6 + PW, ch=178, ox=ox, oy=oy)
    elif mode == "face":
        vy_abs = FREQ_LBL + 17
        cw = size + 10
        wd.update(kx=5, ky=0, vx=(cw - PW) // 2, vy=vy_abs - oy, cw=cw, ch=vy_abs + VAL_H + 6 - oy, ox=ox - 5, oy=oy)
    else:
        wd.update(kx=24, ky=0, vx=24 + size + 6, vy=size // 2 - VAL_H // 2, cw=24 + size + 6 + PW, ch=size + 38, ox=ox - 24, oy=oy)
    return wd


def pedal_widgets():
    wg = []
    for r, p in enumerate(("Level", "Mix", "LPF")):
        wg.append(knob_w(p, COL_A_X, ROWS_A[r], KNOB, "knob_face.png", 127, "right", "A", PRINT))
    wg.append(knob_w("Freq", FREQ_CX, FREQ_CY, BIGK, "knob_big.png", BIG_FRAMES, "face", "B", PRINT))
    for k, p in enumerate(("Wave", "Range")):
        wg.append(dict(kind="lever", param=p, cx=TOG_X, cy=TOG_Y[k], size=TOG, strip="tog_h.png", frames=2, col="C"))
        for i, nm in enumerate(CHOICES[p]):
            wg.append(dict(kind="legend", param=p, idx=i, n=2, x=LEG_X[nm] - LEG_W // 2, y=TOG_Y[k] - LEG_H // 2, w=LEG_W, h=LEG_H,
                           img="legend_tap", col="C"))
    wg.append(dict(kind="led", param="Engage", cx=LED_CX, cy=LED_CY, size=LED, strip="led_amber.png", frames=2, col=""))
    wg.append(dict(kind="stomp", param="Engage", cx=FS_CX, cy=FS_CY, size=FS, col="C"))
    for r, p in enumerate(("Width", "Bleed", "EXP", "EXP Range")):
        wg.append(knob_w(p, OB_CX, OB_CY[r], OB_KNOB, "knob_small.png", 127, "below", "D", OUT_TEXT))
    for p, idx, n, x, w_, txt, img in PILLS:
        wg.append(dict(kind="pill", param=p, idx=idx, n=n, x=x, y=PILL_Y, w=w_, h=38, img=img, text=txt, col=""))
    for p, idx, n, x, w_, txt, img in TGT:
        wg.append(dict(kind="pill", param=p, idx=idx, n=n, x=x, y=TGT_Y, w=w_, h=36, img=img, text=txt, col=""))
    return wg


# ------------------------------------------------------------------------------------------------------------------
# TUI
# ------------------------------------------------------------------------------------------------------------------
def build_tui(widgets, cell_defs):
    defs = list(cell_defs.items())
    bgc = "ff1c1816"
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("menu overlay", overlay_component("MenuOverlay", menu_overlay_data(), bgc)))
    ch = []
    for wd in widgets:
        p = wd["param"]
        remap = [("Data", H(p))]
        k = wd["kind"]
        if k == "knob":
            ch.append(entry(p, cell_name(wd), obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["ox"], wd["oy"], wd["cw"], wd["ch"]), "Yes", "Hide", "Always", remap=remap))
        elif k == "lever":
            s = wd["size"]
            nm = "lever_%s" % p.replace(" ", "_")
            defs.append((nm, lever_def(wd["strip"], s, wd["frames"])))
            ch.append(entry(p + " lever", nm, obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s), "Yes", "Hide", "Always", remap=remap))
        elif k in ("pill", "legend"):
            bid, n = (wd["idx"], wd["n"]) if wd["n"] > 1 else (1, 1)
            nm = "%s %d" % (p, wd["idx"]) if wd["n"] > 1 else p
            if k == "legend":
                nm += " tap"
            ch.append(entry(nm, "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", bid, n),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "stomp":
            s = wd["size"]
            ch.append(entry(p, "Button", button_data("stomp_on.png", "stomp_off.png", 1, 1),
                            "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s), "No", "Hide", "Always", remap=remap))
        elif k == "led":
            s = wd["size"]
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                        ("numFrames", wd["frames"]), ("handleName", "Data"))
            ch.append(entry(p + " led", "Image", strip, "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s), "No", "Hide", "Always",
                            remap=remap))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    uniq = {}
    for k_, v_ in defs:
        uniq[k_] = v_
    tabs = [obj(("version", 1), ("tabName", "PEDAL"), ("fnKeyIndex", 0), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], ch, "ff1c1816", bg_image="bg_pedal.png")),
                ("qlinkBoundsData", pedal_qrects())),
            obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 1), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], bchildren, "ff1c1816", bg_image="bg_bent.png")),
                ("qlinkBoundsData", brects))]
    replacements = []
    for n, c in CHOICES.items():
        replacements.append(obj(("key", H(n)), ("value", list(c))))
    for n in BOOLS:
        replacements.append(obj(("key", H(n)), ("value", ["Off", "On"])))
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in uniq.items()]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


def widget_box(wd):
    k = wd["kind"]
    if k == "knob":
        return wd["ox"], wd["oy"], wd["cw"], wd["ch"]
    if k in ("stomp", "led", "lever"):
        s = wd["size"]
        return wd["cx"] - s // 2, wd["cy"] - s // 2, s, s
    return wd["x"], wd["y"], wd["w"], wd["h"]


def column_qrect(col, gap=7):
    boxes = [widget_box(wd) for wd in pedal_widgets() if wd.get("col") == col]
    l = min(b[0] for b in boxes) - gap
    t = min(b[1] for b in boxes) - gap
    r = max(b[0] + b[2] for b in boxes) + gap
    btm = max(b[1] + b[3] for b in boxes) + gap
    return "%d %d %d %d" % (l, t, r - l, btm - t)


def pedal_qrects():
    return [column_qrect(c) for c in "ABCD"]


def build_qlinks():
    def qmap(groups):
        m = {}
        for c, params in enumerate(groups):
            for r, p in enumerate(params):
                if p:
                    m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    face = [["Level", "Mix", "LPF", None], ["Freq", None, None, None], ["Wave", "Range", None, "Engage"],
            ["Width", "Bleed", "EXP", "EXP Range"]]
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap(face))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"),
                   ("Q-Links", qmap(bent_spec.qlink_columns(bent_spec.SPEC))))]
    prog = qmap([["Freq", "LPF", "Mix", "Level"], ["Wave", "Range", "Width", "Bleed"], ["EXP", "EXP Range", "EXP Target", "Carrier"],
                 ["Sync", "Filter Only", "Engage", None]])
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", prog))


# ------------------------------------------------------------------------------------------------------------------
# Previews
# ------------------------------------------------------------------------------------------------------------------
DEMO = {"Level": 64, "Freq": 73, "LPF": 91, "Mix": 76, "Wave": 1, "Range": 0, "Engage": 1, "Sync": 0, "Width": 0, "Bleed": 64,
        "EXP": 0, "EXP Target": 0, "EXP Range": 64, "Carrier": 0, "Filter Only": 0}
DEMO_TEXT = {"Level": "+0.0 dB", "Freq": "300 Hz", "LPF": "3.7 kHz", "Mix": "60 %", "Width": "0 deg", "Bleed": "-40 dB", "EXP": "0 %",
             "EXP Range": "2.0 oct"}


def norm_of(p):
    v = DEMO.get(p, 0)
    if p in CHOICES:
        return v / max(1, len(CHOICES[p]) - 1)
    if p in BOOLS:
        return float(v)
    return v / 127.0


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


def render_preview(bg, widgets, assets, qrects=None):
    im = bg.copy()
    d = ImageDraw.Draw(im, "RGBA")
    vf = font(FONT_SEMI, 17)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        if k == "knob":
            fi = int(round(norm_of(p) * (wd["frames"] - 1)))
            im.alpha_composite(frame(assets[wd["strip"]], fi, wd["frames"]), (wd["ox"] + wd["kx"], wd["oy"] + wd["ky"]))
            tracked(d, (wd["ox"] + wd["vx"] + PW / 2, wd["oy"] + wd["vy"] + VAL_H / 2), DEMO_TEXT.get(p, str(DEMO.get(p, ""))), vf,
                    rgba(wd["vcol"]), track=0.5)
        elif k == "lever":
            s = wd["size"]
            n = wd["frames"]
            fi = int(round(norm_of(p) * (n - 1)))
            im.alpha_composite(frame(assets[wd["strip"]], fi, n), (wd["cx"] - s // 2, wd["cy"] - s // 2))
        elif k == "pill":
            if wd["n"] > 1:
                on = int(round(norm_of(p) * (wd["n"] - 1))) == wd["idx"]
            else:
                on = norm_of(p) >= 0.5
            im.alpha_composite(assets[wd["img"] + ("_on.png" if on else "_off.png")], (wd["x"], wd["y"]))
        elif k == "stomp":
            s = wd["size"]
            im.alpha_composite(assets["stomp_on.png" if norm_of(p) >= 0.5 else "stomp_off.png"], (wd["cx"] - s // 2, wd["cy"] - s // 2))
        elif k == "led":
            s = wd["size"]
            im.alpha_composite(frame(assets[wd["strip"]], int(DEMO.get(p, 0)), wd["frames"]), (wd["cx"] - s // 2, wd["cy"] - s // 2))
    for q in (qrects or []):
        x, y, w, h = map(int, q.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
    return im


# ------------------------------------------------------------------------------------------------------------------
def check_params(params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(PARAMS)))
    for p in params:
        if p["name"] in CHOICES and p.get("choices") and p["choices"] != CHOICES[p["name"]]:
            sys.exit("make_skin: choices of %s differ: %s" % (p["name"], p["choices"]))


def strip_of(frames_):
    s = Image.new("RGBA", (frames_[0].width, frames_[0].height * len(frames_)), (0, 0, 0, 0))
    for i, f in enumerate(frames_):
        s.paste(f, (0, i * f.height))
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    a = ap.parse_args()
    check_params(a.params)
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    save("knob_face.png", knob_strip(KNOB))
    save("knob_big.png", knob_strip(BIGK, frames=BIG_FRAMES, skirt=0.41, white=True, tip=0.5))
    save("knob_small.png", knob_strip(OB_KNOB))
    save("stomp_off.png", hw.stomp_img(FS, rot=14.0))
    save("stomp_on.png", hw.stomp_img(FS, rot=14.0, pressed=True))
    save("tog_h.png", strip_of(hw.toggle_h(TOG, [-1.0, 1.0], rot=8.0)))
    save("led_amber.png", strip_of(hw.lamp_frames(LED, [None, LED_ON], (74, 52, 36))))
    for wd in pedal_widgets():
        if wd["kind"] == "pill":
            save(wd["img"] + "_on.png", pill_button(wd["text"], True, wd["w"], wd["h"], OUT_LINE))
            save(wd["img"] + "_off.png", pill_button(wd["text"], False, wd["w"], wd["h"], OUT_LINE))
    save("legend_tap_on.png", blank_btn(LEG_W, LEG_H))
    save("legend_tap_off.png", blank_btn(LEG_W, LEG_H))

    def pill_img(pw, rgba_):
        big = Image.new("RGBA", (pw * SS, VAL_H * SS), (0, 0, 0, 0))
        ImageDraw.Draw(big).rounded_rectangle([0, 0, pw * SS - 1, VAL_H * SS - 1], radius=VAL_H * SS // 2, fill=rgba_)
        return downsample(big, pw, VAL_H)

    bg_pedal = draw_pedal_tab()
    # Value pills are printed into the background (an Image widget under the value label was not drawn on the MPC)
    for wd in pedal_widgets():
        if wd["kind"] == "knob":
            dark = wd["vcol"] == OUT_TEXT
            pill = pill_img(wd["pw"], (255, 255, 255, 26) if dark else (255, 255, 255, 120))
            bg_pedal.alpha_composite(pill, (wd["ox"] + wd["vx"], wd["oy"] + wd["vy"]))
    bg_pedal.convert("RGB").save(os.path.join(a.out, "bg_pedal.png"), optimize=True)

    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    cell_defs = {}
    for wd in pedal_widgets():
        if wd["kind"] == "knob":
            name = cell_name(wd)
            if name not in cell_defs:
                cell_defs[name] = knob_cell_def(wd)
    tui = build_tui(pedal_widgets(), cell_defs)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        render_preview(bg_pedal, pedal_widgets(), assets, pedal_qrects()).convert("RGB").save(os.path.join(a.preview, "Grudgez - PEDAL.png"))
        render_preview(bg_pedal, pedal_widgets(), assets, None).convert("RGB").save(os.path.join(a.preview, "Grudgez - PEDAL (clean).png"))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Grudgez - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
