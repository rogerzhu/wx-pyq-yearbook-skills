#!/usr/bin/env python3
"""朋友圈可发版本：长图海报 + 九宫格，PIL 渲染，暖纸质感。

输出: out/poster_{year}_long.png, out/grid/g1..g9.png
（只生成文件，不发送——发送动作留给用户自己在朋友圈完成）
"""
import re
from pathlib import Path

EMOJI = re.compile(r"[\U00010000-\U0010ffff☀-➿]")

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import make_final as MF

W = 1080
BG = (246, 240, 228)
INK = (42, 37, 30)
MUTED = (138, 122, 102)
ACCENT = (192, 122, 58)
JADE = (63, 143, 111)
CARD = (255, 250, 240)

SONGTI = "/System/Library/Fonts/Supplemental/Songti.ttc"
SANS = "/System/Library/Fonts/Hiragino Sans GB.ttc"


def songti(size, bold=False):
    for idx in range(10):
        try:
            f = ImageFont.truetype(SONGTI, size, index=idx)
        except Exception:
            continue
        name = f.getname()[1]
        if "SC" in name and (("Bold" in name or "Black" in name) if bold
                             else ("Regular" in name or "Light" in name)):
            return f
    return ImageFont.truetype(SANS, size)


def sans(size, bold=False):
    return ImageFont.truetype(SANS, size, index=2 if bold else 0)


def wrap(draw, text, font, maxw):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for ch in para:
            if draw.textlength(cur + ch, font=font) <= maxw:
                cur += ch
            else:
                lines.append(cur)
                cur = ch
        lines.append(cur)
    return lines


def sq_tile(path, size):
    im = Image.open(path).convert("RGB")
    s = min(im.size)
    x0 = (im.width - s) // 2
    y0 = (im.height - s) // 2
    im = im.crop((x0, y0, x0 + s, y0 + s)).resize((size, size), Image.LANCZOS)
    return im


def paste_round(base, img, x, y, size, r=18, shadow=True):
    if shadow:
        sh = Image.new("RGBA", (size + 24, size + 24), (0, 0, 0, 0))
        d = ImageDraw.Draw(sh)
        d.rounded_rectangle([12, 16, 12 + size, 16 + size], r, fill=(60, 40, 20, 60))
        sh = sh.filter(ImageFilter.GaussianBlur(6))
        base.paste(sh, (x - 12, y - 8), sh)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size, size], r, fill=255)
    base.paste(img, (x, y), mask)


def center_text(d, y, text, font, fill, spacing=0):
    if spacing:
        total = sum(d.textlength(c, font=font) + spacing for c in text) - spacing
        x = (W - total) / 2
        for c in text:
            d.text((x, y), c, font=font, fill=fill)
            x += d.textlength(c, font=font) + spacing
    else:
        w = d.textlength(text, font=font)
        d.text(((W - w) / 2, y), text, font=font, fill=fill)


def month_imgs(m, cap=9, skip=("img/q000_00.jpg",)):
    MF.ensure_loaded()
    out = []
    for p in MF.posts:
        if int(p["date"][5:7]) == m:
            out += [im for im in p["images"] if im not in skip]
    if len(out) > cap:
        stride = len(out) / cap
        out = [out[int(i * stride)] for i in range(cap)]
    return out


def month_quotes(m, n=1):
    MF.ensure_loaded()
    qs = []
    for p in MF.posts:
        if int(p["date"][5:7]) == m and p["text"].strip():
            t = p["text"].replace("\n", " ").strip()
            if len(t) > 34:
                t = t[:34] + "…"
            qs.append(f"「{t}」")
        if len(qs) >= n:
            break
    return qs


