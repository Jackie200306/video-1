#!/usr/bin/env python3
"""雪球 · 巴菲特的一生 — storyboard + timeline.

Writes build/timeline.json, which drives both the renderer (render/scene.js) and the audio
(audio.py). Everything is a pure function of the frame index, so frames can be rendered in
parallel.

The snowball rolls along a long hill: x = (year - 1930) * PXY. Its motion is a chain of
segments: a slow creep while a card is up (hold), then an eased roll to the next event
(travel). Every card, quote and the final stop is snapped to a beat grid:
  * with a BGM (build/bgm_sync.json from `bgm.py analyze`): the song's beats and downbeats;
    if the sync file names a target for the stop, travel times are scaled to land on it;
  * without one: the 72 BPM grid of the built-in score.
"""
import json, math, os
from datetime import date
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 60
PXY = 240.0           # screen px per year at the ball
BIRTH = date(1930, 8, 30)
DEATH = date(2026, 12, 1)
SYNC = os.path.join(HERE, 'build', 'bgm_sync.json')


def yf(d):
    if isinstance(d, str):
        d = date.fromisoformat(d)
    n = (date(d.year + 1, 1, 1) - date(d.year, 1, 1)).days
    return d.year + (d - date(d.year, 1, 1)).days / n


def age_at(d):
    d = date.fromisoformat(d)
    return d.year - BIRTH.year - ((d.month, d.day) < (BIRTH.month, BIRTH.day))


Y0, Y1 = yf(BIRTH), yf(DEATH)

# ------------------------------------------------------------------ storyboard
# kind: card | big | quote | end.  {…} in body = gold highlight, \n = line break.
EVENTS = [
    dict(date='1930-08-30', kind='card', title='出生',
         body='出生在内布拉斯加州奥马哈，父亲是一名股票经纪人。'),
    dict(date='1941-11-01', kind='card', title='第一次买股票',
         body='38 美元买入，40 美元就卖了。后来它涨到 {202 美元}。'),
    dict(date='1950-07-01', kind='card', title='拜师格雷厄姆',
         body='被哈佛拒绝后，他去了哥伦比亚，{追随《聪明的投资者》的作者}。'),
    dict(date='1952-04-19', kind='card', title='娶了苏珊',
         body='他说：人生中{最重要的决定}，是和谁结婚。'),
    dict(date='1956-05-01', kind='card', title='回到奥马哈',
         body='亲友凑了 10.5 万美元，他自己只投了 {100 美元}。'),
    dict(date='1959-06-01', kind='card', title='遇见芒格',
         body='一次晚宴，结识查理·芒格。{一段 64 年的搭档，从这里开始。}'),
    dict(date='1965-05-10', kind='card', title='一怒之下',
         body='老板压价 1/8 美元，他一气之下买下伯克希尔。{他说：这是最蠢的投资。}'),
    dict(date='1972-01-03', kind='quote', zh=['以合理的价格买一家好公司，', '远胜过以好价格买一家平庸的公司。'],
         en="It's far better to buy a wonderful company at a fair price\nthan a fair company at a wonderful price.",
         src='1972 年，芒格劝他买下喜诗糖果'),
    dict(date='1974-10-01', kind='card', title='至暗时刻', storm=True,
         body='伯克希尔一年跌去近一半。他却说：{现在正是投资的时候。}'),
    dict(date='1980-08-30', kind='big', big='< 1%', title='50 岁时', hit=True,
         body='财富还不到最终的 1%。{99% 以上，来自 50 岁之后。}'),
    dict(date='2006-06-26', kind='card', title='史上最大的捐赠',
         body='宣布捐出 85% 的伯克希尔股票，{约 370 亿美元}。'),
    dict(date='2008-10-16', kind='quote', zh=['别人贪婪时，我恐惧；', '别人恐惧时，我贪婪。'],
         en='Be fearful when others are greedy,\nand be greedy when others are fearful.',
         src='2008 年 10 月 ·《纽约时报》：买美国，我正在买', storm=True),
    dict(date='2023-11-28', kind='quote', zh=['没有查理的启发、智慧和参与，', '伯克希尔不可能有今天。'],
         en="Berkshire Hathaway could not have been built to its present status\nwithout Charlie's inspiration, wisdom and participation.",
         src='2023 年 11 月，芒格离世，离 100 岁只差 33 天', dim=True),
    dict(date='2025-11-10', kind='quote', zh=['善良不花一分钱，', '却无比珍贵。'],
         en='Kindness is costless but also priceless.',
         src='2025 年 11 月 · 最后一封感恩节信'),
    dict(date='2026-12-01', kind='end', title='雪球，停下了',
         body='2026 年 12 月 1 日，\n在奥马哈安详辞世，{享年 96 岁}。'),
]

