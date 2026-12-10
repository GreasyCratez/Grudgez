// grudge_params.h - Grudgez parameter list.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, the Q-Links and the MPC Sample Knob FX mapping
// depend on it). Only ever append.
//
// The real pedal has no MIDI and no presets; its CV jack has no equivalent on the MPC, so the expression idea becomes
// EXP / EXP Target / EXP Range on the outboard. Every knob parameter is 0..127 (like the rest of the family); the
// value text on the screen shows the real unit (Hz, dB, %).

#pragma once

namespace gdp {

enum P
{
    kLevel,                                     // VOLUME knob. Parameter 0 is nudged by the host on load: unity at noon.
    // --- pedal face: FREQ, LPF, MIX, the two toggles, the footswitch -----------------------------------------------
    kFreq, kLpf, kMix,
    kWave,                                      // SQ / SI toggle: the waveform sent to the multiplier
    kRange,                                     // HI / LO toggle: the oscillator's range
    kEngage,                                    // the footswitch (true bypass)
    // --- ours, on the outboard panel ---------------------------------------------------------------------------------
    kSync,                                      // LO range: FREQ steps note divisions of the MPC tempo
    kWidth,                                     // right oscillator phase offset, 0..180 degrees
    kBleed,                                     // multiplier bleedthrough of the carrier and the input
    kExp,                                       // the "expression pedal" (the CV jack's job on the real pedal)
    kExpTarget,                                 // what EXP moves: Osc, Filter or Both
    kExpRange,                                  // how far EXP moves it (octaves)
    kCarrier,                                   // Osc, or Self (the input multiplied by itself)
    kFilterOnly,                                // bypass the multiplier: a plain variable low-pass filter
    // --- BENT page: circuit bends, all inert while Bend is down ------------------------------------------------------
    kBDrift, kBJab, kBOverload, kBLeak, kBStair, kBDetune, kBGen, kBend,
    kNumParams
};

}  // namespace gdp
