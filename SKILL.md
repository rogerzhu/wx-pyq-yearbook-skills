---
name: wx-pyq-yearbook-skills
description: >
  在 macOS 上驱动已登录的微信桌面客户端，采集用户「自己发的朋友圈」全年内容，
  生成四件套：叙事式 Markdown 年终总结、一月一屏「回忆播放」HTML（动效+内嵌图）、
  朋友圈可发静态载体（长图海报 + 九宫格）、以及回忆播放视频（含自制配乐）。
  全程只做浏览类动作（滚动/截图），模拟真人节奏，防封号。
  Use this skill whenever the user asks for 朋友圈年终总结 / 朋友圈回忆 / 朋友圈年鉴 /
  朋友圈长图 / 朋友圈九宫格 / 朋友圈视频 / 把朋友圈做成视频 / 微信朋友圈年度回顾。
  Triggers: "朋友圈总结", "朋友圈年终总结", "朋友圈年鉴", "朋友圈回忆播放",
  "朋友圈九宫格", "朋友圈长图". 泛泛的「年终总结」若未提及朋友圈/微信则不要加载。
  即使只说「帮我做朋友圈年度回顾」也应加载此 skill。
origin: custom
version: 1.2.0
---

# 微信朋友圈 → 年度回忆四件套

本 skill 指导从「用户登录微信」到产出 Markdown / HTML / 长图 / 九宫格 / 视频全链路。
脚本在 `scripts/`；踩坑见 §9。动手前先读 §0 与「布局约定」。

## 布局约定（全局）

- **工作根目录**：含 `shots/`、`posts.json`、`out/` 的项目目录（可叫 `moments{year}/`）。
- 将本仓库的 `scripts/`、`pyproject.toml` 拷入或作为依赖放在可 import 处；**命令一律在工作根目录执行**：
  ```bash
  .venv312/bin/python scripts/stitch.py
  .venv312/bin/python scripts/assemble.py --year 2026
  .venv312/bin/python scripts/make_final.py
  ```
- 不要 `cd scripts` 再跑；产物路径（`shots/`、`out/`、`posts.json`）相对工作根目录。

## 模式分流（先选路）

| 条件 | 走哪条 |
|---|---|
| macOS + 用户愿开「屏幕录制」「辅助功能」+ 已登录 Mac 微信 | **自动采集** §2 → §3 → §4 → §5 |
| 无 Mac / 不愿授权 / 账号敏感 | **手动采集** §7 → §3（含转录）→ §4 → §5 |
| 只要后处理（已有 `shots/` 或 `posts.json`） | 直接 §3 或 §4 |

采集通常 **1–2 小时**（间隔 ≥2s）；后处理 + 四件套约 20–40 分钟。睡前开跑最合适。提前告诉用户耗时预期。

## 0. 开工前必须完成的确认（缺一不可）

1. **用户同意**：确认 (a) 默认只采「自己发的朋友圈」；(b) 时间范围（如 2026 全年）；(c) 产物清单。未确认前不得操作微信。
2. **用户自行登录**微信桌面版。绝不索要/经手账号密码、验证码。
3. **两项 macOS 权限**（系统设置 → 隐私与安全性，授权**运行本会话的进程**）：
   - **屏幕录制** → `CGWindowListCreateImage`
   - **辅助功能** → `CGEventPost`
   验证（在工作根目录、venv 已装 `.[macos]`）：
   ```bash
   .venv312/bin/python -c "
   import sys; sys.path.insert(0,'scripts')
   import wxlib
   ws = wxlib.wechat_windows()
   print(ws[:3] if ws else 'NO WINDOW')
   if ws:
       wxlib.capture_window(ws[0]['id'], '/tmp/wx_probe.png')
       print('probe ok', ws[0])
   "
   ```
   能列出窗口且 `/tmp/wx_probe.png` 有像素 → 截图 OK；再在微信窗口上试一次小幅滚动，画面有动 → 辅助功能 OK。
4. **防封号红线**（写进对用户的承诺）：
   - 只允许：切换窗口、滚动、截图；
   - 禁止：点赞、评论、发布、私信、加人、改资料等一切写动作；
   - 节奏：滚动/截图间隔 ≥ 2 秒；
   - 任何异常（弹窗、验证、风控）立即停止并报告用户。

## 1. 环境准备

