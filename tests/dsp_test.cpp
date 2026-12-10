// DSP tests for src/grudge_engine.h (no plugin framework). Build: python tools/run_tests.py (or tools/build_all.py).
//
// Measures the core effect (oscillator frequency at FREQ min / noon / max in both ranges, sidebands and carrier / input
// suppression, LPF range and slope, square-wave aliasing, Mix 0 bit-exact, Volume unity, sync, EXP), mono
// compatibility and Bend Off, level-matches Init against bypass, renders every factory program and stresses every
// mode with random parameters.
#include "grudge_map.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <functional>
#include <vector>

using namespace gdl;
using gdp::kDef;
static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL line %d: ", __LINE__); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static const float FS = 48000.0f;
static const int B = 128;

struct Run
{
    Engine e;
    std::vector<float> L, R;
    Run() { e.prepare(FS); }
    void feed(int n, const std::function<float(int)>& f, const std::function<Settings(int)>& g)
    {
        L.assign((size_t)n, 0.0f); R.assign((size_t)n, 0.0f);
        std::vector<float> a(B), oa(B), ob(B);
        for (int i = 0; i < n; i += B)
        {
            const int m = std::min(B, n - i);
            for (int k = 0; k < m; ++k) a[k] = f(i + k);
            e.set(g(i));
            e.process(a.data(), a.data(), oa.data(), ob.data(), m);
            for (int k = 0; k < m; ++k) { L[i + k] = oa[k]; R[i + k] = ob[k]; }
        }
    }
    void feed(int n, const std::function<float(int)>& f, const Settings& s) { feed(n, f, [&](int) { return s; }); }
    float rms(int from, int to) const
    {
        double s = 0; int c = 0;
        for (int i = from; i < to && i < (int)L.size(); ++i) { s += (double)L[i] * L[i] + (double)R[i] * R[i]; c += 2; }
        return (float)std::sqrt(s / std::max(1, c));
    }
    float peak() const { float p = 0; for (size_t i = 0; i < L.size(); ++i) p = std::max(p, std::max(std::fabs(L[i]), std::fabs(R[i]))); return p; }
    bool finite(float lim) const
    {
        for (size_t i = 0; i < L.size(); ++i)
            if (!std::isfinite(L[i]) || !std::isfinite(R[i]) || std::fabs(L[i]) > lim || std::fabs(R[i]) > lim) return false;
        return true;
    }
};

static Settings base()
{
    Settings s = gdp::toSettings(kDef);
    s.mix = 127;     // wet only: the measurement sees the effect alone
    s.width = 0;
    s.lpf = 127;     // filter wide open
    return s;
}

static std::function<float(int)> sine(float hz, float amp) { return [=](int i) { return amp * std::sin(2.0f * kPi * hz * (float)i / FS); }; }
static float noiseAt(int i) { uint32_t x = (uint32_t)i * 2654435761u; x ^= x >> 15; x *= 2246822519u; x ^= x >> 13; return (float)(x & 0xFFFF) / 32768.0f - 1.0f; }

// a plucked saw: four notes a second, each decaying
static std::function<float(int)> pluck(float amp = 0.45f)
{
    return [=](int i) {
        static const float notes[4] = { 110.0f, 146.83f, 196.0f, 130.81f };
        const int per = (int)FS / 2;
        const int n = i / per;
        const float t = (float)(i % per) / FS;
        const float f = notes[n & 3];
        float ph = std::fmod(f * t, 1.0f);
        return amp * (2.0f * ph - 1.0f) * std::exp(-t * 5.0f);
    };
}

// Hann-windowed amplitude (linear, peak units) of x at f0 over [from, from+n)
static double amp(const std::vector<float>& x, int from, int n, double f0)
{
    double re = 0, im = 0, w = 0;
    for (int i = 0; i < n; ++i)
    {
        const double h = 0.5 - 0.5 * std::cos(2.0 * 3.14159265358979 * (i + 0.5) / n);
        const double ph = -2.0 * 3.14159265358979 * f0 * (double)(from + i) / FS;
        re += h * x[(size_t)(from + i)] * std::cos(ph); im += h * x[(size_t)(from + i)] * std::sin(ph); w += h;
    }
    return 2.0 * std::sqrt(re * re + im * im) / w;
}
static double dB(double a) { return 20.0 * std::log10(std::max(a, 1e-9)); }

