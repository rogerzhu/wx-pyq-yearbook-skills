#!/usr/bin/env python3
"""Merge transcribed posts + auto-cropped thumbnails into posts.json.

Raw transcript schema (each file is {"posts": [ ... ]}):
  {
    "file": "y26_00.png",   # or chunk_00.png — index used for global y
    "y": 120,               # px from top of that chunk
    "date": "12 18日",      # empty string = continuation of previous post
    "text": "...",
    "n_imgs": 3,
    "n_videos": 0
  }

Posts are driven by the transcript entries themselves:
  * entry with a date  -> new post
  * entry without date -> continuation of previous post (text appended)
  * empty+empty        -> chunk-boundary artifact, skipped
Thumbnails are cropped as content blocks below each post's y position.
"""
import argparse
import json
import os
import re
from datetime import date, datetime

import numpy as np
from PIL import Image

import year_stats

RAW = ["raw_00_09.json", "raw_10_19.json", "raw_20_28.json"]
STITCHED = "shots/stitched.png"
OUTDIR = "out"
CHUNK_H = 1400

MONTH_RE = re.compile(r"(\d{1,2})\s*(\d{1,2})月")
# y26_03.png / y26_3.png / chunk_03.png / chunk_3
CHUNK_IDX_RE = re.compile(r"(?:y\d{2}_|chunk_)(\d+)", re.IGNORECASE)


def chunk_index(file_field):
    """Parse chunk ordinal from transcript 'file' field."""
    m = CHUNK_IDX_RE.search(file_field or "")
    if not m:
        raise ValueError(
            f"无法从 file={file_field!r} 解析 chunk 序号；"
            "请使用 y{{YY}}_{{idx}}.png 或 chunk_{{idx}}.png"
        )
    return int(m.group(1))


def parse_iso(s, year, today):
    if s.strip() == "今天":
        return today.isoformat(), today.month
    m = MONTH_RE.search(s)
    if not m:
        return None
    day, mon = int(m.group(1)), int(m.group(2))
    if day > 31 or mon > 12:
        return None
    return f"{year}-{mon:02d}-{day:02d}", mon


def today_from_frames(log_path="shots/frames.jsonl"):
    """Best-effort: use first capture timestamp as '今天'."""
    try:
        with open(log_path) as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                ts = json.loads(line).get("ts")
                if ts is not None:
                    return datetime.fromtimestamp(ts).date()
    except (OSError, json.JSONDecodeError, TypeError, ValueError, KeyError):
        pass
    return date.today()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=None,
                    help="target year (default: today / frames.jsonl year)")
    ap.add_argument("--today", default=None,
                    help="ISO date for 今天 (default: frames.jsonl ts or system today)")
    ap.add_argument("--raw", nargs="+", default=RAW)
    ap.add_argument("--stitched", default=STITCHED)
    ap.add_argument("--outdir", default=OUTDIR)
    ap.add_argument("--chunk-h", type=int, default=CHUNK_H,
                    help="chunk height in px (must match how chunks were sliced)")
    args = ap.parse_args()

    if args.today:
        today = date.fromisoformat(args.today)
    else:
        today = today_from_frames()
    year = args.year or today.year
    print(f"target year={year}, 今天={today.isoformat()}")

    entries = []
    for f in args.raw:
        with open(f) as fh:
            d = json.load(fh)
        for p in d["posts"]:
            ci = chunk_index(p["file"])
            p["gy"] = ci * args.chunk_h + p["y"]
            entries.append(p)
    entries.sort(key=lambda p: p["gy"])

    # ---- build raw post list (continuations merged) ----
    raw_posts = []
    for e in entries:
        t = e["text"].strip()
        if e["date"].strip():
            raw_posts.append({"date": e["date"], "texts": [t] if t else [],
                              "gy": e["gy"], "n": e["n_imgs"] + e["n_videos"]})
        elif t:
            if raw_posts and e["gy"] - raw_posts[-1]["gy"] < 1500:
                if not raw_posts[-1]["texts"] or \
                        t[:8] != raw_posts[-1]["texts"][-1][:8]:
                    raw_posts[-1]["texts"].append(t)
            # else: orphan continuation, drop
    # ---- dedupe across chunk overlap (same date+text within 1500px) ----
    posts = []
    for p in raw_posts:
        dup = None
        for q in posts:
            if q["date"] == p["date"] and abs(q["gy"] - p["gy"]) < 1500:
                if p["texts"] and (not q["texts"] or
                                   len(p["texts"][0]) >= len(q["texts"][0])):
                    dup = q
                    break
        if dup:
            for t in p["texts"]:
                if not dup["texts"] or t[:8] != dup["texts"][-1][:8]:
                    dup["texts"].append(t)
            dup["gy"] = min(dup["gy"], p["gy"])
        else:
            posts.append(p)
    posts.sort(key=lambda p: p["gy"])

    # ---- year assignment by month order ----
    cur_year, prev_mon = year, None
    kept = []
    for p in posts:
        pd = parse_iso(p["date"], cur_year, today)
        if pd is None:
            continue
        iso, mon = pd
        if prev_mon == 1 and mon == 12 and cur_year == year:
            cur_year = year - 1
        if cur_year != year:
            break
        kept.append({"iso": iso, "p": p})
        prev_mon = mon

    # ---- crop thumbnails per post ----
    im = Image.open(args.stitched).convert("RGB")
    arr = np.asarray(im).astype(np.int16)
    bg = np.median(arr[:, 640:860].reshape(-1, 3), axis=0)
    col = arr[:, 170:420]
    content_frac = (np.abs(col - bg).max(axis=2) > 14).mean(axis=1)

    def blocks_between(a, b):
        out, cur = [], None
        for r in range(max(0, a), min(len(content_frac), b)):
            if content_frac[r] > 0.45:
                cur = r if cur is None else cur
                end = r
            else:
                if cur is not None and end - cur >= 70:
                    out.append((cur, end))
                cur = None
        if cur is not None and end - cur >= 70:
            out.append((cur, end))
        return out

    os.makedirs(f"{args.outdir}/img", exist_ok=True)
    out_posts = []
    for i, kd in enumerate(kept):
        iso, p = kd["iso"], kd["p"]
        nxt = kept[i + 1]["p"]["gy"] if i + 1 < len(kept) \
            else p["gy"] + 1300
        y0 = max(0, p["gy"] - 90)
        y1 = min(im.height, max(nxt - 40, p["gy"] + 200))
        files = []
        for k, (y0b, y1b) in enumerate(blocks_between(y0, y1)):
            path = f"{args.outdir}/img/q{i:03d}_{k:02d}.jpg"
            im.crop((170, y0b - 4, 400, y1b + 4)).save(path, quality=88)
            files.append(f"img/q{i:03d}_{k:02d}.jpg")
        out_posts.append({
            "date": iso,
            "time": "",
            "text": "\n".join(p["texts"]),
            "images": files,
            "likes": 0,
            "comments": [],
        })

    data = {"meta": {"year": year, "total_posts": len(out_posts),
                     "total_images": sum(len(p["images"])
                                        for p in out_posts)},
            "posts": out_posts}
    year_stats.attach(data)
    with open("posts.json", "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"posts: {len(out_posts)}  images: {data['meta']['total_images']}")
    for p in out_posts[:4] + out_posts[-4:]:
        print("  ", p["date"], p["text"][:26].replace("\n", " "),
              len(p["images"]), "imgs")


if __name__ == "__main__":
    main()
