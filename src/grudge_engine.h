// grudge_engine.h - Grudgez DSP: a ring modulator (analogue four-quadrant multiplier) modelled on the Randy's Revenge
// block diagram.
//
// SPDX-License-Identifier: MIT
//
// Signal flow (per channel):
//   in -> JFET input stage (gentle soft saturation) -> x multiplier x carrier -> + bleedthrough (a little carrier and
//      input leak through, like every real multiplier) -> 2nd-order low-pass (LPF, modulated signal only)
//      -> wet
//   out = in * (1 - mix) + wet * mix, then VOLUME (unity at noon), then the footswitch (crossfaded true bypass).
// Carrier: a sine oscillator (HI 18 Hz .. 2.4 kHz, LO 0.5 .. 45 Hz, exponential FREQ) or a band-limited square (polyBLEP)
// by the SQ / SI toggle. The right channel's oscillator is offset by WIDTH (0..180 degrees); 0 = mono-identical.
// Our readings (the maker gives no numbers): FREQ taper, LPF range (100 Hz .. 16 kHz), the soft saturation, the
// bleedthrough amounts, the output gain range (up to +12 dB).
// Ours: SYNC (LO range steps note divisions of the MPC tempo), EXP (the CV jack's expression programs: Osc / Filter /
//   Both, EXP RANGE octaves), CARRIER Self (input x input), FILTER ONLY (multiplier bypassed).
// BENT: six bends + a core switch, gated by the Bend master; they use their own generators and branches, so the stock
// path is bit-identical while Bend is Off (and with Bend on and every bend at zero).
//
// Realtime: no allocation in process(); per-block (16 samples) control work only (a few pow / tan); the oscillator is a
// 4096-point sine table with linear interpolation.

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

namespace gdl {

constexpr float kPi = 3.14159265358979f;
constexpr int kBlk = 16;

inline float clamp127(float v) { return v < 0.0f ? 0.0f : (v > 127.0f ? 127.0f : v); }
// VOLUME: unity at noon (64), off at 0, +12 dB (x4) at the top
inline float levelGain(float v) { v = clamp127(v); return v <= 64.0f ? std::pow(v / 64.0f, 1.6f) : 1.0f + 3.0f * (v - 64.0f) / 63.0f; }

// --- parameter maps (shared by the plugin's value text and the tests) -------------------------------------------------
constexpr float kHiLo = 18.0f, kHiHi = 2400.0f, kLoLo = 0.5f, kLoHi = 45.0f;
inline float oscHzFree(float v, int range) { const float lo = range ? kLoLo : kHiLo, hi = range ? kLoHi : kHiHi; return lo * std::pow(hi / lo, clamp127(v) / 127.0f); }
inline float lpfHz(float v) { return 100.0f * std::pow(160.0f, clamp127(v) / 127.0f); }                 // 100 Hz .. 16 kHz
inline float bleedGain(float v) { const float x = clamp127(v) / 64.0f; return 0.01f * x * x; }          // 0 .. -28 dB, 64 = -40 dB
inline float widthDeg(float v) { return clamp127(v) / 127.0f * 180.0f; }
inline float expOctaves(float r) { return clamp127(r) / 127.0f * 4.0f; }
constexpr int kNumDiv = 8;
constexpr float kDivBeats[kNumDiv] = { 16.0f, 8.0f, 4.0f, 2.0f, 1.0f, 0.5f, 0.25f, 0.125f };   // beats per oscillator cycle
inline const char* divName(int i) { static const char* n[kNumDiv] = { "4 bars", "2 bars", "1 bar", "1/2", "1/4", "1/8", "1/16", "1/32" }; return n[i]; }
inline int divIndex(float v) { return std::min(kNumDiv - 1, (int)(clamp127(v) / 127.0f * kNumDiv)); }

struct Settings
{
    float level = 64, freq = 73, lpf = 91, mix = 76;
    int wave = 1;                   // 0 SQ, 1 SI
    int range = 0;                  // 0 HI, 1 LO
    bool engage = true;
    bool sync = false;
    double bpm = 0.0;               // > 0 while a tempo is known
    float width = 0, bleed = 64, exp = 0, expRange = 64;
    int expTarget = 0;              // 0 Osc, 1 Filter, 2 Both
    int carrier = 0;                // 0 Osc, 1 Self
    bool filterOnly = false;
    bool bend = false;
    float bDrift = 0, bJab = 0, bOverload = 0, bLeak = 0, bStair = 0, bDetune = 0;
    int bGen = 0;                   // 0 sine core, 1 triangle, 2 saw
};

class Engine
{
public:
    Engine() { buildTable(); prepare(48000.0f); }

