// grudge_map.h - parameter defaults, the plain-value -> engine Settings map and the factory programs.
//
// SPDX-License-Identifier: MIT
//
// Shared by the plugin and tests/dsp_test.cpp, so the tests render exactly the programs the user gets.

#pragma once

#include "grudge_engine.h"
#include "grudge_params.h"

#include <cmath>
#include <initializer_list>

namespace gdp {

// Plain defaults, in parameter order (knobs 0..127, choices = index, switches 0/1).
constexpr float kDef[kNumParams] = {
    64,                       // Level (VOLUME): unity
    73, 91, 76,               // Freq (~300 Hz in HI), LPF (~4 kHz), Mix 60 %
    1, 0,                     // Wave SI, Range HI
    1,                        // Engage on
    0, 0, 64, 0, 0, 64, 0, 0, // Sync off, Width 0, Bleed -40 dB, EXP 0, Target Osc, Range 2 oct, Carrier Osc, Filter Only off
    0, 0, 0, 0, 0, 0, 0, 0,   // BENT
};

inline gdl::Settings toSettings(const float* v)
{
    auto i = [&](int k) { return (int)std::lround(v[k]); };
    auto b = [&](int k) { return v[k] >= 0.5f; };
    gdl::Settings s;
    s.level = v[kLevel]; s.freq = v[kFreq]; s.lpf = v[kLpf]; s.mix = v[kMix];
    s.wave = std::clamp(i(kWave), 0, 1);
    s.range = std::clamp(i(kRange), 0, 1);
    s.engage = b(kEngage);
    s.sync = b(kSync);
    s.width = v[kWidth]; s.bleed = v[kBleed]; s.exp = v[kExp]; s.expRange = v[kExpRange];
    s.expTarget = std::clamp(i(kExpTarget), 0, 2);
    s.carrier = std::clamp(i(kCarrier), 0, 1);
    s.filterOnly = b(kFilterOnly);
    s.bend = b(kBend);
    s.bDrift = v[kBDrift]; s.bJab = v[kBJab]; s.bOverload = v[kBOverload]; s.bLeak = v[kBLeak];
    s.bStair = v[kBStair]; s.bDetune = v[kBDetune];
    s.bGen = std::clamp(i(kBGen), 0, 2);
    return s;
}

struct KV { int p; float v; };
struct ProgDef { const char* name; std::initializer_list<KV> kv; };

// Factory programs, each built around a different part of the pedal. The last five carry bends.
inline const std::initializer_list<ProgDef>& programs()
{
    static const std::initializer_list<ProgDef> p = {
        { "Init", {} },
        { "Slow Trem", { { kRange, 1 }, { kFreq, 59 }, { kMix, 110 }, { kLpf, 120 }, { kLevel, 55 } } },
        { "Chop", { { kRange, 1 }, { kWave, 0 }, { kSync, 1 }, { kFreq, 87 }, { kMix, 127 }, { kLpf, 110 }, { kLevel, 45 } } },
        { "Bell Tower", { { kFreq, 80 }, { kMix, 90 }, { kLpf, 100 }, { kLevel, 60 } } },
        { "Sub Rumble", { { kRange, 1 }, { kFreq, 110 }, { kMix, 80 }, { kLpf, 40 }, { kLevel, 66 } } },
        { "Lo-Fi Synth", { { kWave, 0 }, { kFreq, 60 }, { kMix, 127 }, { kLpf, 70 }, { kLevel, 48 } } },
        { "Octave Self", { { kCarrier, 1 }, { kMix, 100 }, { kLpf, 95 }, { kLevel, 82 } } },
        { "Filter Only", { { kFilterOnly, 1 }, { kLpf, 50 }, { kMix, 127 }, { kExpTarget, 1 }, { kExp, 60 }, { kExpRange, 90 }, { kLevel, 64 } } },
        { "Space Travel", { { kFreq, 100 }, { kMix, 100 }, { kLpf, 80 }, { kWidth, 127 }, { kLevel, 55 } } },
        { "Wide Tremolo", { { kRange, 1 }, { kFreq, 50 }, { kMix, 120 }, { kWidth, 127 }, { kLpf, 120 }, { kLevel, 51 } } },
        { "Metal Pipes", { { kWave, 0 }, { kFreq, 95 }, { kMix, 127 }, { kLpf, 110 }, { kBleed, 100 }, { kLevel, 42 } } },
        { "Pedal Sweep", { { kExpTarget, 2 }, { kExp, 70 }, { kExpRange, 100 }, { kFreq, 40 }, { kMix, 100 }, { kLevel, 57 } } },
        { "Bent: Drifting", { { kBend, 1 }, { kBDrift, 90 }, { kFreq, 70 }, { kMix, 100 }, { kLevel, 58 } } },
        { "Bent: Jab", { { kBend, 1 }, { kBJab, 100 }, { kFreq, 50 }, { kMix, 110 }, { kLevel, 53 } } },
        { "Bent: Overload", { { kBend, 1 }, { kBOverload, 110 }, { kWave, 0 }, { kFreq, 85 }, { kMix, 100 }, { kLevel, 19 } } },
        { "Bent: Loop Back", { { kBend, 1 }, { kBLeak, 80 }, { kFreq, 90 }, { kMix, 100 }, { kLevel, 52 } } },
        { "Bent: Stairs", { { kBend, 1 }, { kBStair, 90 }, { kBDetune, 60 }, { kBGen, 2 }, { kFreq, 70 }, { kMix, 100 }, { kLevel, 64 } } },
    };
    return p;
}

}  // namespace gdp
