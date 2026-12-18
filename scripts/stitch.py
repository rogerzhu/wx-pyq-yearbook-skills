#!/usr/bin/env python3
"""Stitch overlapping capture frames into one long image.

The WeChat window has a FIXED header (traffic lights / title / year
selector) that does not scroll. Frames are compared only below the
header; the header height is detected per consecutive pair as the
leading identical prefix (capped).

Usage: python stitch.py --indir shots [--chunk 1400]
"""
import argparse
import glob
import os
import sys

import numpy as np
from PIL import Image


def to_gray_arr(img):
    return np.asarray(img.convert("L"), dtype=np.float32)


def detect_header(a, b, max_h=340, thr=2.0):
    """Leading rows where a and b are identical = fixed header height."""
    k = 0
    while k < max_h:
        if np.mean(np.abs(a[k] - b[k])) >= thr:
            break
        k += 1
    return k


def row_signature(img):
    diff = np.abs(np.diff(img, axis=1))
    return diff.mean(axis=1)


def best_shift(acc, nxt, tol=12.0, k=6):
    """acc, nxt: content-region gray arrays (header already cropped).
    Returns (shift s, pixel_diff). s = how many rows nxt is offset from
    acc (nxt[c] == acc[c+s]). s=0 means no match.

    Coarse-to-fine: pixel diff on a 4x-downscaled image ranks candidates,
    then full-resolution verification with a small refinement window.
    """
    ha, hb = acc.shape[0], nxt.shape[0]
    # overlap o = min(ha-s, hb) >= 40  =>  s <= ha-40 (hb is ~constant)
    hi = ha - 40
    if hi < 40 or hb < 40:
        return 0, None

    def pix_diff(s):
        o = min(ha - s, hb)
        if o < 40:
            return 999.0
        return float(np.mean(np.abs(acc[s:s + o] - nxt[0:o])))

    # coarse pass on 4x-downscaled grayscale
    fac = 4
    a = acc[::fac, ::fac]
    b = nxt[::fac, ::fac]
    hi4 = (ha - 40) // fac
    scores = []
    for s4 in range(10, hi4 + 1):
        o4 = min(a.shape[0] - s4, b.shape[0])
        if o4 < 10:
            continue
        d4 = float(np.mean(np.abs(a[s4:s4 + o4] - b[:o4])))
        scores.append((d4, s4 * fac))
    scores.sort()
    for d4, s in scores[:k]:
        best_s, best_d = None, None
        for s2 in range(s - 8, s + 9):
            if 40 <= s2 <= hi:
                d = pix_diff(s2)
                if best_d is None or d < best_d:
                    best_s, best_d = s2, d
        if best_d is not None and best_d < tol:
            o = min(ha - best_s, hb)
            # guard against false matches on flat/blank strips
            if (row_signature(nxt[0:o]) > 3).mean() < 0.08:
                continue
            return best_s, best_d
    return 0, pix_diff(scores[0][1]) if scores else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--indir", default="shots")
    ap.add_argument("--chunk", type=int, default=0)
    args = ap.parse_args()

    frames = sorted(glob.glob(os.path.join(args.indir, "f_*.png")))
    if not frames:
        print("no frames found", file=sys.stderr)
        sys.exit(1)
    print(f"{len(frames)} frames")

    imgs = [Image.open(f).convert("RGB") for f in frames]
    grays = [to_gray_arr(im) for im in imgs]
    # frame 0's header: compare with frame 1
    hdr0 = detect_header(grays[0], grays[1]) if len(imgs) > 1 else 0
    print(f"frame-0 header detected: {hdr0}px")

    segments = []          # list of (start_frame, Image) accumulations
    cur_rgb = imgs[0].crop((0, hdr0, imgs[0].width, imgs[0].height))
    cur_arr = to_gray_arr(cur_rgb)
    seg_start = 0
    merged = skipped = gaps = 0

    def flush(i):
        nonlocal cur_rgb, cur_arr, seg_start, gaps
        if cur_rgb.height > 0:
            segments.append((seg_start, cur_rgb))
            print(f"segment: frames {seg_start}..{i-1} "
                  f"-> {cur_rgb.width}x{cur_rgb.height}")
        if i >= len(imgs):
            return
        gaps += 1
        hdr = detect_header(grays[i - 1], grays[i])
        cur_rgb = imgs[i].crop((0, hdr, imgs[i].width, imgs[i].height))
        cur_arr = to_gray_arr(cur_rgb)
        seg_start = i

    for i in range(1, len(imgs)):
        if np.array_equal(grays[i], grays[i - 1]):
            skipped += 1
            continue
        hdr = detect_header(grays[i - 1], grays[i])
        nxt_c = grays[i][hdr:]
        if nxt_c.shape[0] <= 40:
            skipped += 1
            continue
        # duplicate-frame check FIRST (scroll didn't advance this step)
        hb = min(cur_arr.shape[0], nxt_c.shape[0])
        d0 = float(np.mean(np.abs(cur_arr[-hb:] - nxt_c[:hb])))
        rich = (row_signature(nxt_c[:hb]) > 3).mean()
        if d0 < 6 and rich > 0.10:
            skipped += 1
            continue
        s, d = best_shift(cur_arr, nxt_c)
        if s == 0:
            print(f"frame {i}: no reliable overlap (d={d}); new segment")
            flush(i)
            continue
        if (acc_o := cur_arr.shape[0] - s) < 0 or acc_o >= nxt_c.shape[0]:
            print(f"frame {i}: bad overlap o={acc_o}; new segment")
            flush(i)
            continue
        strip = imgs[i].crop((0, hdr + acc_o, imgs[i].width, imgs[i].height))
        if strip.height == 0:
            skipped += 1
            continue
        full = Image.new("RGB", (cur_rgb.width, cur_rgb.height + strip.height))
        full.paste(cur_rgb, (0, 0))
        full.paste(strip, (0, cur_rgb.height))
        cur_rgb = full
        cur_arr = np.concatenate([cur_arr, nxt_c[acc_o:]], axis=0)
        merged += 1
    flush(len(imgs))

    # concatenate segments
    total_h = sum(im.height for _, im in segments)
    acc_rgb = Image.new("RGB", (segments[0][1].width, total_h))
    y = 0
    for _, im in segments:
        acc_rgb.paste(im, (0, y))
        y += im.height
    print(f"{len(segments)} segments, {merged} merged, {skipped} skipped, "
          f"{gaps} gaps")

    out = os.path.join(args.indir, "stitched.png")
    acc_rgb.save(out)
    print(f"saved {out} {acc_rgb.width}x{acc_rgb.height} "
          f"(merged={merged} skipped={skipped})")

    if args.chunk > 0:
        ch = args.chunk
        n = 0
        for k in range(0, acc_rgb.height, ch):
            part = acc_rgb.crop((0, k, acc_rgb.width,
                                 min(k + ch, acc_rgb.height)))
            part.save(os.path.join(args.indir, f"chunk_{k // ch:03d}.png"))
            n += 1
        print(f"sliced into {n} chunks of {ch}px")


if __name__ == "__main__":
    main()