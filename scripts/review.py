#!/usr/bin/env python3
"""本地校对 posts.json：浏览缩略图、改正文/日期、删废帖，写回文件。

  python scripts/review.py              # 生成 out/review.html 并在 127.0.0.1:8765 提供服务
  python scripts/review.py --static     # 只生成 HTML，保存时下载 posts.json
"""
import argparse
import json
import sys
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import year_stats

ROOT = Path(".").resolve()
POSTS_PATH = Path("posts.json")
HTML_PATH = Path("out/review.html")
PORT = 8765

PAGE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>校对 posts.json</title>
<style>
:root{--bg:#171310;--card:#201a16;--line:#35281e;--ink:#f2e9dc;--muted:#a8977f;--acc:#e7a55e;--bad:#c45c4a}
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,"PingFang SC",sans-serif;background:var(--bg);color:var(--ink)}
header{position:sticky;top:0;z-index:2;background:rgba(23,19,16,.94);border-bottom:1px solid var(--line);
  padding:14px 20px;display:flex;gap:12px;flex-wrap:wrap;align-items:center}
h1{font-size:18px;margin:0;font-weight:600}
.muted{color:var(--muted);font-size:13px}
button{background:var(--acc);color:#241505;border:0;border-radius:999px;padding:8px 16px;font-weight:700;cursor:pointer}
button.ghost{background:transparent;color:var(--muted);border:1px solid var(--line)}
button.danger{background:transparent;color:var(--bad);border:1px solid #5a3028}
input,textarea,select{background:#16120f;color:var(--ink);border:1px solid var(--line);border-radius:10px;padding:8px 10px}
main{max-width:920px;margin:0 auto;padding:18px 16px 80px}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px 16px 12px;margin:12px 0}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:8px}
.idx{color:var(--acc);font-variant-numeric:tabular-nums;min-width:3em}
textarea{width:100%;min-height:72px;resize:vertical;line-height:1.6}
.imgs{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
.imgs img{width:88px;height:88px;object-fit:cover;border-radius:10px;background:#111}
.warn{color:var(--bad);font-size:12px}
#status{min-width:8em}
</style>
</head>
<body>
<header>
  <h1>校对朋友圈转录</h1>
  <span class="muted" id="meta"></span>
  <select id="month"><option value="">全部月份</option></select>
  <input id="q" placeholder="搜索正文…" style="min-width:160px">
  <button id="save">保存</button>
  <button class="ghost" id="reload">重新加载</button>
  <span class="muted" id="status"></span>
</header>
<main id="list"></main>
<script>
const STATIC = __STATIC__;
let data = {meta:{}, posts:[]};

function $(id){return document.getElementById(id)}
function setStatus(t){$("status").textContent=t}

async function load(){
  if(STATIC){
    data = window.EMBEDDED;
  }else{
    const r = await fetch("/api/posts");
    if(!r.ok){setStatus("读 posts.json 失败");return}
    data = await r.json();
  }
  const months=[...new Set((data.posts||[]).map(p=>p.date.slice(0,7)))];
  $("month").innerHTML = '<option value="">全部月份</option>' +
    months.map(m=>`<option value="${m}">${m}</option>`).join("");
  render();
}

function render(){
  const m=$("month").value, q=$("q").value.trim();
  const posts=data.posts||[];
  $("meta").textContent = `${posts.length} 条 · ${(data.meta&&data.meta.year)||""}`;
  const box=$("list"); box.innerHTML="";
  posts.forEach((p,i)=>{
    if(m && !p.date.startsWith(m)) return;
    if(q && !(p.text||"").includes(q) && !p.date.includes(q)) return;
    const warn = (!(p.text||"").trim() && !(p.images||[]).length) ? "<div class='warn'>空帖：无正文也无图</div>" : "";
    const imgs=(p.images||[]).map(src=>{
      const url = STATIC ? src : ("/out/"+src);
      return `<img src="${url}" alt="">`;
    }).join("");
    const el=document.createElement("div");
    el.className="card";
    el.innerHTML = `<div class="row"><span class="idx">#${i+1}</span>
      <input type="date" data-i="${i}" class="date" value="${p.date}">
      <button class="danger" data-del="${i}">删除</button></div>
      <textarea data-i="${i}" class="text">${escapeHtml(p.text||"")}</textarea>
      ${warn}<div class="imgs">${imgs}</div>`;
    box.appendChild(el);
  });
  box.querySelectorAll("textarea.text").forEach(el=>{
    el.onchange=el.oninput=()=>{data.posts[+el.dataset.i].text=el.value};
  });
  box.querySelectorAll("input.date").forEach(el=>{
    el.onchange=()=>{data.posts[+el.dataset.i].date=el.value};
  });
  box.querySelectorAll("[data-del]").forEach(el=>{
    el.onclick=()=>{
      const i=+el.dataset.del;
      if(!confirm("删除第 "+(i+1)+" 条？")) return;
      data.posts.splice(i,1); render();
    };
  });
}

function escapeHtml(s){
  return s.replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]));
}

