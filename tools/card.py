#!/usr/bin/env python3
"""WORLDORA Instagram card renderer (1080x1350).

Usage:
  python3 tools/card.py weather input.json out.jpg
  python3 tools/card.py news    input.json out.jpg
  python3 tools/card.py horoscope input.json out.jpg

weather JSON:
  {"city": "بيروت", "date_label": "الخميس 17 كانون الأول",
   "temp_max": 14, "temp_min": 10,
   "condition": "rain|cloud|partly|sun|storm|snow",
   "headline": "رذاذ خفيف اليوم...", "subline": "ثم دفء تدريجي حتى 20° الأربعاء",
   "days": [{"name": "الجمعة", "max": 15}, ...]   # up to 6, nearest day first
  }

horoscope JSON:
  {"date_label": "الخميس 17 كانون الأول"}   # optional "title" (default "أبراج اليوم")
  Draws the 12 signs (glyph + name) in a grid; the texts go in the caption.

news JSON:
  {"headline": "...", "label": "لبنان" , "date_label": "الخميس 17 كانون الأول",
   "breaking": true, "summary": "سطر أو سطران اختياريان"}
"""
import json, math, os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "fonts", "Cairo.ttf")
W, H = 1080, 1350
M = 70  # side margin

NAVY_TOP = (10, 18, 38)
NAVY_BOT = (6, 10, 22)
GLOW = (30, 70, 140)
WHITE = (245, 248, 252)
MUTED = (150, 165, 190)
ACCENT = (64, 196, 255)
RED = (214, 32, 40)
TILE = (20, 34, 64)


def font(size, weight="Bold"):
    f = ImageFont.truetype(FONT, size)
    try:
        f.set_variation_by_name(weight)
    except Exception:
        pass
    return f


def ar(draw, xy, text, f, fill, anchor="ra"):
    draw.text(xy, text, font=f, fill=fill, anchor=anchor,
              direction="rtl", language="ar", features=["kern", "liga"])


def ar_len(draw, text, f):
    return draw.textlength(text, font=f, direction="rtl", language="ar")


