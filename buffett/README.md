# 雪球 · 沃伦·巴菲特的一生 (1930–2026)

A 1920×1080 / 60 fps animated tribute, about 3 minutes long. The title comes from Buffett's own line:
「人生就像滚雪球。重要的是，找到很湿的雪，和很长的坡。」

- **One snowball, one life.** A snowball is born on 1930-08-30 and rolls down a long snowy hill,
  one year per 240 px, until it stops on 2026-12-01. Its size follows his (approximate) net worth.
  It includes a cube-root term, so most of the growth happens late in life, as it did. It shrinks
  in the 1974 crash and in 2008–09. Behind it, the trail widens as it grows.
- **A day for a lifetime.** The sky runs from pre-dawn at his birth through morning, noon and a
  golden afternoon, then sunset around Munger's death and night at the end. There are snowstorms
  for 1974 and 2008. A few landmarks appear along the way: decade posts, event flags, and the
  Omaha house of 1958.
- **10 life cards, 2 "big number" cards, a closing card and 4 quotes.** Each quote has the Chinese text, the
  English original and its context. While a card is up, the ball slows to a creep and the HUD
  shows the card's year and age. A life bar at the bottom tracks progress through all 96 years.
- **Opening:** the news (2026-12-01, Omaha, age 96), then the snowball quote, then the title.
  A single snowflake falls through the opening and lands on the spot where the snowball is born.
- **Ending:** the snowball stops, glows, and dissolves into about 1,100 particles. They drift up
  and become stars, standing for the 99% of his wealth pledged to philanthropy. The camera tilts
  up to the night sky for the name card: 1930.8.30 — 2026.12.1, then
  「他把一生，活成了复利。」 and 「谢谢您，巴菲特先生。」
- **Music.** The video can run on the user's own song (BGM) with beat sync, or on the built-in
  original score.
  - **With the song:** `bgm.py analyze` finds the song's tempo, beat grid, downbeats and drops.
    The title lands on an early downbeat, and the snowball lands on a downbeat. Every card appears
    on a beat, and every quote and big-number card on a downbeat. The moment the snowball turns
    into stars lands on the song's main drop, because the journey's travel times are scaled to
    fit. The video ends on a downbeat about 16 s later. Only a few quiet accents are added, set
    about 16 dB under the song: card chimes, the birth sparkle and the star shimmer.
  - **Built-in score:** `audio.py` synthesizes it (piano, celesta, strings and cello; no samples).
    It is in D major at 72 BPM, and its chord chart comes from the timeline. A music box plays in
    childhood, piano and strings come in as the snowball grows, it turns minor for 1974 and 2008,
    drops to solo piano for Munger, and ends on a cadence under the name card.

## The We Never cut (`output/buffett_snowball.mp4`, 3:05)

The song is the user's 《We Never》 in its "first-pass drop" edit (第一遍炸点版). It is not
committed, for copyright reasons. It runs at 112.80 BPM with a bar of 2.128 s and the first beat
at 0.384 s. Drops land on bars 8 and 48, and the sections are 8 bars long. The video maps onto
the song like this:

| song | video |
|---|---|
| 0:00.4–0:17.4 (intro, 8 bars) | the news → 「人生就像滚雪球」 → the title 「雪球」 on bar 4 |
| **0:17.41, first drop** | the snowball is born (birth sparkle) |
| 0:17–1:38 | the first 50 years at a calm pace: one card every 4 bars, each on a downbeat |
| 1:25.5–1:42.5 (quieter breakdown) | 1974, 至暗时刻 (snowstorm), then the "50 岁时 < 1%" card, 2 bars before the drop |
| **1:42.51, main drop** | 「99% 以上，来自 50 岁之后」 lights up with a flash; the snowball rushes ahead |
| 1:42–2:31 | 2006 donation, 2008 「别人贪婪时，我恐惧」, Munger, 「善良不花一分钱」, the stop |
| **2:33.58, last section** | the snowball turns into stars |
| 2:46.3 / 2:50.6 / 2:54.9 | name card / 「他把一生，活成了复利。」 / 「谢谢您，巴菲特先生。」 |
| 3:05.3 (song ends) | the video ends |

Every card and quote starts on a downbeat, and every hold lasts a whole number of bars (cards 2,
quotes 3). Quote lines appear one per beat. The only added sounds are soft card chimes, the
birth sparkle and the star shimmer, set about 16 dB under the song.

## Build

```bash
./fetch_fonts.sh   # Noto Serif/Sans SC, Barlow Condensed, Cormorant Garamond (SIL OFL), not committed
./build.sh                      # built-in score -> output/buffett_snowball.mp4
BGM=build/song/we_never_first_drop.m4a ./build.sh   # the We Never cut (song file not committed)
DISSOLVE_AT=151.2 BGM=we_never.m4a ./build.sh   # pick the drop yourself (seconds into the song)
AUDIO_ONLY=1 ./build.sh         # remake the soundtrack and remux it, without re-rendering
```

Requirements: Python 3 with numpy, scipy and Pillow, Node with Playwright and Chromium, and ffmpeg.

| file | role |
|---|---|
| `prep.py` | storyboard (events, quotes, net-worth anchors), the ball's hold/travel motion, music-grid snapping → `build/timeline.json` |
| `render/scene.js` | deterministic canvas renderer. `renderFrame(i)` draws frame *i* |
| `render/capture.js` | headless Chromium frame capture piped to ffmpeg |
| `bgm.py` | BGM analysis: tempo, beats, downbeats, drops → anchors in `build/bgm_sync.json` |
| `audio.py` | the song aligned to the video plus quiet accents, or the built-in score → `build/mix.wav` |
| `cover.py` | 16:9 and 3:4 covers from a clean (`CLEAN=1`) frame |
| `build.sh` | parallel render, mux, loudness normalization |

## Facts and sources

The life events come from widely reported biography: Berkshire Hathaway shareholder letters,
Buffett's own accounts, and press coverage. The details of his death and of the 2025–26
succession are as reported by Berkshire's announcement and the press (CNBC, Washington Post,
KETV, Fortune):

- he stepped down as CEO on Dec 31, 2025, with Greg Abel succeeding him;
- he stepped down as chairman on Sep 18, 2026, with his son Howard succeeding him;
- he died peacefully in Omaha on Dec 1, 2026, at 96.

The performance figures (1964–2024: 19.9% vs 10.4% a year; 5,502,284% overall) are from the 2024
shareholder letter. The on-screen net worth is a log interpolation between public estimates
(Forbes and press) and is only illustrative; the video says so in its closing credits.
