#!/usr/bin/env python3
"""Original score + sound design for 雪球 · 巴菲特的一生, composed to build/timeline.json.

Everything is synthesised here (additive piano, celesta, strings, no samples), so the
soundtrack is free to use anywhere. 72 BPM, D major. The chord chart below has one chord per
bar; the arrangement follows the life: music box in childhood, piano and strings as the
snowball grows, minor turns for 1974 and 2008, solo piano for Munger, and a rising shimmer
when the snowball turns into stars.

    python3 audio.py      -> build/mix.wav
"""
import json, math, os, wave
import numpy as np
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 48000
TL = json.load(open(os.path.join(HERE, 'build', 'timeline.json')))
BAR = TL['bar']; BEAT = BAR / 4
T = TL['T']; N = int((T + 0.5) * SR)
E = TL['end']; EV = TL['events']
rng = np.random.default_rng(1930)


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def tb(bar, beat=0.0):
    return bar * BAR + beat * BEAT


def lp(x, f, order=2):
    return signal.sosfilt(signal.butter(order, min(f, SR * 0.45), 'low', fs=SR, output='sos'), x, axis=0)


def hp(x, f, order=2):
    return signal.sosfilt(signal.butter(order, f, 'high', fs=SR, output='sos'), x, axis=0)


def bp(x, lo, hi, order=2):
    return signal.sosfilt(signal.butter(order, [lo, min(hi, SR * 0.45)], 'band', fs=SR, output='sos'), x, axis=0)


def saw(freq, n, phase=0.0):
    """polyBLEP saw; freq may be an array (vibrato)."""
    dt = np.broadcast_to(np.asarray(freq, float) / SR, (n,))
    ph = (phase + np.cumsum(dt) - dt[0]) % 1.0
    y = 2 * ph - 1
    m = ph < dt; tt = ph[m] / dt[m]; y[m] -= tt + tt - tt * tt - 1
    m = ph > 1 - dt; tt = (ph[m] - 1) / dt[m]; y[m] -= tt * tt + tt + tt + 1
    return y


class Track:
    def __init__(self):
        self.buf = np.zeros((N, 2))

    def add(self, t0, sig, gain=1.0, pan=0.0):
        i0 = int(round(t0 * SR))
        if sig.ndim == 1:
            gl, gr = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
            sig = np.stack([sig * gl, sig * gr], 1) * 1.414
        if i0 < 0:
            sig = sig[-i0:]; i0 = 0
        n = min(len(sig), N - i0)
        if n > 0:
            self.buf[i0:i0 + n] += sig[:n] * gain


# ------------------------------------------------------------------ instruments
_pcache = {}


def piano(m, dur, vel):
    """Additive piano: slightly inharmonic partials, two-stage decay, two detuned strings,
    hammer noise, damper at note end."""
    vel = round(min(max(vel, 0.05), 1.0) * 20) / 20
    dur = round(dur * 4) / 4
    key = (m, dur, vel)
    if key in _pcache:
        return _pcache[key]
    f0 = mtof(m)
    ring = float(np.clip(7.5 * (261.6 / f0) ** 0.55, 1.4, 11.0))
    L = min(dur + 1.2, ring * 1.6) + 0.05
    n = int(L * SR); t = np.arange(n) / SR
    base_tau = ring / 2.2
    out = np.zeros(n)
    for k in range(1, 16):
        fk = k * f0 * math.sqrt(1 + 0.00032 * k * k)
        if fk > 11000:
            break
        amp = k ** -1.15 * math.exp(-(k - 1) * (0.62 - 0.38 * vel))
        if k % 7 == 0:
            amp *= 0.25
        tau = base_tau / (1 + 0.42 * (k - 1) ** 1.1)
        env = 0.6 * np.exp(-t / (tau * 0.2)) + 0.4 * np.exp(-t / tau)
        for d in (-0.4, 0.45):
            out += 0.5 * amp * env * np.sin(2 * np.pi * fk * (1 + d / 1731.0) * t + rng.random() * 6.28)
    out *= 1 - np.exp(-t / 0.0012)
    hn = min(n, int(0.03 * SR))
    ham = lp(rng.normal(0, 1, hn), 1500 + 3500 * vel) * np.exp(-np.arange(hn) / SR / 0.004) * 0.06 * vel
    out[:hn] += ham
    rel = t > dur
    out[rel] *= np.exp(-(t[rel] - dur) / 0.22)
    out *= 0.22 * vel ** 1.5 / (1 + 0.004 * max(0, 60 - m) ** 1.5)
    _pcache[key] = out
    return out


