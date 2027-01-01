# Grudgez

![Grudgez](docs/screenshots/grudgez.png)

A ring modulator for the Akai MPC, modelled on the Fairfield Circuitry Randy's Revenge: a four-quadrant multiplier
between your signal and a sine or square oscillator, a low-pass filter on the modulated signal only, MIX and VOLUME.
Slow, it is a deep tremolo or a chopper; fast, it is bells, tuned intervals and robot-synth edges.

**GreasyCratez - VST - Grudgez** · version 0.2.1 · uid `Grdz` · BENT GC-52 · effect (stereo in / out), MIT licence.

**Status:** 0.2.0 (2026-12-20): new skin only. The PEDAL page is now a 3D-rendered pedal with the Greasy.wtf mark, and the BENT page carries the Greasy.wtf mark too. Sound, parameters, Q-Links, presets and the MPC Sample knob mapping are unchanged from 0.1.2. Built and tested offline (validator 0 errors, host_sim PASS, preset report PASS) and tested on the MPC Key 61 (MPC OS 3.11.0.12), 2026-12-20 (`tested.json`). Not tried on a 64-bit (Gen2) MPC.

Needs MPC OS 3.10.1 or later with External plugins enabled (Preferences, Enhancements (Beta), Enable Enhancements and
External Plugin Support). It also runs on the MPC Sample as a Knob FX (firmware v1.4.0 or later; see below).

## Controls

On the pedal face (as on the real box):

| Control | What it does |
|---|---|
| VOLUME | Output level. Unity at noon, silent at the left, +12 dB at the right (our reading of "plenty of output"). Parameter 0. |
| MIX | Fully dry to fully wet. Mix 0 is the dry signal bit-exact. |
| LPF | Cutoff of the 2nd-order (12 dB/oct) low-pass on the modulated signal, 100 Hz to 16 kHz (our reading). |
| FREQ | Oscillator rate inside the range, exponential. |
| SQ / SI | Waveform sent to the multiplier: band-limited square or sine. |
| HI / LO | Oscillator range: HI 18 Hz to 2.4 kHz, LO 0.5 to 45 Hz (the maker's numbers). |
| Footswitch | On / true bypass (crossfaded, click-free). The LED shows it. |

Outboard ("OURS", not on the pedal):

| Control | What it does |
|---|---|
| SYNC MPC | LO range only: FREQ steps note divisions of the MPC tempo (4 bars to 1/32 per cycle) while the sequence plays. |
| WIDTH | Right oscillator phase offset, 0 to 180 degrees. 0 = both sides identical (mono-safe). |
| BLEED | Multiplier bleedthrough of the input and the carrier. Default about -40 dB; the carrier's share fades out when nothing is playing. |
| EXP, EXP TARGET, EXP RANGE | The CV jack's expression idea: EXP is your "pedal" (0 to 100 %), the target is Osc / Filter / Both (the manual's three expression programs), RANGE is how far it pushes (0 to 4 octaves). |
| CARRIER | Osc, or Self (the signal multiplied by itself: octave-up and distortion). Our reading of feeding the signal into the multiplier's second input. |
| FILTER ONLY | Bypasses the multiplier: the "simple but effective variable low-pass filter" the maker describes. |

The CV jack's other uses (oscillator output, external carrier) have no equivalent on the MPC.

## Pages

PEDAL (the face and the outboard panel) and BENT (circuit bends on the multiplier board: Drift, Jab, Overload, Leak,
Stair, Detune, a core switch Sine / Tri / Saw, and the BEND master; Bend Off is bit-identical to the stock pedal).

## Q-Links on the Key 61 (vertical columns of four)

| Column | Q-Links, top to bottom |
|---|---|
| A (left strip of the face) | VOLUME, MIX, LPF, (empty) |
| B (centre) | FREQ |
| C (right strip) | SQ / SI, HI / LO, (empty), footswitch |
| D (outboard) | WIDTH, BLEED, EXP, EXP RANGE |

The legends SQ, SI, HI, LO are touch targets; the outboard buttons are touch only.

## Programs

