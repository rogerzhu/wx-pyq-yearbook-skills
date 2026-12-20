#!/usr/bin/env python3
"""Year-end stats derived from posts.json (no extra capture needed)."""
from collections import Counter
from datetime import date, timedelta


def _d(iso):
    y, m, dd = (int(x) for x in iso.split("-"))
    return date(y, m, dd)


def compute(posts, year=None):
    """Return a dict of yearly stats. Empty posts → empty dict."""
    if not posts:
        return {}
    year = year or int(posts[0]["date"][:4])
    days = sorted({_d(p["date"]) for p in posts})
    by_month = Counter(p["date"][:7] for p in posts)
    months_present = sorted({int(p["date"][5:7]) for p in posts})
    missing_months = [m for m in range(1, 13) if m not in months_present]

    best_s, cur_s = 1, 1
    best_s_end = days[0]
    for a, b in zip(days, days[1:]):
        if (b - a).days == 1:
            cur_s += 1
            if cur_s > best_s:
                best_s = cur_s
                best_s_end = b
        else:
            cur_s = 1
    best_s_start = best_s_end - timedelta(days=best_s - 1)

    best_g = 0
    gap_after = gap_before = ""
    for a, b in zip(days, days[1:]):
        silent = (b - a).days - 1
        if silent > best_g:
            best_g = silent
            gap_after, gap_before = a.isoformat(), b.isoformat()

    with_img = sum(1 for p in posts if p.get("images"))
    total_imgs = sum(len(p.get("images") or []) for p in posts)
    busiest = max(by_month.items(), key=lambda kv: kv[1])
    quietest = min(by_month.items(), key=lambda kv: kv[1])

    return {
        "year": year,
        "total_posts": len(posts),
        "total_images": total_imgs,
        "with_images": with_img,
        "text_only": len(posts) - with_img,
        "active_days": len(days),
        "months": len(months_present),
        "missing_months": missing_months,
        "first_date": days[0].isoformat(),
        "last_date": days[-1].isoformat(),
        "busiest_month": busiest[0],
        "busiest_count": busiest[1],
        "quietest_month": quietest[0],
        "quietest_count": quietest[1],
        "avg_per_active_month": round(len(posts) / max(1, len(months_present)), 1),
        "longest_streak_days": best_s,
        "streak_start": best_s_start.isoformat(),
        "streak_end": best_s_end.isoformat(),
        "longest_gap_days": best_g,
        "gap_after": gap_after,
        "gap_before": gap_before,
        "month_counts": dict(sorted(by_month.items())),
    }


def attach(data):
    """Fill meta.stats on a posts.json-shaped dict. Mutates and returns data."""
    posts = data.get("posts") or []
    year = data.get("meta", {}).get("year")
    stats = compute(posts, year)
    meta = data.setdefault("meta", {})
    if stats:
        meta["year"] = stats["year"]
        meta["total_posts"] = stats["total_posts"]
        meta["total_images"] = stats["total_images"]
        meta["stats"] = stats
    return data
