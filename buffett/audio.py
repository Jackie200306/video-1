#!/usr/bin/env python3
"""Soundtrack for 雪球 · 巴菲特的一生, timed from build/timeline.json.

With a BGM (build/bgm_sync.json written by `bgm.py analyze`), the song is aligned to the video
(song time = video time + offset, optional splices) and only a few quiet accents are added:
card chimes, the birth sparkle and the shimmer when the snowball turns into stars.

Without one, an original score is synthesised (additive piano, celesta, strings; no samples),
72 BPM in D major. Its chord chart is generated from the timeline: music box in childhood,
piano and strings as the snowball grows, minor turns for 1974 and 2008, solo piano for Munger,
a cadence for the name card.

    python3 audio.py      -> build/mix.wav
"""
import json, math, os, subprocess, wave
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


# ------------------------------------------------------------------ chord chart
CH = {  # name: (arp voicing, pad voicing, bass)
    'D': ([50, 57, 62, 66, 69], [62, 66, 69], 38), 'A/C#': ([49, 57, 61, 64, 69], [61, 64, 69], 37),
    'Bm': ([47, 54, 59, 62, 66], [62, 66, 71], 35), 'G': ([43, 50, 55, 59, 62], [59, 62, 67], 31),
    'Gmaj7': ([43, 50, 54, 59, 62], [59, 62, 66], 31), 'A': ([45, 52, 57, 61, 64], [61, 64, 69], 33),
    'Asus4': ([45, 52, 57, 62, 64], [62, 64, 69], 33), 'F#m': ([42, 49, 54, 57, 61], [57, 61, 66], 30),
    'F#': ([42, 49, 54, 58, 61], [58, 61, 66], 30), 'Em7': ([40, 47, 52, 55, 62], [55, 59, 62], 28),
    'D/F#': ([42, 50, 54, 57, 62], [57, 62, 66], 30), 'Dmaj9': ([38, 50, 57, 61, 64], [61, 64, 66, 69], 38),
}
PA, PB = ['D', 'A/C#', 'Bm', 'G'], ['G', 'A', 'F#m', 'Bm']
# melodies: per bar of a 4-bar phrase, (beat, length, midi)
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
PHRASES = {  # section -> cycle of (chords, melody)
    'news': [(['Bm', 'Gmaj7', 'D/F#', 'Asus4'], NEWS)], 'title': [(['Dmaj9'] * 4, None)],
    'child': [(PA, M1), (PA, M2)], 'youth': [(PA, M1), (PB, M3), (PA, M2)], 'build': [(PA, M1), (PB, M3)],
    'grow': [(PA, M1), (PA, M2)], 'gold': [(PB, M3), (PA, M1)], 'final': [(PA, M1)],
    'storm': [(['Bm', 'F#', 'Bm', 'F#'], MINOR + MINOR)], 'sad': [(['Bm', 'G', 'D/F#', 'Asus4'], SAD)],
    'stop': [(['Gmaj7', 'Gmaj7', 'D/F#', 'Asus4'], None)], 'coda': [(['D', 'A/C#', 'Gmaj7', 'D', 'D', 'D', 'D'], CODA)],
}
QUOTES = [(e['tIn'], e['tOut']) for e in EV if e['kind'] == 'quote']
FY = np.array(TL['f']['y']); FPS = TL['fps']


def ball_year(t):
    return FY[min(len(FY) - 1, max(0, int(t * FPS)))]


def section_at(t):
    I = TL['intro']
    if t < I['title'] - 0.05:
        return 'news'
    if t < TL['tIntro'] - 0.05:
        return 'title'
    if t >= E['name'] - 0.05:
        return 'coda'
    if t >= E['stop'] - 0.05:
        return 'stop'
    for e in EV:
        if e.get('dim') and e['tIn'] - BAR - 0.05 <= t < e['tOut']:
            return 'sad'
        if e.get('storm') and e['tIn'] - 0.5 * BAR - 0.05 <= t < e['tOut'] + 0.25 * BAR:
            return 'storm'
    y = ball_year(t + 0.05)
    for lim, s in ((1950, 'child'), (1966, 'youth'), (1985, 'build'), (2006, 'grow'), (2023, 'gold')):
        if y < lim:
            return s
    return 'final'