# ------------------------------------------------------------------ 长图
def build_long():
    MF.ensure_loaded()
    yr = MF.year
    sections = []          # (height, draw_fn)
    # ---- 封面
    def cover(d, h, yr=yr):
        center_text(d, 150, "MY MOMENTS · YEAR END", sans(30), MUTED, spacing=6)
        center_text(d, 240, str(yr), songti(300, True), ACCENT)
        center_text(d, 640, "我的朋友圈 · 年终回忆", songti(64, True), INK, spacing=4)
        center_text(d, 760, "努力做一个有趣又有钱的人，", sans(32), MUTED)
        center_text(d, 810, "实在做不到，光有钱也行。", sans(32), MUTED)
        stats = [(len(MF.posts), "条朋友圈"), (MF.total_imgs, "张照片"),
                 (len(MF.by_month), "个月份"), (MF.active_days, "个发布日")]
        x = 150
        for v, k in stats:
            d.text((x, 950), str(v), font=songti(76, True), fill=INK)
            d.text((x, 1060), k, font=sans(28), fill=MUTED)
            x += 210
        d.line([(90, 1188), (W - 90, 1188)], fill=(220, 205, 180), width=2)
        extra = []
        st = MF.stats or {}
        if st.get("longest_streak_days"):
            extra.append(f"连续发布最长 {st['longest_streak_days']} 天")
        if st.get("longest_gap_days"):
            extra.append(f"最长空白 {st['longest_gap_days']} 天")
        if extra:
            center_text(d, 1210, "  ·  ".join(extra), sans(26), MUTED)
    sections.append((1300, cover))

    # ---- 月份
    for m in range(1, 13):
        imgs = month_imgs(m, cap=6)
        quotes = month_quotes(m)
        line = MF.MONTH_LINES[m]

        def month(d, h, m=m, imgs=imgs, quotes=quotes, line=line):
            d.text((90, 90), f"{m:02d}", font=songti(96, True), fill=ACCENT)
            d.text((280, 118), f"{MF.MONTH_CN[m-1]}月", font=songti(52, True), fill=INK)
            for i, ln in enumerate(wrap(d, line, sans(30), 900)):
                d.text((90, 250 + i * 46), ln, font=sans(30), fill=MUTED)
            size, gap = 292, 12
            x0 = (W - (3 * size + 2 * gap)) // 2
            rows = (min(len(imgs), 6) + 2) // 3
            for i, im in enumerate(imgs[:6]):
                r, c = divmod(i, 3)
                paste_round(d._image, sq_tile("out/" + im, size),
                            x0 + c * (size + gap), 380 + r * (size + gap), size)
            yq = 380 + rows * (size + gap) + 26
            if quotes:
                for i, ln in enumerate(wrap(d, quotes[0], sans(28), 900)):
                    d.text((90, yq + i * 42), ln, font=sans(28), fill=JADE)
        sections.append((1080, month))

    # ---- 主题卡
    for after, title, body in MF.INTERLUDES:
        title = EMOJI.sub("", title).strip()
        def card(d, h, title=title, body=body):
            d.rounded_rectangle([70, 70, W - 70, h - 70], 28, fill=CARD)
            d.rectangle([70, 70, 78, h - 70], fill=ACCENT)
            d.text((130, 120), title, font=songti(48, True), fill=ACCENT)
            y = 220
            for ln in wrap(d, body, sans(30), 800):
                d.text((130, y), ln, font=sans(30), fill=INK)
                y += 52
        sections.append((max(620, 240 + 52 * (body.count("\n") + 3)), card))

    # ---- 结语
    def ending(d, h, yr=yr):
        y = 140
        for ln in MF.ENDING.split("\n"):
            center_text(d, y, ln, sans(34), INK)
            y += 66
        y += 40
        center_text(d, y, f"{yr + 1} · 再见", songti(110, True), ACCENT, spacing=6)
        center_text(d, y + 180, f"我的 {yr} 朋友圈 · 自动回忆播放", sans(26), MUTED)
    sections.append((900, ending))

    H = sum(h for h, _ in sections)
    img = Image.new("RGB", (W, H), BG)
    y = 0
    for h, fn in sections:
        sub = Image.new("RGB", (W, h), BG)
        fn(ImageDraw.Draw(sub), h)
        img.paste(sub, (0, y))
        y += h
    Path("out").mkdir(exist_ok=True)
    out = f"out/poster_{yr}_long.png"
    img.save(out)
    print("wrote", out, img.size)


