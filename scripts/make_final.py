#!/usr/bin/env python3
"""叙事式 Markdown 年终总结。

读取 posts.json，输出 out/summary.md。
文案常量（OPENING / MONTH_LINES / INTERLUDES / ENDING）在本文件顶部改写。
HTML 回忆播放见 make_reel.py。
"""
import json
from collections import Counter
from pathlib import Path

import year_stats

MONTH_CN = ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一", "十二"]

# 由 load_posts() 填充
POSTS = None
posts = []
year = None
by_month = Counter()
active_days = 0
with_img = 0
total_imgs = 0
busiest = ("", 0)
stats = {}

OPENING = (
    "【示例文案 · 使用前请按自己的内容改写】\n"
    "三百六十五天，N 条朋友圈，M 张照片。\n"
    "把一年压缩成一次滚动，剩下的不是时间线，而是日子本身。\n"
    "按下播放键，从一月开始，把这一年重放一遍。"
)

MONTH_LINES = {
    1: "以烟花和球声开年。（示例）",
    2: "冬日里试了一颗新镜头。（示例）",
    3: "高能量 month，好久不见的朋友。（示例）",
    4: "院子里的花终于开好了。（示例）",
    5: "从冬泳到夏泳。（示例）",
    6: "小城之旅，夜景很漂亮。（示例）",
    7: "夏夜跑步，山路没有白跑。（示例）",
    8: "暑期 plog 准时出现。（示例）",
    9: "周末邻省之旅，晚霞明亮。（示例）",
    10: "秋天登高，电瓶车逛小城。（示例）",
    11: "新技能 get，新坑踏平。（示例）",
    12: "一切稳定运行，期待明年。（示例）",
}

INTERLUDES = [
    (3, "🎾 运动线",
     "这一年，每项运动都有高光：\n"
     "「自由泳终于能动了」\n"
     "运动从来不只是为了输赢，而是为了证明：你还在场上。"),
    (6, "🧳 旅行线",
     "从古法咖啡到山间泥巴路。\n"
     "plog 从不缺席，世界也从不缺席。"),
]

ENDING = (
    "【示例文案 · 使用前请按自己的内容改写】\n"
    "合上相册。\n"
    "N 条朋友圈，是 N 次「想被记住的一天」。\n"
    "今年谢谢陪伴，明年继续。"
)


def load_posts(path="posts.json"):
    """Load posts.json into module-level stats. Safe to call multiple times."""
    global POSTS, posts, year, by_month, active_days, with_img, total_imgs, busiest, stats
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"找不到 {path.resolve()} —— 请先跑 assemble.py / make_demo.py，"
            "并在项目目录下执行本脚本"
        )
    with open(path, encoding="utf-8") as fh:
        POSTS = json.load(fh)
    posts = POSTS["posts"]
    if not posts:
        raise ValueError(f"{path} 里没有 posts")
    year = POSTS.get("meta", {}).get("year") or int(posts[0]["date"][:4])
    by_month = Counter(p["date"][:7] for p in posts)
    active_days = len({p["date"] for p in posts})
    with_img = sum(1 for p in posts if p["images"])
    total_imgs = sum(len(p["images"]) for p in posts)
    busiest = max(by_month.items(), key=lambda kv: kv[1]) if by_month else ("", 0)
    stats = year_stats.compute(posts, year)
    return POSTS


def ensure_loaded(path="posts.json"):
    if POSTS is None:
        load_posts(path)
    return POSTS


def month_posts(m):
    ensure_loaded()
    return [p for p in posts if int(p["date"][5:7]) == m]


def build_md():
    ensure_loaded()
    Path("out").mkdir(exist_ok=True)
    L = []
    L.append(f"# 我的 {year} · 朋友圈年终总结\n")
    L.append("> " + OPENING.replace("\n", "  \n> ") + "\n")
    L.append("## 年度数据\n")
    L.append(
        f"- 全年 **{len(posts)}** 条朋友圈，**{total_imgs}** 张照片，"
        f"**{active_days}** 个发布日，{len(by_month)} 个月份"
    )
    L.append(f"- 时间跨度：**{stats.get('first_date', '')}** → **{stats.get('last_date', '')}**")
    L.append(f"- 发布最密的月份：**{busiest[0]}**（{busiest[1]} 条）")
    if stats.get("quietest_month") and stats.get("quietest_count") != stats.get("busiest_count"):
        L.append(
            f"- 有发布但最少的月份：**{stats['quietest_month']}**"
            f"（{stats['quietest_count']} 条）；月均 {stats.get('avg_per_active_month')} 条"
        )
    elif stats.get("avg_per_active_month"):
        L.append(f"- 有发布的月份月均 **{stats['avg_per_active_month']}** 条")
    L.append(f"- 带图帖 **{with_img}**，纯文字 **{stats.get('text_only', 0)}**")
    L.append(
        f"- 最长连续发布：**{stats.get('longest_streak_days', 0)}** 天"
        f"（{stats.get('streak_start', '')} ~ {stats.get('streak_end', '')}）"
    )
    gap = stats.get("longest_gap_days") or 0
    if gap:
        L.append(
            f"- 最长空白：**{gap}** 天"
            f"（{stats.get('gap_after', '')} 之后，到 {stats.get('gap_before', '')}）"
        )
    missing = stats.get("missing_months") or []
    if missing:
        L.append("- 未发月份：" + "、".join(f"{m} 月" for m in missing))
    L.append("")
    for after, title, body in INTERLUDES:
        L.append(f"## {title}\n")
        L.append(body + "\n")
    L.append("## 按月回放\n")
    for m in range(1, 13):
        ps = month_posts(m)
        if not ps:
            continue
        L.append(f"### {year} 年 {MONTH_CN[m-1]}月\n")
        L.append(f"{MONTH_LINES[m]}\n")
        for p in ps:
            t = p["text"].replace("\n", " ") or "（纯图片）"
            if len(t) > 66:
                t = t[:66] + "…"
            imgs = f"（{len(p['images'])} 图）" if p["images"] else ""
            L.append(f"- **{p['date']}**　{t}{imgs}")
        L.append("")
    L.append("## 结语\n")
    L.append(ENDING + "\n")
    L.append("## 附：全年完整记录\n")
    for p in posts:
        t = p["text"].replace("\n", " ") or "（纯图片）"
        L.append(f"- **{p['date']}**　{t}")
        for im in p["images"]:
            L.append(f"  ![{p['date']}]({im})")
    Path("out/summary.md").write_text("\n".join(L), encoding="utf-8")
    print("wrote out/summary.md")


if __name__ == "__main__":
    load_posts()
    build_md()