# Net worth anchors (USD, approximate public estimates; log-interpolated between them).
NW = [
    ('1930-08-30', 1), ('1936-09-15', 3), ('1941-11-01', 120), ('1945-03-01', 2000), ('1950-06-01', 9800),
    ('1951-12-31', 19700), ('1954-08-01', 60000), ('1956-05-01', 174000), ('1959-06-01', 420000),
    ('1962-12-01', 1.0e6), ('1965-05-10', 6.0e6), ('1969-01-01', 25e6), ('1973-01-01', 34e6),
    ('1974-12-01', 19e6), ('1979-12-01', 150e6), ('1982-09-01', 250e6), ('1985-10-01', 1.0e9),
    ('1987-09-01', 2.1e9), ('1987-11-01', 1.6e9), ('1990-01-01', 3.3e9), ('1993-10-01', 8.3e9),
    ('1995-10-01', 10.7e9), ('1998-06-15', 36e9), ('2000-03-10', 25e9), ('2004-03-01', 43e9),
    ('2007-03-01', 52e9), ('2008-03-05', 62e9), ('2009-03-05', 37e9), ('2012-03-01', 44e9),
    ('2015-03-01', 72.7e9), ('2016-03-01', 60.8e9), ('2019-03-01', 82.5e9), ('2020-04-01', 67.5e9),
    ('2021-04-01', 96e9), ('2022-04-01', 118e9), ('2023-04-01', 106e9), ('2024-09-01', 145e9),
    ('2025-04-01', 154e9), ('2025-12-31', 150e9), ('2026-09-18', 145e9), ('2026-12-01', 150e9),
]
NW_Y = np.array([yf(d) for d, _ in NW]); NW_L = np.log10([v for _, v in NW])


def nw_at(y):
    return 10 ** np.interp(y, NW_Y, NW_L)


def radius(nw):
    """Snowball radius in px: a log term so the child-sized ball is visible, plus a
    cube-root (volume ∝ wealth) term so most of the growth happens late in life."""
    nw = np.asarray(nw, float)
    return 10.0 + 3.2 * np.log10(1 + nw / 10) + 138.0 * (nw / 1.6e11) ** (1 / 3)


def n_chars(e):
    s = e.get('title', '') + e.get('body', '')
    return sum(1 for ch in s if not ch.isspace() and ch not in '{}')


def hold_of(e):
    k = e['kind']
    if k == 'quote':
        return 6.0 if len(e['zh']) > 2 or len(e['en']) > 70 else 5.6
    if k == 'big':
        return 5.0
    if k == 'end':
        return 4.0
    return float(np.clip(1.6 + n_chars(e) / 12.0, 3.6, 4.8))


V_CREEP = 0.026       # years/s while a card is up: the ball keeps rolling, slowly


def travel_time(D):
    return 1.0 + 0.95 * math.sqrt(max(D, 0))


