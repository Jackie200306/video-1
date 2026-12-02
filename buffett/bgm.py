#!/usr/bin/env python3
"""Beat-sync a BGM track (e.g. the user's 《We Never》) to 雪球.

  python3 bgm.py analyze <song>    tempo, beat grid, downbeats, per-bar loudness and drops;
                                   picks the anchors below and writes build/bgm_sync.json
Then prep.py lays the whole video on the song's grid and audio.py mixes the song in.

Anchors (all can be forced with env vars, in seconds of the song). "Bursts" are the song's
near-silence-then-drop moments, found from short RMS dips and snapped to the beat grid:
  LAND_AT      the snowball is born here (default: the first burst 8-30 s in)
  TITLE_AT     the title 「雪球」 (default: 4 bars before the landing)
  HIT_AT       the mid-song drop the "50 岁时 < 1%" card resolves on (default: a burst 70-125 s in)
  DISSOLVE_AT  the snowball turns into stars (default: an 8-bar section start after the hit,
               leaving ~30 s for the ending); the name card, the closing line and the thanks
               follow 6, 8 and 10 bars later
  END_AT       where the video ends (default: the end of the song if it is near)
  BGM_START    song time at video 0:00 (default 0)
  SPLICE       "at:lag[:xfade]" (video seconds) - jump back `lag` seconds in the song at `at`
"""
import json, math, os, subprocess, sys
import numpy as np
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 48000
SYNC = os.path.join(HERE, 'build', 'bgm_sync.json')


def load(path):
    # BGM_SPEED=0.9 plays the song slowed like the popular "0.9x" edits (tempo and pitch both drop)
    sp = float(os.environ.get('BGM_SPEED', '1'))
    af = ['-af', 'asetrate=%d,aresample=%d' % (round(SR * sp), SR)] if sp != 1 else []
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ar', str(SR)] + af + ['-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, '<f4').reshape(-1, 2).astype(np.float64)


def onset_env(mono, hop=512, n_fft=2048):
    f, t, Z = signal.stft(mono, SR, nperseg=n_fft, noverlap=n_fft - hop, boundary=None, padded=False)
    mag = np.log1p(np.abs(Z) * 100)
    flux = np.maximum(np.diff(mag, axis=1), 0)
    full = np.concatenate([[0], flux.sum(0)])
    low = np.concatenate([[0], flux[(f >= 30) & (f <= 160)].sum(0)])
    rms = np.sqrt(np.mean(np.abs(Z) ** 2, axis=0))
    times = (np.arange(len(full)) * hop + n_fft / 2) / SR
    return times, full, low, rms


def tempo_and_beats(times, env, lo=70, hi=180):
    hop_t = times[1] - times[0]
    e = env - env.mean()
    ac = np.correlate(e, e, 'full')[len(e) - 1:]
    lags = np.arange(len(ac)) * hop_t
    ok = (lags >= 60 / hi) & (lags <= 60 / lo)
    # weight toward 90-150 BPM to avoid octave errors
    bpm = 60 / np.maximum(lags, 1e-9)
    w = np.exp(-0.5 * (np.log2(bpm / 120) / 0.6) ** 2)
    k = np.argmax(np.where(ok, ac * w, -np.inf))
    if 0 < k < len(ac) - 1:                               # parabolic refinement
        a, b, c = ac[k - 1], ac[k], ac[k + 1]
        k = k + 0.5 * (a - c) / (a - 2 * b + c + 1e-12)
    period = k * hop_t
    # refine the period and phase against the onset envelope (constant tempo grid)
    best = (-1, period, 0)
    for p in np.linspace(period * 0.995, period * 1.005, 21):
        for ph in np.arange(0, p, hop_t):
            idx = np.round((ph + np.arange(0, times[-1] - ph, p)) / hop_t).astype(int)
            idx = idx[idx < len(env)]
            sc = env[idx].mean()
            if sc > best[0]:
                best = (sc, p, ph)
    _, period, phase = best
    beats = phase + np.arange(0, (times[-1] - phase) / period) * period
    return period, beats


def fine_grid(times, env, p0):
    """constant-tempo grid: search BPM within ±2.5% of the coarse estimate (0.01 BPM steps)
    and the phase, maximising the onset envelope on the grid."""
    ht = times[1] - times[0]
    best = (-1, p0, 0)
    for bpm in np.arange(60 / p0 * 0.975, 60 / p0 * 1.025, 0.01):
        p = 60 / bpm
        ks = np.arange(0, (times[-1] - 2) / p)
        phs = np.arange(0, p, ht)
        idx = np.clip(np.round((phs[:, None] + ks[None, :] * p - times[0]) / ht).astype(int), 0, len(env) - 1)
        s = env[idx].mean(1)
        j = int(np.argmax(s))
        if s[j] > best[0]:
            best = (s[j], p, phs[j])
    _, p, ph = best
    return p, ph + np.arange(0, (times[-1] - ph) / p) * p


