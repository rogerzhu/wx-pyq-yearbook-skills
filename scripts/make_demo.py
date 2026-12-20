#!/usr/bin/env python3
"""生成 demo 数据：示例 posts.json + 抽象色块缩略图，供 README 预览与管线自检。
在项目目录下运行：python scripts/make_demo.py  （之后可跑四件套）"""
import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import year_stats

random.seed(42)
WARM = [(231, 165, 94), (143, 214, 176), (242, 233, 220),
        (168, 151, 127), (201, 183, 149)]
TEXTS = ["天气好，出门走走。", "新技能 get。", "院子里的花开了。",
         "在路上。", "睡个好觉。", "一杯咖啡。", "完成徒步。", "新镜头试拍。"]
posts = []
k = 0
for m, d in [(1, 10), (1, 28), (2, 14), (2, 25), (3, 8), (3, 20),
             (4, 12), (4, 26), (5, 6), (5, 18), (6, 2), (6, 16)]:
    for _ in range(2):
        k += 1
        imgs = []
        for t in range(random.randint(0, 3)):
            fn = f"img/q{k:03d}_{t:02d}.jpg"
            Path("out", fn).parent.mkdir(parents=True, exist_ok=True)
            im = Image.new("RGB", (300, 300), WARM[(k + t) % 5])
            dr = ImageDraw.Draw(im)
            for _ in range(6):
                c = WARM[random.randint(0, 4)]
                x0, y0 = random.randint(0, 300), random.randint(0, 300)
                r = random.randint(30, 90)
                dr.ellipse([x0 - r, y0 - r, x0 + r, y0 + r], fill=c)
            im.save(Path('out', fn), quality=85)
            imgs.append(fn)
        posts.append({"date": f"2026-{m:02d}-{d:02d}", "time": "12:00",
                      "text": TEXTS[k % 8], "images": imgs,
                      "likes": 0, "comments": []})
data = {"meta": {"year": 2026, "total_posts": len(posts),
                 "total_images": sum(len(p["images"]) for p in posts)},
        "posts": posts}
year_stats.attach(data)
Path("posts.json").write_text(json.dumps(data, ensure_ascii=False, indent=1))
print("demo posts:", len(posts))