// frequency of a (nearly) sinusoidal / square signal from its rising zero crossings
static double crossHz(const std::vector<float>& x, int from, int to)
{
    int first = -1, last = -1, cnt = 0;
    for (int i = std::max(from, 1); i < to; ++i)
        if (x[(size_t)i - 1] < 0.0f && x[(size_t)i] >= 0.0f) { if (first < 0) first = i; last = i; ++cnt; }
    return cnt > 1 ? (cnt - 1) * (double)FS / (double)(last - first) : 0.0;
}

static bool same(const Run& a, const Run& b)
{
    for (size_t i = 0; i < a.L.size(); ++i) if (a.L[i] != b.L[i] || a.R[i] != b.R[i]) return false;
    return true;
}

static void fft(std::vector<double>& re, std::vector<double>& im)
{
    const size_t n = re.size();
    for (size_t i = 1, j = 0; i < n; ++i)
    {
        size_t bit = n >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) { std::swap(re[i], re[j]); std::swap(im[i], im[j]); }
    }
    for (size_t len = 2; len <= n; len <<= 1)
    {
        const double a = -2.0 * 3.14159265358979 / (double)len;
        for (size_t i = 0; i < n; i += len)
            for (size_t k = 0; k < len / 2; ++k)
            {
                const double c = std::cos(a * (double)k), s = std::sin(a * (double)k);
                const double ur = re[i + k], ui = im[i + k];
                const double vr = re[i + k + len / 2] * c - im[i + k + len / 2] * s, vi = re[i + k + len / 2] * s + im[i + k + len / 2] * c;
                re[i + k] = ur + vr; im[i + k] = ui + vi; re[i + k + len / 2] = ur - vr; im[i + k + len / 2] = ui - vi;
            }
    }
}