def bursts(mono, min_dip=6.0):
    """'near-silence then burst' moments: short RMS dips >= min_dip dB that snap back."""
    h = int(0.01 * SR)
    r = np.sqrt(np.convolve(mono ** 2, np.ones(h) / h, 'same')[::h]) + 1e-9
    db_ = 20 * np.log10(r)
    sm = np.convolve(db_, np.ones(5) / 5, 'same')
    out, k = [], 300
    while k < len(sm) - 100:
        ref = np.median(sm[k - 200:k])
        if sm[k] < ref - min_dip and ref > -30:
            j = k
            while j < len(sm) - 1 and sm[j] < ref - 3 and j - k < 100:
                j += 1
            if j - k < 100:
                out.append(dict(t=j * 0.01, depth=float(ref - sm[k:j].min())))
            k = j + 100
        else:
            k += 1
    return out


def analyze(song_path):
    x = load(song_path)
    mono = x.mean(1)
    L = len(mono) / SR
    times, full, low, rms = onset_env(mono)
    hop = times[1] - times[0]

    def norm(e):
        e = e - signal.medfilt(e, 31)
        return np.maximum(e, 0) / (np.percentile(e, 97) + 1e-9)
    comb = norm(full) + 2.0 * norm(low)
    p0, _ = tempo_and_beats(times, comb)
    period, beats = fine_grid(times, comb, p0)
    bar = 4 * period
    bu = bursts(mono)
    for b_ in bu:
        b_['beat'] = int(np.argmin(np.abs(beats - b_['t'])))
        b_['t_grid'] = float(beats[b_['beat']])
    if bu:      # downbeat phase from the bursts (drops start bars)
        votes = np.bincount([b_['beat'] % 4 for b_ in bu], weights=[b_['depth'] for b_ in bu], minlength=4)
        ph = int(np.argmax(votes))
    else:
        li = np.clip(np.round(beats / hop).astype(int), 0, len(low) - 1)
        ph = int(np.argmax([low[li[k::4]].mean() for k in range(4)]))
    downs = beats[ph::4]
    db_ = 20 * np.log10(rms + 1e-9)

    def mean_db(a, b):
        m = (times >= a) & (times < b)
        return float(db_[m].mean()) if m.any() else -120.0
    bar_db = [mean_db(d, d + bar) for d in downs]
    off = float(os.environ.get('BGM_START', '0'))
    vt = lambda s: s - off
    dn = lambda s: float(downs[np.argmin(np.abs(downs - s))])
    env_f = lambda k: float(os.environ[k]) if os.environ.get(k) else None
    bt = [b_['t_grid'] for b_ in bu]
    # --- structural anchors (song time); every one can be forced with an env var
    early = [b_ for b_ in bu if 8 <= vt(b_['t_grid']) <= 30]
    land = env_f('LAND_AT') or (max(early, key=lambda b_: b_['depth'])['t_grid'] if early else dn(off + 12))
    title = env_f('TITLE_AT') or max(dn(off + 6), dn(land - 4 * bar))
    hit = env_f('HIT_AT') or next((t for t in bt if 70 <= vt(t) <= 125), None)
    if env_f('DISSOLVE_AT'):
        dis = dn(env_f('DISSOLVE_AT'))
    else:   # an 8-bar section start after the hit, leaving ~30 s for the ending
        base = hit if hit else land
        n = int((L - 30 - base) / (8 * bar))
        dis = dn(base + n * 8 * bar)
    end = env_f('END_AT') or (L - 0.05 if L - dis < 40 else dn(dis + 14 * bar))
    tg = dict(title=vt(title), land=vt(land), dissolve=vt(dis), name=vt(dis + 6 * bar), line=vt(dis + 8 * bar),
              thanks=vt(dis + 10 * bar), end=vt(end))
    if hit:
        tg['hit'] = vt(hit)
    info = dict(song=os.path.abspath(song_path), song_len=L, bpm=60 / period, beat_period=period, offset=off,
                beats=[float(b) for b in beats], downbeats=[float(d) for d in downs],
                bar_db=[round(v, 1) for v in bar_db], bursts=bu, targets=tg, fade_in=0.0)
    if os.environ.get('SPLICE'):
        sp = []
        for item in os.environ['SPLICE'].split(','):
            p = [float(v) for v in item.split(':')]
            sp.append(dict(at=p[0], lag=p[1], xfade=p[2] if len(p) > 2 else 0.25))
        info['splices'] = sp
    os.makedirs(os.path.dirname(SYNC), exist_ok=True)
    json.dump(info, open(SYNC, 'w'), indent=1)
    print('song %.1fs  BPM %.3f  bar %.4fs  first beat %.3fs  downbeat phase %d' % (L, 60 / period, bar, beats[0], ph))
    for b_ in bu:
        print('  burst %.2fs (grid %.3f, bar %d beat %d, dip %.0f dB)' % (b_['t'], b_['t_grid'], (b_['beat'] - ph) // 4, (b_['beat'] - ph) % 4, b_['depth']))
    print('anchors (video s): ' + '  '.join('%s %.2f' % kv for kv in tg.items()))
    print('bar loudness (dB):')
    for k in range(0, len(downs), 8):
        print('  %6.1fs ' % downs[k] + ' '.join('%4.0f' % v for v in bar_db[k:k + 8]))


if __name__ == '__main__':
    if sys.argv[1] == 'analyze':
        analyze(sys.argv[2])