```bash
# 工作根目录内
uv venv .venv312 --python 3.12
UV_CACHE_DIR=.uvcache uv sync --python .venv312/bin/python --extra macos \
  --index-url https://pypi.tuna.tsinghua.edu.cn/simple
# 仅后处理可去掉 --extra macos
```
（沙箱挡 `~/.cache/uv` 时用 `UV_CACHE_DIR`。依赖见 `pyproject.toml`。）

采集时长跑时另开：`caffeinate -dimsu`。

## 2. 自动采集（macOS · scripts/wxlib.py + capture.py）

1. `wxlib.wechat_windows()` 枚举窗口，默认取**面积最大**者（或 `--win-id`）。
2. **导航到「我的朋友圈」**（坐标按 Retina 2x：`screen = 窗口原点 + 图像坐标/2`）：
   侧栏罗盘(发现) →「朋友圈」行 → 右上角打开独立窗口 → 自己头像 → 资料卡「朋友圈」→
   本人时间线。
   **校验**：再截一张，用 `read_image` 确认能看到**自己的签名/头像墙**，不是好友圈信息流。
   坐标因分辨率/窗口大小会漂，应用截图识图定位后再 `click_at`，不要死记绝对像素。
3. 开始采集（默认已对齐红线；`shots/` 里已有帧则**自动续跑**）：
   ```bash
   .venv312/bin/python scripts/capture.py \
     --scroll -320 --interval 2.2 --duration 7200 --outdir shots
   ```
   - **负 dy = 向更早内容**；不要传正数。
   - 每帧：`shots/f_%05d.png` + `shots/frames.jsonl`；进度写 `shots/capture_progress.json`。
   - 续跑前把微信滚回上次停下的画面；窗口尺寸变了会拒绝续跑（可用 `--allow-resize`）。
   - 要从头采：先挪走旧 `shots/`，或 `--fresh`（目录非空会退出）。
   - 结束后自动写 `shots/capture_report.json`。也可单独质检：
     `.venv312/bin/python scripts/capture.py --check --outdir shots`
4. **跨年停止（脚本不会自动做，由 Agent 负责）**：
   每隔一段时间抽查最新帧顶部：出现上一年份选择器（如「2025 ▾」），或月份从 01 跳回 12，
   即已跨年 → 终止 `capture.py`。也可先设合理 `--duration`，到点后再人工确认边界。

## 3. 后处理（五步）

目标年记为 `{YEAR}`（如 2026），两位后缀 `{YY}`=`YEAR % 100`（如 26）。

能自动的步骤可用流水线（**不含转录**）：
```bash
.venv312/bin/python scripts/run_post.py --year {YEAR}
```
有 `raw_*.json` 时会装配 `posts.json` 并生成 `out/review.html`。

### 3.1 拼接

```bash
.venv312/bin/python scripts/stitch.py --indir shots
# → shots/stitched.png
```

### 3.2 裁出目标年份区域

若长图含跨年内容，按 §3 年份规则裁掉非目标年，另存后再切块。

### 3.3 切 chunk（1400px）

```bash
.venv312/bin/python scripts/stitch.py --indir shots --chunk 1400
# 或对裁好的年份长图按 1400px 竖切
```
`stitch.py --chunk` 会写出 `shots/chunk_000.png`…。转录时 `file` 字段用
`chunk_000.png` 或重命名为 `y{YY}_{idx}.png` 均可（assemble 两种都认）。

### 3.4 转录（识图 → raw JSON）

对每个 chunk **并行**子代理 `read_image`，产出若干 `raw_*.json`（可按块段拆分，如
`raw_00_09.json`）。**schema**：

```json
{
  "posts": [
    {
      "file": "y26_00.png",
      "y": 120,
      "date": "12 18日",
      "text": "正文，可多行",
      "n_imgs": 3,
      "n_videos": 0
    }
  ]
}
```

字段说明：

| 字段 | 含义 |
|---|---|
| `file` | chunk 文件名，须含 `y{YY}_{idx}` 或 `chunk_{idx}` |
| `y` | 该帖在**本 chunk 内**的大致纵向像素（顶部为 0） |
| `date` | 朋友圈左侧日期原文，如 `12 18日`、`昨天`、`今天`；跨 chunk 续文可留空字符串 |
| `text` | 正文；无字图帖可 `""` |
| `n_imgs` / `n_videos` | 该帖图片/视频数（整数） |

**规则**：有 `date` → 新帖；`date` 为空但有 `text` → 上一条续写；双空 → 丢弃。

### 3.5 装配

