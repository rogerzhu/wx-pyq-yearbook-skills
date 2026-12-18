#!/usr/bin/env python3
"""Continuously scroll WeChat's front window and capture frames.

Usage:
  python capture.py --duration 1800 --interval 2.2 --scroll -320 --outdir shots

Scroll sign: negative dy = toward older Moments (required for year-end capture).
Stops early when the feed stops changing (K identical frames in a row)
or when --duration expires. Frames are named f_%05d.png; a frames.jsonl
log records timestamp + window bounds per frame.
"""
import argparse
import json
import os
import sys
import time

import wxlib


def frame_hash(path):
    """Cheap perceptual hash: 8x8 grayscale average."""
    from PIL import Image
    im = Image.open(path).convert("L").resize((8, 8))
    px = list(im.getdata())
    avg = sum(px) / len(px)
    bits = 0
    for i, v in enumerate(px):
        if v > avg:
            bits |= 1 << i
    return bits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--duration", type=float, default=600, help="max seconds")
    ap.add_argument("--interval", type=float, default=2.2,
                    help="seconds between scroll+capture steps (≥2 recommended)")
    ap.add_argument("--scroll", type=int, default=-320,
                    help="pixels per step (negative = older Moments)")
    ap.add_argument("--outdir", default="shots")
    ap.add_argument("--stable-stop", type=int, default=6,
                    help="stop after N identical frames in a row (0=never)")
    ap.add_argument("--max-frames", type=int, default=4000)
    ap.add_argument("--win-id", type=int, default=0,
                    help="capture this window id instead of the largest one")
    args = ap.parse_args()

    os.makedirs(args.outdir, exist_ok=True)
    log_path = os.path.join(args.outdir, "frames.jsonl")

    def resolve():
        wins = wxlib.wechat_windows()
        if not wins:
            return None
        if args.win_id:
            for w in wins:
                if w["id"] == args.win_id:
                    return w
            return None
        return wins[0]

    win = resolve()
    if not win:
        print("ERROR: no WeChat window found (is WeChat running & logged in?)",
              file=sys.stderr)
        sys.exit(2)
    print(f"target window: id={win['id']} {win['w']}x{win['h']} @({win['x']},{win['y']}) name={win['name']!r}")
    print(f"scroll={args.scroll} (negative=older Moments), interval={args.interval}s")

    if not wxlib.activate_wechat():
        print("WARN: could not activate WeChat; continuing anyway")

    cx = win["x"] + win["w"] // 2
    cy = win["y"] + int(win["h"] * 0.6)  # aim below the header area

    t0 = time.time()
    n = 0
    stable = 0
    last_hash = None
    with open(log_path, "a") as log:
        while True:
            elapsed = time.time() - t0
            if elapsed > args.duration or n >= args.max_frames:
                break
            # re-resolve window in case it moved/resized
            win = resolve()
            if not win:
                print("window vanished; stopping", file=sys.stderr)
                break
            try:
                wxlib.scroll_at(cx, cy, args.scroll)
            except Exception as e:
                print(f"scroll failed: {e}", file=sys.stderr)
            time.sleep(args.interval)
            try:
                win = resolve()
                if not win:
                    break
                path = os.path.join(args.outdir, f"f_{n:05d}.png")
                wxlib.capture_window(win["id"], path)
            except Exception as e:
                print(f"capture failed: {e}", file=sys.stderr)
                break
            n += 1
            h = frame_hash(path)
            rec = {"frame": path, "ts": round(time.time(), 3),
                   "win": [win["x"], win["y"], win["w"], win["h"]]}
            log.write(json.dumps(rec) + "\n")
            log.flush()
            print(f"[{int(elapsed):4d}s] frame {n:04d} saved")
            if args.stable_stop:
                if h == last_hash:
                    stable += 1
                    if stable >= args.stable_stop:
                        print("feed appears stable; stopping")
                        break
                else:
                    stable = 0
                last_hash = h
    print(f"done: {n} frames in {args.outdir}")


if __name__ == "__main__":
    main()