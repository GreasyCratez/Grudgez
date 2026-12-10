# Grudgez design notes

Modelled on the Fairfield Circuitry Randy's Revenge ring modulator (the current RM361 face). Sources, all reference only,
saved in `briefs/Grudgez-ref/`: `RM-specs.pdf` (the maker's spec sheet), `RM-programming.pdf` (the CV micro-switch
programs), `photo_front.jpg` (straight top view), `photo_gut.jpg`. Numbers and behaviour only; no text, artwork or code
copied.

## Behaviour: the manual's numbers and our readings

| Item | Source | Ours |
|---|---|---|
| Signal path | spec: JFET buffer, four-quadrant multiplier, 2nd-order low-pass on the modulated signal only, MIX dry to wet, VOLUME, true bypass | same order |
| VCO | spec: low-distortion sine; HI 18 Hz-2.4 kHz, LO 0.5-45 Hz; FREQ inside the range | exact ranges, exponential taper (our reading) |
| Wave | spec: SQ / SI toggle to the multiplier | polyBLEP square (0.85 peak) or a sine table |
| LPF | spec: second order, cutoff by the LPF knob | 12 dB/oct Butterworth-ish, 100 Hz-16 kHz (our reading) |
| VOLUME | spec: unity around noon, "plenty of output" | unity at 64, +12 dB at max (our reading) |
| JFET stage | spec: "a characteristic tone" | gentle tanh-like saturation, only on the multiplier's input; the dry path is untouched so Mix 0 is bit-exact |
| Bleedthrough | spec: every multiplier leaks, more audible with gain | input and carrier leak, -40 dB at the default (our reading); the carrier part fades with the input envelope so silence stays silent |
| CV jack | programmer's reference: CVO and CVF are summed with FREQ and LPF; REF to OSC = plain filter | EXP knob, EXP Target (Osc / Filter / Both = the three expression programs), EXP Range (0-4 octaves); FILTER ONLY = the "variable low-pass" trick; Carrier Self = the signal into the second input (our reading) |

Ours, not on the pedal: SYNC MPC (LO range steps note divisions per oscillator cycle), WIDTH (right oscillator phase
offset 0-180 degrees, identical at 0), BLEED, EXP / EXP TARGET / EXP RANGE, CARRIER, FILTER ONLY.

## Face (new plugin: photo gate passed, `briefs/Grudgez-ref/photo_front.jpg`)

| Part | Real pedal (photo) | Ours |
|---|---|---|
| Enclosure | landscape stone-washed aluminium, 4.7 x 3.8 in, small corner radius, four jacks along the top edge (three chrome, one black DC) | same, 800 x 596 px (1.34 : 1), mottled grain at four scales plus flecks, four jack nuts drawn above the top edge |
| Knobs | black, glossy dome, knurled skirt, a pointed tip at the pointer; three small in a left column, one large in the centre with a white line | same: black glossy dome, knurled collar, tear-drop tip; the large FREQ knob also has the white line |
| Switches | two chrome mini toggles, hex nut, bat across the face (SQ / SI, HI / LO) | same, drawn lit; the legends are touch targets too |
| LED | small domed lens in a ring, lower centre, dark in the photo | same place; amber when the pedal is on |
| Footswitch | chrome hex nut, polished ring, bright flat button, lower right | same, pressed state drawn |
| Lettering | hand-stamped capitals, uneven baseline and spacing, small and widely tracked ("VOLU ME", "M I X", "LpF", "F R E Q") | rendered stamp: per-letter jitter, tilt, a lit edge; the "VOLU ME" gap and the lower-case p kept |
| Maker mark | "FAIRFIELD CIRCUITRY" top right | "GREASYCRATEZ" stamped there, "GRUDGEZ" small under it (Puddlez placed its name the same way) |
| Model code | "RM361 3" under the footswitch | "GRDZ 1209" |
| Artwork | none | none: our spin is only the stamps |

