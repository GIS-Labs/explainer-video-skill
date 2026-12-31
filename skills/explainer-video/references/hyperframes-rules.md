# HyperFrames 合成规则（本 skill 用到的部分）

HyperFrames 把 HTML 当成一条暂停的时间轴，逐帧 seek 后截图，所以每次渲染结果一致。完整文档：`ev.py hf <dir> -- docs compositions`，或装官方 skill：`npx skills add heygen-com/hyperframes`。

## 工程结构

```
<dir>/
  script.json            你写：脚本和分镜
  timing.json            ev.py voice 生成：场景时间、cue、字幕
  styles.css             你写（可选）：各场景共用的样式，build 时并进 index.html
  index.html             ev.py build 生成，不要手改
  compositions/
    captions.html        ev.py build 生成，不要手改
    <scene-id>.html      你写：每个场景的画面
  assets/voice/*.mp3     配音
  assets/fonts/zh.woff2  中文字体子集
  cover/index.html       你写：封面（独立的小工程）
  out/                   video.mp4、cover-*.png、文案
```

## 必须遵守

1. 场景文件的样式、标签、脚本都写在 `<template>` 里，根元素是 `<div id="root" data-composition-id="<id>" ...>`，样式用 `#root` 选它。
2. 每个场景建一条暂停的时间轴，在所有 tween 之后注册：`window.__timelines["<id>"] = tl`。`<id>` 和文件名、`data-composition-id` 一致。
3. 用 `fromTo`，不用 `from`（场景会被反复 seek）。
4. 不用 `Date.now()`、`Math.random()`、`setTimeout`、网络请求、`repeat: -1`。画面上的一切都只由时间决定。
5. 不对带 `class="clip"` 的元素补间 `display`/`visibility`；场景里的元素一般不需要 `clip`。
6. 被 GSAP 改变 transform 的元素不要再写 CSS `transform`。
7. 资源路径写 `assets/...`，不带开头的 `/`。
8. 场景内时间从 0 开始，对应这个场景在全片里的起点；场景时长由配音决定（`timing.json`），时间轴短于它就停在最后一帧。
9. 动画结束状态要在场景结束前落地。

## 检查和查看

- `ev.py hf <dir> -- lint`：写的过程中随时跑。
- `ev.py hf <dir> -- check --json`：交付前的关卡（语法、运行时、版式、安全区、对比度、字号）。
- `ev.py hf <dir> -- snapshot --review`：每场开头和中间各截一帧，拼成 `review-beats.jpg`，另有切场接缝图。
- `ev.py hf <dir> -- snapshot --at 12.5,30`：看指定时刻。
- `ev.py hf <dir> -- preview`：浏览器里实时预览和拖时间轴。