def celesta(m, vel=0.6, decay=1.1):
    f0 = mtof(m)
    n = int((decay * 3.2) * SR); t = np.arange(n) / SR
    y = (np.sin(2 * np.pi * f0 * t) * np.exp(-t / decay)
         + 0.32 * np.sin(2 * np.pi * 2 * f0 * t) * np.exp(-t / (decay * 0.3))
         + 0.08 * np.sin(2 * np.pi * 3.01 * f0 * t) * np.exp(-t / 0.12)
         + 0.12 * np.sin(2 * np.pi * 6.27 * f0 * t) * np.exp(-t / 0.018))
    return y * (1 - np.exp(-t / 0.0008)) * 0.16 * vel


def strings(m, dur, att=0.9, rel=1.5, bright=2200):
    n = int((dur + rel) * SR); t = np.arange(n) / SR
    f0 = mtof(m)
    vib = 1 + (5.5 / 1200) * np.sin(2 * np.pi * 5.1 * t + rng.random() * 6) * np.minimum(1, t / 0.8) * math.log(2)
    x = np.zeros((n, 2))
    for c, pan in ((-8, -0.7), (-3, -0.25), (3, 0.25), (8, 0.7)):
        v = saw(f0 * 2 ** (c / 1200) * vib, n, rng.random())
        x[:, 0] += v * (1 - pan) * 0.5; x[:, 1] += v * (1 + pan) * 0.5
    x = lp(hp(x, 110), bright, 2) * 0.09
    env = np.minimum(1, t / att) ** 1.6
    env = np.where(t > dur, env * np.exp(-(t - dur) / (rel / 3)), env)
    return x * env[:, None]


def cello(m, dur, att=0.7, rel=1.4):
    n = int((dur + rel) * SR); t = np.arange(n) / SR
    f0 = mtof(m)
    vib = 1 + (4 / 1200) * np.sin(2 * np.pi * 4.7 * t) * np.minimum(1, t / 1.0) * math.log(2)
    x = saw(f0 * vib, n, 0.1) * 0.6 + saw(f0 * 1.003 * vib, n, 0.6) * 0.4
    x = lp(x, 650, 2) * 0.16
    env = np.minimum(1, t / att) ** 1.5
    env = np.where(t > dur, env * np.exp(-(t - dur) / (rel / 3)), env)
    return x * env


def boom(d=2.6, f1=72, f2=40):
    n = int(d * SR); t = np.arange(n) / SR
    f = f2 + (f1 - f2) * np.exp(-t / 0.35)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.9)
    y += lp(rng.normal(0, 1, n), 180) * np.exp(-t / 0.25) * 0.5
    return y * (1 - np.exp(-t / 0.004)) * 0.55


def swell(d=1.6):
    """reverse-cymbal-like build that cuts exactly at its end."""
    n = int(d * SR); t = np.arange(n) / SR; u = t / d
    x = rng.normal(0, 1, (n, 2))
    out = np.zeros((n, 2)); seg = 2048
    for k in range(0, n, seg):
        f = 500 * (5000 / 500) ** (k / n)
        y = bp(x[max(0, k - 4096):k + seg], f * 0.6, f * 1.6)
        out[k:k + seg] = y[-len(out[k:k + seg]):]
    return out * (u ** 2.4)[:, None] * 0.35


def whoosh(d=0.35, lo=900, hi=5000):
    n = int(d * SR); t = np.arange(n) / SR
    x = bp(rng.normal(0, 1, n), lo, hi) * np.sin(np.pi * t / d) ** 2
    return x * 0.12


