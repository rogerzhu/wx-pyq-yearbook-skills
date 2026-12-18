#!/usr/bin/env python3
"""把"回忆播放"做成视频：PIL 逐帧渲染 + imageio-ffmpeg 编码 + 自制暖色配乐。

输出: out/yearbook_silent.mp4 → 混音后 out/yearbook_{year}.mp4
      + out/yearbook_{year}_lite.mp4（约 720p，供发圈）
尺寸 1080x1350 (4:5)，30fps，约 67 秒。
"""
import math
import subprocess
import wave
from pathlib import Path

import imageio
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import make_final as MF
from poster import songti, sans, wrap, sq_tile, EMOJI, ACCENT, INK, MUTED, JADE

W, H = 1080, 1350
FPS = 30
XF = 0.7          # 交叉淡化秒数
BG = (23, 19, 16)
CARD = (32, 26, 22)
CREAM = (242, 233, 220)

SONGTI_BIG = songti(230, True)
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def base_canvas():
    im = Image.new("RGB", (W, H), BG)
    glow = Image.new("L", (W, H), 0)
    gd = ImageDraw.Draw(glow)
    gd.ellipse([-300, -700, W + 300, 500], fill=70)
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    warm = Image.new("RGB", (W, H), (51, 36, 26))
    im = Image.composite(warm, im, glow)
    return im


def text_block(d, y, text, font, fill, maxw=900, lh=None, center=False):
    lh = lh or int(font.size * 1.7)
    for ln in wrap(d, text, font, maxw):
        if center:
            w = d.textlength(ln, font=font)
            d.text(((W - w) / 2, y), ln, font=font, fill=fill)
        else:
            d.text((90, y), ln, font=font, fill=fill)
        y += lh
    return y


def scene_cover():
    im = base_canvas()
    d = ImageDraw.Draw(im)
    yr = str(MF.year)
    w = d.textlength(yr, font=SONGTI_BIG)
    d.text(((W - w) / 2, 260), yr, font=SONGTI_BIG, fill=ACCENT)
    t = "我的朋友圈 · 回忆播放"
    f = songti(64, True)
    w = d.textlength(t, font=f)
    d.text(((W - w) / 2, 560), t, font=f, fill=CREAM)
    text_block(d, 700, "努力做一个有趣又有钱的人，\n实在做不到，光有钱也行。",
               sans(34), MUTED, center=True)
    stats = [(len(MF.posts), "条朋友圈"), (MF.total_imgs, "张照片"),
             (len(MF.by_month), "个月份"), (MF.active_days, "个发布日")]
    for i, (v, k) in enumerate(stats):
        r, c = divmod(i, 2)
        x = 240 + c * 330
        y = 880 + r * 150
        d.text((x, y), str(v), font=songti(76, True), fill=ACCENT)
        d.text((x + 110, y + 34), k, font=sans(30), fill=MUTED)
    d.line([(90, 1210), (W - 90, 1210)], fill=(58, 44, 32), width=2)
    return im


def scene_text(title, body, big=False):
    im = base_canvas()
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([70, 90, W - 70, H - 90], 30, fill=CARD)
    d.rectangle([70, 90, 78, H - 90], fill=ACCENT)
    y = 150
    if title:
        d.text((130, y), EMOJI.sub("", title).strip(),
               font=songti(52, True), fill=ACCENT)
        y += 110
    text_block(d, y, body, sans(33) if not big else sans(36),
               CREAM, maxw=840)
    if big:
        t = f"{MF.year + 1} · 再见"
        w = d.textlength(t, font=songti(110, True))
        d.text(((W - w) / 2, H - 260), t, font=songti(110, True), fill=ACCENT)
    return im


def scene_month(m):
    im = base_canvas()
    d = ImageDraw.Draw(im)
    d.text((90, 80), f"{m:02d}", font=songti(120, True), fill=ACCENT)
    d.text((300, 128), f"{MF.year} 年 {MF.MONTH_CN[m-1]}月",
           font=songti(56, True), fill=CREAM)
    y = text_block(d, 250, MF.MONTH_LINES[m], sans(32), MUTED, maxw=900)
    qs = []
    for p in MF.posts:
        if int(p["date"][5:7]) == m and p["text"].strip():
            t = p["text"].replace("\n", " ").strip()
            if len(t) > 30:
                t = t[:30] + "…"
            qs.append(f"「{t}」")
        if len(qs) >= 2:
            break
    for q in qs:
        y = text_block(d, y + 18, q, sans(29), JADE, maxw=900)
    imgs = []
    for p in MF.posts:
        if int(p["date"][5:7]) == m:
            imgs += [im2 for im2 in p["images"] if im2 != "img/q000_00.jpg"]
    imgs = imgs[:6]
    size, gap = 300, 14
    x0 = (W - (3 * size + 2 * gap)) // 2
    y0 = H - 2 * (size + gap) - 40
    for i, ip in enumerate(imgs):
        r, c = divmod(i, 3)
        tile = sq_tile("out/" + ip, size)
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, size, size], 18, fill=255)
        im.paste(tile, (x0 + c * (size + gap), y0 + r * (size + gap)), mask)
    return im


