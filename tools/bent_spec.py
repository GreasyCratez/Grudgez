"""bent_spec.py - Grudgez's BENT page: the multiplier board after a circuit bender got to it (drawn by tools/bent_board.py,
the family's shared board; this file only says what is on Grudgez's board).

The board: a JFET input stage (Q1), an analogue four-quadrant multiplier (U1), a sine oscillator on a quad op-amp (U2) with
its timing capacitors (C1, C2) and FREQ trimpot (RV1), a 2nd-order low-pass on a dual op-amp (U3), a little envelope
follower (U5) and a sample-and-hold chip (U6) that the maker never populated. The bends:
  DRIFT     brass body contacts on the oscillator's timing caps -> a finger on the cap: the pitch wanders
  JAB       a bodge wire from an envelope follower to FREQ       -> loud playing kicks the oscillator up
  OVERLOAD  a trimpot spliced into the multiplier's output stage  -> the output driven into a wall
  LEAK      a lead from the output amp back to the JFET stage     -> the output comes back round the multiplier
  STAIR     a wire to the spare sample-and-hold chip              -> the oscillator is held in steps: a staircase carrier
  DETUNE    a second trimpot on the right channel's timing cap    -> the two oscillators do not match
  GEN       three jumpers on the oscillator's core                -> Sine / Tri / Saw
  BEND      the toggle that switches all of it in (down = the stock pedal)
Rust-orange solder mask, a boxing glove in the copper, REV GC-52.

Q-Links in COLUMNS (the house direction): left column (bank 1) Drift, Jab, Overload, Leak; right column (bank 2)
Stair, Detune, Gen, BEND. The two-column layout is registered here at import (the Lost Hertz way), so bent_board.py stays
identical to MoodRing's master. The rust mask and the boxing glove are registered here too.
"""

import math

import bent_board as bb

# ---- Grudgez's own mask and mascot (added to the shared board's tables at import)
bb.MASKS.setdefault("rust", dict(sub=(54, 24, 10), pour=(150, 70, 30), hi=(176, 86, 40), hi2=(212, 120, 66),
                                 hatch=(204, 110, 58), panel=(32, 13, 6), line=(250, 228, 208),
                                 dim=(242, 210, 184), edge=(38, 15, 6), bevel=(180, 92, 44)))

_mascot_mask = bb.mascot_mask


def _glove_mask(kind, x, y, s=1.0):
    """A boxing glove throwing a jab to the left: the fist, a thumb set off by a seam, a padded cuff, laces."""
    if kind != "boxing glove":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def ell(cx, cy, rx, ry, fill=255):
        ax, ay = T(cx, cy)
        bb._ell(d, ax, ay, rx * s, ry * s, fill)

    def poly(points, fill=255):
        d.polygon(bb.pts([T(*q) for q in points]), fill=fill)

    rr = lambda x0, y0, x1, y1, r, fill=255: d.rounded_rectangle([bb.P(T(x0, y0)[0]), bb.P(T(x0, y0)[1]), bb.P(T(x1, y1)[0]), bb.P(T(x1, y1)[1])], radius=bb.P(r * s), fill=fill)
    rr(44, 6, 176, 112, 50)                                                      # the fist: one big padded bulb
    rr(78, 96, 150, 160, 14)                                                     # the wrist
    rr(70, 150, 158, 192, 12)                                                    # the cuff
    ell(52, 98, 34, 40, 0); ell(52, 98, 30, 36)                                  # the thumb, set off by a thin seam
    poly([(100, 150), (128, 150), (128, 154), (100, 154)], 0)                    # cuff band, cut out
    poly([(118, 46), (170, 46), (170, 50), (118, 50)], 0)                        # finger seams, cut out
    poly([(112, 70), (172, 70), (172, 74), (112, 74)], 0)
    for k in range(3):                                                           # laces down the wrist
        extras.append(([T(96, 108 + k * 14), T(132, 112 + k * 14)], 2.2))
    for k in range(3):                                                           # impact lines round the fist
        a_ = math.radians(200 + k * 22)
        extras.append(([T(110 + math.cos(a_) * 86, 56 + math.sin(a_) * 70), T(110 + math.cos(a_) * 112, 56 + math.sin(a_) * 92)], 2.4))
    dots.append((T(70, 30)[0], T(70, 30)[1], 3.4 * s))
    return m, extras, dots


bb.mascot_mask = _glove_mask