int main()
{
    // ---- 1. oscillator frequency: FREQ min / noon / max in both ranges (rising zero crossings of 0.3 x carrier) ----------
    {
        std::printf("-- oscillator frequency (SI, input = constant 0.3, LPF open):\n");
        const double want[2][3] = { { 18.0, 208.0, 2400.0 }, { 0.5, 4.74, 45.0 } };
        for (int range = 0; range < 2; ++range)
            for (int k = 0; k < 3; ++k)
            {
                Settings s = base(); s.range = range; s.freq = k == 0 ? 0.0f : (k == 1 ? 63.5f : 127.0f); s.bleed = 0;
                Run r; const int n = (int)((range ? 12.0f : 2.0f) * FS);
                r.feed(n, [](int) { return 0.3f; }, s);
                const double hz = crossHz(r.L, (int)(0.5 * FS), n);
                std::printf("   %s FREQ %5.1f: %8.3f Hz (engine says %.3f; target %.2f)\n", range ? "LO" : "HI", (double)s.freq, hz, (double)r.e.oscHz(), want[range][k]);
                CHECK(std::fabs(hz / want[range][k] - 1.0) < (range ? 0.06 : 0.02), "oscillator %s FREQ %g: %.3f Hz, want %.2f", range ? "LO" : "HI", (double)s.freq, hz, want[range][k]);
            }
    }

    // ---- 2. sidebands: 440 Hz sine x 100 Hz SI -> 340 / 540 Hz; carrier and input suppression ------------------------------
    {
        for (float bleed : { 0.0f, 64.0f })
        {
            Settings s = base(); s.freq = 127.0f * std::log(100.0f / 18.0f) / std::log(2400.0f / 18.0f); s.bleed = bleed;
            Run r; const int n = 2 * (int)FS;
            r.feed(n, sine(440.0f, 0.5f), s);
            const double f0 = oscHzFree(s.freq, 0);
            const int from = (int)FS, len = 24000;
            const double a340 = amp(r.L, from, len, 440.0 - f0), a540 = amp(r.L, from, len, 440.0 + f0);
            const double ain = amp(r.L, from, len, 440.0), acar = amp(r.L, from, len, f0);
            std::printf("-- 440 Hz x %.1f Hz SI, bleed %3.0f: sidebands %.1f / %.1f dB, input %.1f dB, carrier %.1f dB (re 0.5 in)\n",
                        f0, (double)bleed, dB(a340 / 0.5), dB(a540 / 0.5), dB(ain / 0.5), dB(acar / 0.5));
            CHECK(std::fabs(a340 - a540) < 0.05 * a340, "sidebands unequal");
            if (bleed == 0.0f) CHECK(dB(ain / a340) < -40.0 && dB(acar / a340) < -40.0, "carrier / input not suppressed with Bleed off");
            else CHECK(dB(ain / a340) < -25.0 && dB(acar / a340) < -25.0, "bleed too loud at default");
        }
    }

    // ---- 3. LPF range and slope (Filter Only, sine sweep points) ----------------------------------------------------------
    {
        std::printf("-- LPF (Filter Only): cutoff (-3 dB) and slope\n");
        for (float v : { 0.0f, 64.0f, 127.0f })
        {
            Settings s = base(); s.filterOnly = true; s.lpf = v; s.mix = 127;
            const double fc = lpfHz(v);
            auto gain = [&](double f) {
                Run r; r.feed((int)FS, sine((float)f, 0.3f), s);
                return amp(r.L, (int)(0.5 * FS), 16000, f) / 0.3;
            };
            const double g0 = gain(fc / 40.0);
            const double gc = gain(fc);
            const double g2 = gain(std::min(fc * 2.0, 0.45 * FS)), g4 = gain(std::min(fc * 4.0, 0.46 * FS));
            std::printf("   LPF %5.1f: nominal %7.0f Hz  passband %+.2f dB  at fc %+.2f dB  at 2fc %+.1f dB  at 4fc %+.1f dB\n", (double)v, fc, dB(g0), dB(gc) - dB(g0), dB(g2) - dB(g0), dB(g4) - dB(g0));
            if (v < 100.0f) CHECK(std::fabs(dB(gc) - dB(g0) + 3.0) < 1.0, "cutoff of LPF %g is not -3 dB at fc", (double)v);
            if (v < 100.0f) CHECK(dB(g4) - dB(g2) < -10.0 && dB(g4) - dB(g2) > -14.0, "slope is not 12 dB/oct");
        }
    }

    // ---- 4. Mix 0 bit-exact, Volume noon = unity, bypass ----------------------------------------------------------------------
    {
        Settings s = gdp::toSettings(kDef); s.mix = 0; s.level = 64;
        Run r; r.feed((int)(2 * FS), pluck(), s);
        bool ok = true; for (size_t i = 0; i < r.L.size(); ++i) { if (r.L[i] != pluck()((int)i) || r.R[i] != r.L[i]) { ok = false; break; } }
        std::printf("-- Mix 0 with Volume at noon: output == input bit-exact: %s\n", ok ? "yes" : "NO");
        CHECK(ok, "Mix 0 / Volume 64 must be the dry signal bit-exact");
        Settings b = s; b.engage = false; Run rb; rb.feed((int)(2 * FS), pluck(), b);
        bool okb = true; for (size_t i = 0; i < rb.L.size(); ++i) if (rb.L[i] != pluck()((int)i)) { okb = false; break; }
        CHECK(okb, "bypass must be bit-exact");
        s.level = 127; Run rl; rl.feed((int)(2 * FS), pluck(), s);
        double e = 0, d = 0; for (size_t i = 0; i < rl.L.size(); ++i) { e += (double)rl.L[i] * rl.L[i]; d += (double)pluck()((int)i) * pluck()((int)i); }
        std::printf("   Volume max (dry only): %+.2f dB; Volume 32: ", 10.0 * std::log10(e / d));
        s.level = 32; Run r2; r2.feed((int)(2 * FS), pluck(), s);
        e = 0; for (size_t i = 0; i < r2.L.size(); ++i) e += (double)r2.L[i] * r2.L[i];
        std::printf("%+.2f dB\n", 10.0 * std::log10(e / d));
    }

    // ---- 5. square-wave aliasing at the top of HI -----------------------------------------------------------------------------
    {
        Settings s = base(); s.wave = 0; s.freq = 127.0f; s.bleed = 0;
        Run r; r.feed((int)(2 * FS), [](int) { return 0.3f; }, s);
        const int N = 16384, from = (int)FS;
        std::vector<double> re(N), im(N, 0.0);
        for (int i = 0; i < N; ++i) re[(size_t)i] = r.L[(size_t)(from + i)] * (0.5 - 0.5 * std::cos(2.0 * 3.14159265358979 * i / N));
        fft(re, im);
        const double f0 = r.e.oscHz();
        double tot = 0, bad = 0;
        for (int k = 1; k < N / 2; ++k)
        {
            const double f = (double)k * FS / N, p = re[(size_t)k] * re[(size_t)k] + im[(size_t)k] * im[(size_t)k];
            tot += p;
            const double h = f / f0;
            if (std::fabs(h - std::round(h)) * f0 > 40.0) bad += p;
        }
        std::printf("-- square at %.0f Hz (FREQ max, HI): energy off the harmonics = %.1f dB re total (aliasing + noise)\n", f0, 10.0 * std::log10(bad / tot));
        CHECK(10.0 * std::log10(bad / tot) < -30.0, "square wave aliases too much");
    }

    // ---- 6. sync, EXP, mono compatibility, Bend Off -----------------------------------------------------------------------------
    {
        Settings s = base(); s.range = 1; s.sync = true; s.bpm = 120.0; s.bleed = 0;
        for (int d = 0; d < kNumDiv; ++d)
        {
            s.freq = (d + 0.5f) / kNumDiv * 127.0f;
            Run r; r.feed((int)(8 * FS), [](int) { return 0.3f; }, s);
            const double want = 120.0 / 60.0 / kDivBeats[d];
            const double got = d < 2 ? (double)r.e.oscHz() : crossHz(r.L, (int)FS, (int)(8 * FS));   // 4 and 2 bars: under one cycle in the window
            std::printf("   sync %-6s: %.3f Hz (want %.3f)\n", divName(d), got, want);
            CHECK(std::fabs(got / want - 1.0) < 0.05, "sync division %d wrong", d);
        }
        Settings e = base(); e.freq = 40; e.bleed = 0;
        Run r0; r0.feed((int)(2 * FS), [](int) { return 0.3f; }, e);
        e.exp = 127; e.expRange = 127.0f / 4.0f * 1.0f;     // 1 octave
        Run r1; r1.feed((int)(2 * FS), [](int) { return 0.3f; }, e);
        const double ratio = crossHz(r1.L, (int)FS, (int)(2 * FS)) / crossHz(r0.L, (int)FS, (int)(2 * FS));
        std::printf("-- EXP 100 %% x 1 octave on Osc: oscillator x%.3f (want 2)\n", ratio);
        CHECK(std::fabs(ratio - 2.0) < 0.05, "EXP octave wrong");
        Settings m = gdp::toSettings(kDef); m.width = 0;
        Run rm; rm.feed((int)(2 * FS), pluck(), m);
        bool mono = true; for (size_t i = 0; i < rm.L.size(); ++i) if (rm.L[i] != rm.R[i]) { mono = false; break; }
        m.width = 127; Run rw; rw.feed((int)(2 * FS), pluck(), m);
        bool wide = false; for (size_t i = 0; i < rw.L.size(); ++i) if (std::fabs(rw.L[i] - rw.R[i]) > 1e-3f) { wide = true; break; }
        std::printf("-- mono input, Width 0: L == R: %s; Width 180: channels differ: %s\n", mono ? "yes" : "NO", wide ? "yes" : "NO");
        CHECK(mono, "Width 0 must be mono-identical"); CHECK(wide, "Width 180 must differ");
        Settings t = gdp::toSettings(kDef);
        Run a; a.feed((int)(3 * FS), pluck(), t);
        Settings u = t; u.bDrift = u.bJab = u.bOverload = u.bLeak = u.bStair = u.bDetune = 70; u.bGen = 2;
        Run b; b.feed((int)(3 * FS), pluck(), u);
        u.bend = true; for (float* p : { &u.bDrift, &u.bJab, &u.bOverload, &u.bLeak, &u.bStair, &u.bDetune }) *p = 0; u.bGen = 0;
        Run c; c.feed((int)(3 * FS), pluck(), u);
        CHECK(same(a, b), "Bend Off must equal the stock sound"); CHECK(same(a, c), "Bend on with every bend at zero must equal the stock sound");
        std::printf("-- Bend Off bit-identical (all bends 70 %%, Gen Saw), Bend on at zero identical: %s\n", same(a, b) && same(a, c) ? "ok" : "FAIL");
    }

    // ---- 7. level match: Init against bypass on a plucked saw ---------------------------------------------------------------------
    {
        Settings s = gdp::toSettings(kDef);
        const int n = (int)(16 * FS);
        Run r; r.feed(n, pluck(), s);
        double e = 0, d = 0;
        for (int i = (int)FS; i < n; ++i) { e += (double)r.L[i] * r.L[i]; d += (double)pluck()(i) * pluck()(i); }
        const double db = 10.0 * std::log10(e / d);
        std::printf("-- Init level vs bypass on a plucked saw: %+.2f dB (window +-1 dB)\n", db);
        CHECK(std::fabs(db) <= 1.0, "Init is not level-matched (%+.2f dB)", db);
        for (float mix : { 30.0f, 127.0f })
        {
            Settings t = s; t.mix = mix; Run q; q.feed(n, pluck(), t);
            double e2 = 0; for (int i = (int)FS; i < n; ++i) e2 += (double)q.L[i] * q.L[i];
            std::printf("   (Mix %3.0f: %+.2f dB)\n", mix, 10.0 * std::log10(e2 / d));
        }
    }

    // ---- 8. clicks: toggles and jumps on a sine ---------------------------------------------------------------------------------------
    {
        const int n = (int)(8 * FS);
        Settings a = gdp::toSettings(kDef);
        Run r;
        r.feed(n, sine(220.0f, 0.5f), [&](int i) {
            Settings s = a; const int k = (int)(i / (0.5 * FS));
            s.engage = (k % 2) == 0;
            s.mix = (k % 4) * 40.0f; s.level = 40.0f + (k % 3) * 20.0f; s.width = (k % 2) * 127.0f; s.lpf = 60.0f + (k % 5) * 12.0f;
            return s;
        });
        double mx = 0;
        for (int i = 2; i < n; ++i) mx = std::max(mx, (double)std::fabs(r.L[i] - 2.0f * r.L[i - 1] + r.L[i - 2]));
        std::printf("-- toggles / jumps on a 220 Hz sine: largest 2nd difference %.4f (a clean sine: 0.0010)\n", mx);
        CHECK(mx < 0.35, "click on a parameter jump (%.4f)", mx);
        // an oscillator-frequency jump: the phase accumulator never resets, so no step in the carrier
        Run q; q.feed(n, [](int) { return 0.3f; }, [&](int i) { Settings s = base(); s.freq = (i / 24000) % 2 ? 100.0f : 30.0f; s.lpf = 90; return s; });
        double m2 = 0; for (int i = 2; i < n; ++i) m2 = std::max(m2, (double)std::fabs(q.L[i] - 2.0f * q.L[i - 1] + q.L[i - 2]));
        std::printf("   FREQ jumps 30 <-> 100 every 0.5 s: largest 2nd difference %.4f\n", m2);
    }

    // ---- 9. bends: bounded ------------------------------------------------------------------------------------------------------------------
    {
        Settings s = gdp::toSettings(kDef); s.bend = true;
        s.bDrift = s.bJab = s.bOverload = s.bLeak = s.bStair = s.bDetune = 127;
        for (int g = 0; g < 3; ++g)
        {
            s.bGen = g;
            Run r; r.feed((int)(20 * FS), pluck(0.9f), s);
            std::printf("-- every bend at 100 %%, Gen %d: peak %.2f\n", g, r.peak());
            CHECK(r.finite(6.0f), "bends must stay finite and bounded (Gen %d)", g);
        }
        Settings t = gdp::toSettings(kDef); t.bend = true; t.bLeak = 127; t.bleed = 0; t.mix = 127; t.lpf = 127; t.level = 127;
        Run r; r.feed((int)(6 * FS), [](int i) { return i < 200 ? 0.8f : 0.0f; }, t);
        const double tail = r.rms((int)(5 * FS), (int)(6 * FS));
        std::printf("   leak 100 %%, Volume max: tail rms %.2e after 5 s\n", tail);
        CHECK(tail < 1e-3, "feedback tail must die away (%.2e)", tail);
    }

    // ---- 10. every program, and a stress with random parameters ----------------------------------------------------------------------------
    {
        int idx = 0;
        for (const gdp::ProgDef& pd : gdp::programs())
        {
            float v[gdp::kNumParams];
            for (int i = 0; i < gdp::kNumParams; ++i) v[i] = kDef[i];
            for (const gdp::KV& x : pd.kv) v[x.p] = x.v;
            Settings s = gdp::toSettings(v);
            if (s.sync) s.bpm = 120.0;
            Run r; r.feed((int)(8 * FS), pluck(0.5f), s);
            const float rm = r.rms((int)FS, (int)(8 * FS));
            std::printf("   program %2d %-18s rms %.3f peak %.3f\n", idx, pd.name, rm, r.peak());
            CHECK(r.finite(2.0f), "program %s not finite / far over full scale", pd.name);
            CHECK(rm > 0.01f, "program %s is silent", pd.name);
            ++idx;
        }
        uint32_t rs = 12345;
        auto rnd = [&]() { rs ^= rs << 13; rs ^= rs >> 17; rs ^= rs << 5; return (float)(rs >> 8) / 16777216.0f; };
        int runs = 0;
        for (int bend = 0; bend < 2; ++bend)
            for (int gen = 0; gen < 3; ++gen)
                for (int sqs = 0; sqs < 2; ++sqs)
                {
                    Settings s = gdp::toSettings(kDef);
                    Run r;
                    r.feed((int)(25 * FS), [&](int i) { return 0.6f * noiseAt(i) * (((i / 12000) % 3) ? 1.0f : 0.05f); }, [&](int i) {
                        if (i % (B * 5) == 0)
                        {
                            s.freq = rnd() * 127; s.lpf = rnd() * 127; s.mix = rnd() * 127; s.level = rnd() * 127;
                            s.wave = rnd() > 0.5f; s.range = rnd() > 0.5f; s.width = rnd() * 127; s.bleed = rnd() * 127;
                            s.exp = rnd() * 127; s.expRange = rnd() * 127; s.expTarget = (int)(rnd() * 2.99f);
                            s.carrier = rnd() > 0.7f; s.filterOnly = rnd() > 0.85f;
                            s.engage = rnd() > 0.15f; s.sync = rnd() > 0.5f; s.bpm = rnd() > 0.5f ? 60.0 + 180.0 * rnd() : 0.0;
                            s.bend = bend; s.bGen = gen;
                            if (sqs) s.wave = 0;
                            s.bDrift = rnd() * 127; s.bJab = rnd() * 127; s.bOverload = rnd() * 127; s.bLeak = rnd() * 127;
                            s.bStair = rnd() * 127; s.bDetune = rnd() * 127;
                        }
                        return s;
                    });
                    CHECK(r.finite(30.0f), "stress run bend %d gen %d square %d not finite", bend, gen, sqs);
                    ++runs;
                }
        std::printf("-- %d random-parameter stress runs of 25 s (bend off/on x gen x square): done\n", runs);
    }

    // ---- 11. CPU --------------------------------------------------------------------------------------------------------------------------------
    {
        Settings s = gdp::toSettings(kDef); s.bend = true; s.bDrift = 60; s.bJab = 60; s.bLeak = 60; s.bStair = 20; s.bDetune = 60; s.bOverload = 40;
        Engine e; e.prepare(FS); e.set(s);
        std::vector<float> in(B), oa(B), ob(B);
        for (int k = 0; k < B; ++k) in[k] = 0.3f * noiseAt(k);
        const int blocks = (int)(60.0 * FS / B);
        const auto t0 = std::chrono::steady_clock::now();
        float sink = 0;
        for (int b = 0; b < blocks; ++b) { e.process(in.data(), in.data(), oa.data(), ob.data(), B); sink += oa[0]; }
        const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::printf("-- CPU: 60 s of stereo audio (all bends on) in %.3f s = %.2f %% of one PC core (%.0fx real time) [%g]\n", sec, sec / 60.0 * 100.0, 60.0 / sec, (double)sink * 0.0);
        std::printf("-- memory: a %d-point sine table = %.0f KB per instance\n", 4097, 4097.0 * 4 / 1024.0);
    }

    std::printf(fails ? "\n%d FAILURES\n" : "\nALL PASS\n", fails);
    return fails ? 1 : 0;
}