```bash
.venv312/bin/python scripts/assemble.py --year {YEAR} --raw raw_00_09.json raw_10_19.json ...
# → posts.json + out/img/*.jpg
```

- 「今天」默认 = `frames.jsonl` 首条时间戳日期，可用 `--today YYYY-MM-DD` 覆盖。
- **年份归属**：时间线新→旧，月应 12→01；「01」后出现「12」即上一年，之后丢弃。
- **去重**：同日期且全局 y 差小于 1500px → 合并取长文。

### 3.6 校对 posts.json（生成四件套之前）

```bash
.venv312/bin/python scripts/review.py
# 浏览器打开 http://127.0.0.1:8765/  改正文/日期、删废帖、保存
```
或 `--static` 只生成 `out/review.html`（保存时下载 json）。校对完再进入 §4 / §5。

## 4. 文案改写（生成四件套之前必做）

1. 读 `posts.json`，归纳主题与月份要点。
2. **先改** `scripts/make_final.py` 顶部常量：`OPENING` / `MONTH_LINES` / `INTERLUDES` / `ENDING`。
3. 禁止带着仓库里的「【示例文案】」交付给用户。

## 5. 四件产物

| 脚本 | 产物 | 说明 |
|---|---|---|
| `make_final.py` | `out/summary.md` | 叙事总结；年份来自 `posts.json.meta.year` |
| `make_reel.py` | `out/yearbook.html` | 一月一屏回忆播放，图 base64 单文件 |
| `poster.py` | `out/poster_{year}_long.png` + `out/grid/g1..g9.png` | 长图 + 九宫格（PIL 无彩色 emoji，标题会剥离） |
| `make_video.py` | `out/yearbook_{year}.mp4` + `_lite.mp4` | 成片 + 720p lite（供发圈） |

```bash
.venv312/bin/python scripts/run_post.py --artifacts
# 或逐个：make_final.py / make_reel.py / poster.py / make_video.py
```
`--skip-video` 可跳过视频。Markdown 年度数据含连续发布、最长空白、纯文字条数、未发月份等。

## 6. 验证清单（交付前必做）

- [ ] `posts.json` 已在校对页过一遍：日期范围正确、条数/图数与 meta 一致、顺序新→旧
- [ ] `shots/capture_report.json` 无尺寸变化、无序号缺口（手动截图同样可 `--check`）
- [ ] HTML：`python3 -m http.server` + 浏览器：封面数字滚动、一月一屏、播放自动前进
- [ ] 长图/九宫格 `read_image` 抽查：无方框 emoji、无错位
- [ ] 视频抽帧 2–3 张；`_lite.mp4` ≤ 10MB
- [ ] 文案已去「示例」字样，贴合用户真实内容
- [ ] **不发送**到朋友圈——发送永远留给用户本人

## 7. 手动采集模式（平台无关兜底）

1. 用户自己滚动微信，浏览「自己的朋友圈」；
2. 系统截图（Win: Win+Shift+S；Mac: Shift-Cmd-4），按序命名 `shots/f_00001.png`…；
3. 要求：同窗口同尺寸；相邻帧保留重叠；中途不改窗口大小；
4. 然后走 **完整 §3**（拼接 → 裁年 → 切块 → **转录** → assemble → 校对）→ §4 → §5；
5. 跨年边界若串年，先手动裁目标年再切 chunk。

零自动化、零特殊权限、零封号风险（人自己滚）。

## 8. 平台兼容性

- **后处理**：stitch / assemble / make_final / make_reel / poster / make_video 纯 Python，Windows 可用。
- **自动采集**：仅 macOS（Quartz + Mac 微信 UI）。Windows 全自动不在本 skill 内置；用户要时再单独做并标「未测试」。
- 第 0 节同意、自登录、防封号红线与平台无关。

## 9. 踩坑速查

- 滚动：负 = 更早内容；默认 `-320` / `interval 2.2`
- 拼接：固定 header 要头部感知；重复帧先于重叠检测
- 懒加载：间隔太短或滚幅太大 → 长图缺口
- 采集防休眠：`caffeinate -dimsu`
- 视频：imageio 写 x264 用 `macro_block_size=1`；混音与 lite 由 `make_video.py` 收尾
- 缩略图列约 x=170–400（右侧是正文）
- HTML 必须 base64 内嵌图
- 近背景废块（占比超过 0.75）应丢弃
- 字体：Hiragino Sans GB / Songti SC；emoji 勿依赖 PIL 彩色渲染
