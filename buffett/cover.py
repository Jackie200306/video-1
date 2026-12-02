#!/usr/bin/env python3
"""Cover images (3:4 and 16:9) built from a clean frame of the golden years.

  CLEAN=1 node render/capture.js stills build/cover 10200
  python3 cover.py build/cover/f10200.png
"""
import os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
F = lambda name, size: ImageFont.truetype(os.path.join(HERE, 'fonts', name), size)
SK, SB, SM = 'NotoSerifCJKsc-Black.otf', 'NotoSerifCJKsc-Bold.otf', 'NotoSerifCJKsc-Medium.otf'
BAR = 'BarlowCondensed-SemiBold.ttf'
GOLD, WHITE, SOFT = (255, 222, 160), (255, 255, 255), (232, 236, 246)


def shadowed(base, xy, s, font, fill, anchor='la', blur=14, spacing=0, glow=None):
    layer = Image.new('RGBA', base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    draw_spaced(d, (xy[0], xy[1] + 6), s, font, (0, 0, 0, 170), anchor, spacing)
    base.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur)))
    if glow:
        layer = Image.new('RGBA', base.size, (0, 0, 0, 0))
        draw_spaced(ImageDraw.Draw(layer), xy, s, font, glow, anchor, spacing)
        base.alpha_composite(layer.filter(ImageFilter.GaussianBlur(26)))
    draw_spaced(ImageDraw.Draw(base), xy, s, font, fill, anchor, spacing)


def draw_spaced(d, xy, s, font, fill, anchor, spacing):
    if not spacing:
        d.text(xy, s, font=font, fill=fill, anchor=anchor); return
    w = sum(d.textlength(ch, font=font) for ch in s) + spacing * (len(s) - 1)
    x = xy[0] - (w / 2 if anchor[0] == 'm' else 0)
    for ch in s:
        d.text((x, xy[1]), ch, font=font, fill=fill, anchor='l' + anchor[1])
        x += d.textlength(ch, font=font) + spacing


def veil(img, box, top_a, bot_a, vertical=True):
    x0, y0, x1, y1 = box
    g = Image.new('L', (x1 - x0, y1 - y0))
    for k in range(g.size[1] if vertical else g.size[0]):
        u = k / max(1, (g.size[1] if vertical else g.size[0]) - 1)
        a = int(top_a + (bot_a - top_a) * u)
        if vertical:
            g.paste(a, (0, k, g.size[0], k + 1))
        else:
            g.paste(a, (k, 0, k + 1, g.size[1]))
    dark = Image.new('RGBA', g.size, (6, 10, 28, 255)); dark.putalpha(g)
    img.alpha_composite(dark, (x0, y0))


def landscape(still, out):
    img = still.copy()
    veil(img, (900, 0, 1920, 1080), 0, 150, vertical=False)
    shadowed(img, (1450, 300), '雪球', F(SK, 230), WHITE, 'mm', spacing=40, glow=(170, 200, 255, 150))
    shadowed(img, (1450, 485), '沃伦·巴菲特的一生', F(SB, 66), SOFT, 'mm', spacing=10)
    shadowed(img, (1450, 575), '1930 — 2026', F(BAR, 62), GOLD, 'mm', spacing=8)
    shadowed(img, (1450, 730), '99% 的财富，来自 50 岁之后', F(SB, 54), GOLD, 'mm')
    shadowed(img, (1450, 812), '人生就像滚雪球：很湿的雪，很长的坡', F(SM, 36), SOFT, 'mm')
    img.convert('RGB').save(out, quality=92)


def portrait(still, out):
    W, H = 1080, 1440
    crop = still.crop((200, 0, 200 + 1215, 1080)).resize((1215 * H // 1080, H), Image.LANCZOS)
    img = Image.new('RGBA', (W, H))
    img.alpha_composite(crop, (-(crop.size[0] - W) // 2 + 60, 0))
    veil(img, (0, 0, W, 760), 190, 0)
    shadowed(img, (W // 2, 230), '雪球', F(SK, 250), WHITE, 'mm', spacing=40, glow=(170, 200, 255, 150))
    shadowed(img, (W // 2, 425), '沃伦·巴菲特的一生', F(SB, 70), SOFT, 'mm', spacing=10)
    shadowed(img, (W // 2, 520), '1930 — 2026', F(BAR, 64), GOLD, 'mm', spacing=8)
    shadowed(img, (W // 2, 640), '99% 的财富，来自 50 岁之后', F(SB, 56), GOLD, 'mm')
    img.convert('RGB').save(out, quality=92)


if __name__ == '__main__':
    still = Image.open(sys.argv[1]).convert('RGBA')
    os.makedirs(os.path.join(HERE, 'output'), exist_ok=True)
    landscape(still, os.path.join(HERE, 'output', 'cover_16x9.jpg'))
    portrait(still, os.path.join(HERE, 'output', 'cover_3x4.jpg'))
    print('covers written')
