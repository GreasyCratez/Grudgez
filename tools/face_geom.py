"""Grudgez face geometry, shared by the painter (face_paint.py) and the 3D bake (render_pedal.py). No dependencies.

Face units: 800 wide x 596 tall, origin top left, the same frame the flat 0.1.x face used (laid out from the maker's
photo, briefs/Grudgez-ref, reference only): a landscape stone-washed box seen straight down.
Model space (Blender): inches, x to the right, y to the back (top of the pedal), z up, origin under the box's centre.
"""
FW, FH = 800, 596
PED_W = 4.80                         # inches across
PED_L = PED_W * FH / FW              # 3.58 deep
PED_H = 1.35                         # box height
UNIT = PED_W / FW                    # inches per face unit

SMALL = {"Level": (112, 90), "Mix": (112, 272), "LPF": (112, 474)}   # the three black knobs, left column
BIG = {"Freq": (401, 235)}                                            # the large FREQ knob
R_SMALL = 57                         # small knob skirt radius, face units
R_BIG = 85
TOGGLES = {"Wave": (687, 144), "Range": (687, 239)}                   # SQ | SI, HI | LO (bat leans left / right)
LED = (482, 490)
LED_R = 21
FS = (694, 490)                      # footswitch
JACK_V = 250                         # the side jacks, face units from the top


def model_xy(u, v):
    """Face units -> model x, y."""
    return (u - FW / 2.0) * UNIT, (FH / 2.0 - v) * UNIT
