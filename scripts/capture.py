#!/usr/bin/env python3
"""Continuously scroll WeChat's front window and capture frames.

Usage:
  python capture.py --duration 7200 --interval 2.2 --scroll -320 --outdir shots
  python capture.py --check --outdir shots          # QA only, no WeChat needed

Scroll sign: negative dy = toward older Moments (required for year-end capture).
If shots/ already has frames, capture resumes numbering (scroll WeChat back to
the last captured view first). Stops early when the feed stops changing
(K identical frames in a row) or when --duration expires.
"""
import argparse
import glob
import json
import os
import re
import sys
import time

FRAME_RE = re.compile(r"f_(\d+)\.png$", re.I)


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


def list_frames(outdir):
    paths = glob.glob(os.path.join(outdir, "f_*.png"))
    indexed = []
    for p in paths:
        m = FRAME_RE.search(os.path.basename(p))
        if m:
            indexed.append((int(m.group(1)), p))
    indexed.sort()
    return indexed


def write_progress(outdir, payload):
    path = os.path.join(outdir, "capture_progress.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)


def inspect_shots(outdir):
    """Build a QA report for captured frames. Writes shots/capture_report.json."""
    from PIL import Image

    indexed = list_frames(outdir)
    issues = []
    warnings = []
    sizes = []
    hashes = []
    missing = []
    if not indexed:
        report = {"ok": False, "frames": 0, "issues": ["没有找到 f_*.png"],
                  "warnings": [], "outdir": outdir}
        _write_report(outdir, report)
        return report

    ids = [i for i, _ in indexed]
    expect = list(range(ids[0], ids[-1] + 1))
    if ids[0] not in (0, 1):
        warnings.append(f"起始序号是 {ids[0]}，常见为 0 或 1")
    have = set(ids)
    missing = [i for i in expect if i not in have]
    if missing:
        issues.append(f"帧序号缺口 {len(missing)} 个，例如 {missing[:8]}")

    prev_hash = None
    dup_pairs = 0
    run = 0
    max_run = 0
    for i, path in indexed:
        try:
            with Image.open(path) as im:
                sizes.append((im.width, im.height))
        except OSError as e:
            issues.append(f"无法读取 {path}: {e}")
            continue
        h = frame_hash(path)
        hashes.append(h)
        if prev_hash is not None and h == prev_hash:
            dup_pairs += 1
            run += 1
            max_run = max(max_run, run)
        else:
            run = 0
        prev_hash = h

    uniq_sizes = sorted(set(sizes))
    if len(uniq_sizes) > 1:
        issues.append(f"窗口尺寸中途变化：{uniq_sizes}")

    log_path = os.path.join(outdir, "frames.jsonl")
    log_n = 0
    log_sizes = []
    first_ts = last_ts = None
    if os.path.exists(log_path):
        with open(log_path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    warnings.append("frames.jsonl 有无法解析的行")
                    continue
                log_n += 1
                win = rec.get("win") or []
                if len(win) >= 4:
                    log_sizes.append((int(win[2]), int(win[3])))
                ts = rec.get("ts")
                if ts is not None:
                    first_ts = first_ts if first_ts is not None else ts
                    last_ts = ts
        if log_n != len(indexed):
            warnings.append(f"frames.jsonl {log_n} 条，截图文件 {len(indexed)} 张")
        if len(set(log_sizes)) > 1:
            issues.append(f"jsonl 记录的窗口尺寸变化：{sorted(set(log_sizes))}")
    else:
        warnings.append("没有 frames.jsonl（手动截图模式可忽略）")

    n = len(indexed)
    dup_ratio = round(dup_pairs / max(1, n - 1), 3)
    if dup_ratio > 0.35:
        warnings.append(f"相邻重复帧比例偏高 ({dup_ratio})，滚动可能没生效")
    if max_run >= 6:
        warnings.append(f"连续相同帧最长 {max_run}，可能已滚到底或卡住")

    report = {
        "ok": not issues,
        "outdir": outdir,
        "frames": n,
        "index_from": ids[0],
        "index_to": ids[-1],
        "missing_indexes": missing,
        "sizes": [list(s) for s in uniq_sizes],
        "duplicate_ratio": dup_ratio,
        "max_identical_run": max_run,
        "log_records": log_n,
        "first_ts": first_ts,
        "last_ts": last_ts,
        "issues": issues,
        "warnings": warnings,
    }
    _write_report(outdir, report)
    return report


def _write_report(outdir, report):
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "capture_report.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    print(f"QA → {path}")
    print(f"  frames={report.get('frames')} ok={report.get('ok')} "
          f"dup_ratio={report.get('duplicate_ratio')}")
    for msg in report.get("issues") or []:
        print("  ISSUE:", msg)
    for msg in report.get("warnings") or []:
        print("  WARN:", msg)


def _resume_state(outdir):
    indexed = list_frames(outdir)
    if not indexed:
        return 0, None, None
    last_i, last_path = indexed[-1]
    last_win = None
    log_path = os.path.join(outdir, "frames.jsonl")
    if os.path.exists(log_path):
        last = None
        with open(log_path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    last = line
        if last:
            try:
                rec = json.loads(last)
                win = rec.get("win") or []
                if len(win) >= 4:
                    last_win = (int(win[2]), int(win[3]))
            except json.JSONDecodeError:
                pass
    return last_i + 1, frame_hash(last_path), last_win


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--duration", type=float, default=7200, help="max seconds")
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
    ap.add_argument("--check", action="store_true",
                    help="only write QA report for existing frames")
    ap.add_argument("--fresh", action="store_true",
                    help="refuse to resume; require an empty outdir")
    ap.add_argument("--allow-resize", action="store_true",
                    help="continue even if window size differs from last session")
    args = ap.parse_args()

    os.makedirs(args.outdir, exist_ok=True)

    if args.check:
        report = inspect_shots(args.outdir)
        sys.exit(0 if report.get("ok") else 1)

    existing = list_frames(args.outdir)
    if args.fresh and existing:
        print("ERROR: --fresh 但 outdir 里已有截图。请先挪走 shots/ 或去掉 --fresh 以续跑。",
              file=sys.stderr)
        sys.exit(2)

    try:
        import wxlib
    except ImportError as e:
        print(f"ERROR: 自动采集需要 macOS 依赖 wxlib / pyobjc：{e}", file=sys.stderr)
        sys.exit(2)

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

    n, last_hash, last_win = _resume_state(args.outdir)
    if n:
        print(f"resume: next frame index {n}（请先把微信滚回上次停下的画面）")
        if last_win and last_win != (win["w"], win["h"]) and not args.allow_resize:
            print(f"ERROR: 窗口尺寸从 {last_win} 变为 {(win['w'], win['h'])}。"
                  "拼接会失败。恢复原窗口大小，或加 --allow-resize。",
                  file=sys.stderr)
            sys.exit(2)

    if not wxlib.activate_wechat():
        print("WARN: could not activate WeChat; continuing anyway")

    cx = win["x"] + win["w"] // 2
    cy = win["y"] + int(win["h"] * 0.6)  # aim below the header area
    first_size = (win["w"], win["h"])

    t0 = time.time()
    stable = 0
    captured = 0
    with open(log_path, "a") as log:
        while True:
            elapsed = time.time() - t0
            if elapsed > args.duration or n >= args.max_frames:
                break
            win = resolve()
            if not win:
                print("window vanished; stopping", file=sys.stderr)
                break
            if (win["w"], win["h"]) != first_size:
                print(f"WARN: window resized to {win['w']}x{win['h']}", file=sys.stderr)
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
            h = frame_hash(path)
            rec = {"frame": path, "ts": round(time.time(), 3),
                   "win": [win["x"], win["y"], win["w"], win["h"]]}
            log.write(json.dumps(rec) + "\n")
            log.flush()
            captured += 1
            write_progress(args.outdir, {
                "next_index": n + 1,
                "captured_this_run": captured,
                "elapsed_s": round(elapsed, 1),
                "last_frame": path,
                "win": rec["win"],
                "ts": rec["ts"],
            })
            print(f"[{int(elapsed):4d}s] frame {n:04d} saved")
            n += 1
            if args.stable_stop:
                if h == last_hash:
                    stable += 1
                    if stable >= args.stable_stop:
                        print("feed appears stable; stopping")
                        break
                else:
                    stable = 0
                last_hash = h
    print(f"done: +{captured} frames, next index {n} in {args.outdir}")
    inspect_shots(args.outdir)


if __name__ == "__main__":
    main()