# ------------------------------------------------------------------ 九宫格
def build_grid():
    MF.ensure_loaded()
    yr = MF.year
    out_dir = Path("out/grid")
    out_dir.mkdir(parents=True, exist_ok=True)
    files = []

    def new():
        im = Image.new("RGB", (W, W), BG)
        return im, ImageDraw.Draw(im)

    def save(im, name):
        p = out_dir / name
        im.save(p)
        files.append(p)

    # g1 封面
    im, d = new()
    center_text(d, 170, "MY MOMENTS · YEAR END", sans(30), MUTED, spacing=6)
    center_text(d, 250, str(yr), songti(330, True), ACCENT)
    center_text(d, 640, "我的朋友圈 · 年终回忆", songti(58, True), INK, spacing=4)
    stats = [(len(MF.posts), "条朋友圈"), (MF.total_imgs, "张照片"),
             (len(MF.by_month), "个月份"), (MF.active_days, "个发布日")]
    for i, (v, k) in enumerate(stats):
        r, c = divmod(i, 2)
        x = 250 + c * 340
        d.text((x, 780 + r * 130), f"{v}  {k}", font=sans(34), fill=MUTED)
    st = MF.stats or {}
    extra = []
    if st.get("longest_streak_days"):
        extra.append(f"连续 {st['longest_streak_days']} 天")
    if st.get("text_only") is not None:
        extra.append(f"纯文字 {st['text_only']} 条")
    if extra:
        center_text(d, 990, " · ".join(extra), sans(26), MUTED)
    center_text(d, 1030, "滑动查看 8 张 →", sans(26), MUTED)
    save(im, "g1.png")

    # g2-g5 主题
    for gi, (after, title, body) in enumerate(MF.INTERLUDES):
        im, d = new()
        d.text((90, 120), EMOJI.sub("", title).strip(),
               font=songti(64, True), fill=ACCENT)
        d.line([(90, 230), (400, 230)], fill=ACCENT, width=3)
        y = 300
        for ln in wrap(d, body, sans(34), 900):
            d.text((90, y), ln, font=sans(34), fill=INK)
            y += 62
        save(im, f"g{2 + gi}.png")

    # g6-g8 季节拼图
    seasons = [("春 · 三 — 五月", (3, 4, 5)), ("夏 · 六 — 八月", (6, 7, 8)),
               ("秋冬 · 九 — 十二月", (9, 10, 11, 12))]
    for gi, (name, months) in enumerate(seasons):
        im, d = new()
        d.text((90, 90), name, font=songti(56, True), fill=INK)
        imgs = []
        for m in months:
            imgs += month_imgs(m, cap=2)
        imgs = imgs[:6]
        size, gap = 292, 12
        x0 = (W - (3 * size + 2 * gap)) // 2
        for i, im_path in enumerate(imgs[:9]):
            r, c = divmod(i, 3)
            paste_round(im, sq_tile("out/" + im_path, size),
                        x0 + c * (size + gap), 240 + r * (size + gap), size)
        save(im, f"g{6 + gi}.png")

    # g9 结语
    im, d = new()
    y = 200
    for ln in MF.ENDING.split("\n"):
        center_text(d, y, ln, sans(32), INK)
        y += 60
    center_text(d, y + 60, f"{yr + 1} · 再见", songti(120, True), ACCENT, spacing=6)
    save(im, "g9.png")
    print("wrote out/grid:", [f.name for f in files])


if __name__ == "__main__":
    MF.load_posts()
    build_long()
    build_grid()