# ---- the two-column layout (registered into the shared board at import) --------------------------------------
COL_X = (40, 962)                 # left / right column of panels
ROW_Y = (44, 186, 328, 470)       # the four panels of a column, top to bottom


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    """The two Q-Link banks as columns, top to bottom (parameter names)."""
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14
RPAD = -14


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


# ---- the parts -------------------------------------------------------------------------------------------------
Q1 = (470, 96)           # JFET input stage
U1 = (700, 100)          # the multiplier
U2 = (470, 214)          # the oscillator quad op-amp
RV1 = (396, 322)         # FREQ trimpot
CAPS = ((470, 306), (540, 306))      # oscillator timing caps C1 / C2
CONTACTS = ((470, 270), (540, 270))  # DRIFT body contacts
RVO = (850, 100)         # OVERLOAD trimpot in the multiplier's output stage
U3 = (870, 232)          # the low-pass / output amp
U5 = (800, 460)          # envelope follower
FREQPOT = (440, 410)     # the FREQ pot JAB is wired to
U6 = (640, 460)          # the spare sample-and-hold chip (STAIR)
CAPR = (880, 360)        # the right channel's cap
RVD = (900, 330)         # DETUNE trimpot
JMP = (460, 500)         # oscillator core jumpers (GEN)


def parts(d, lyr):
    _ = lyr
    bb.dip(d, Q1[0], Q1[1], 4, 56, 36, ["J201", "JFET"], print_size=13)
    bb.silk_text(d, (Q1[0] - 36, Q1[1] - 40), "Q1", 14)
    bb.dip(d, U1[0], U1[1], 8, 120, 44, ["MULT", "X x Y"], print_size=14)
    bb.silk_text(d, (U1[0] - 70, U1[1] - 40), "U1", 14)
    bb.dip(d, U2[0], U2[1], 14, 150, 50, ["VCO", "QUAD  OP-AMP"], print_size=14)
    bb.silk_text(d, (U2[0] - 90, U2[1] - 38), "U2", 14)
    bb.trimpot(d, RV1[0], RV1[1], 28, 60)
    bb.silk_text(d, (RV1[0] - 12, RV1[1] + 22), "RV1", 13)
    for k, c in enumerate(CAPS):
        bb.film_box(d, c[0], c[1], 40, 22, "47n" if k == 0 else "47n")
        bb.silk_text(d, (c[0] - 12, c[1] + 18), "C%d" % (1 + k), 12)
    for c in CONTACTS:
        bb.body_contact(d, c[0], c[1])
    bb.trimpot(d, RVO[0], RVO[1], 26, 120)
    bb.silk_text(d, (RVO[0] - 14, RVO[1] + 20), "RV2", 12)
    bb.dip(d, U3[0], U3[1], 8, 90, 38, ["LPF", "TL072"], print_size=13)
    bb.silk_text(d, (U3[0] + 54, U3[1] - 6), "U3", 14)
    bb.dip(d, U5[0], U5[1], 8, 90, 38, ["ENV", "TL072"], print_size=13)
    bb.silk_text(d, (U5[0] + 54, U5[1] - 6), "U5", 14)
    bb.pot(d, FREQPOT[0], FREQPOT[1], 22, "FREQ")
    bb.dip(d, U6[0], U6[1], 8, 90, 38, ["S & H", "NOT FITTED"], print_size=12)
    bb.silk_text(d, (U6[0] - 60, U6[1] - 34), "U6", 14)
    bb.film_box(d, CAPR[0], CAPR[1], 36, 20, "47n")
    bb.silk_text(d, (CAPR[0] - 12, CAPR[1] + 16), "C3", 12)
    bb.trimpot(d, RVD[0], RVD[1], 24, 30)
    bb.silk_text(d, (RVD[0] - 8, RVD[1] + 20), "RV3", 12)
    for k in range(3):
        bb.silk_rect(d, (JMP[0] - 30 + k * 34 - 12, JMP[1] - 10, JMP[0] - 30 + k * 34 + 12, JMP[1] + 10), r=3)
    bb.silk_text(d, (JMP[0] - 44, JMP[1] + 16), "JP1  SINE TRI SAW", 12)
    bb.film_box(d, 560, 540, 34, 18, "100n")
    bb.silk_text(d, (556, 564), "C7", 12)
    bb.resistor(d, 700, 770, 560)


