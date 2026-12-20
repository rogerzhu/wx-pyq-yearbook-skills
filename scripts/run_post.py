#!/usr/bin/env python3
"""后处理一键流水线（转录仍需 Agent / 人工）。

默认：质检截图 → 拼接 → 切块；若已有 raw_*.json 则装配并生成校对页。
四件套需显式 --artifacts（建议先校对 posts.json）。

  python scripts/run_post.py --year 2026
  python scripts/run_post.py --artifacts --skip-video
"""
import argparse
import glob
import subprocess
import sys
from pathlib import Path

PY = sys.executable
SCRIPTS = Path(__file__).resolve().parent


def run(script, *args):
    cmd = [PY, str(SCRIPTS / script), *args]
    print("+", " ".join(cmd))
    subprocess.check_call(cmd)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=None)
    ap.add_argument("--indir", default="shots")
    ap.add_argument("--chunk", type=int, default=1400)
    ap.add_argument("--skip-stitch", action="store_true")
    ap.add_argument("--artifacts", action="store_true",
                    help="在已有 posts.json 时生成四件套")
    ap.add_argument("--skip-video", action="store_true")
    ap.add_argument("--skip-review", action="store_true")
    args = ap.parse_args()

    shots = Path(args.indir)
    frames = sorted(shots.glob("f_*.png")) if shots.exists() else []

    if frames and not args.skip_stitch:
        run("capture.py", "--check", "--outdir", args.indir)
        run("stitch.py", "--indir", args.indir)
        run("stitch.py", "--indir", args.indir, "--chunk", str(args.chunk))
        print(f"chunks → {args.indir}/chunk_*.png  （转录时 file 字段用这些文件名即可）")
    elif not frames:
        print("没有截图帧，跳过拼接")

    raws = sorted(glob.glob("raw_*.json"))
    stitched = shots / "stitched.png"
    if raws and stitched.exists():
        assemble = ["--stitched", str(stitched), "--raw", *raws]
        if args.year:
            assemble += ["--year", str(args.year)]
        run("assemble.py", *assemble)
    elif raws and not stitched.exists():
        print("有 raw_*.json 但缺少", stitched, "—— 先拼接")
    else:
        print("还没有 raw_*.json：请按 SKILL 转录 chunk 后再跑本脚本")

    posts = Path("posts.json")
    if posts.exists() and not args.skip_review:
        run("review.py", "--static")
        print("校对：.venv312/bin/python scripts/review.py   然后浏览器改完再 --artifacts")

    if args.artifacts:
        if not posts.exists():
            print("ERROR: --artifacts 需要 posts.json", file=sys.stderr)
            sys.exit(2)
        run("make_final.py")
        run("make_reel.py")
        run("poster.py")
        if not args.skip_video:
            run("make_video.py")
        print("四件套已写入 out/")
    elif posts.exists():
        print("posts.json 已就绪。校对后执行：python scripts/run_post.py --artifacts")


if __name__ == "__main__":
    main()