What still differs from the photo and why: the LED is lit on screen when engaged; the value pills under or beside the
knobs (the MPC draws live values, it has no print on a real pedal); the stamping is rendered text (Barlow Semi Condensed,
OFL) rather than letters struck one at a time; the knob tip is a drawn spike; the metal grain is procedural.

Fonts: Barlow Semi Condensed (OFL, shared with Puddlez); Sedgwick Ave for the BENT marker notes (OFL). Licences are in
`tools/fonts/`.

## Q-Links (vertical columns of four, Key 61)

| Column | Rows |
|---|---|
| A, left strip | VOLUME, MIX, LPF, empty |
| B, centre | FREQ |
| C, right strip | SQ / SI, HI / LO, empty, footswitch |
| D, outboard | WIDTH, BLEED, EXP, EXP RANGE |

Why: each frame is the bounding box of real components, so a frame follows a strip of the real face. FREQ stands alone
because the large knob sits between the strips; putting it in a column with other controls would draw a frame across
stamps. VOLUME is parameter 0 and sits on the left strip where it is on the pedal. All stamps (labels, maker line, model
code) lie inside a frame or well clear of one; the frames are checked on `docs/skin-preview/Grudgez - PEDAL.png`.
Pedal-style reading order: left strip, centre, right strip, outboard.

## MPC Sample (Knob FX)

Freq / LPF / Mix on the knobs; SHIFT Range / Wave / Width. Program 0 (Init) plays with only those six: engaged, HI, SI,
300 Hz, Mix 60 %, Sync off. `shortName` GRUDGEZ.

## BENT page (REV GC-52, rust mask, boxing glove)

Drift (the oscillator wanders in pitch: random, slow), Jab (the input's envelope raises the oscillator up to three
octaves), Overload (multiplier output into a soft wall), Leak (output fed back to the multiplier's input, bounded), Stair
(sample-and-hold on the carrier), Detune (right oscillator off by up to 4 %), Gen (Sine / Tri / Saw core), Bend (master).
All inert while Bend is down; Bend Off is bit-identical.

## Measured (tests/dsp_test.cpp, native build, 48 kHz)

- Oscillator, rising zero crossings: HI 18.000 / 207.85 / 2400.0 Hz at FREQ 0 / 63.5 / 127, LO 0.501 / 4.744 / 45.00 Hz.
- 440 Hz x 100 Hz SI: sidebands 340 / 540 Hz equal; with Bleed off the input and carrier are 101 / 147 dB below them,
  at the default Bleed (about -40 dB) 34 / 38 dB below.
- LPF (Filter Only): -3.0 dB at the nominal cutoff at 1.29 kHz and 16 kHz, 12.4-12.7 dB at 2 fc and 24.5-24.7 dB at 4 fc.
- Mix 0, Volume at noon: output equals input bit-exact. Volume max (dry): +12.04 dB.
- Square at 2.4 kHz: energy off the harmonics -76 dB re total.
- Sync at 120 BPM: 4 bars to 1/32 give 0.125 to 16 Hz exactly. EXP 100 % x 1 octave on Osc: x2.000.
- Width 0 on a mono input: L equals R; Width 180: they differ.
- Init vs bypass on a plucked saw: -0.7 dB (level_check: -0.7 pluck, -1.7 pad, peak 0.80). Programs: -4.0 to -0.3 dB, no
  peak over 0.86.
- Largest second difference on parameter jumps (220 Hz sine, toggles, FREQ jumps): 0.015 and 0.0075.
- Every bend at 100 %: bounded (peak about 2 at Volume noon; Leak with the Bleed off dies away).
- 12 random-parameter stress runs of 25 s: finite. CPU 0.24 % of a PC core with every bend on.

## Reviews and rounds

Face look-and-fix rounds against the photo: four, with `face_compare.py` (full face, then a crop of the toggles and
footswitch): letter size and tracking, knob form, toggle washer, outboard frame and note layout, the BENT mascot.
