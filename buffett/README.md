# 雪球 · 沃伦·巴菲特的一生 (1930–2026)

A 1920×1080 / 60 fps animated tribute, about 4 minutes long. The title comes from Buffett's own line:
「人生就像滚雪球。重要的是，找到很湿的雪，和很长的坡。」

- **One snowball, one life.** A snowball is born on 1930-08-30 and rolls down a long snowy hill,
  one year per 290 px, until it stops on 2026-12-01. Its size follows his (approximate) net worth.
  It includes a cube-root term, so most of the growth happens late in life, as it did. It shrinks
  in the 1974 crash and in 2008–09. Behind it, the trail widens as it grows.
- **A day for a lifetime.** The sky runs from pre-dawn at his birth through morning, noon and a
  golden afternoon, then sunset around Munger's death and night at the end. There are snowstorms
  for 1974 and 2008. A few landmarks appear along the way: decade posts, event flags, and the
  Omaha house of 1958.
- **22 life cards, 2 "big number" cards, a closing card and 6 quotes.** Each quote has the Chinese text, the
  English original and its context. While a card is up, the ball slows to a creep and the HUD
  shows the card's year and age. A life bar at the bottom tracks progress through all 96 years.
- **Opening:** the news (2026-12-01, Omaha, age 96), then the snowball quote, then the title.
  A single snowflake falls through the opening and lands on the spot where the snowball is born.
- **Ending:** the snowball stops, glows, and dissolves into about 1,100 particles. They drift up
  and become stars, standing for the 99% of his wealth pledged to philanthropy. The camera tilts
  up to the night sky for the name card: 1930.8.30 — 2026.12.1, then
  「他把一生，活成了复利。」 and 「谢谢您，巴菲特先生。」
- **Original score.** `audio.py` synthesizes everything in Python: additive piano, celesta,
  strings and cello. There are no samples, so the soundtrack is free to use. It is in D major at
  72 BPM, with one chord per bar on a hand-written chart. The arrangement moves from a music box
  in childhood, to flowing piano arpeggios, strings and cello as the snowball grows. It turns
  minor for 1974 and 2008, and drops to solo piano for Munger. A rising pentatonic shimmer plays
  as the snowball turns into stars, and a final cadence closes on D. Every quote starts on the
  music's half-bar grid, and so does the final stop. Under the quotes the accompaniment gets
  quieter and darker, with a soft swell and a low boom. The ambience is wind, a rolling rumble
  that scales with the ball's speed and size, and a soft chime for each card.

## Build

```bash
./fetch_fonts.sh   # Noto Serif/Sans SC, Barlow Condensed, Cormorant Garamond (SIL OFL), not committed
./build.sh         # -> output/buffett_snowball.mp4
AUDIO_ONLY=1 ./build.sh   # re-synthesize the soundtrack and remux it, without re-rendering
```

Requirements: Python 3 with numpy, scipy and Pillow, Node with Playwright and Chromium, and ffmpeg.

| file | role |
|---|---|
| `prep.py` | storyboard (events, quotes, net-worth anchors), the ball's hold/travel motion, music-grid snapping → `build/timeline.json` |
| `render/scene.js` | deterministic canvas renderer. `renderFrame(i)` draws frame *i* |
| `render/capture.js` | headless Chromium frame capture piped to ffmpeg |
| `audio.py` | original score and sound design, timed from the same timeline → `build/mix.wav` |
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
