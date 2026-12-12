"""성구 한 건을 4:5 세로 '말씀 카드' 이미지(JPEG bytes)로 그린다."""

import io
import math
import os
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1350
MARGIN = 84
TEXT_W = W - MARGIN * 2
WEEKDAYS = "월화수목금토일"

SEASONS = {
    "winter": {"top": (12, 82, 74), "bottom": (44, 138, 102), "hill": (218, 238, 226), "tree": (12, 64, 52)},
    "spring": {"top": (24, 92, 72), "bottom": (98, 172, 112), "hill": (238, 246, 224), "tree": (28, 82, 50)},
    "summer": {"top": (8, 68, 96), "bottom": (30, 140, 138), "hill": (196, 236, 208), "tree": (10, 66, 52)},
    "autumn": {"top": (86, 40, 22), "bottom": (176, 96, 38), "hill": (238, 214, 170), "tree": (68, 34, 16)},
}
LEAF_COLORS = [(240, 140, 40), (214, 72, 36), (248, 196, 60), (190, 92, 28)]
PETAL_COLORS = [(255, 204, 220), (255, 226, 234), (250, 176, 202)]
CANOPY = {
    "spring": [(246, 176, 200), (255, 214, 226), (120, 190, 120)],
    "summer": [(44, 146, 90), (30, 118, 78), (70, 168, 104)],
    "autumn": [(226, 120, 40), (200, 70, 34), (240, 176, 56)],
}


def season_for(day):
    if day.month in (3, 4, 5):
        return "spring"
    if day.month in (6, 7, 8):
        return "summer"
    if day.month in (9, 10, 11):
        return "autumn"
    return "winter"


GOLD = (244, 200, 92)

BOLD_FONTS = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    r"C:\Windows\Fonts\NanumBarunGothicBold.ttf",
    r"C:\Windows\Fonts\malgunbd.ttf",
]
REGULAR_FONTS = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    r"C:\Windows\Fonts\NanumBarunGothic.ttf",
    r"C:\Windows\Fonts\malgun.ttf",
]


def _font_path(env_name, candidates):
    override = os.environ.get(env_name)
    for path in ([override] if override else []) + candidates:
        if path and Path(path).exists():
            return path
    raise FileNotFoundError(
        "한글 폰트를 찾지 못했습니다. fonts-noto-cjk 를 설치하거나 "
        f"{env_name} 환경변수에 폰트 파일 경로를 지정하세요."
    )


def _font(path, size):
    return ImageFont.truetype(path, size)


def _wrap(draw, text, font, max_width):
    lines = []
    for paragraph in text.split("\n"):
        words = paragraph.split(" ")
        line = ""
        for word in words:
            trial = f"{line} {word}".strip()
            if draw.textlength(trial, font=font) <= max_width:
                line = trial
                continue
            if line:
                lines.append(line)
            while draw.textlength(word, font=font) > max_width:
                cut = len(word)
                while cut > 1 and draw.textlength(word[:cut], font=font) > max_width:
                    cut -= 1
                lines.append(word[:cut])
                word = word[cut:]
            line = word
        lines.append(line)
    return lines


def _lens(cx, cy, length, width, angle, power=0.8):
    pts = []
    n = 12
    for sign in (-1, 1):
        for k in range(n + 1):
            u = -1 + 2 * (k if sign == -1 else n - k) / n
            pts.append((u * length / 2, sign * width * (1 - u * u) ** power))
    c, s_ = math.cos(angle), math.sin(angle)
    return [(cx + x * c - y * s_, cy + x * s_ + y * c) for x, y in pts]


def _scatter(layer, rng, season, count):
    d = ImageDraw.Draw(layer)
    for _ in range(count):
        x, y = rng.randint(0, W), rng.randint(0, 1120)
        faint = 280 < y < 1000
        ang = rng.uniform(0, math.pi)
        if season == "winter":
            r = rng.choice([2, 2, 3, 3, 4, 6])
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, rng.randint(30, 80) if faint else rng.randint(70, 190)))
        elif season == "spring":
            color = rng.choice(PETAL_COLORS)
            d.polygon(_lens(x, y, rng.randint(18, 28), rng.randint(7, 11), ang, 0.5), fill=color + ((rng.randint(60, 110) if faint else rng.randint(150, 235)),))
        elif season == "autumn":
            color = rng.choice(LEAF_COLORS)
            d.polygon(_lens(x, y, rng.randint(30, 46), rng.randint(10, 16), ang, 0.9), fill=color + ((rng.randint(60, 110) if faint else rng.randint(160, 240)),))
        else:
            r = rng.choice([2, 3, 3, 4])
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 244, 190, rng.randint(50, 100) if faint else rng.randint(110, 220)))