# ------------------------------------------------------------------ chord chart (one chord per bar)
CH = {  # name: (arp voicing, pad voicing, bass)
    'D': ([50, 57, 62, 66, 69], [62, 66, 69], 38), 'A/C#': ([49, 57, 61, 64, 69], [61, 64, 69], 37),
    'Bm': ([47, 54, 59, 62, 66], [62, 66, 71], 35), 'G': ([43, 50, 55, 59, 62], [59, 62, 67], 31),
    'Gmaj7': ([43, 50, 54, 59, 62], [59, 62, 66], 31), 'A': ([45, 52, 57, 61, 64], [61, 64, 69], 33),
    'Asus4': ([45, 52, 57, 62, 64], [62, 64, 69], 33), 'F#m': ([42, 49, 54, 57, 61], [57, 61, 66], 30),
    'F#': ([42, 49, 54, 58, 61], [58, 61, 66], 30), 'Em7': ([40, 47, 52, 55, 62], [55, 59, 62], 28),
    'D/F#': ([42, 50, 54, 57, 62], [57, 62, 66], 30), 'Dmaj9': ([38, 50, 57, 61, 64], [61, 64, 66, 69], 38),
}
CHART = ('Bm Gmaj7 D/F# Asus4 Dmaj9 Dmaj9 '                         # 0-5   news, title
         'D A/C# Bm G D A/C# Bm G '                                   # 6-13  childhood
         'D A/C# Bm G G A F#m Bm D A/C# Bm G '                        # 14-25 youth
         'G A Bm F# D A/C# Bm G G A '                                 # 26-35 building, 1974
         'D A/C# Bm G D A/C# Bm Em7 Asus4 D A/C# G '                  # 36-47 growth, Susan
         'Bm F# G A F#m Bm '                                          # 48-53 2008, golden years
         'Bm G D/F# Asus4 D A/C# Bm G Em7 Asus4 '                     # 54-63 Munger, last years
         'Gmaj7 Gmaj7 D/F# Asus4 D A/C# Gmaj7 D D').split()           # 64-72 stop, stars, coda
SECTIONS = [(0, 4, 'news'), (4, 6, 'title'), (6, 14, 'child'), (14, 26, 'youth'), (26, 28, 'build'),
            (28, 30, 'storm'), (30, 36, 'build'), (36, 43, 'grow'), (43, 45, 'soft'), (45, 48, 'grow'),
            (48, 50, 'crisis'), (50, 54, 'gold'), (54, 58, 'sad'), (58, 64, 'final'), (64, 68, 'stop'),
            (68, 73, 'coda')]


def section(b):
    for a, z, s in SECTIONS:
        if a <= b < z:
            return s
    return 'coda'


# melodies: list of (beat, length, midi) per bar of a 4-bar phrase
M1 = [[(0, 1.5, 69), (1.5, .5, 66), (2, 1, 64), (3, 1, 62)], [(0, 1.5, 64), (1.5, .5, 66), (2, 2, 69)],
      [(0, 1.5, 71), (1.5, .5, 69), (2, 1, 66), (3, 1, 62)], [(0, 1, 64), (1, 1, 66), (2, 2, 64)]]
M2 = [[(0, 1.5, 69), (1.5, .5, 71), (2, 1, 69), (3, 1, 66)], [(0, 1.5, 64), (1.5, .5, 62), (2, 2, 61)],
      [(0, 1, 62), (1, 1, 66), (2, 1, 71), (3, 1, 69)], [(0, 2, 67), (2, 1, 66), (3, 1, 64)]]
M3 = [[(0, 1, 71), (1, 1, 74), (2, 1.5, 76), (3.5, .5, 74)], [(0, 1, 73), (1, 1, 69), (2, 2, 76)],
      [(0, 1.5, 78), (1.5, .5, 76), (2, 1, 73), (3, 1, 69)], [(0, 1.5, 71), (1.5, .5, 73), (2, 2, 74)]]
MINOR = [[(0, 2, 66), (2, 2, 62)], [(0, 3, 70), (3, 1, 73)]]
SAD = [[(0, 3, 74), (3, 1, 73)], [(0, 3, 71), (3, 1, 69)], [(0, 2, 69), (2, 2, 66)], [(0, 4, 64)]]
NEWS = [[(2, 1, 74), (3, 1, 73)], [(0, 3, 71), (3, 1, 69)], [(0, 2, 69), (2, 1, 66), (3, 1, 64)], [(0, 4, 64)]]
CODA = [[(0, 1.5, 69), (1.5, .5, 66), (2, 1, 64), (3, 1, 62)], [(0, 1.5, 64), (1.5, .5, 66), (2, 2, 69)],
        [(0, 2, 71), (2, 1, 69), (3, 1, 64)], [(0, 4, 66)]]
