# 朋友圈年鉴 · wx-pyq-yearbook-skills

一到年底，就能看到各大app开始生成年中总结，我想着有没有办法生成一份朋友圈的年底总结。微信没有原生的接口，看过的几个三方库我都担心玩脱了会被封号，或者信息泄漏什么。
想到信息泄漏，我突然想到我那mac mini上本地部署的qwen4.0 +dsh，想着试试借助它的力量在电脑端登录微信，然后借助AI自己操作，截屏识图的方法来试试，几轮来回之后，我发现效果还可以。 
我是在晚上睡觉的时候让它运行的，然后起来一看，真成了，至少有点唬人的样子，然后我就想着把它搞成一个skills。
但我也要声明下，我只有mac机器，所以windows机器我没有测试，当然有人测试之后发现有问题，欢迎修改+提出PR。 
这有一些我mask掉之后的真实跑出来的效果：

![真实样品 · HTML 月份场景（照片已打码）](preview/real_month.jpg)
![真实样品 · 长图海报（照片已打码）](preview/real_poster.png)
![真实样品 · 九宫格（照片已打码）](preview/real_grid.png)

下面是正文部分：

把一年的微信朋友圈变成「年终回忆四件套」：

叙事式 Markdown 总结 · 一月一屏「回忆播放」HTML · 朋友圈可发长图 + 九宫格 · 回忆播放视频。

## ⚠️ 安全与伦理声明（先读这个）

- **只驱动用户自己已登录的客户端**，且只做窗口切换 / 滚动 / 截图等**浏览类**动作；
  绝不执行点赞 / 评论 / 发布 / 私信 / 加人等写动作。
- 采集节奏 ≥ 2 秒/步、模拟真人浏览，尽可能降低风控风险；
  但任何对第三方客户端的自动化都存在风险，**请自行斟酌、责任自负，作者不承担责任**。
- **数据全程留在本地**：截图、拼接、渲染都在你的机器上完成，不上传任何服务器。
- 仓库**不含任何用户数据**：文案常量均为中性示例，使用前请改成你自己的内容。

## 你能得到什么

| 产物 | 说明 |
|---|---|
| `summary.md` | 叙事式年终总结：开场散文 + 年度数据 + 主题线 + 按月回放 + 附录 |
| `yearbook.html` | 一月一屏「回忆播放」：暖色光粒子 / 数字滚动 / 照片墙动画，单文件内嵌图 |
| `poster_*_long.png` + `grid/g1..g9.png` | 朋友圈可发长图 + 九宫格 |
| `yearbook_*.mp4`（含 `_lite`） | 回忆播放视频：转场 + 粒子 + 自制暖色配乐，lite 版供发圈 |

## 平台支持

- **macOS**：全自动采集（Quartz 窗口截图 + CGEvent 滚动/点击），已实测。
- **任意平台（含 Windows）**：手动采集兜底——自己滚动 + 系统截图丢进 `shots/`，
  后处理链纯 Python，原样可用。详见 SKILL.md §7/§8。

## 效果预览

以下均由 demo 示例数据渲染（`scripts/make_demo.py`），不含任何真实内容。

| HTML 回忆播放 | 长图海报 |
|---|---|
| ![HTML 封面](preview/reel_cover.jpg) | ![长图海报顶部](preview/poster.png) |

| 月份场景 | 九宫格总览 | 视频抽帧 |
|---|---|---|
| ![HTML 月份场景](preview/reel_month.jpg) | ![九宫格](preview/grid.png) | ![视频帧](preview/video.png) |

## ⏱ 整体要跑多久？为什么"慢"？

- 全流程的耗时大头是**采集段**：要以真人浏览的节奏把一整年内容滚下来——
  每步滚动 + 截图间隔 ≥ 2 秒，尽量模拟真实手速，避免被微信风控判定为异常。
- 一年内容（几百条帖子、数万像素长图）采集通常 **1–2 小时**；帖子特多可分多段跑。
- 后处理（拼接 → 转录 → 装配）+ 四件套生成（含视频逐帧渲染）约 **20–40 分钟**。
- 所以最舒服的用法是：**睡前跑上，醒来就全有了**。
  采集期间别在微信窗口里干别的、别让电脑休眠（`caffeinate -dimsu`）。
- 再次强调：慢节奏是**降低**风险，不是**保证**零风险；自行斟酌、责任自负。

## 快速开始

```bash
# 1. 环境（依赖声明见 pyproject.toml）
uv venv .venv312 --python 3.12
# 后处理（全平台）：
UV_CACHE_DIR=.uvcache uv sync --python .venv312/bin/python
# macOS 全自动采集：
UV_CACHE_DIR=.uvcache uv sync --python .venv312/bin/python --extra macos

# 2. 自己登录微信客户端；macOS 给运行 agent 的进程开「屏幕录制」+「辅助功能」
# 3. 按 SKILL.md §2-§3 采集 → 拼接 → 转录 → 装配 posts.json
# 4. 生成四件套（在项目目录下，保证能读到 posts.json）：
.venv312/bin/python scripts/make_final.py && \
.venv312/bin/python scripts/make_reel.py && \
.venv312/bin/python scripts/poster.py && \
.venv312/bin/python scripts/make_video.py
# 5. 按 SKILL.md §6 验证清单自检后再考虑发布
```

## 目录结构

```
wx-pyq-yearbook-skills/
├── SKILL.md               # agent 执行指南（含授权/同意/红线/验证清单）
├── README.md
├── LICENSE                # MIT
├── pyproject.toml         # 依赖声明（macos 为可选 extra）
├── scripts/
│   ├── wxlib.py           # 窗口发现/截图/滚动/点击 原语（macOS）
│   ├── capture.py         # 滚动 + 截帧主循环
│   ├── stitch.py          # 帧 → 长图（头部感知重叠拼接）
│   ├── assemble.py        # 转录 JSON → posts.json + 缩略图
│   ├── make_final.py      # Markdown 总结（文案常量在这里改）
│   ├── make_reel.py       # 回忆播放 HTML
│   ├── poster.py          # 长图 + 九宫格
│   ├── make_video.py      # 视频 + 自制配乐 + lite
│   └── make_demo.py       # demo 示例数据生成器（预览图）
├── preview/               # 效果预览 + 打码真实样品
```

## 文案个性化

所有个性化文案集中在 `scripts/make_final.py` 顶部常量：
`OPENING` / `MONTH_LINES` / `INTERLUDES` / `ENDING`。
当前为中性示例——**发布前请改成你自己的内容**。

## FAQ

- **滚动方向反了？** 默认已是 `--scroll -320`（负 = 向下滚到更早内容）；别传正数。
- **找不到微信窗口？** `wxlib.wechat_windows()` 按进程名「微信/WeChat」枚举，默认取最大窗口；可用 `capture.py --win-id` 指定。
- **HTML 图裂？** 产物已 base64 内嵌；若你改回相对路径，独立打开会失效。
- **九宫格出现方框？** PIL 渲不出彩色 emoji，标题会自动剥离，正文别放 emoji。
- **uv 被沙箱挡缓存？** `UV_CACHE_DIR` 指到工作区即可。
- **跨年内容混入？** 按 SKILL.md §3 年份规则：01 之后出现 12 即上一年，丢弃。

## License

MIT — 见 [LICENSE](LICENSE)。自动化第三方客户端有风险，请遵守所在司法辖区法律与平台条款，后果自负。