    // Only sets the sample rate: no allocation (the plugin calls this on the audio thread).
    void prepare(float fs)
    {
        fs_ = fs < 8000.0f ? 8000.0f : fs;
        cS_ = 1.0f - std::exp(-1.0f / (0.02f * fs_));
        cEng_ = 1.0f - std::exp(-1.0f / (0.004f * fs_));
        cEnvA_ = 1.0f - std::exp(-1.0f / (0.003f * fs_));
        cEnvR_ = 1.0f - std::exp(-1.0f / (0.06f * fs_));
        cDc_ = 1.0f - std::exp(-2.0f * kPi * 6.0f / fs_);
        reset();
    }

    void reset()
    {
        phL_ = phR_ = 0.0f;
        for (int c = 0; c < 2; ++c) { lp_[c] = Svf(); wetPrev_[c] = 0.0f; dcLp_[c] = 0.0f; hold_[c] = 0.0f; }
        driftS_ = 0x1F2E3D4Cu; drift_ = driftT_ = 0.0f;
        env_ = envN_ = 0.0f;
        hz_ = 300.0f; fcHz_ = 4000.0f;
        engF_ = tgtEngage_; first_ = true; stairCnt_ = 0;
    }

    void set(const Settings& s)
    {
        s_ = s;
        tgtEngage_ = s.engage ? 1.0f : 0.0f;
        tgtLvl_ = levelGain(s.level);
        tgtMix_ = clamp127(s.mix) / 127.0f;
        if (first_) { lvl_ = tgtLvl_; mix_ = tgtMix_; engF_ = tgtEngage_; first_ = false; }
    }

    // Test / screen readouts
    float oscHz() const { return hz_; }
    float lpfNow() const { return fcHz_; }
    float envNorm() const { return envN_; }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        int i = 0;
        while (i < n)
        {
            const int m = std::min(kBlk, n - i);
            controlStep(inL + i, inR + i, m);
            for (int k = 0; k < m; ++k) sample(inL[i + k], inR[i + k], outL[i + k], outR[i + k]);
            i += m;
        }
    }

private:
    struct Svf
    {
        float ic1 = 0.0f, ic2 = 0.0f;
        inline float lp(float x, float a1, float a2, float a3)
        {
            const float v3 = x - ic2;
            const float v1 = a1 * ic1 + a2 * v3;
            const float v2 = ic2 + a2 * ic1 + a3 * v3;
            ic1 = 2.0f * v1 - ic1;
            ic2 = 2.0f * v2 - ic2;
            return v2;
        }
        void flush() { if (std::fabs(ic1) < 1e-18f) ic1 = 0.0f; if (std::fabs(ic2) < 1e-18f) ic2 = 0.0f; }
    };
    struct Coef { float a1 = 0.0f, a2 = 0.0f, a3 = 0.0f; };
    static Coef coefFor(float hz, float fs, float k)
    {
        const float g = std::tan(kPi * std::min(hz, 0.47f * fs) / fs);
        Coef c; c.a1 = 1.0f / (1.0f + g * (g + k)); c.a2 = g * c.a1; c.a3 = g * c.a2;
        return c;
    }

    static constexpr int kTab = 4096;
    void buildTable() { for (int i = 0; i <= kTab; ++i) tab_[i] = std::sin(2.0f * kPi * (float)i / (float)kTab); }
    inline float sine(float ph) const        // ph in 0..1
    {
        const float x = ph * (float)kTab;
        const int i = (int)x;
        const float f = x - (float)i;
        return tab_[i] + f * (tab_[i + 1] - tab_[i]);
    }
    static inline float blep(float t, float dt)     // polyBLEP residual, t = phase distance from the edge
    {
        if (t < dt) { t /= dt; return t + t - t * t - 1.0f; }
        if (t > 1.0f - dt) { t = (t - 1.0f) / dt; return t * t + t + t + 1.0f; }
        return 0.0f;
    }
    // one carrier sample for a phase in 0..1; dt = the phase step (for the band-limiting)
    inline float carrier(float ph, float dt, bool sq, int core) const
    {
        if (sq)
        {
            float v = ph < 0.5f ? 1.0f : -1.0f;
            v += blep(ph, dt);
            float p2 = ph + 0.5f; if (p2 >= 1.0f) p2 -= 1.0f;
            v -= blep(p2, dt);
            return 0.85f * v;
        }
        if (core == 1) return ph < 0.5f ? 4.0f * ph - 1.0f : 3.0f - 4.0f * ph;
        if (core == 2) { float v = 2.0f * ph - 1.0f; v -= blep(ph, dt); return v; }
        return sine(ph);
    }

