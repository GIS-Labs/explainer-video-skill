# 竖屏画面：版式、安全区、配色、动效

## 安全区（1080x1920）

小红书和抖音都会在画面上盖界面：顶部状态栏和搜索，底部标题、作者、文案，右侧点赞评论栏。HyperFrames `check` 按 TikTok / Reels / Shorts 三家的交集检查（`outside_safe_zone`），抖音、小红书的遮挡和它们基本一致。

| 区域 | 范围 | 放什么 |
| --- | --- | --- |
| 主体区 | x 120–888，y 288–1080；y 840 以下 x 收到 780 | 标题、图、所有要读的文字 |
| 字幕带 | x 120–780，y 1100–1248 | 只放字幕（`ev.py build` 生成） |
| 其他 | 顶部 0–288、底部 1248 以下、右侧 | 只放背景、纹理、装饰 |

主体区实际只有约 768x790，所以一屏只讲一件事，图要简单、大。

## 版式

- 标题在 y 300–420，72–110px，每行不超过 9 个字，一个强调词用 `--accent`。
- 主图放在 y 440–1080。终端、代码、文件卡片宽度 600–768。
- 阅读文字最小 28px（`check` 的 `text_below_floor`）；字幕 60px。
- 中文字体统一 `"EV Sans"`（工程自带的 Noto Sans SC 子集），等宽用 `"JetBrains Mono"`（HyperFrames 自带），等宽里要出现中文就写 `"JetBrains Mono", "EV Sans", monospace`。
- 每个场景文件开头都要有 `@font-face`（草稿里已带）。

## 配色

默认深色主题（`script.json` 的 `theme`）：底色 `#0e1116`、面板 `#171b22`、正文 `#f4f1ea`、次要 `#8b929c`、强调橙 `#ff7a45`、辅助蓝 `#4cc2ff`。一条视频最多两种强调色，各有含义（比如蓝 = 提交，橙 = 分支）。不用紫色渐变、发光、emoji 当图标。

## 讲解的画法

- **一张图逐步长出来**：从最简单的正确图开始，旁白念到哪个部件，它就在那一刻出现（用 `timing.json` 的 cue 秒数）。
- **共用舞台**：多个场景共用的图放在完全相同的坐标，下一场开头就已经在那里（不重新入场），只让新东西动。观众感觉是同一张图在变化，不是翻幻灯片。共用样式写在 `styles.css`。
- **一个具体例子**：真实的命令、文件路径、请求，从头走到尾。
- **形状对应内容**：步骤用流程，前后对比用并排后划掉，数字用一个会落地的大数字，误解用“划掉 → 正确答案”。
- 不要：要点列表幻灯片、三张卡片一排、圆圈里的图标、旁白逐字重复画面上的大段文字。

## 动效

- 入场用长尾缓出（`expo.out`、`power4.out`，0.3–0.5 秒）；移动用 `power3.inOut`；退场比入场短一半。
- 标题入场：模糊 8px → 0、透明 → 不透明，0.2 秒，不位移。落地后就静止。
- 不要呼吸、漂浮、循环脉冲；不要 UI 弹跳；不要每个元素都“淡入上滑”。
- 一个元素一次移动就是一个 tween；同组元素一起动用一个 tween 带数组。
- 竖屏节奏快：每 2–4 秒画面上要有新东西。3 秒以上没有任何变化 `check` 会报 `sweep_static`。

## 场景文件骨架

`ev.py build` 生成的草稿就是骨架。关键点：

```html
<template>
  <style>
    @font-face { font-family: "EV Sans"; src: url("assets/fonts/zh.woff2") format("woff2"); font-weight: 100 900; }
    #root { position: absolute; inset: 0; font-family: "EV Sans", sans-serif; color: var(--ink); }
    #s1-title { position: absolute; left: 120px; top: 312px; font-size: 80px; font-weight: 800; }
  </style>
  <div id="root" data-composition-id="s1" data-width="1080" data-height="1920">
    <h1 id="s1-title">提交 = <em>快照</em></h1>
    <div id="s1-c1" class="commit" style="opacity:0">C1</div>
  </div>
  <script>
    const tl = gsap.timeline({ paused: true });
    tl.fromTo("#s1-title", { opacity: 0, filter: "blur(8px)" }, { opacity: 1, filter: "blur(0px)", duration: 0.2, ease: "power4.out" }, 0.1);
    tl.fromTo("#s1-c1", { opacity: 0, scale: 0.6 }, { opacity: 1, scale: 1, duration: 0.45, ease: "expo.out" }, 4.35); // cue「快照」
    window.__timelines["s1"] = tl;
  </script>
</template>
```

- 元素 id 加场景前缀（`s1-…`），整个页面里不能重名。
- 一开始不显示的元素写 `style="opacity:0"`，再用 `fromTo` 出场。
- 要用 GSAP 移动的元素不要写 CSS `transform`；居中靠固定宽度 + `left` 算出来。
