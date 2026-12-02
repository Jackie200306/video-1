#!/usr/bin/env python3
"""Beat-sync a BGM track (e.g. the user's 《We Never》) to 雪球.

  python3 bgm.py analyze <song>    tempo, beat grid, downbeats, per-bar loudness and drops;
                                   picks the anchors below and writes build/bgm_sync.json
Then prep.py lays the whole video on the song's grid and audio.py mixes the song in.

Anchors (all can be forced with env vars, in seconds of the song):
  DISSOLVE_AT  the drop the snowball turns into stars on (default: the strongest drop that
               leaves a 2:00-2:50 journey before it)
  TITLE_AT     the downbeat the title 「雪球」 lands on (default: the first section change
               between 6 s and 14 s, else the downbeat nearest 9 s)
  END_AT       where the video ends (default: the downbeat ~16 s after the dissolve)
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
    period, beats = tempo_and_beats(times, comb)
    li = np.clip(np.round(beats / hop).astype(int), 0, len(low) - 1)
    ph = int(np.argmax([low[li[k::4]].mean() for k in range(4)]))
    downs = beats[ph::4]
    db_ = 20 * np.log10(rms + 1e-9)

    def mean_db(a, b):
        m = (times >= a) & (times < b)
        return float(db_[m].mean()) if m.any() else -120.0
    bar = 4 * period
    bar_db = [mean_db(d, d + bar) for d in downs]
    # drops / section changes: loudness jump at a downbeat after a quieter stretch
    cands = []
    for k, d in enumerate(downs):
        if d < 2 * bar or d > L - 2 * bar:
            continue
        after, before = mean_db(d, d + 2 * bar), mean_db(d - 4 * bar, d)
        kick = float(low[min(len(low) - 1, int(round(d / hop)))])
        cands.append(dict(t=float(d), jump=after - before, after=after, score=after - before + 0.002 * kick))
    cands.sort(key=lambda c: -c['score'])
    off = float(os.environ.get('BGM_START', '0'))
    vt = lambda s: s - off          # song -> video time

    if os.environ.get('DISSOLVE_AT'):
        dis = float(os.environ['DISSOLVE_AT'])
        dis = float(downs[np.argmin(np.abs(downs - dis))]) if not os.environ.get('EXACT') else dis
    else:
        ok = [c for c in cands[:12] if 125 <= vt(c['t']) <= 175 and c['jump'] > 2]
        if not ok:
            ok = [c for c in cands if 125 <= vt(c['t']) <= 175] or cands
        dis = ok[0]['t']
    if os.environ.get('TITLE_AT'):
        tit = float(os.environ['TITLE_AT'])
    else:
        early = [c for c in cands if 6 <= vt(c['t']) <= 14 and c['jump'] > 3]
        tit = min(early, key=lambda c: c['t'])['t'] if early else float(downs[np.argmin(np.abs(downs - (off + 9)))])
    if os.environ.get('END_AT'):
        end = float(os.environ['END_AT'])
    else:
        end = float(downs[np.argmin(np.abs(downs - (dis + 16)))])
        end = min(end, L - 0.1)
    info = dict(song=os.path.abspath(song_path), song_len=L, bpm=60 / period, beat_period=period, offset=off,
                beats=[float(b) for b in beats], downbeats=[float(d) for d in downs],
                bar_db=[round(v, 1) for v in bar_db], candidates=cands[:12],
                targets=dict(title=vt(tit), dissolve=vt(dis), end=vt(end)),
                anchors_song=dict(title=tit, dissolve=dis, end=end), fade_in=0.0)
    if os.environ.get('SPLICE'):
        sp = []
        for item in os.environ['SPLICE'].split(','):
            p = [float(v) for v in item.split(':')]
            sp.append(dict(at=p[0], lag=p[1], xfade=p[2] if len(p) > 2 else 0.25))
        info['splices'] = sp
    os.makedirs(os.path.dirname(SYNC), exist_ok=True)
    json.dump(info, open(SYNC, 'w'), indent=1)
    print('song %.1fs  BPM %.2f  bar %.3fs  downbeat phase %d' % (L, 60 / period, bar, ph))
    print('anchors (song s): title %.2f  dissolve %.2f  end %.2f   offset %.2f' % (tit, dis, end, off))
    for c in cands[:8]:
        print('  drop candidate %7.2fs  jump %+5.1f dB  level %5.1f dB' % (c['t'], c['jump'], c['after']))
    print('bar loudness (dB):')
    for k in range(0, len(downs), 8):
        print('  %6.1fs ' % downs[k] + ' '.join('%4.0f' % v for v in bar_db[k:k + 8]))


if __name__ == '__main__':
    if sys.argv[1] == 'analyze':
        analyze(sys.argv[2])