    static inline float jfet(float x)          // gentle soft saturation (tanh-like): unity gain below about 0.3
    {
        const float u = 0.7f * x;
        if (u > 3.0f) return 1.0f / 0.7f;
        if (u < -3.0f) return -1.0f / 0.7f;
        return u * (27.0f + u * u) / (27.0f + 9.0f * u * u) * (1.0f / 0.7f);
    }

    void controlStep(const float* l, const float* r, int m)
    {
        for (int k = 0; k < m; ++k)
        {
            const float a = std::fabs(0.5f * (l[k] + r[k]));
            env_ += (a > env_ ? cEnvA_ : cEnvR_) * (a - env_);
        }
        if (!(env_ < 1e6f)) env_ = 0.0f;
        const float db = 20.0f * std::log10(env_ + 1e-5f);
        envN_ = std::clamp((db + 55.0f) / 45.0f, 0.0f, 1.0f);

        const bool bd = s_.bend;
        // --- oscillator frequency
        const int range = s_.range ? 1 : 0;
        double f;
        if (range == 1 && s_.sync && s_.bpm > 0.0) f = s_.bpm / 60.0 / (double)kDivBeats[divIndex(s_.freq)];
        else f = oscHzFree(s_.freq, range);
        const float e = clamp127(s_.exp) / 127.0f * expOctaves(s_.expRange);
        float oct = 0.0f, octF = 0.0f;
        if (s_.expTarget == 0 || s_.expTarget == 2) oct += e;
        if (s_.expTarget == 1 || s_.expTarget == 2) octF += e;
        float fHz = (float)f;
        if (bd)
        {
            // DRIFT: a slow random wander of the pitch; JAB: the input's envelope kicks the oscillator up
            const float dr = clamp127(s_.bDrift) / 127.0f;
            if (dr > 0.0f)
            {
                driftS_ ^= driftS_ << 13; driftS_ ^= driftS_ >> 17; driftS_ ^= driftS_ << 5;
                driftT_ = 2.0f * ((float)(driftS_ >> 8) * (1.0f / 16777216.0f)) - 1.0f;
                drift_ += (kBlk / fs_ / 0.35f) * (driftT_ - drift_);
                oct += dr * 1.6f * drift_;
            }
            oct += 3.0f * clamp127(s_.bJab) / 127.0f * envN_;
        }
        fHz *= std::pow(2.0f, oct);
        fHz = std::clamp(fHz, 0.05f, std::min(12000.0f, 0.45f * fs_));
        hz_ = fHz;
        tgtInc_ = fHz / fs_;
        // --- LPF
        float fc = lpfHz(s_.lpf) * std::pow(2.0f, octF);
        fc = std::clamp(fc, 40.0f, std::min(18000.0f, 0.45f * fs_));
        fcHz_ = fc;
        cLpf_ = coefFor(fc, fs_, 1.4142f);
        for (int c = 0; c < 2; ++c) lp_[c].flush();
        bleed_ = bleedGain(s_.bleed);
        carGate_ = std::min(1.0f, env_ * 100.0f);      // the carrier leak rides in with the signal: silent in, silent out
        widthPh_ = widthDeg(s_.width) / 360.0f;
        detune_ = bd ? 1.0f + 0.04f * clamp127(s_.bDetune) / 127.0f : 1.0f;
        stairN_ = bd && s_.bStair > 0.0f ? 1 + (int)(clamp127(s_.bStair) / 127.0f * 47.0f) : 1;
        if (std::fabs(wetPrev_[0]) < 1e-18f) wetPrev_[0] = 0.0f;
        if (std::fabs(wetPrev_[1]) < 1e-18f) wetPrev_[1] = 0.0f;
        if (first_ || inc_ <= 0.0f) inc_ = tgtInc_;
        incStep_ = (tgtInc_ - inc_) / (float)m;
        (void)m;
    }