def chart():
    """-> per bar: (section, chord, melody bar or None)"""
    nb = int(T / BAR) + 2
    out, s0, prev = [], 0, None
    for b in range(nb):
        sec = section_at(tb(b))
        if sec != prev:
            s0, prev = b, sec
        k = b - s0
        cyc = PHRASES[sec]
        chords, mel = cyc[(k // 4) % len(cyc)] if sec not in ('coda', 'title', 'stop') else cyc[0]
        if sec == 'coda':
            ch = chords[min(k, len(chords) - 1)]
            mb = mel[k] if k < len(mel) else None
        elif sec in ('news',):
            ch = chords[k % 4]; mb = mel[k] if k < len(mel) else None
        else:
            ch = chords[k % len(chords)] if sec in ('title', 'stop') else chords[k % 4]
            mb = mel[k % len(mel)] if mel else None
        out.append((sec, ch, mb))
    return out


def in_quote(t):
    return any(a - 0.05 <= t < b for a, b in QUOTES)


def hum(k, amt=0.008):
    return (rng.random() - 0.5) * 2 * amt


def compose(tr):
    C = chart()
    for b, (sec, name, mbar) in enumerate(C):
        arp, pad, bass = CH[name]
        t0 = tb(b)
        if t0 > T:
            break
        run = 1
        while b + run < len(C) and C[b + run][1] == name and C[b + run][0] == sec:
            run += 1
        hold = run * BAR + 0.15
        if sec in ('news', 'title', 'stop', 'coda'):
            if not (b > 0 and C[b - 1][1] == name and C[b - 1][0] == sec):
                vel = {'news': 0.42, 'title': 0.62, 'stop': 0.45, 'coda': 0.5}[sec]
                for k, m in enumerate(arp):
                    tr['arp'].add(t0 + k * 0.045 + hum(k), piano(m, hold, vel * (0.85 if k else 1.0)), 1.0, pan=(m - 60) / 50)
        elif sec in ('child', 'sad', 'final'):
            vel = {'child': 0.34, 'sad': 0.3, 'final': 0.36}[sec]
            pat = [0, 2, 3, 2] if sec != 'child' else [1, 2, 3, 4]
            for k in range(4):
                m = arp[pat[k]]
                tr['arp'].add(t0 + k * BEAT + hum(k), piano(m, BAR - k * BEAT + 0.2, vel * (1.15 if k == 0 else 1)), 1.0, pan=(m - 60) / 50)
            tr['arp'].add(t0, piano(arp[0] - 12 if arp[0] > 40 else arp[0], BAR + 0.2, vel * 0.9), 1.0, pan=-0.3)
        else:
            vel = {'youth': 0.36, 'build': 0.42, 'storm': 0.46, 'grow': 0.46, 'gold': 0.5}[sec]
            pat = [0, 1, 2, 3, 4, 3, 2, 1]
            for k in range(8):
                m = arp[pat[k]]
                v = vel * (1.12 if k == 0 else 0.92 if k % 2 else 1.0)
                tr['arp'].add(t0 + k * BEAT / 2 + hum(k), piano(m, BAR - k * BEAT / 2 + 0.25, v), 1.0, pan=(m - 60) / 50)
            if sec != 'youth':
                tr['arp'].add(t0, piano(arp[0] - 12, BAR + 0.2, vel * 0.8), 1.0, pan=-0.35)
        lvl = dict(news=0.0, title=0.5, child=0.16, youth=0.28, build=0.5, storm=0.62, grow=0.56,
                   sad=0.3, final=0.42, gold=0.7, stop=0.55, coda=0.4)[sec]
        if lvl > 0:
            for m in pad:
                tr['str'].add(t0, strings(m, BAR + 0.1, att=1.1 if sec in ('title', 'stop') else 0.7,
                                          bright=1500 if sec in ('storm', 'sad') else 2300), lvl)
        bl = dict(build=0.45, storm=0.65, grow=0.5, gold=0.55, final=0.32, stop=0.36, coda=0.28, title=0.36).get(sec, 0)
        if bl:
            tr['bass'].add(t0, cello(bass + 12 if bass < 33 else bass, BAR + 0.05), bl)
        if mbar:
            for (bt, ln, m) in mbar:
                tt = tb(b, bt)
                q = in_quote(tt)
                if sec == 'child':
                    tr['cel'].add(tt + hum(0, 0.005), celesta(m + 12, 0.7), 0.8, pan=0.15)
                    tr['piano'].add(tt, piano(m, ln * BEAT + 0.3, 0.22), 1.0, pan=0.1)
                    continue
                if q and sec not in ('sad', 'final'):
                    continue
                vel = dict(news=0.42, youth=0.5, build=0.55, storm=0.5, grow=0.58, gold=0.6, sad=0.4,
                           final=0.42, coda=0.48).get(sec, 0.5) * (0.75 if q else 1)
                tr['piano'].add(tt + hum(0, 0.006), piano(m + 12 if sec in ('grow', 'gold') else m, ln * BEAT + 0.35, vel), 1.0, pan=0.12)
    # soft accents of the score
    tr['fx'].add(TL['intro']['title'], boom(3.0, 62, 38), 0.35)
    for a, z in QUOTES:
        tr['fx'].add(a - 1.4, swell(1.4), 0.25)
    for k, m in enumerate([86, 90, 93, 97, 98]):
        tr['cel'].add(TL['intro']['title'] + 0.12 * k, celesta(m, 0.45, 1.6), 0.6, pan=-0.4 + 0.2 * k)


def accents(tr, bgm):
    """quiet sound design shared by both modes"""
    g = 0.55 if bgm else 1.0
    tr['sfx'].add(TL['intro']['said'] - 0.4, celesta(93, 0.35, 1.4), 0.5 * g, pan=0.5)          # the first snowflake
    for k, m in enumerate([86, 90, 93, 98]):                                                   # birth sparkle
        tr['sfx'].add(TL['tIntro'] + 0.07 * k, celesta(m, 0.45, 0.9), 0.6 * g, pan=-0.2)
    for e in EV:                                                                               # card chimes
        if e['kind'] in ('card', 'big', 'end'):
            top = 93 if e['kind'] != 'end' else 86
            tr['sfx'].add(e['tIn'] + 0.15, celesta(top, 0.3, 0.8), 0.5 * g, pan=0.45)
            if not bgm:
                tr['sfx'].add(e['tIn'] + 0.05, whoosh(0.4), 0.35, pan=0.5)
    d0 = E['dissolve']                                                                         # stars
    n = int(4.5 * SR); t = np.arange(n) / SR
    up = np.zeros(n); x = rng.normal(0, 1, n); seg = 2048
    for k in range(0, n, seg):
        f = 300 * (6000 / 300) ** min(1, k / (n * 0.7))
        yb = bp(x[max(0, k - 4096):k + seg], f * 0.6, f * 1.5)
        up[k:k + seg] = yb[-len(up[k:k + seg]):]
    up *= np.sin(np.pi * np.minimum(1, t / 4.5)) ** 2 * 0.25
    tr['sfx'].add(d0, up, 0.25 * g)
    pent = [74, 76, 78, 81, 83, 86, 88, 90, 93, 95, 98]
    for k in range(48):
        tt = d0 + 6.0 * (k / 48) ** 0.9 + rng.random() * 0.12
        m = pent[min(len(pent) - 1, int(k / 48 * len(pent) + rng.integers(0, 3)))]
        tr['sfx'].add(tt, celesta(m, 0.2 + 0.3 * (1 - k / 48), 1.6), 0.3 * g, pan=float(rng.uniform(-0.8, 0.8)))
    if not bgm:                                                                                # soft winter air
        ts = np.arange(N) / SR
        wind = bp(rng.normal(0, 1, (N, 2)), 250, 1100)
        lfo = 0.6 + 0.4 * np.sin(2 * np.pi * 0.07 * ts + 1.0) * np.sin(2 * np.pi * 0.031 * ts)
        storm = np.zeros(N)
        for e in EV:
            if e.get('storm'):
                a, z = e['tIn'] - 1.2, e['tOut'] + 1.2
                storm = np.maximum(storm, np.clip(np.minimum((ts - a) / 1.2, (z - ts) / 1.5), 0, 1))
        wl = (0.025 + 0.08 * storm) * lfo * np.clip((ts - TL['tIntro'] + 2) / 2.5, 0, 1) * np.clip((E['stop'] + BAR - ts) / BAR, 0, 1)
        tr['amb'].add(0, wind * wl[:, None], 1.0)


def reverb_ir(dur=3.2, decay=0.75, seed=7):
    r = np.random.default_rng(seed)
    n = int(dur * SR); t = np.arange(n) / SR
    ir = r.normal(0, 1, (n, 2)) * np.exp(-t / decay)[:, None]
    ir = lp(ir, 6500); ir[:int(0.012 * SR)] *= np.linspace(0, 1, int(0.012 * SR))[:, None]
    for d, g in ((0.017, 0.5), (0.029, 0.4), (0.041, 0.33), (0.056, 0.25)):
        ir[int(d * SR), 0] += g; ir[int((d + 0.004) * SR), 1] += g
    return ir / np.sqrt((ir ** 2).sum(0))


def load_song(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, '<f4').reshape(-1, 2).astype(np.float64)


def song_track(info):
    """the song aligned to the video: song time = video time + offset, with optional splices
    (sample-aligned raised-cosine crossfades to `lag` seconds earlier in the song)."""
    song = load_song(info['song'])
    t_out = np.arange(N) / SR
    ts = t_out + info['offset']

    def take(ts_):
        i_ = np.clip(np.round(ts_ * SR).astype(int), 0, len(song) - 1)
        ok = (ts_ >= 0) & (ts_ < len(song) / SR)
        return song[i_] * ok[:, None]
    out = take(ts)
    for sp in info.get('splices', []):
        a0, a1 = sp['at'] - sp['xfade'] / 2, sp['at'] + sp['xfade'] / 2
        w = np.clip((t_out - a0) / max(1e-6, a1 - a0), 0, 1)
        w = 0.5 - 0.5 * np.cos(np.pi * w)
        out = out * (1 - w[:, None]) + take(ts - sp['lag']) * w[:, None]
        ts = np.where(t_out >= sp['at'], ts - sp['lag'], ts)
    fi = float(info.get('fade_in', 0.0))
    if fi > 0:
        out *= np.clip(t_out / fi, 0, 1)[:, None]
    return out


def main():
    sync_p = os.path.join(HERE, 'build', 'bgm_sync.json')
    bgm = bool(TL.get('bgm')) and os.path.exists(sync_p)
    tr = {k: Track() for k in ('piano', 'arp', 'cel', 'str', 'bass', 'fx', 'sfx', 'amb')}
    if not bgm:
        compose(tr)
    accents(tr, bgm)
    ts = np.arange(N) / SR
    qe = np.zeros(N)
    for a, z in QUOTES:
        qe = np.maximum(qe, np.clip(np.minimum((ts - a + 0.3) / 0.6, (z - ts + 0.2) / 0.8), 0, 1))
    if not bgm:   # under quotes the flowing accompaniment steps back (quieter, darker)
        dark = lp(tr['arp'].buf, 1100)
        tr['arp'].buf = tr['arp'].buf * (1 - qe[:, None]) + dark * (qe[:, None] * 0.5)
    ir = reverb_ir()
    gains = dict(piano=1.0, arp=0.85, cel=0.7, str=0.62, bass=0.5, fx=0.5, sfx=0.5, amb=0.4)
    sends = dict(piano=0.32, arp=0.3, cel=0.55, str=0.35, bass=0.15, fx=0.25, sfx=0.45, amb=0.0)
    dry = sum(tr[k].buf * g for k, g in gains.items())
    wet_in = sum(tr[k].buf * gains[k] * s for k, s in sends.items())
    wet = np.stack([signal.fftconvolve(wet_in[:, c], ir[:, c])[:N] for c in range(2)], 1)
    fx = hp(dry + wet * 0.9, 30)
    if bgm:
        info = json.load(open(sync_p))
        song = song_track(info)
        srms = np.sqrt(np.mean(song[int(TL['tIntro'] * SR):int(E['stop'] * SR)] ** 2)) + 1e-9
        frms = np.sqrt(np.mean(fx ** 2)) + 1e-9
        # accents sit ~16 dB under the song on average; they are sparse, so peaks still read
        fx *= srms / frms * 10 ** (-16 / 20) * float(os.environ.get('SFX_GAIN', '1'))
        mix = song + fx
    else:
        mix = fx
    pk = np.percentile(np.abs(mix), 99.95) + 1e-9
    mix = np.tanh(mix / pk * 0.92) * 0.92 if not bgm else mix / max(1.0, np.abs(mix).max() / 0.98)
    mix *= np.clip((E['T'] - ts) / max(0.5, E['T'] - E['fade']), 0, 1)[:, None] ** 1.5
    mix *= np.clip(ts / 0.03, 0, 1)[:, None]
    out = os.path.join(HERE, 'build', 'mix.wav')
    with wave.open(out, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype('<i2').tobytes())
    print('wrote %s  %.1fs  mode=%s  piano notes cached: %d' % (out, N / SR, 'bgm' if bgm else 'score', len(_pcache)))


if __name__ == '__main__':
    main()
