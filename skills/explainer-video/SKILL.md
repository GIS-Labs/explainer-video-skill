---
name: explainer-video
description: 制作知识、工具、软件、技术类的中文讲解短视频（9:16 竖屏），发小红书和抖音。从一个主题出发，依次产出讲解脚本、分镜、图表和动画画面（HyperFrames，HTML/CSS/GSAP）、edge-tts 中文配音和逐句字幕、1080x1920 MP4、封面图、两个平台的标题/简介/话题标签。用户说“做个讲解视频”“把 X 讲成一条短视频”“出一条小红书/抖音视频”时使用。
---

# 讲解视频（小红书 / 抖音竖屏）

固定流程：主题 → 讲解脚本 → 分镜 → 画面 → 配音和字幕 → 渲染 → 封面 → 文案。

- 创作部分（脚本、分镜、每个场景的 HTML 画面、封面、文案）由你来写。
- 机械部分（配音、对时间轴、字幕、中文字体、工程拼装、渲染、校验）交给 `scripts/ev.py`，不要手写这些。
- 底座是 HyperFrames（HTML 渲染成视频）。版本固定在 `ev.py` 的 `HF_VERSION`，一律通过 `ev.py hf <dir> -- <命令>` 调用，不要直接 `npx hyperframes`，以免版本漂移。
- 不自动发布。最后把 MP4、封面、文案交给用户手动上传。

下文 `EV` 指 `python <本 skill 目录>/scripts/ev.py`。

## 0. 环境

先跑 `EV doctor`，任何一项 ✗ 都把提示原样告诉用户再继续。依赖：Node 22.19+、FFmpeg、`pip install edge-tts fonttools brotli`。中文字体自动找本机 Noto Sans SC，找不到会下载（OFL 授权），并按用到的字做子集，打包进工程，所以渲染不依赖系统字体。

## 1. 定题和脚本

读 `references/script.md`。要点：

- 一条视频只讲一个点（`one_idea`），用一个具体例子从头走到尾。
- 时长 45–75 秒；中文语速约 4.5–5 字/秒，全片旁白 250–330 字。
- 第一句就是钩子：一个反常识的问题或结论。最后一句把那一个点用一句话收住。
- 分 6–9 个场景，每个场景 25–60 字、讲一件事。

`EV init <dir> --title "<主题>"` 建工程，然后写 `<dir>/script.json`：每个场景有 `id`、`narration`（旁白，也就是字幕）、`cues`（旁白里要配画面的关键词，原文照抄）、`visual`（这一段画面怎么演）。完整字段见 `references/script.md`。

写完先把脚本（每场旁白 + 画面一句话）给用户过目；用户说“不用停”或“直接出片”才跳过。

## 2. 配音和时间轴

`EV voice <dir>`：每个场景单独合成配音（默认音色“晓晓” zh-CN-XiaoxiaoNeural，`script.json` 的 `voice` 可改），拿到逐词时间，写出 `timing.json`：

- 每个场景的起点和时长（由配音长度决定，画面跟着声音走）。
- 每个 cue 在场景内的秒数，打印在终端里。画面元素在“念到它”的那一刻出现。
- 字幕分组：按标点和词边界断句，每组不超过 10 个字宽，不把一个词拆开。某处断得不好，在旁白里加 `|` 强制断开（会念成一个短停顿），再跑一次。

改了旁白就重跑 `voice`（没改的场景走缓存）。

## 3. 画面

`EV build <dir>` 生成 `index.html`（根合成、配音轨、字幕轨）、`compositions/captions.html`，并给每个还没有画面的场景生成 `compositions/<id>.html` 草稿，草稿顶部注释里写着这一场的时长和 cue 时间。

然后逐个场景写画面。必读 `references/visual-style.md`（竖屏版式、安全区、配色、动效）。规则摘要：

- 画布 1080x1920。文字和主体放在 x 120–888、y 288–1080（y 840 以下右边界收到 780）；y 1100–1248 是字幕带，不要放东西；其余区域只放背景装饰。这是小红书、抖音界面都不遮挡的区域。
- 一张图逐步长出来：每个部件在旁白念到它时出现，不要一次性摆满，不要做成要点幻灯片。
- 相邻场景共用的图（比如同一条链、同一个架构图）放在相同坐标，切场景时像同一张图在变化。多个场景共用的样式写在工程根目录 `styles.css`，`build` 会把它并进 `index.html`。
- 第 0 帧就是缩略图：开场场景的标题从第一帧就在画面上。
- HyperFrames 合成规则（`<template>`、`fromTo`、时间轴注册、禁止随机和定时器）见 `references/hyperframes-rules.md`。
- 阅读文字不小于 28px；标题 72–110px，每行不超过 9 个字。

每写完一批场景：`EV build <dir>`，再 `EV hf <dir> -- check --json` 修掉所有 error、认真看 warning；`EV hf <dir> -- snapshot --review` 后看 `review-beats.jpg`，确认每一场的画面和字幕都对。

## 4. 渲染

`EV render <dir>`：重新 build（含字体子集），跑 check（有 error 就停），以 delivery 画质渲染到 `<dir>/out/video.mp4`，并核对分辨率、时长和音轨。迭代时可以 `--quality draft`。渲染完抽几帧看一眼（`ffmpeg -ss <秒> -i out/video.mp4 -frames:v 1 x.png`）。

## 5. 封面

改 `<dir>/cover/index.html`（`init` 从模板拷来），再 `EV cover <dir>`，得到：

- `out/cover-9x16.png`：抖音封面。
- `out/cover-3x4.png`：小红书封面（取画面中间 1080x1440，所以文字和主图都要在 y 240–1680 之内）。

封面写法见 `references/cover-and-copy.md`：大字标题两行、一个强调词、配一张和视频一致的图。

## 6. 文案

按 `references/cover-and-copy.md` 写两份，存到 `out/xiaohongshu.md` 和 `out/douyin.md`：标题、正文（简介）、话题标签。两个平台风格不同，不要同一份复制粘贴。

## 交付

给用户：`out/video.mp4`、两张封面、两份文案，以及 HyperFrames 预览命令（`EV hf <dir> -- preview`）方便再改。告诉用户哪些内容是示意（比如示例里的哈希值），让他们发布前确认事实。

## 常见问题

见 `references/troubleshooting.md`（edge-tts 联网失败、FFmpeg 找不到、字体缺字、字幕断句、渲染慢）。