    inline void sample(float inL, float inR, float& outL, float& outR)
    {
        lvl_ += cS_ * (tgtLvl_ - lvl_); if (std::fabs(tgtLvl_ - lvl_) < 1e-6f) lvl_ = tgtLvl_;
        mix_ += cS_ * (tgtMix_ - mix_); if (std::fabs(tgtMix_ - mix_) < 1e-6f) mix_ = tgtMix_;
        engF_ += cEng_ * (tgtEngage_ - engF_); if (std::fabs(tgtEngage_ - engF_) < 1e-5f) engF_ = tgtEngage_;
        inc_ += incStep_;
        phL_ += inc_; if (phL_ >= 1.0f) phL_ -= 1.0f;
        phR_ += inc_ * detune_; if (phR_ >= 1.0f) phR_ -= 1.0f;

        const bool bd = s_.bend;
        const bool sq = s_.wave == 0;
        const int core = bd && s_.bGen >= 0 && s_.bGen <= 2 ? s_.bGen : 0;
        float pr = phR_ + widthPh_; if (pr >= 1.0f) pr -= 1.0f;
        float car[2] = { carrier(phL_, inc_, sq, core), carrier(pr, inc_ * detune_, sq, core) };
        if (stairN_ > 1)            // STAIR: the oscillator is sampled and held (a staircase)
        {
            if (stairCnt_ <= 0) { hold_[0] = car[0]; hold_[1] = car[1]; stairCnt_ = stairN_; }
            --stairCnt_;
            car[0] = hold_[0]; car[1] = hold_[1];
        }
        const float lk = bd ? 0.82f * clamp127(s_.bLeak) / 127.0f : 0.0f;
        const float ov = bd ? 1.0f + 7.0f * clamp127(s_.bOverload) / 127.0f : 1.0f;

        const float dry[2] = { inL, inR };
        float wet[2], out[2];
        for (int c = 0; c < 2; ++c)
        {
            float x = jfet(dry[c]);
            if (lk > 0.0f) x += lk * wetPrev_[c];
            float p;
            if (s_.filterOnly) p = x;
            else
            {
                const float cr = s_.carrier == 1 ? x : car[c];
                p = x * cr + bleed_ * (carGate_ * 0.3f * car[c] + x);
                if (ov > 1.0f) { const float q = p * ov; p = q / (1.0f + std::fabs(q)) * 1.5f; }
            }
            float y = lp_[c].lp(p, cLpf_.a1, cLpf_.a2, cLpf_.a3);
            if (!s_.filterOnly && s_.carrier == 1)       // x * x carries DC: take it out
            {
                dcLp_[c] += cDc_ * (y - dcLp_[c]);
                y -= dcLp_[c];
            }
            if (!s_.filterOnly) y *= kWetGain;
            wetPrev_[c] = lk > 0.0f ? (y / (1.0f + std::fabs(y))) * (1.0f / kWetGain) : 0.0f;
            wet[c] = y;
        }
        for (int c = 0; c < 2; ++c)
        {
            if (engF_ <= 0.0f) { out[c] = dry[c]; continue; }
            float y = dry[c] * (1.0f - mix_) + wet[c] * mix_;
            y *= lvl_;
            out[c] = engF_ >= 1.0f ? y : dry[c] * (1.0f - engF_) + y * engF_;
        }
        outL = out[0]; outR = out[1];
    }

public:
    static constexpr float kWetGain = 2.0f;   // the JFET stage's makeup: a ring modulator's product is 6 dB down; tuned by the level test

private:
    float fs_ = 48000.0f, cS_ = 0, cEng_ = 0, cEnvA_ = 0, cEnvR_ = 0, cDc_ = 0;
    Settings s_;
    float tab_[kTab + 1];
    float phL_ = 0, phR_ = 0, inc_ = 0, tgtInc_ = 0, incStep_ = 0, widthPh_ = 0, detune_ = 1.0f;
    Svf lp_[2];
    Coef cLpf_;
    float wetPrev_[2] = { 0, 0 }, dcLp_[2] = { 0, 0 }, hold_[2] = { 0, 0 };
    uint32_t driftS_ = 1;
    float drift_ = 0, driftT_ = 0;
    float carGate_ = 0, env_ = 0, envN_ = 0, hz_ = 300, fcHz_ = 4000, bleed_ = 0.01f;
    float lvl_ = 1, mix_ = 0.5f, engF_ = 1, tgtLvl_ = 1, tgtMix_ = 0.5f, tgtEngage_ = 1;
    int stairN_ = 1, stairCnt_ = 0;
    bool first_ = true;
};

}  // namespace gdl
