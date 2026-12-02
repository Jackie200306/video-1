#!/usr/bin/env python3
"""雪球 · 巴菲特的一生 — storyboard + timeline.

Writes build/timeline.json, which drives both the renderer (render/scene.js) and the
score (music.py). Everything is a pure function of the frame index, so frames can be
rendered in parallel.

The snowball rolls along a long hill: x = (year - 1930) * PXY. Its speed comes from
    dt/dy = 1/V_BASE + sum_k H_k * gauss(y - y_k, sigma_k) + ease terms at both ends
so the ball slows down at every event card by about H_k seconds, then rolls on.
Quote cards, the start of the journey and the final stop are snapped to the music's
half-bar grid (72 BPM) by lengthening the card that comes just before them.
"""
import json, math, os
from datetime import date
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 60
BPM = 72.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT
HALF = BAR / 2
PXY = 290.0           # screen px per year at the ball
V_BASE = 3.0          # years per second when no card is near
BIRTH = date(1930, 8, 30)
DEATH = date(2026, 12, 1)
T_INTRO = 5.5 * BAR   # journey (and the snowball) starts here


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
# kind: card | big | quote | end.  {…} in body = gold highlight.
EVENTS = [
    dict(date='1930-08-30', kind='card', title='出生',
         body='8 月 30 日，出生在内布拉斯加州奥马哈。父亲霍华德是一名股票经纪人。'),
    dict(date='1936-09-15', kind='card', title='第一笔生意',
         body='花 {25 美分} 买进 6 瓶可口可乐，再以每瓶 {5 美分} 卖给邻居。'),
    dict(date='1941-11-01', kind='card', title='第一次买股票',
         body='以每股 38 美元买入 3 股，涨到 40 美元就卖了——后来它涨到了 {202 美元}。'),
    dict(date='1949-10-01', kind='card', title='遇见一本书',
         body='读到格雷厄姆的《聪明的投资者》。第二年被哈佛拒绝，他去了哥伦比亚，{拜格雷厄姆为师}。'),
    dict(date='1951-12-01', kind='card', title='克服恐惧',
         body='害怕当众讲话，他花 100 美元报了卡耐基演讲课。{这张结业证书，一直挂在他的办公室。}'),
    dict(date='1952-04-19', kind='card', title='娶了苏珊',
         body='他说：人生中{最重要的决定}，是和谁结婚。'),
    dict(date='1956-05-01', kind='card', title='回到奥马哈',
         body='7 位亲友凑了 10.5 万美元，他自己只放进 {100 美元}。巴菲特合伙公司成立。'),
    dict(date='1958-03-01', kind='card', title='一栋房子',
         body='花 3.15 万美元在奥马哈买下一栋房子。{此后几十年，他一直住在这里。}', house=True),
    dict(date='1959-06-01', kind='card', title='遇见芒格',
         body='在奥马哈的一次晚宴上结识查理·芒格。{一段 64 年的搭档，从这里开始。}'),
    dict(date='1962-12-01', kind='card', title='第一个 100 万',
         body='32 岁，身家突破 100 万美元。他开始买入一家衰落的纺织厂：{伯克希尔·哈撒韦}。'),
    dict(date='1965-05-10', kind='card', title='一怒之下',
         body='老板想压价 {1/8 美元}，他一气之下买下整家公司。后来他说：这是我做过最蠢的投资。'),
    dict(date='1972-01-03', kind='quote', zh=['以合理的价格买一家好公司，', '远胜过以好价格买一家平庸的公司。'],
         en="It's far better to buy a wonderful company at a fair price\nthan a fair company at a wonderful price.",
         src='1972 年，芒格劝他买下喜诗糖果'),
    dict(date='1974-10-01', kind='card', title='至暗时刻', storm=True,
         body='股市崩盘，伯克希尔一年跌去近一半。他却对《福布斯》说：{现在正是投资、变富的时候。}'),
    dict(date='1980-08-30', kind='big', big='< 1%', title='50 岁时',
         body='他的财富，还不到最终的 1%。{99% 以上的财富，来自 50 岁之后。}'),
    dict(date='1985-10-01', kind='card', title='十亿美元',
         body='身家首次超过 {10 亿美元}。同一年，他关掉了伯克希尔最后的纺织厂。'),
    dict(date='1988-06-01', kind='card', title='可口可乐',
         body='股灾之后，他买入 10 亿美元可口可乐。{那个 6 岁卖可乐的孩子，成了它的大股东。}'),
    dict(date='1991-09-04', kind='quote', zh=['让公司亏钱，我可以理解；', '让公司失去一丝一毫的声誉，', '我将毫不留情。'],
         en='Lose money for the firm, and I will be understanding;\nlose a shred of reputation for the firm, and I will be ruthless.',
         src='1991 年，临危出任所罗门兄弟董事长 · 国会作证'),
    dict(date='1999-12-27', kind='card', title='「沃伦，你怎么了？」',
         body='科技股狂热，他不买看不懂的东西。股价落后，{《巴伦周刊》说他过时了}。'),
    dict(date='2001-03-01', kind='quote', zh=['只有当潮水退去，', '你才知道谁在裸泳。'],
         en="Only when the tide goes out\ndo you discover who's been swimming naked.",
         src='互联网泡沫破裂之后'),
    dict(date='2004-07-29', kind='card', title='告别',
         body='相伴 {52 年}的妻子苏珊离世。'),
    dict(date='2006-06-26', kind='card', title='史上最大的捐赠',
         body='宣布捐出 85% 的伯克希尔股票，当时价值约 370 亿美元——{史上最大的个人捐赠}。'),
    dict(date='2008-03-05', kind='card', title='世界首富',
         body='福布斯：身家 {620 亿美元}，他成为世界首富。半年后，金融海啸来了。'),
    dict(date='2008-10-16', kind='quote', zh=['别人贪婪时，我恐惧；', '别人恐惧时，我贪婪。'],
         en='Be fearful when others are greedy,\nand be greedy when others are fearful.',
         src='2008 年 10 月 ·《纽约时报》：买美国，我正在买', storm=True),
    dict(date='2016-05-01', kind='card', title='买入苹果',
         body='一生远离科技股的他，开始买入苹果。{它后来成了伯克希尔最大的持仓。}'),
    dict(date='2022-06-17', kind='card', title='最后一次午餐',
         body='最后一次慈善午餐拍出 1,900 万美元。{22 年间，共为慈善筹得约 5,300 万美元。}'),
    dict(date='2023-11-28', kind='quote', zh=['没有查理的启发、智慧和参与，', '伯克希尔不可能有今天。'],
         en="Berkshire Hathaway could not have been built to its present status\nwithout Charlie's inspiration, wisdom and participation.",
         src='2023 年 11 月 28 日，芒格离世，离 100 岁只差 33 天', dim=True),
    dict(date='2025-05-03', kind='card', title='告别讲台',
         body='宣布年底卸任 CEO，由格雷格·阿贝尔接任。{全场起立，掌声久久不息。}'),
    dict(date='2025-07-15', kind='big', big='1 → 55,000', title='60 年',
         body='1964 年底投入伯克希尔的 1 美元，到 2024 年底约值 {5.5 万美元}。年化 19.9%，标普 500 为 10.4%。'),
    dict(date='2025-11-10', kind='quote', zh=['善良不花一分钱，', '却无比珍贵。'],
         en='Kindness is costless but also priceless.',
         src='2025 年 11 月 · 最后一封感恩节信：「我要安静下来了。」'),
    dict(date='2026-09-18', kind='card', title='卸任董事长',
         body='由儿子霍华德接任。他说：{「时间老人，总会赢。」}'),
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
        return 5.9 if len(e['zh']) > 2 or len(e['en']) > 70 else 5.4
    if k == 'big':
        return 5.0
    if k == 'end':
        return 4.2
    return float(np.clip(1.15 + n_chars(e) / 13.0, 3.1, 4.9))


V_CREEP = 0.026       # years/s while a card is up: the ball keeps rolling, slowly


def travel_time(D):
    return 0.5 + 0.78 * math.sqrt(max(D, 0))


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


def build():
    ev = []
    for e in EVENTS:
        e = dict(e)
        e['y'] = yf(e['date'])
        e['age'] = age_at(e['date'])
        e['year'] = int(e['date'][:4])
        e['H'] = hold_of(e)
        ev.append(e)
    ev[0]['H'] = 4.4

    # ---- schedule: start-hold, then (travel, hold) pairs, then the final stop
    segs = []
    t = T_INTRO
    first = ev[0]
    r0 = 0.9
    a_first = V_CREEP * (first['H'] - r0 * (1 - math.exp(-first['H'] / r0)))
    segs.append(Seg('start', t, first['H'], Y0, a_first)); first['hs'], first['he'] = t, t + first['H']
    t += first['H']; y = Y0 + a_first
    for k in range(1, len(ev)):
        e = ev[k]
        if e['kind'] == 'end':
            a = V_CREEP * e['H'] / 2
            ys_ = Y1 - a
        else:
            a = V_CREEP * e['H'] / 2
            ys_ = e['y']
        D = ys_ - y
        assert D > 0.01, (e['date'], D)
        tau = travel_time(D)
        # snap quote starts and the final stop to the music's half-bar grid (slower travel)
        if e['kind'] in ('quote', 'end'):
            target = t + tau
            if e['kind'] == 'end':
                target += e['H']
            snap = math.ceil((target - 1e-6) / HALF) * HALF
            tau += snap - target
        vp = 2 * (D - V_CREEP * tau) / tau + V_CREEP
        segs.append(Seg('travel', t, tau, y, D, vp)); t += tau; y = ys_
        e['hs'] = t
        if e['kind'] == 'end':
            segs.append(Seg('stop', t, e['H'], y, a)); t += e['H']; y = Y1
        else:
            segs.append(Seg('hold', t, e['H'], y, 2 * a)); t += e['H']; y += 2 * a
        e['he'] = t
    t_stop = t

    # ---------------------------------------------------------------- ending (relative to t_stop)
    end = dict(stop=t_stop)
    for k, v in dict(cardOut=1.0 * BAR, glow=0.75 * BAR, dissolve=1.25 * BAR, txt1=1.5 * BAR, txt2=2.25 * BAR,
                     txtOut=3.25 * BAR, pan=3.25 * BAR, name=4.0 * BAR, line=5.0 * BAR, thanks=6.0 * BAR,
                     note=6.0 * BAR, fade=7.25 * BAR, T=8.0 * BAR).items():
        end[k] = t_stop + v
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
        for k in ('title', 'body', 'zh', 'en', 'src', 'big', 'house', 'storm', 'dim'):
            if k in e:
                o[k] = e[k]
        if e['kind'] == 'quote':
            o['tIn'], o['tOut'] = e['hs'], e['he']
        else:
            o['tIn'], o['tOut'] = e['hs'] - 0.3, e['he'] + 0.15
        if e['kind'] == 'end':
            o['tOut'] = end['cardOut']
        o['tAt'] = e['hs']
        out_ev.append(o)
    out_ev[0]['tIn'] = T_INTRO + 0.6

    TL = dict(fps=FPS, nF=nF, T=T, bpm=BPM, bar=BAR, pxy=PXY, y0=Y0, y1=Y1, tIntro=T_INTRO, end=end,
              intro=dict(date=0.6, name=1.0 * HALF, age=2.0 * HALF, out1=3.5 * HALF, said=4 * HALF, q1=4.5 * HALF,
                         q2=5.5 * HALF, qen=6.0 * HALF, out2=7.4 * HALF, title=8 * HALF, titleOut=10 * HALF,
                         land=T_INTRO),
              events=out_ev,
              f=dict(y=np.round(y, 6).tolist(), r=np.round(r, 3).tolist(), rot=np.round(rot, 4).tolist(),
                     spd=np.round(spd, 2).tolist(), nw=[float('%.3g' % v) for v in nw]),
              trail=dict(y0=1930.0, dy=0.02, r=np.round(tr, 2).tolist()))
    os.makedirs(os.path.join(HERE, 'build'), exist_ok=True)
    json.dump(TL, open(os.path.join(HERE, 'build', 'timeline.json'), 'w'), ensure_ascii=False, separators=(',', ':'))

    print('duration %.2fs (%d:%04.1f)  frames %d  journey %.2f..%.2f  stop on bar %.3f  max speed %.0f px/s' %
          (T, T // 60, T % 60, nF, T_INTRO, t_stop, t_stop / BAR, spd.max()))
    for e in out_ev:
        lab = e.get('title') or e['zh'][0]
        print('%7.2f-%7.2f (%4.1fs) %s %-5s %s' % (e['tIn'], e['tOut'], e['tOut'] - e['tIn'], e['date'], e['kind'], lab))
    print('radius: birth %.1f  1962 %.1f  1985 %.1f  2008 %.1f  end %.1f px' %
          tuple(radius(nw_at(v)) for v in (Y0, 1962.9, 1985.8, 2008.2, Y1)))


if __name__ == '__main__':
    build()