class Seg:
    """One piece of the ball's motion: hold (creep), travel (ease up and down), start, stop."""
    def __init__(self, kind, t0, dur, y0, D, vp=0.0):
        self.kind, self.t0, self.dur, self.y0, self.D, self.vp = kind, t0, dur, y0, D, vp

    def y(self, t):
        s = min(max(t - self.t0, 0.0), self.dur)
        vc = V_CREEP
        if self.kind == 'hold':
            return self.y0 + vc * s
        if self.kind == 'start':                       # from rest, settles into the creep speed
            r0 = 0.9
            return self.y0 + vc * (s - r0 * (1 - math.exp(-s / r0)))
        if self.kind == 'stop':                        # creep speed -> 0, quadratic ease-out
            u = s / self.dur
            return self.y0 + vc * self.dur * (u - u * u / 2)
        tau = self.dur                                 # travel: v = vc + (vp - vc) sin^2(pi s / tau)
        return self.y0 + vc * s + (self.vp - vc) * (s / 2 - tau * math.sin(2 * math.pi * s / tau) / (4 * math.pi))


# ------------------------------------------------------------------ beat grid
def load_grid():
    """beats / downbeats in video time, plus the optional targets from the BGM analysis."""
    if os.path.exists(SYNC) and not os.environ.get('NO_BGM'):
        s = json.load(open(SYNC))
        off = s['offset']
        beats = np.array(s['beats']) - off
        downs = np.array(s['downbeats']) - off
        return dict(bgm=True, beats=beats, downs=downs, period=s['beat_period'], targets=s.get('targets', {}), info=s)
    period = 60 / 72.0
    beats = np.arange(0, 400, period)
    return dict(bgm=False, beats=beats, downs=beats[::4], period=period, targets={}, info=None)


def snap_up(t, grid):
    i = np.searchsorted(grid, t - 1e-6)
    return float(grid[i]) if i < len(grid) else t


def snap_near(t, grid):
    return float(grid[np.argmin(np.abs(grid - t))])


def schedule(ev, G, t_land, scale, forced=None):
    """Lay out the ball's motion. Returns (segs, t_stop).
    scale: travel-time multiplier, a number or a function of the event index.
    forced: {event index: exact hold start} (the hit card, the final stop).
    Hold starts snap to the grid: with a BGM every card and quote starts on a downbeat;
    with the built-in score cards start on a beat and quotes / big numbers on a downbeat."""
    forced = forced or {}
    sc = scale if callable(scale) else (lambda k: scale)
    segs = []
    t = t_land
    first = ev[0]
    r0 = 0.9
    a_first = V_CREEP * (first['H'] - r0 * (1 - math.exp(-first['H'] / r0)))
    segs.append(Seg('start', t, first['H'], Y0, a_first)); first['hs'], first['he'] = t, t + first['H']
    t += first['H']; y = Y0 + a_first
    for k in range(1, len(ev)):
        e = ev[k]
        a = V_CREEP * e['H'] / 2
        ys_ = Y1 - a if e['kind'] == 'end' else e['y']
        D = ys_ - y
        assert D > 0.01, (e['date'], D)
        tau = travel_time(D) * sc(k)
        target = t + tau
        if k in forced:
            snap = max(forced[k], t + 0.6)
        elif e['kind'] == 'end':
            snap = snap_up(target + e['H'], G['downs']) - e['H']
        elif e['kind'] in ('quote', 'big') or G['bgm']:
            snap = snap_up(target, G['downs'])
        else:
            snap = snap_up(target, G['beats'])
        tau += snap - target
        vp = 2 * (D - V_CREEP * tau) / tau + V_CREEP
        segs.append(Seg('travel', t, tau, y, D, vp)); t += tau; y = ys_
        e['hs'] = t
        if e['kind'] == 'end':
            segs.append(Seg('stop', t, e['H'], y, a)); t += e['H']; y = Y1
        else:
            segs.append(Seg('hold', t, e['H'], y, 2 * a)); t += e['H']; y += 2 * a
        e['he'] = t
    return segs, t