MELODY = {}
for b0, mel in ((0, NEWS), (6, M1), (10, M2), (14, M1), (18, M3), (22, M2), (28, MINOR), (30, M1),
                (34, M3[:2]), (36, M1), (40, M2[:3]), (45, [M1[0], M1[1], M2[3]]), (50, M3), (54, SAD),
                (58, M1), (68, CODA)):
    for k, bar in enumerate(mel):
        MELODY[b0 + k] = bar
MELODY[43] = [(0, 2, 67), (2, 2, 71)]
MELODY[44] = [(0, 4, 69)]
MELODY[62] = [(0, 2, 67), (2, 2, 71)]
MELODY[63] = [(0, 2, 69), (2, 2, 73)]

QUOTES = [(e['tIn'], e['tOut']) for e in EV if e['kind'] == 'quote']


def in_quote(t):
    return any(a - 0.05 <= t < b for a, b in QUOTES)


def hum(k, amt=0.008):
    return (rng.random() - 0.5) * 2 * amt


def compose():
    tr = {k: Track() for k in ('piano', 'arp', 'cel', 'str', 'bass', 'fx', 'sfx', 'amb')}
    nb = int(T / BAR) + 1
    for b in range(nb):
        name = CHART[min(b, len(CHART) - 1)]
        arp, pad, bass = CH[name]
        sec = section(b)
        t0 = tb(b)
        run = 1
        while b + run < len(CHART) and CHART[b + run] == name:
            run += 1
        hold = run * BAR + 0.15
        # ---- accompaniment
        if sec in ('news', 'title', 'stop', 'coda'):
            if not (b > 0 and CHART[b - 1] == name and section(b - 1) == sec):
                vel = {'news': 0.42, 'title': 0.62, 'stop': 0.45, 'coda': 0.5}[sec]
                for k, m in enumerate(arp):
                    tr['arp'].add(t0 + k * 0.045 + hum(k), piano(m, hold, vel * (0.85 if k else 1.0)), 1.0, pan=(m - 60) / 50)
        elif sec in ('child', 'soft', 'sad', 'final'):
            vel = {'child': 0.34, 'soft': 0.32, 'sad': 0.3, 'final': 0.36}[sec]
            pat = [0, 2, 3, 2] if sec != 'child' else [1, 2, 3, 4]
            for k in range(4):
                m = arp[pat[k]]
                tr['arp'].add(t0 + k * BEAT + hum(k), piano(m, BAR - k * BEAT + 0.2, vel * (1.15 if k == 0 else 1)), 1.0, pan=(m - 60) / 50)
            tr['arp'].add(t0, piano(arp[0] - 12 if arp[0] > 40 else arp[0], BAR + 0.2, vel * 0.9), 1.0, pan=-0.3)
        else:
            vel = {'youth': 0.36, 'build': 0.42, 'storm': 0.46, 'grow': 0.46, 'crisis': 0.48, 'gold': 0.5}[sec]
            pat = [0, 1, 2, 3, 4, 3, 2, 1]
            for k in range(8):
                m = arp[pat[k]]
                v = vel * (1.12 if k == 0 else 0.92 if k % 2 else 1.0)
                tr['arp'].add(t0 + k * BEAT / 2 + hum(k), piano(m, BAR - k * BEAT / 2 + 0.25, v), 1.0, pan=(m - 60) / 50)
            if sec in ('grow', 'gold', 'crisis', 'storm', 'build'):
                tr['arp'].add(t0, piano(arp[0] - 12, BAR + 0.2, vel * 0.8), 1.0, pan=-0.35)
        # ---- strings / cello
        lvl = dict(news=0.0, title=0.55, child=0.18, youth=0.3 if b >= 18 else 0.0, build=0.55, storm=0.7, grow=0.62,
                   soft=0.45, crisis=0.72, gold=0.8, sad=0.32, final=0.45, stop=0.6, coda=0.42)[sec]
        if lvl > 0:
            for m in pad:
                tr['str'].add(t0, strings(m, BAR + 0.1, att=1.1 if sec in ('title', 'stop') else 0.7,
                                          bright=1500 if sec in ('storm', 'crisis', 'sad') else 2300), lvl)
            if sec in ('gold',):
                for m in pad:
                    tr['str'].add(t0, strings(m + 12, BAR + 0.1, att=0.9, bright=2800), 0.28)
        bl = dict(build=0.5, storm=0.75, grow=0.55, crisis=0.8, gold=0.6, final=0.35, stop=0.4, coda=0.3, title=0.4).get(sec, 0)
        if bl:
            tr['bass'].add(t0, cello(bass + 12 if bass < 33 else bass, BAR + 0.05), bl)
        # ---- melody
        if b in MELODY:
            for (bt, ln, m) in MELODY[b]:
                tt = tb(b, bt)
                q = in_quote(tt)
                if sec == 'child':
                    tr['cel'].add(tt + hum(0, 0.005), celesta(m + 12, 0.75), 1.0, pan=0.15)
                    tr['piano'].add(tt, piano(m, ln * BEAT + 0.3, 0.22), 1.0, pan=0.1)
                    continue
                if q and sec not in ('sad', 'final'):
                    continue
                vel = dict(news=0.42, youth=0.5, build=0.55, storm=0.5, grow=0.6, soft=0.42, gold=0.62, sad=0.4,
                           final=0.42, coda=0.48).get(sec, 0.5) * (0.75 if q else 1)
                tr['piano'].add(tt + hum(0, 0.006), piano(m + 12 if sec in ('grow', 'gold') else m, ln * BEAT + 0.35, vel), 1.0, pan=0.12)
                if sec in ('gold',):
                    tr['piano'].add(tt, piano(m, ln * BEAT + 0.35, vel * 0.7), 1.0, pan=0.0)
    # ---- hits
    tr['fx'].add(tb(4), boom(3.2, 66, 38), 0.7)
    for b in (28, 48):
        tr['fx'].add(tb(b), boom(), 0.85)
    for a, z in QUOTES:
        tr['fx'].add(a - 1.6, swell(1.6), 0.55)
        tr['fx'].add(a, boom(2.4, 60, 36), 0.45)
    tr['fx'].add(E['stop'], boom(3.0, 58, 34), 0.5)
    # title shimmer
    for k, m in enumerate([86, 90, 93, 97, 98]):
        tr['cel'].add(tb(4) + 0.12 * k, celesta(m, 0.5, 1.6), 0.8, pan=-0.4 + 0.2 * k)
    # the first snowflake starts falling
    tr['cel'].add(TL['intro']['said'] - 0.4, celesta(93, 0.4, 1.4), 0.7, pan=0.5)
    # birth sparkle
    for k, m in enumerate([86, 90, 93, 98]):
        tr['cel'].add(TL['tIntro'] + 0.07 * k, celesta(m, 0.55, 0.9), 0.8, pan=-0.2)
    # dissolve: whoosh up + rising shimmer of the D-major pentatonic
    d0 = E['dissolve']
    n = int(4.5 * SR); t = np.arange(n) / SR
    up = np.zeros(n); x = rng.normal(0, 1, n); seg = 2048
    for k in range(0, n, seg):
        f = 300 * (6000 / 300) ** min(1, k / (n * 0.7))
        yb = bp(x[max(0, k - 4096):k + seg], f * 0.6, f * 1.5)
        up[k:k + seg] = yb[-len(up[k:k + seg]):]
    up *= np.sin(np.pi * np.minimum(1, t / 4.5)) ** 2 * 0.25
    tr['fx'].add(d0, up, 0.4)
    pent = [74, 76, 78, 81, 83, 86, 88, 90, 93, 95, 98]
    for k in range(64):
        tt = d0 + 7.5 * (k / 64) ** 0.9 + rng.random() * 0.12
        m = pent[min(len(pent) - 1, int(k / 64 * len(pent) + rng.integers(0, 3)))]
        tr['cel'].add(tt, celesta(m, 0.25 + 0.35 * (1 - k / 64), 1.8), 0.42, pan=float(rng.uniform(-0.8, 0.8)))
    # ---- sound design: card tings, wind, rolling
    for e in EV:
        if e['kind'] in ('card', 'big', 'end'):
            b = int(e['tIn'] / BAR); name = CHART[min(b, len(CHART) - 1)]
            top = CH[name][1][-1] + 12
            tr['sfx'].add(e['tIn'] + 0.1, whoosh(0.4), 0.8, pan=0.5)
            tr['sfx'].add(e['tIn'] + 0.18, celesta(top, 0.35, 0.9), 0.75, pan=0.45)
            if e['kind'] == 'big':
                tr['sfx'].add(e['tIn'] + 0.38, celesta(top + 5, 0.3, 0.9), 0.75, pan=0.5)
    fr_t = np.arange(len(TL['f']['spd'])) / TL['fps']
    ts = np.arange(N) / SR
    spd = np.interp(ts, fr_t, np.abs(np.array(TL['f']['spd'])))
    rad = np.interp(ts, fr_t, np.array(TL['f']['r']))
    brown = np.cumsum(rng.normal(0, 1, N)); brown = hp(brown, 25)
    brown /= np.percentile(np.abs(brown), 99) + 1e-9
    roll = lp(brown, 260) * (np.minimum(1, spd / 1500) ** 0.8) * (0.35 + 0.65 * np.minimum(1, rad / 180))
    roll *= (ts > TL['tIntro']) * (ts < E['stop'])
    tr['amb'].add(0, np.stack([roll, roll], 1), 0.3)
    wind_n = rng.normal(0, 1, (N, 2))
    wind = bp(wind_n, 250, 1100)
    lfo = 0.6 + 0.4 * np.sin(2 * np.pi * 0.07 * ts + 1.0) * np.sin(2 * np.pi * 0.031 * ts)
    storm = np.zeros(N)
    for e in EV:
        if e.get('storm'):
            a, z = e['tIn'] - 1.2, e['tOut'] + 1.2
            storm = np.maximum(storm, np.clip(np.minimum((ts - a) / 1.2, (z - ts) / 1.5), 0, 1))
    wl = (0.05 + 0.2 * storm) * lfo
    wl *= np.clip((ts - 16.0) / 2.5, 0, 1) * np.clip((E['stop'] + BAR - ts) / BAR, 0, 1)
    tr['amb'].add(0, wind * wl[:, None], 1.0)
    return tr