async function save(){
  const payload={meta:data.meta||{}, posts:data.posts||[]};
  if(STATIC){
    const blob=new Blob([JSON.stringify(payload,null,1)],{type:"application/json"});
    const a=document.createElement("a");
    a.href=URL.createObjectURL(blob); a.download="posts.json"; a.click();
    setStatus("已下载 posts.json，请放回项目根目录");
    return;
  }
  const r=await fetch("/api/posts",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify(payload)});
  if(!r.ok){setStatus("保存失败");return}
  data=await r.json();
  setStatus("已写回 posts.json");
  render();
}

$("save").onclick=save;
$("reload").onclick=load;
$("month").onchange=render;
$("q").oninput=render;
load();
</script>
</body></html>
"""


def load_posts():
    if not POSTS_PATH.exists():
        raise FileNotFoundError("找不到 posts.json，请先 assemble.py 或 make_demo.py")
    with open(POSTS_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def save_posts(data):
    year_stats.attach(data)
    # keep posts in original order; do not re-sort unless dates changed wildly
    with open(POSTS_PATH, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    return data


def write_html(static=False, embedded=None):
    HTML_PATH.parent.mkdir(exist_ok=True)
    html = PAGE.replace("__STATIC__", "true" if static else "false")
    if static:
        blob = json.dumps(embedded, ensure_ascii=False).replace("<", "\\u003c")
        html = html.replace(
            "const STATIC = true;",
            "const STATIC = true;\nwindow.EMBEDDED = " + blob + ";",
        )
    HTML_PATH.write_text(html, encoding="utf-8")
    print("wrote", HTML_PATH)


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write("[review] " + (fmt % args) + "\n")

    def _json(self, code, obj):
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/review.html", "/out/review.html"):
            html = HTML_PATH.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return
        if path == "/api/posts":
            try:
                self._json(200, load_posts())
            except FileNotFoundError as e:
                self._json(404, {"error": str(e)})
            return
        if path.startswith("/out/"):
            self.path = path
            return SimpleHTTPRequestHandler.do_GET(self)
        self.send_error(404)

    def do_POST(self):
        path = urlparse(self.path).path
        if path != "/api/posts":
            self.send_error(404)
            return
        n = int(self.headers.get("Content-Length") or 0)
        try:
            data = json.loads(self.rfile.read(n).decode("utf-8"))
            if "posts" not in data or not isinstance(data["posts"], list):
                raise ValueError("payload 需要 posts 数组")
            saved = save_posts(data)
            self._json(200, saved)
        except (ValueError, json.JSONDecodeError) as e:
            self._json(400, {"error": str(e)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--static", action="store_true", help="只生成 HTML，不启动服务")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--no-open", action="store_true")
    args = ap.parse_args()

    data = load_posts()
    if args.static:
        # images in posts.json are like img/q000_00.jpg under out/
        write_html(static=True, embedded=data)
        print("用浏览器打开 out/review.html；保存会下载 posts.json")
        return

    write_html(static=False)
    httpd = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}/"
    print("校对页", url, "（只监听本机）")
    if not args.no_open:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")


if __name__ == "__main__":
    main()
