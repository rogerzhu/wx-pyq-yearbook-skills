#!/usr/bin/env python3
"""v3 年鉴：一月一屏的"回忆播放"HTML，温馨配色 + 动效，图片 base64 内嵌。
Markdown 总结仍由 make_final.py 的 build_md 生成（结构不变）。
"""
import base64
import html
from pathlib import Path

import make_final as MF   # 复用文案（OPENING / MONTH_LINES / INTERLUDES / ENDING）


def b64(path):
    return base64.b64encode(Path(path).read_bytes()).decode()


def esc(s):
    return html.escape(s)


def month_posts(m):
    return [p for p in MF.posts if int(p["date"][5:7]) == m]


def _statline():
    s = MF.stats or {}
    if not s:
        return ""
    bits = [
        f"连续发布最长 {s.get('longest_streak_days', 0)} 天",
        f"纯文字 {s.get('text_only', 0)} 条",
    ]
    if s.get("longest_gap_days"):
        bits.append(f"最长空白 {s['longest_gap_days']} 天")
    return "<div class='statline'>" + " · ".join(bits) + "</div>"


def pick_imgs(ps, cap=9):
    """把当月所有图按帖子顺序摊平，超过 cap 则等距抽样，返回 (路径列表, 额外数)"""
    allim = [im for p in ps for im in p["images"]]
    if len(allim) <= cap:
        return allim, 0
    stride = len(allim) / cap
    idxs = [int(i * stride) for i in range(cap)]
    return [allim[i] for i in idxs], len(allim) - cap


def pick_quotes(ps, n=2):
    qs = []
    for p in ps:
        t = p["text"].replace("\n", " ").strip()
        if t:
            if len(t) > 42:
                t = t[:42] + "…"
            qs.append(t)
        if len(qs) >= n:
            break
    return qs


CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html{scroll-behavior:smooth}
body{font-family:-apple-system,"PingFang SC","Hiragino Sans GB",sans-serif;
     background:#171310;color:#f2e9dc;overflow-x:hidden}
#fx{position:fixed;inset:0;pointer-events:none;z-index:0}
.serif{font-family:"Songti SC","STSong","Hiragino Sans GB",serif}
/* ---- 封面 ---- */
.cover{min-height:100vh;position:relative;z-index:1;display:flex;flex-direction:column;
       justify-content:center;align-items:center;text-align:center;padding:40px 20px;
       background:radial-gradient(1100px 620px at 50% -12%,#33241a 0%,#171310 62%)}
.cover .yr{font-size:min(20vh,190px);font-weight:700;letter-spacing:6px;line-height:1.05;
           background:linear-gradient(115deg,#e7a55e 10%,#f2e9dc 55%,#8fd6b0 95%);
           -webkit-background-clip:text;background-clip:text;color:transparent;
           animation:breathe 7s ease-in-out infinite}
@keyframes breathe{0%,100%{filter:brightness(1)}50%{filter:brightness(1.18)}}
.cover h1{font-size:clamp(22px,3.4vh,32px);font-weight:600;margin-top:10px;letter-spacing:2px}
.cover .sig{color:#a8977f;margin-top:16px;font-size:14px;max-width:560px;line-height:2}
.chips{display:flex;gap:14px;margin:34px 0 6px;flex-wrap:wrap;justify-content:center}
.chip{background:#201a16;border:1px solid #35281e;border-radius:16px;padding:14px 26px;text-align:center}
.chip b{display:block;font-size:30px;color:#e7a55e;font-variant-numeric:tabular-nums}
.chip span{font-size:12px;color:#a8977f}
.btnrow{display:flex;gap:14px;margin-top:30px}
.btn{background:#e7a55e;color:#241505;border:none;border-radius:999px;font-size:16px;
     padding:14px 36px;cursor:pointer;font-weight:700;transition:transform .2s,box-shadow .2s}
.btn:hover{transform:translateY(-2px);box-shadow:0 10px 30px rgba(231,165,94,.25)}
.btn.ghost{background:transparent;color:#c9b795;border:1px solid #3d2f22}
.hint{margin-top:16px;font-size:12px;color:#77685a}
.statline{margin-top:10px;font-size:13px;color:#a8977f;line-height:1.8;max-width:560px}
/* ---- 场景通用 ---- */
.scene{position:relative;z-index:1;opacity:0;transform:translateY(30px);
       transition:opacity .9s ease,transform .9s ease}
.scene.on{opacity:1;transform:none}
/* ---- 一月一屏 ---- */
.month{height:100vh;min-height:640px;display:flex;align-items:center;justify-content:center;
       gap:4vw;padding:0 5vw;overflow:hidden}
.mleft{flex:0 0 34%;max-width:430px}
.mleft .num{font-size:min(15vh,130px);font-weight:700;color:#3a2c1f;line-height:1}
.mleft .num em{font-style:normal;color:#e7a55e}
.mleft h2{font-size:clamp(20px,3vh,28px);margin:6px 0 14px;letter-spacing:1px}
.mleft .line{color:#c9b795;font-size:14.5px;line-height:2;margin-bottom:18px}
.mleft .q{background:#201a16;border-left:3px solid #e7a55e;border-radius:0 12px 12px 0;
          padding:10px 14px;margin-top:10px;font-size:13px;color:#a8977f;line-height:1.8;
          max-width:400px}
.mright{flex:1;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));
        gap:clamp(8px,1.4vh,14px);max-width:60vh}
.mright img,.mright .more{width:100%;aspect-ratio:1;object-fit:cover;border-radius:14px}
.mright .more{display:flex;align-items:center;justify-content:center;background:#201a16;
              color:#77685a;font-size:14px}
.mright>*{opacity:0;transform:scale(.92);transition:opacity .7s ease,transform .7s ease}
.scene.on .mright>*{opacity:1;transform:none}
.scene.on .mright>*:nth-child(1){transition-delay:.05s}
.scene.on .mright>*:nth-child(2){transition-delay:.12s}
.scene.on .mright>*:nth-child(3){transition-delay:.19s}
.scene.on .mright>*:nth-child(4){transition-delay:.26s}
.scene.on .mright>*:nth-child(5){transition-delay:.33s}
.scene.on .mright>*:nth-child(6){transition-delay:.40s}
.scene.on .mright>*:nth-child(7){transition-delay:.47s}
.scene.on .mright>*:nth-child(8){transition-delay:.54s}
.scene.on .mright>*:nth-child(9){transition-delay:.61s}
.scene.on .mright>*:nth-child(10){transition-delay:.68s}
/* ---- 总结卡片 ---- */
.inter{min-height:100vh;display:flex;align-items:center;justify-content:center;padding:40px 24px}
.inter .card{max-width:660px;background:#201a16;border:1px solid #35281e;border-radius:22px;
             padding:44px 48px;box-shadow:0 24px 70px rgba(0,0,0,.45);position:relative}
.inter .card::before{content:"";position:absolute;left:48px;right:48px;top:0;height:3px;
             background:linear-gradient(90deg,#e7a55e,transparent);border-radius:2px;
             transform:scaleX(0);transform-origin:left;transition:transform 1.2s .3s ease}
.inter .card.on::before,.scene.on .intercard::before{transform:scaleX(1)}
.inter h2{color:#e7a55e;font-size:21px;margin-bottom:16px;letter-spacing:1px}
.inter .body{font-size:16px;line-height:2.15;white-space:pre-wrap;color:#d9cdbb}
/* ---- 结语 ---- */
.ending{min-height:100vh;display:flex;align-items:center;justify-content:center;
         text-align:center;padding:40px 24px 120px}
.ending .card{max-width:640px}
.ending .body{font-size:17px;line-height:2.2;white-space:pre-wrap;color:#d9cdbb}
.ending .bye{margin-top:34px;font-size:min(9vh,72px);color:#e7a55e;font-weight:700;letter-spacing:4px}
.ending a{color:#77685a;font-size:13px}
/* ---- 播放条 ---- */
#bar{position:fixed;left:0;right:0;bottom:0;background:rgba(18,14,11,.88);backdrop-filter:blur(10px);
     border-top:1px solid #2a211a;padding:10px 16px;display:flex;align-items:center;gap:12px;z-index:9}
#bar .pp{background:#e7a55e;border:none;color:#241505;border-radius:50%;width:38px;height:38px;
         font-size:15px;cursor:pointer;flex:none}
#ticks{display:flex;gap:5px;flex:1;flex-wrap:wrap}
#ticks button{background:#241d17;border:none;color:#8d7c69;border-radius:9px;padding:5px 9px;
              font-size:12px;cursor:pointer;transition:all .25s}
#ticks button.cur{background:#e7a55e;color:#241505;font-weight:700}
#prog{position:absolute;top:-2px;left:0;height:2px;background:#e7a55e;width:0;transition:width .5s}
@media (max-width:760px){.month{flex-direction:column;justify-content:center;gap:18px;
  height:auto;min-height:100vh;padding:70px 6vw 90px}
  .mleft{flex:none;max-width:100%}.mright{max-width:92vw}}
"""

JS = """
const cv=document.getElementById('fx'),cx=cv.getContext('2d');
function rs(){cv.width=innerWidth;cv.height=innerHeight}rs();addEventListener('resize',rs);
const P=[];for(let i=0;i<42;i++)P.push({x:Math.random()*cv.width,y:Math.random()*cv.height,
 r:.8+Math.random()*1.8,s:.12+Math.random()*.3,a:.05+Math.random()*.1,w:Math.random()*6.28});
(function loop(){cx.clearRect(0,0,cv.width,cv.height);
 for(const p of P){p.y-=p.s;p.w+=.004;p.x+=Math.sin(p.w)*.18;
  if(p.y<-6){p.y=cv.height+6;p.x=Math.random()*cv.width}
  cx.beginPath();cx.arc(p.x,p.y,p.r,0,6.28);
  cx.fillStyle='rgba(231,165,94,'+p.a+')';cx.fill();}
 requestAnimationFrame(loop)})();
const scenes=[...document.querySelectorAll('[data-scene]')];
const io=new IntersectionObserver(es=>es.forEach(e=>{
  if(e.isIntersecting){e.target.classList.add('on');
    if(e.target.dataset.scene==='cover')countUp();}
 }),{threshold:.12});
scenes.forEach(s=>io.observe(s));
let counted=false;
function countUp(){if(counted)return;counted=true;
 document.querySelectorAll('.chip b').forEach(el=>{const v=+el.dataset.n,t0=performance.now();
  (function st(t){const k=Math.min(1,(t-t0)/1200);
   el.textContent=Math.round(v*(1-Math.pow(1-k,3)));
   if(k<1)requestAnimationFrame(st)})(t0)});}
const ticks=[...document.querySelectorAll('#ticks button')];
let playing=false,timer=null,idx=0;
function go(i){idx=Math.max(0,Math.min(scenes.length-1,i));
  scenes[idx].scrollIntoView({behavior:'smooth',block:'start'});
  const m=scenes[idx].dataset.scene;
  ticks.forEach(t=>t.classList.toggle('cur',t.dataset.m===m));
  document.getElementById('prog').style.width=(idx/(scenes.length-1)*100)+'%';}
function tick(){if(!playing)return;
  if(idx>=scenes.length-1){stop();return;}
  go(idx+1);timer=setTimeout(tick,4500);}
function stop(){playing=false;clearTimeout(timer);
  document.getElementById('pp').textContent='▶';}
function start(){if(playing){stop();return;}
  playing=true;document.getElementById('pp').textContent='⏸';
  if(idx===0||idx>=scenes.length-1)go(1);
  timer=setTimeout(tick,4500);}
ticks.forEach(t=>t.onclick=()=>{stop();
  go(scenes.findIndex(s=>s.dataset.scene===t.dataset.m));});
document.getElementById('pp').onclick=start;
document.getElementById('play2').onclick=()=>{go(1);setTimeout(start,600);};
"""


def build_html():
    MF.ensure_loaded()
    yr = MF.year
    Path("out").mkdir(exist_ok=True)
    P = []
    P.append("<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'>")
    P.append("<meta name='viewport' content='width=device-width,initial-scale=1'>")
    P.append(f"<title>我的 {yr} · 朋友圈回忆播放</title>")
    P.append(f"<style>{CSS}</style></head><body><canvas id='fx'></canvas>")
    chips = [(len(MF.posts), "条朋友圈"), (MF.total_imgs, "张照片"),
             (MF.active_days, "个发布日"), (len(MF.by_month), "个月份")]
    chip_html = "".join(
        f"<div class='chip'><b data-n='{v}'>0</b><span>{k}</span></div>"
        for v, k in chips)
    P.append(
        "<div class='cover scene' data-scene='cover'>"
        f"<div class='yr serif'>{yr}</div>"
        "<h1>我的朋友圈 · 回忆播放</h1>"
        f"<div class='sig'>「努力做一个有趣又有钱的人，实在做不到，光有钱也行。」<br>"
        f"{esc(MF.OPENING.split(chr(10))[0])}</div>"
        f"<div class='chips'>{chip_html}</div>"
        f"{_statline()}"
        "<div class='btnrow'><button class='btn' id='play2'>▶ 播放这一年</button></div>"
        "<div class='hint'>播放模式逐月回放 · 也可以随时慢慢滚</div></div>")
    P.append("<div class='inter scene' data-scene='intro'><div class='card intercard'>"
             "<h2 class='serif'>序</h2><div class='body'>" + esc(MF.OPENING) +
             "</div></div></div>")
    inter_by_after = {a: (t, b) for a, t, b in MF.INTERLUDES}
    for m in range(1, 13):
        ps = month_posts(m)
        if not ps:
            continue
        imgs, extra = pick_imgs(ps)
        quotes = pick_quotes(ps)
        tiles = "".join(f"<img src='data:image/jpeg;base64,{b64('out/' + im)}' loading='lazy'>"
                        for im in imgs)
        if extra:
            tiles += f"<div class='more'>+{extra}</div>"
        qh = "".join(f"<div class='q'>「{esc(q)}」</div>" for q in quotes)
        P.append(f"<section class='month scene' data-scene='{m}'>")
        P.append(f"<div class='mleft'><div class='num serif'><em>{m:02d}</em></div>"
                 f"<h2>{yr} 年 {MF.MONTH_CN[m-1]}月</h2>"
                 f"<div class='line'>{esc(MF.MONTH_LINES[m])}</div>{qh}</div>")
        P.append(f"<div class='mright'>{tiles}</div></section>")
        if m in inter_by_after:
            t, b = inter_by_after[m]
            P.append(f"<div class='inter scene' data-scene='x{m}'>"
                     f"<div class='card'><h2 class='serif'>{esc(t)}</h2>"
                     f"<div class='body'>{esc(b)}</div></div></div>")
    P.append("<div class='ending scene' data-scene='end'><div class='card'>"
             f"<div class='body serif'>{esc(MF.ENDING)}</div>"
             f"<div class='bye serif'>{yr + 1} · 再见</div>"
             "<div style='margin-top:18px'><a href='summary.md'>查看全年完整文字记录 →</a></div>"
             "</div></div>")
    ticks = "".join(
        f"<button data-m='{m}'>{MF.MONTH_CN[m-1]}</button>" for m in range(1, 13))
    P.append("<div id='bar'><div id='prog'></div>"
             "<button class='pp' id='pp'>▶</button>"
             f"<div id='ticks'>{ticks}</div></div>")
    P.append(f"<script>{JS}</script></body></html>")
    Path("out/yearbook.html").write_text("".join(P), encoding="utf-8")
    print("wrote out/yearbook.html")


if __name__ == "__main__":
    MF.load_posts()
    build_html()