def fit_scale(ev, G, t_land, k_last, want, base_scale, forced):
    """largest travel scale for events up to k_last such that event k_last arrives by `want`."""
    lo, hi = 0.15, 6.0
    for _ in range(40):
        mid = (lo + hi) / 2
        f = lambda k, m=mid: m if k <= k_last and k > base_scale[0] else base_scale[1](k)
        evc = [dict(e) for e in ev]
        schedule(evc, G, t_land, f, {kk: vv for kk, vv in forced.items() if kk < k_last})
        arr = evc[k_last]['hs'] if ev[k_last]['kind'] != 'end' else evc[k_last]['he']
        lo, hi = (mid, hi) if arr <= want else (lo, mid)
    return lo


# ending, in seconds after the stop (each snapped to the nearest beat)
END_OFFS = dict(glow=1.6, cardOut=2.4, dissolve=2.8, txt1=3.4, txtOut=8.4, pan=8.0, name=9.6,
                line=12.0, thanks=13.8, note=13.8, fade=16.4, T=18.2)


def build():
    G = load_grid()
    ev = []
    for e in EVENTS:
        e = dict(e)
        e['y'] = yf(e['date'])
        e['age'] = age_at(e['date'])
        e['year'] = int(e['date'][:4])
        e['H'] = hold_of(e)
        ev.append(e)
    ev[0]['H'] = 4.4
    if G['bgm']:    # holds are whole bars, so every card starts and ends on a downbeat
        bar_ = 4 * G['period']
        for e in ev:
            e['H'] = bar_ * dict(card=2, quote=3, big=3, end=2)[e['kind']]
        ev[0]['H'] = 2 * bar_

    # ---- intro: news, the snowball quote, the title (on a downbeat), the landing (on a downbeat)
    tg = G['targets']
    t_title = snap_near(tg.get('title', 8.4), G['downs'])
    t_land = snap_near(tg.get('land', t_title + 3.0), G['downs'])
    if t_land < t_title + 2.2:
        t_land = snap_up(t_title + 2.2, G['downs'])
    k = t_title / 8.4
    intro = dict(date=0.4 * k, name=0.9 * k, age=1.6 * k, out1=3.3 * k, said=4.0 * k, q1=4.4 * k, q2=5.4 * k,
                 qen=5.9 * k, out2=7.4 * k, title=t_title, titleOut=t_land - 1.6, land=t_land)

    # ---- journey. With a BGM: the hit card ("50 岁时") starts 2 bars before the mid-song drop and
    # stays 1 bar after it; the stop comes 1 bar before the dissolve. Travel before the hit and
    # after it is scaled separately so both land exactly.
    bar = 4 * G['period']
    ih = next((k for k, e in enumerate(ev) if e.get('hit')), None)
    ie = len(ev) - 1
    forced = {}
    if G['bgm'] and 'hit' in tg and ih is not None:
        hit = snap_near(tg['hit'], G['downs'])
        ev[ih]['H'] = 3 * bar
        ev[ih]['hit_t'] = hit
        forced[ih] = hit - 2 * bar
        s1 = fit_scale(ev, G, t_land, ih, forced[ih], (0, lambda k: 1.0), {})
    else:
        ih, s1 = 0, float(os.environ.get('TRAVEL_SCALE', '1'))
    if 'dissolve' in tg:
        stop_at = snap_near(tg['dissolve'], G['downs']) - (bar if G['bgm'] else END_OFFS['dissolve'])
        forced[ie] = stop_at - ev[ie]['H']
        s2 = fit_scale(ev, G, t_land, ie, stop_at, (ih, lambda k: s1), {k: v for k, v in forced.items() if k != ie})
    else:
        s2 = s1
    scale = lambda k: s1 if k <= ih else s2
    segs, t_stop = schedule(ev, G, t_land, scale, forced)
    T_INTRO = t_land

    # ---------------------------------------------------------------- ending
    end = dict(stop=t_stop)
    if G['bgm'] and 'dissolve' in tg:
        D_ = snap_near(tg['dissolve'], G['downs']); beat = G['period']
        end.update(glow=t_stop + 0.7 * bar, cardOut=D_ - 0.15, dissolve=D_, txt1=D_ + beat, txtOut=D_ + 4 * bar,
                   pan=D_ + 4 * bar, name=tg.get('name', D_ + 6 * bar), line=tg.get('line', D_ + 8 * bar),
                   thanks=tg.get('thanks', D_ + 10 * bar))
        end['note'] = end['thanks']
        end['T'] = tg.get('end', end['thanks'] + 6)
        end['fade'] = end['T'] - 2.6
    else:
        for key, v in END_OFFS.items():
            end[key] = snap_near(t_stop + v, G['beats'])
    end['txt2'] = end['txtOut']                       # (second line retired: keep the ending calm)
    print('travel scale: before the hit x%.2f, after x%.2f' % (s1, s2))
    T = end['T']
    nF = int(round(T * FPS))

    # ---------------------------------------------------------------- per-frame arrays
    fr_t = np.arange(nF) / FPS
    y = np.empty(nF)
    j = 0
    for i, tt in enumerate(fr_t):
        if tt < T_INTRO:
            y[i] = Y0; continue
        while j < len(segs) - 1 and tt >= segs[j].t0 + segs[j].dur:
            j += 1
        y[i] = segs[j].y(tt)
    y = np.minimum(y, Y1)
    nw = nw_at(y)
    r = radius(nw)
    x = (y - 1930) * PXY
    rot = np.concatenate([[0], np.cumsum(np.diff(x) / r[1:])])
    spd = np.concatenate([[0], np.diff(x) * FPS])    # px/s
    ty = np.arange(1930.0, 2027.0, 0.02)
    tr = radius(nw_at(ty))

    out_ev = []
    for e in ev:
        o = {k: e[k] for k in ('date', 'kind', 'y', 'age', 'year')}
        for k in ('title', 'body', 'zh', 'en', 'src', 'big', 'house', 'storm', 'dim', 'hit_t'):
            if k in e:
                o[k] = e[k]
        if e['kind'] == 'quote':
            o['tIn'], o['tOut'] = e['hs'], e['he']
        else:
            o['tIn'], o['tOut'] = e['hs'] - (0.12 if G['bgm'] else 0.3), e['he'] + 0.15
        if e['kind'] == 'end':
            o['tOut'] = end['cardOut']
        o['tAt'] = e['hs']
        out_ev.append(o)
    out_ev[0]['tIn'] = T_INTRO + 0.5

    bar = 4 * G['period']
    TL = dict(fps=FPS, nF=nF, T=T, bpm=60 / G['period'], bar=bar, pxy=PXY, y0=Y0, y1=Y1, tIntro=T_INTRO, end=end,
              intro=intro, bgm=G['bgm'], events=out_ev,
              beats=[float(b) for b in G['beats'] if 0 <= b <= T + 1],
              downbeats=[float(b) for b in G['downs'] if 0 <= b <= T + 1],
              f=dict(y=np.round(y, 6).tolist(), r=np.round(r, 3).tolist(), rot=np.round(rot, 4).tolist(),
                     spd=np.round(spd, 2).tolist(), nw=[float('%.3g' % v) for v in nw]),
              trail=dict(y0=1930.0, dy=0.02, r=np.round(tr, 2).tolist()))
    os.makedirs(os.path.join(HERE, 'build'), exist_ok=True)
    json.dump(TL, open(os.path.join(HERE, 'build', 'timeline.json'), 'w'), ensure_ascii=False, separators=(',', ':'))

    print('duration %.2fs (%d:%04.1f)  frames %d  title %.2f  land %.2f  stop %.2f  dissolve %.2f  max speed %.0f px/s  bgm=%s' %
          (T, T // 60, T % 60, nF, t_title, T_INTRO, t_stop, end['dissolve'], spd.max(), G['bgm']))
    for e in out_ev:
        lab = e.get('title') or e['zh'][0]
        print('%7.2f-%7.2f (%4.1fs) %s %-5s %s' % (e['tIn'], e['tOut'], e['tOut'] - e['tIn'], e['date'], e['kind'], lab))


if __name__ == '__main__':
    build()