Init (HI, SI, about 300 Hz bell tones, MIX 60 %, LPF about 4 kHz), Slow Trem, Chop (synced square), Bell Tower, Sub
Rumble, Lo-Fi Synth, Octave Self, Filter Only, Space Travel, Wide Tremolo, Metal Pipes, Pedal Sweep, then five bent:
Drifting, Jab, Overload, Loop Back, Stairs. Every program is level-matched to bypass on a plucked saw (-4 to -0.3 dB,
Octave Self is the lowest).

## MPC Sample (Knob FX)

| Knob | Normal | SHIFT |
|---|---|---|
| 1 | Freq | Range (HI / LO) |
| 2 | LPF | Wave (SQ / SI) |
| 3 | Mix | Width |

Program 0 on the MPC Sample: engaged, HI range, sine, about 300 Hz, Mix 60 %, Sync off. It plays with the knobs alone.

## Look

Drawn from the maker's product photo (reference only, never shipped): a landscape stone-washed aluminium box, three
black pointer-tip knobs in a column, one large FREQ knob, two chrome mini toggles, a domed LED, a chrome footswitch and
hand-stamped lettering. GREASYCRATEZ is stamped where the maker's name is, GRUDGEZ small beneath it and a model code
"GRDZ 1209" where theirs is. Our spin is only the stamps. The outboard panel is dark rust and says it is ours. What does
not match the photo: the LED is lit when the pedal is on (the photo's is off), the value readouts under the knobs
(the MPC draws them), and the stamping is rendered, not struck.

## CPU and memory

About 0.25 % of one PC core for 60 s of stereo audio with every bend on (the PC number; the MPC is several times
slower, so a few percent of one core at most). Per-block control work, a 4096-point sine table (16 KB), no allocation in
`process()`. Plugin identity (uid `Grdz`, parameter order, the Knob FX mapping) is permanent once released.

## What is our reading, and what is not implemented

- Our reading: the FREQ taper, the LPF range, the JFET input saturation (gentle, tanh-like, only inside the wet path), the
  bleedthrough amounts, the output gain range, the Self carrier, the EXP behaviour. The maker's numbers (oscillator
  ranges, 2nd-order filter, unity at noon) are followed.
- Not implemented: the CV jack's oscillator out, external carrier and CVF / CVO wiring as such (replaced by EXP);
  the true-bypass relay is a crossfade; mono-summed input is not used (both channels run their own multiplier).

## Tests

`python tools/build_all.py`: DSP tests (oscillator at FREQ min / noon / max in both ranges: 18 / 208 / 2400 Hz and
0.5 / 4.74 / 45 Hz; sidebands 340 / 540 Hz for 440 x 100 Hz with the input and carrier at -101 / -147 dB re the sidebands
with Bleed off and -34 / -38 dB at the default; LPF -3 dB at the cutoff and 12 dB/oct; Mix 0 bit-exact; Volume noon
unity; square aliasing -76 dB at 2.4 kHz; sync divisions; EXP octave; mono at Width 0), the three builds, the validator
(0 errors, 0 warnings) and host_sim (PASS).

## Changes

- 0.2.1 (2026-12-31): skin only: the pedal and the panel lie on a butcher-block desk. Sound, parameters, Q-Links unchanged.
- 0.2.0 (2026-12-20): new 3D pedal skin on the PEDAL page and the Greasy.wtf mark on the PEDAL and BENT pages. Sound, parameters, Q-Links unchanged.
- 0.1.2 (2026-12-12): Picking a preset in the MPC's PRESET menu now moves the knobs on the screen to the preset's values. Before, the sound changed but the knobs kept showing the old settings. Sound and parameters unchanged.
- 0.1.1 (2026-12-10): first public release. Skin: status LEDs glow when on and stay dark when off.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).

## Licence

MIT, Copyright (c) 2026 GreasyCratez. The DSP is our own; the fonts under `tools/fonts/` are OFL (licences included).
Modelled on the Fairfield Circuitry Randy's Revenge from the maker's published specification; no code, artwork or
text of theirs is used.