def build_scenes():
    sc = [(scene_cover(), 4.0)]
    sc.append((scene_text("", MF.OPENING), 4.0))
    inter = {a: (t, b) for a, t, b in MF.INTERLUDES}
    for m in range(1, 13):
        sc.append((scene_month(m), 3.2))
        if m in inter:
            sc.append((scene_text(inter[m][0], inter[m][1]), 4.0))
    sc.append((scene_text("", MF.ENDING, big=True), 5.0))
    return sc


PART = [(np.random.RandomState(i).uniform(0, W), np.random.RandomState(i + 100).uniform(0, H),
         0.8 + np.random.RandomState(i + 200).uniform(0, 1.8),
         0.3 + np.random.RandomState(i + 300).uniform(0, 0.8),
         np.random.RandomState(i + 400).uniform(0, 6.28))
        for i in range(40)]


def particles(img, t):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for x0, y0, r, s, w in PART:
        y = (y0 - s * 45 * t) % (H + 20) - 10
        x = x0 + math.sin(t * 0.35 + w) * 22
        a = int(38 * (0.5 + 0.5 * math.sin(w * 3 + t * 0.7)))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(231, 165, 94, a))
    return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")


def zoom(img, k):
    zw, zh = int(W * k), int(H * k)
    im = img.resize((zw, zh), Image.BILINEAR)
    x0 = (zw - W) // 2
    y0 = (zh - H) // 2
    return im.crop((x0, y0, x0 + W, y0 + H))


def make_audio(total):
    sr = 44100
    n = int(sr * total)
    t = np.linspace(0, total, n, endpoint=False)
    chords = [[261.63, 329.63, 392.00, 493.88],
              [220.00, 261.63, 329.63, 392.00],
              [174.61, 220.00, 261.63, 329.63],
              [196.00, 246.94, 293.66, 329.63]]
    seg = total / 4
    sig = np.zeros(n)
    for ci, ch in enumerate(chords):
        s0, s1 = int(ci * seg * sr), int((ci + 1) * seg * sr)
        tc = t[s0:s1] - t[s0]
        dur = seg
        env = np.minimum(np.minimum(tc / 2.0, (dur - tc) / 2.5), 1.0)
        env = np.clip(env, 0, 1)
        for f in ch:
            sig[s0:s1] += env * (np.sin(2 * np.pi * f * tc) +
                                 0.4 * np.sin(2 * np.pi * f / 2 * tc))
        sig[s0:s1] += 0.6 * env * np.sin(2 * np.pi * ch[0] / 2 * tc)
    sig *= 0.055
    sig *= 1 + 0.08 * np.sin(2 * np.pi * 0.25 * t)
    pcm = (sig * 32767).astype(np.int16)
    stereo = np.column_stack([pcm, pcm])
    with wave.open("out/pad.wav", "wb") as wv:
        wv.setnchannels(2)
        wv.setsampwidth(2)
        wv.setframerate(sr)
        wv.writeframes(stereo.tobytes())
    print("wrote out/pad.wav", total, "s")


def mux(silent, wav, out):
    """Mux silent video + wav → aac mp4 (video stream copied)."""
    subprocess.run(
        [FFMPEG, "-y", "-i", silent, "-i", wav,
         "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest", out],
        check=True, capture_output=True,
    )
    print("wrote", out)


def make_lite(src, out, width=720):
    """Downscale for Moments upload (keep 4:5, CRF for ≤~10MB)."""
    subprocess.run(
        [FFMPEG, "-y", "-i", src,
         "-vf", f"scale={width}:-2",
         "-c:v", "libx264", "-crf", "28", "-preset", "medium",
         "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", out],
        check=True, capture_output=True,
    )
    size_mb = Path(out).stat().st_size / (1024 * 1024)
    print(f"wrote {out} ({size_mb:.1f} MB)")


def main():
    MF.load_posts()
    Path("out").mkdir(exist_ok=True)
    scenes = build_scenes()
    starts = [sum(d for _, d in scenes[:i]) for i in range(len(scenes))]
    total = starts[-1] + scenes[-1][1]
    print(f"timeline: {total:.1f}s, {len(scenes)} scenes, year={MF.year}")
    make_audio(total)
    silent = "out/yearbook_silent.mp4"
    writer = imageio.get_writer(
        silent, fps=FPS, codec="libx264", quality=8,
        pixelformat="yuv420p", macro_block_size=1)
    nf = int(total * FPS)
    for fi in range(nf):
        t = fi / FPS
        si = max(i for i in range(len(scenes)) if starts[i] <= t)
        k = 1 + 0.03 * ((t - starts[si]) / scenes[si][1])
        cur = zoom(scenes[si][0], k)
        if si + 1 < len(scenes) and starts[si + 1] - t < XF:
            a = 1 - (starts[si + 1] - t) / XF
            nxt = zoom(scenes[si + 1][0], 1.03)
            cur = Image.blend(cur, nxt, a)
        cur = particles(cur, t)
        writer.append_data(np.asarray(cur))
        if fi % 300 == 0:
            print(f"  frame {fi}/{nf}")
    writer.close()
    print("wrote", silent)

    final = f"out/yearbook_{MF.year}.mp4"
    lite = f"out/yearbook_{MF.year}_lite.mp4"
    mux(silent, "out/pad.wav", final)
    make_lite(final, lite)


if __name__ == "__main__":
    main()