def reverb_ir(dur=3.2, decay=0.75, seed=7):
    r = np.random.default_rng(seed)
    n = int(dur * SR); t = np.arange(n) / SR
    ir = r.normal(0, 1, (n, 2)) * np.exp(-t / decay)[:, None]
    ir = lp(ir, 6500); ir[:int(0.012 * SR)] *= np.linspace(0, 1, int(0.012 * SR))[:, None]
    for d, g in ((0.017, 0.5), (0.029, 0.4), (0.041, 0.33), (0.056, 0.25)):
        ir[int(d * SR), 0] += g; ir[int((d + 0.004) * SR), 1] += g
    return ir / np.sqrt((ir ** 2).sum(0))


def main():
    tr = compose()
    ts = np.arange(N) / SR
    # quotes: the flowing accompaniment steps back (quieter, darker) while the words are up
    qe = np.zeros(N)
    for a, z in QUOTES:
        qe = np.maximum(qe, np.clip(np.minimum((ts - a + 0.3) / 0.6, (z - ts + 0.2) / 0.8), 0, 1))
    dark = lp(tr['arp'].buf, 1100)
    tr['arp'].buf = tr['arp'].buf * (1 - qe[:, None]) + dark * (qe[:, None] * 0.5)
    ir = reverb_ir()
    gains = dict(piano=1.0, arp=0.85, cel=0.7, str=0.62, bass=0.5, fx=0.55, sfx=0.42, amb=0.5)
    sends = dict(piano=0.32, arp=0.3, cel=0.55, str=0.35, bass=0.15, fx=0.25, sfx=0.4, amb=0.0)
    dry = sum(tr[k].buf * g for k, g in gains.items())
    wet_in = sum(tr[k].buf * gains[k] * s for k, s in sends.items())
    wet = np.stack([signal.fftconvolve(wet_in[:, c], ir[:, c])[:N] for c in range(2)], 1)
    mix = hp(dry + wet * 0.9, 30)
    pk = np.percentile(np.abs(mix), 99.9) + 1e-9
    mix = np.tanh(mix / pk * 0.9) * 0.9
    mix *= np.clip((E['T'] - ts) / (E['T'] - E['fade']), 0, 1)[:, None] ** 1.5
    mix *= np.clip(ts / 0.05, 0, 1)[:, None]
    out = os.path.join(HERE, 'build', 'mix.wav')
    with wave.open(out, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype('<i2').tobytes())
    print('wrote %s  %.1fs  piano notes cached: %d' % (out, N / SR, len(_pcache)))


if __name__ == '__main__':
    main()