def _tree(gd, rng, season, tx, base, scale, palette):
    if season == "winter":
        for tier in range(3):
            tw = (64 - tier * 14) * scale
            ty = base - tier * 46 * scale
            gd.polygon([(tx, ty - 62 * scale), (tx - tw, ty), (tx + tw, ty)], fill=palette["tree"] + (120,))
            gd.polygon([(tx, ty - 62 * scale), (tx - tw * 0.45, ty - 28 * scale), (tx + tw * 0.45, ty - 28 * scale)], fill=(255, 255, 255, 90))
        return
    gd.rectangle([tx - 7 * scale, base - 90 * scale, tx + 7 * scale, base], fill=palette["tree"] + (150,))
    for _ in range(4):
        cx = tx + rng.uniform(-38, 38) * scale
        cy = base - 120 * scale + rng.uniform(-30, 20) * scale
        r = rng.uniform(34, 54) * scale
        gd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=rng.choice(CANOPY[season]) + (140,))


def _background(palette, season, seed):
    rng = random.Random(seed)
    top, bottom = palette["top"], palette["bottom"]
    img = Image.new("RGB", (W, H))
    px = ImageDraw.Draw(img)
    for y in range(H):
        t = y / (H - 1)
        px.line([(0, y), (W, y)], fill=tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    img = img.convert("RGBA")

    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    if season == "summer":
        for r in range(320, 30, -18):
            gd.ellipse([W - 170 - r, 170 - r, W - 170 + r, 170 + r], fill=(255, 238, 170, 6 + (320 - r) // 14))
    for _ in range(26):
        x, y, r = rng.randint(0, W), rng.randint(0, 900), rng.randint(18, 60)
        gd.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, rng.randint(14, 34)))
    glow = glow.filter(ImageFilter.GaussianBlur(14))
    img = Image.alpha_composite(img, glow)

    particles = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    _scatter(particles, rng, season, 170 if season in ("winter", "summer") else 70)
    if season == "winter":
        sd = ImageDraw.Draw(particles)
        for _ in range(9):
            cx, cy, r = rng.randint(40, W - 40), rng.choice([rng.randint(60, 250), rng.randint(1000, 1100)]), rng.randint(16, 30)
            a = rng.randint(80, 150)
            for k in range(3):
                ang = math.pi * k / 3
                dx, dy = math.cos(ang) * r, math.sin(ang) * r
                sd.line([(cx - dx, cy - dy), (cx + dx, cy + dy)], fill=(255, 255, 255, a), width=3)
    img = Image.alpha_composite(img, particles)

    ground = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(ground)
    for _ in range(7):
        _tree(gd, rng, season, rng.randint(30, W - 30), rng.randint(1165, 1215), rng.uniform(0.5, 0.85), palette)
    for layer, (base, amp, alpha) in enumerate([(1190, 26, 170), (1235, 22, 235)]):
        phase = rng.uniform(0, 6.28)
        pts = [(x, base + amp * math.sin(x / 150 + phase + layer)) for x in range(0, W + 12, 12)]
        gd.polygon(pts + [(W, H), (0, H)], fill=palette["hill"] + (alpha,))
    img = Image.alpha_composite(img, ground)
    return img


def _pill(draw, xy, text, font, fill, ink):
    x, y = xy
    pad_x, pad_y = 30, 14
    box = draw.textbbox((0, 0), text, font=font)
    w, h = box[2] - box[0], box[3] - box[1]
    right, bottom = x + w + pad_x * 2, y + h + pad_y * 2
    draw.rounded_rectangle([x, y, right, bottom], radius=(bottom - y) // 2, fill=fill)
    draw.text((x + pad_x - box[0], y + pad_y - box[1]), text, font=font, fill=ink)
    return right, bottom


def _fit_quote(draw, text, regular, budget):
    for size in range(38, 27, -2):
        font = _font(regular, size)
        lines = _wrap(draw, text, font, TEXT_W)
        if len(lines) * round(size * 1.55) <= budget:
            return font, lines, False
    size = 28
    font = _font(regular, size)
    max_lines = max(1, budget // round(size * 1.55))
    lines = _wrap(draw, text, font, TEXT_W)
    kept = " ".join(lines[:max_lines])
    cut = max(kept.rfind(mark) for mark in (".", "?", "!"))
    if cut > len(kept) * 0.5:
        kept = kept[: cut + 1]
    lines = _wrap(draw, kept.rstrip() + " …", font, TEXT_W)[:max_lines]
    return font, lines, True


def render_card(verse, today, index, total, season=None):
    """verse: {'title','content','quote'}. (JPEG bytes, 어록이 잘렸는지) 를 돌려준다."""
    bold = _font_path("CARD_FONT_BOLD", BOLD_FONTS)
    regular = _font_path("CARD_FONT_REGULAR", REGULAR_FONTS)
    season = season or season_for(today)
    palette = SEASONS[season]
    img = _background(palette, season, seed=today.toordinal())
    draw = ImageDraw.Draw(img)

    f_tag, f_small, f_ref = _font(bold, 30), _font(regular, 30), _font(bold, 38)
    _pill(draw, (MARGIN, 80), "오늘의 암송 성구", f_tag, (255, 255, 255, 255), palette["top"])
    counter = f"{index + 1} / {total}"
    draw.text((W - MARGIN, 96), counter, font=f_small, fill=(255, 255, 255, 170), anchor="ra")

    quote = verse["quote"]
    bar_h, gap_bar, gap_ref, ref_h = 6, 30, 34, 66
    quote_extra = 44 + 36 + 14 if quote else 0
    area = 800 - (bar_h + gap_bar + gap_ref + ref_h + quote_extra)
    verse_budget = area * 0.45 if quote else area

    v_size = 40
    for size in range(72, 39, -2):
        lines = _wrap(draw, verse["content"], _font(bold, size), TEXT_W)
        if len(lines) * round(size * 1.38) <= verse_budget:
            v_size = size
            break
    f_verse = _font(bold, v_size)
    v_lines = _wrap(draw, verse["content"], f_verse, TEXT_W)
    v_lh = round(v_size * 1.38)
    verse_h = len(v_lines) * v_lh

    q_font, q_lines, truncated = None, [], False
    if quote:
        q_font, q_lines, truncated = _fit_quote(draw, quote, regular, area - verse_h)
        q_lh = round(q_font.size * 1.55)
    quote_h = len(q_lines) * q_lh if quote else 0

    block_h = bar_h + gap_bar + verse_h + (quote_extra + quote_h if quote else 0) + gap_ref + ref_h
    y = max(230, 230 + (800 - block_h) // 2)

    draw.rectangle([MARGIN, y, MARGIN + 76, y + bar_h], fill=GOLD)
    y += bar_h + gap_bar
    _pill(draw, (MARGIN, y), verse["title"], f_ref, (255, 255, 255, 255), palette["top"])
    y += ref_h + gap_ref
    for line in v_lines:
        draw.text((MARGIN, y), line, font=f_verse, fill=(255, 255, 255, 255))
        y += v_lh
    if quote:
        y += 44
        draw.text((MARGIN, y), "생명의 어록", font=_font(bold, 28), fill=GOLD)
        y += 36 + 14
        for line in q_lines:
            draw.text((MARGIN, y), line, font=q_font, fill=(236, 246, 242, 235))
            y += q_lh

    date_text = f"{today.year}.{today.month:02d}.{today.day:02d} ({WEEKDAYS[today.weekday()]})"
    draw.text((MARGIN, H - 52), date_text, font=f_small, fill=palette["tree"], anchor="ls")

    out = io.BytesIO()
    img.convert("RGB").save(out, format="JPEG", quality=93, subsampling=0)
    return out.getvalue(), truncated
