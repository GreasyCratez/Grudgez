// Grudgez.cpp - Grudgez: a ring modulator (four-quadrant multiplier, sine / square oscillator, low-pass on the modulated
// signal) insert effect for standalone MPCs, modelled on the Randy's Revenge pedal.
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/grudge_engine.h (signal flow in its header), the parameter list in src/grudge_params.h, the
// defaults / settings map / factory programs in src/grudge_map.h (shared with the tests). This file feeds the engine,
// follows the MPC tempo and formats the values for the screen.
//
// Threads (the MoodRing 0.1.3 way): Grudgez never calls the host (the exception: a short report after a preset pick, see gc_preset_report.h), never writes its own parameters and starts no
// threads. prepare() / reset() can arrive on the UI thread while process() runs (host contract), so they only raise a
// flag and the engine is reset at the start of the next block, on the audio thread. The footswitch LED is drawn by the
// skin straight from the Engage parameter.
//
// MIDI: the MPC gives effects no MIDI and the real pedal has none, so there is no MIDI code.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "grudge_engine.h"
#include "grudge_map.h"
#include "grudge_params.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

using namespace gdp;

class Grudgez : public mpc::Plugin
{
public:
    Grudgez() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, int idx) { addParam(floatParam(id, name, 0.0f, 127.0f, kDef[idx], "", 0)); };
        auto sw = [&](const char* id, const char* name, int idx) { addParam(boolParam(id, name, kDef[idx] >= 0.5f)); };
        knob("level", "Level", kLevel);
        // pedal face
        knob("freq", "Freq", kFreq);
        knob("lpf", "LPF", kLpf);
        knob("mix", "Mix", kMix);
        addParam(choiceParam("wave", "Wave", { "SQ", "SI" }, (int)kDef[kWave]));
        addParam(choiceParam("range", "Range", { "HI", "LO" }, (int)kDef[kRange]));
        sw("engage", "Engage", kEngage);
        // ours
        sw("sync", "Sync", kSync);
        knob("width", "Width", kWidth);
        knob("bleed", "Bleed", kBleed);
        knob("exp", "EXP", kExp);
        addParam(choiceParam("exp_target", "EXP Target", { "Osc", "Filter", "Both" }, (int)kDef[kExpTarget]));
        knob("exp_range", "EXP Range", kExpRange);
        addParam(choiceParam("carrier", "Carrier", { "Osc", "Self" }, (int)kDef[kCarrier]));
        sw("filter_only", "Filter Only", kFilterOnly);
        // BENT page: circuit bends on the multiplier board. Plugin-only; inert while Bend is down.
        knob("b_drift", "Drift", kBDrift);          // a sagging supply: the oscillator wanders in pitch
        knob("b_jab", "Jab", kBJab);                // the input's envelope kicks the oscillator's frequency up
        knob("b_overload", "Overload", kBOverload); // the multiplier's output stage driven into a wall
        knob("b_leak", "Leak", kBLeak);             // the output wired back into the multiplier's input
        knob("b_stair", "Stair", kBStair);          // a sample-and-hold on the oscillator: a staircase carrier
        knob("b_detune", "Detune", kBDetune);       // the right oscillator's capacitor does not match the left
        addParam(choiceParam("b_gen", "Gen", { "Sine", "Tri", "Saw" }, 0));   // swap the oscillator core
        addParam(boolParam("b_bend", "Bend", false));                          // the master toggle: down = stock
        if (numParams() != kNumParams) mpc::log("Grudgez: parameter count mismatch");
        addPrograms();
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { fs_ = newFs; engine_.prepare((float)fs_); resetPending_.store(false); }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) engine_.reset();

        float v[kNumParams];
        for (int i = 0; i < kNumParams; ++i) v[i] = param(i).toPlain(getNormalised(i));
        gdl::Settings s = toSettings(v);
        // tempo: the MPC's while it plays, else free
        double bpm = 0.0;
        if (s.sync && ctx.transport.playing && ctx.transport.tempoValid) bpm = std::clamp(ctx.transport.bpm, 20.0, 400.0);
        s.bpm = bpm;
        lastBpm_.store((float)bpm, std::memory_order_relaxed);
        engine_.set(s);

        const int n = ctx.numFrames;
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        engine_.process(inL, inR, outL, outR, n);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[40];
        const int iv = (int)std::lround(v);
        auto pct = [&](float x) { std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(x / 127.0f * 100.0f)); return std::string(buf); };
        switch (index)
        {
            case kLevel:
            {
                const float g = gdl::levelGain(v);
                if (g <= 0.0f) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%+.1f dB", 20.0 * std::log10((double)g));
                out = buf; return true;
            }
            case kFreq:
            {
                const int range = getInt(kRange) ? 1 : 0;
                if (range == 1 && getBool(kSync) && lastBpm_.load(std::memory_order_relaxed) > 0.0f) { out = gdl::divName(gdl::divIndex(v)); return true; }
                const float hz = gdl::oscHzFree(v, range);
                if (hz < 10.0f) std::snprintf(buf, sizeof buf, "%.2f Hz", hz);
                else if (hz < 1000.0f) std::snprintf(buf, sizeof buf, "%.0f Hz", hz);
                else std::snprintf(buf, sizeof buf, "%.2f kHz", hz / 1000.0f);
                out = buf; return true;
            }
            case kLpf:
            {
                const float hz = gdl::lpfHz(v);
                if (hz < 1000.0f) std::snprintf(buf, sizeof buf, "%.0f Hz", hz);
                else std::snprintf(buf, sizeof buf, "%.1f kHz", hz / 1000.0f);
                out = buf; return true;
            }
            case kMix: case kExp:
                out = pct(v); return true;
            case kWidth:
                std::snprintf(buf, sizeof buf, "%.0f deg", (double)gdl::widthDeg(v)); out = buf; return true;
            case kBleed:
            {
                const float g = gdl::bleedGain(v);
                if (g <= 1e-5f) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%.0f dB", 20.0 * std::log10((double)g));
                out = buf; return true;
            }
            case kExpRange:
                std::snprintf(buf, sizeof buf, "%.1f oct", (double)gdl::expOctaves(v)); out = buf; return true;
            case kBDrift: case kBJab: case kBOverload: case kBLeak: case kBStair: case kBDetune:
                if (iv <= 0) { out = "Off"; return true; }
                out = pct(v); return true;
            default: break;
        }
        if (index < kNumParams && param(index).kind == mpc::Param::Kind::Float)
        {
            std::snprintf(buf, sizeof buf, "%d", iv);
            out = buf; return true;
        }
        return false;
    }

private:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Grudgez";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('G', 'r', 'd', 'z');   // == "uid" in plugin.json
        i.version = 2000;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;
        i.wantsMidi = false;
        i.tailSamples = 0;
        return i;
    }

    void addPrograms()
    {
        for (const ProgDef& pd : programs())
        {
            std::vector<float> v((size_t)numParams());
            for (int i = 0; i < numParams(); ++i) v[(size_t)i] = param(i).def;
            for (const KV& x : pd.kv) v[(size_t)x.p] = x.v;
            addProgram(pd.name, v);
        }
    }

    gdl::Engine engine_;
    double fs_ = 48000.0;
    std::atomic<float> lastBpm_{ 0.0f };
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
};

GC_PLUGIN_ENTRY(Grudgez)