def wrap(draw, text, f, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if ar_len(draw, t, f) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def background():
    img = Image.new("RGB", (W, H), NAVY_BOT)
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        c = tuple(int(NAVY_TOP[i] * (1 - t) + NAVY_BOT[i] * t) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)
    glow = Image.new("L", (W // 4, H // 4), 0)
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W // 4 * 0.35, H // 4 * 0.12, W // 4 * 1.15, H // 4 * 0.62], fill=150)
    glow = glow.filter(ImageFilter.GaussianBlur(40)).resize((W, H))
    img = Image.composite(Image.new("RGB", (W, H), GLOW), img, glow)
    return img


def header(d, right_title, right_sub):
    f = font(54, "Black")
    d.text((M, 95), "WORLDORA", font=f, fill=WHITE, anchor="lm")
    d.rectangle([M, 150, M + 100, 156], fill=ACCENT)
    ar(d, (W - M, 110), right_title, font(40, "Bold"), ACCENT, "rm")
    ar(d, (W - M, 155), right_sub, font(28, "Regular"), MUTED, "rm")


def footer(d):
    d.line([(M, 1215), (W - M, 1215)], fill=(40, 55, 85), width=2)
    d.text((M, 1283), "worldoraco.com", font=font(32, "Bold"), fill=ACCENT, anchor="lm")
    ar(d, (W - M, 1278), "تابعنا لأخبار لبنان والعالم", font(30, "Regular"), MUTED, "rm")


# ---------- weather icons ----------
def cloud(d, cx, cy, s, fill=(205, 222, 245)):
    d.ellipse([cx - 1.0 * s, cy - 0.35 * s, cx - 0.1 * s, cy + 0.45 * s], fill=fill)
    d.ellipse([cx - 0.55 * s, cy - 0.85 * s, cx + 0.45 * s, cy + 0.15 * s], fill=fill)
    d.ellipse([cx + 0.05 * s, cy - 0.4 * s, cx + 1.0 * s, cy + 0.45 * s], fill=fill)
    d.rounded_rectangle([cx - 1.0 * s, cy - 0.05 * s, cx + 1.0 * s, cy + 0.45 * s],
                        radius=0.22 * s, fill=fill)


def sun(d, cx, cy, r):
    col = (255, 200, 60)
    for k in range(12):
        a = k * math.pi / 6
        d.line([(cx + math.cos(a) * r * 1.35, cy + math.sin(a) * r * 1.35),
                (cx + math.cos(a) * r * 1.75, cy + math.sin(a) * r * 1.75)], fill=col, width=10)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)


def icon(img, cond, cx=300, cy=450):
    big = Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    X, Y, s = cx * 2, cy * 2, 300
    if cond == "sun":
        sun(d, X, Y, 150)
    elif cond == "partly":
        sun(d, X + 120, Y - 130, 110)
        cloud(d, X - 20, Y + 40, s * 0.9)
    else:
        cloud(d, X, Y, s, (170, 185, 210) if cond == "storm" else (205, 222, 245))
        if cond in ("rain", "storm"):
            for i, dx in enumerate((-220, -110, 0, 110)):
                oy = 0 if i % 2 == 0 else 50
                d.line([(X + dx + 20, Y + 180 + oy), (X + dx, Y + 260 + oy)], fill=ACCENT, width=14)
        if cond == "storm":
            d.polygon([(X + 30, Y + 150), (X - 50, Y + 320), (X + 10, Y + 320),
                       (X - 40, Y + 450), (X + 110, Y + 260), (X + 40, Y + 260), (X + 90, Y + 150)],
                      fill=(255, 210, 70))
        if cond == "snow":
            for dx, oy in ((-200, 0), (-70, 60), (60, 0), (190, 60)):
                d.text((X + dx, Y + 230 + oy), "*", font=font(120, "Bold"), fill=WHITE, anchor="mm")
    big = big.resize((W, H), Image.LANCZOS)
    img.paste(big, (0, 0), big)


def render_weather(data, out):
    img = background()
    icon(img, data.get("condition", "cloud"))
    d = ImageDraw.Draw(img)
    header(d, "طقس " + data.get("city", "بيروت"), data["date_label"])
    tf = font(230, "Black")
    d.text((W - M - 120, 520), str(data["temp_max"]), font=tf, fill=WHITE, anchor="rm")
    d.ellipse([W - M - 105, 395, W - M - 30, 470], outline=WHITE, width=20)
    ar(d, (W - M - 20, 640), "الصغرى %s°" % data["temp_min"], font(44, "Bold"), MUTED, "rm")

    y = 800
    for line in wrap(d, data["headline"], font(76, "Black"), W - 2 * M)[:2]:
        ar(d, (W - M, y), line, font(76, "Black"), WHITE, "rm")
        y += 90
    if data.get("subline"):
        ar(d, (W - M, y - 10), data["subline"], font(46, "Bold"), ACCENT, "rm")

    days = data.get("days", [])[:6]
    if days:
        n = len(days)
        gap = 12
        tw = (W - 2 * M - gap * (n - 1)) / n
        for i, day in enumerate(days):
            x1 = W - M - i * (tw + gap)
            x0 = x1 - tw
            d.rounded_rectangle([x0, 960, x1, 1150], radius=22, fill=TILE)
            ar(d, ((x0 + x1) / 2, 1012), day["name"], font(30, "Bold"), MUTED, "mm")
            d.text(((x0 + x1) / 2, 1100), "%s°" % day["max"], font=font(58, "Black"), fill=WHITE, anchor="mm")
    footer(d)
    img.save(out, "JPEG", quality=92)


def render_news(data, out):
    img = background()
    d = ImageDraw.Draw(img)
    header(d, data.get("label", "أخبار"), data.get("date_label", ""))
    y = 300
    if data.get("breaking"):
        bf = font(52, "Black")
        bw = ar_len(d, "عاجل", bf) + 80
        d.rounded_rectangle([W - M - bw, y, W - M, y + 90], radius=14, fill=RED)
        ar(d, (W - M - bw / 2, y + 45), "عاجل", bf, WHITE, "mm")
        y += 150
    else:
        d.rectangle([W - M - 120, y + 30, W - M, y + 38], fill=ACCENT)
        y += 110

    hl = data["headline"]
    for size in (88, 80, 72, 64, 58):
        hf = font(size, "Black")
        lines = wrap(d, hl, hf, W - 2 * M)
        if len(lines) <= 5:
            break
    lh = int(size * 1.35)
    for line in lines[:6]:
        ar(d, (W - M, y), line, hf, WHITE, "ra")
        y += lh

    if data.get("summary"):
        y += 30
        sf = font(40, "Regular")
        for line in wrap(d, data["summary"], sf, W - 2 * M)[:3]:
            if y > 1140:
                break
            ar(d, (W - M, y), line, sf, (200, 212, 232), "ra")
            y += 58
    ar(d, (W - M, 1165), "التفاصيل كاملة: الرابط بالكابشن", font(32, "Bold"), ACCENT, "rm")
    footer(d)
    img.save(out, "JPEG", quality=92)


SIGNS = [("الحمل", "\u2648"), ("الثور", "\u2649"), ("الجوزاء", "\u264A"),
         ("السرطان", "\u264B"), ("الأسد", "\u264C"), ("العذراء", "\u264D"),
         ("الميزان", "\u264E"), ("العقرب", "\u264F"), ("القوس", "\u2650"),
         ("الجدي", "\u2651"), ("الدلو", "\u2652"), ("الحوت", "\u2653")]
GLYPH_FONT = os.path.join(HERE, "fonts", "DejaVuSans.ttf")


def render_horoscope(data, out):
    img = background()
    d = ImageDraw.Draw(img)
    header(d, "أبراج", data.get("date_label", ""))
    ar(d, (W - M, 275), data.get("title", "أبراج اليوم"), font(84, "Black"), WHITE, "rm")
    cols, rows, gap = 3, 4, 18
    top, bottom = 360, 1125
    tw = (W - 2 * M - gap * (cols - 1)) / cols
    th = (bottom - top - gap * (rows - 1)) / rows
    gf = ImageFont.truetype(GLYPH_FONT, 78)
    nf = font(38, "Bold")
    for i, (name, glyph) in enumerate(SIGNS):
        r, c = divmod(i, cols)
        x1 = W - M - c * (tw + gap)
        x0 = x1 - tw
        y0 = top + r * (th + gap)
        d.rounded_rectangle([x0, y0, x1, y0 + th], radius=24, fill=TILE)
        cx = (x0 + x1) / 2
        d.text((cx, y0 + th * 0.40), glyph, font=gf, fill=ACCENT, anchor="mm")
        ar(d, (cx, y0 + th * 0.78), name, nf, WHITE, "mm")
    ar(d, (W - M, 1165), "برجك كامل بالكابشن وعلى worldoraco.com", font(32, "Bold"), ACCENT, "rm")
    footer(d)
    img.save(out, "JPEG", quality=92)


if __name__ == "__main__":
    kind, src, out = sys.argv[1:4]
    with open(src, encoding="utf-8") as fh:
        data = json.load(fh)
    {"weather": render_weather, "news": render_news, "horoscope": render_horoscope}[kind](data, out)
    print(out)