SPEC = dict(
    mask="rust",
    title="GRUDGEZ",
    rev="REV GC-52",
    mascot=("boxing glove", 590, 238, 0.86),
    seed=52,
    top=[
        dict(kind="knob", param="Drift", name="Drift", pad_dx=LPAD, to=(CONTACTS[0][0], CONTACTS[0][1] - 12),
             path=bb.route_hv(lpad(0), (CONTACTS[0][0], CONTACTS[0][1] - 12))),
        dict(kind="knob", param="Jab", name="Jab", pad_dx=LPAD, to=(FREQPOT[0] - 14, FREQPOT[1] + 6),
             path=bb.route_hv(lpad(1), (FREQPOT[0] - 14, FREQPOT[1] + 6))),
        dict(kind="knob", param="Overload", name="Overload", pad_dx=LPAD, to=(RVO[0] - 14, RVO[1] + 10),
             path=bb.route_hv(lpad(2), (RVO[0] - 14, RVO[1] + 10))),
        dict(kind="knob", param="Leak", name="Leak", pad_dx=LPAD, to=(Q1[0] - 36, Q1[1] - 40),
             path=bb.route_hv(lpad(3), (Q1[0] - 36, Q1[1] - 40))),
    ],
    bottom=[
        dict(kind="knob", param="Stair", name="Stair", pad_dx=RPAD, to=(U6[0] + 50, U6[1] - 6),
             path=bb.route_hv(rpad(0), (U6[0] + 50, U6[1] - 6))),
        dict(kind="knob", param="Detune", name="Detune", pad_dx=RPAD, to=(RVD[0] + 18, RVD[1]),
             path=bb.route_hv(rpad(1), (RVD[0] + 18, RVD[1]))),
        dict(kind="seg", param="Gen", name="Gen", options=["Sine", "Tri", "Saw"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(Q1[0] + 30, Q1[1]), (U1[0] - 70, U1[1])],                                   # JFET -> multiplier
        [(U1[0] + 62, U1[1] + 12), (U3[0] - 46, U3[1] - 10)],                         # multiplier -> low-pass
        [(U2[0] + 80, U2[1] - 10), (U1[0] - 20, 180), (U1[0] - 20, U1[1] + 40)],      # oscillator -> multiplier
        [(RV1[0] + 14, RV1[1]), (U2[0] - 60, U2[1] + 30)],                            # FREQ trim -> oscillator
        [(CAPS[0][0] + 22, CAPS[0][1]), (CAPS[1][0] - 22, CAPS[1][1])],               # caps
        [(U5[0] - 48, U5[1]), (U6[0] + 46, U6[1])],                                   # envelope -> S&H
    ],
    parts=parts,
    tape=[(500, 372, 70, 20, -8, 52)],
    wires=[
        ((U5[0] - 30, U5[1] - 14), (700, 420), (560, 420), (FREQPOT[0] + 10, FREQPOT[1] - 12), (240, 200, 40)),       # JAB: env -> FREQ pot
        ((U6[0] - 6, U6[1] - 16), (570, 440), (560, 360), (CONTACTS[1][0] + 10, CONTACTS[1][1] - 6), (60, 160, 236)),  # STAIR: S&H -> caps
        ((RVO[0] - 12, RVO[1] - 6), (800, 60), (740, 60), (U1[0] + 60, U1[1] - 30), (226, 60, 60)),                   # OVERLOAD: trimpot -> output
    ],
    leads=[((U3[0] + 40, U3[1] + 10), (Q1[0] + 20, Q1[1] + 26), 20, 160, (220, 40, 40), 50)],                         # LEAK: out -> JFET
    glue=[],
    kapton=[(JMP[0] + 6, JMP[1] - 30, 56, 14, 8, 21)],
    sticker=(1190, 396),
    notes=[
        (330, 360, "wobble the pitch", 19, -3),
        (480, 440, "kick it up", 19, 4),
        (800, 176, "push it hard", 19, -3),
        (360, 40, "back round", 19, 3),
        (640, 520, "hold the steps", 19, -4),
        (830, 300, "out of tune", 19, 3),
        (330, 522, "pick a core", 19, 4),
        (1130, 548, "flip it", 20, -5),
    ],
    arrows=[[(900, 560), (920, 552), (944, 540)]],
    skulls=[(1150, 120, 10)],
    stars=[(360, 250), (944, 500)],
    tag=(840, 395),
    legend=(360, 570),
)

PRODUCT = "Grudgez"
TABS = ["PEDAL", "BENT"]
ACTIVE = 1
DEMO = {"Drift": (0.4, "40 %"), "Jab": (0.25, "25 %"), "Overload": (0.0, "Off"), "Leak": (0.35, "35 %"),
        "Stair": (0.5, "50 %"), "Detune": (0.15, "15 %"), "Gen": (1, ""), "Bend": (1, "")}
