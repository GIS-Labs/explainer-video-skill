# HyperFrames 合成规则（本 skill 用到的部分）

HyperFrames 把 HTML 当成一条暂停的时间轴，逐帧 seek 后截图，所以每次渲染结果一致。完整文档：`ev.py hf <dir> -- docs compositions`，或装官方 skill：`npx skills add heygen-com/hyperframes`。

## 工程结构

```
<dir>/
  script.json              你写：脚本和分镜
  timing.json              ev.py voice 生成：场景时间、cue、字幕
  styles.css               你写（可选）：额外的共用样式，build 时并进 index.html
  index.html               ev.py build 生成：背景、场景、配音轨，不要手改
  compositions/
    chrome.html            ev.py build 生成：章节标签、标题、进度条
    captions.html          ev.py build 生成：字幕
    <scene-id>.html        你写：每个场景的主视觉
  assets/kit/              ev.py build 拷入：EVKit 组件和设计规范 CSS
  assets/voice/            配音（CosyVoice 为 wav，edge-tts 为 mp3）和逐字时间
  assets/fonts/zh.woff2    中文字体子集
  cover/index.html         你写：封面（独立的小工程）
  out/                     video.mp4、keyframes/、cover-*.png、文案
```

## 必须遵守

1. 场景文件的样式、标签、脚本都写在 `<template>` 里，根元素是 `<div id="root" data-composition-id="<id>" ...>`，样式用 `#root` 选它。
2. 每个场景建一条暂停的时间轴，在所有 tween 之后注册：`window.__timelines["<id>"] = tl`。`<id>` 和文件名、`data-composition-id` 一致。
3. 用 `fromTo`，不用 `from`（场景会被反复 seek）。EVKit 组件内部已经遵守。
4. 不用 `Date.now()`、`Math.random()`、`setTimeout`、网络请求、`repeat: -1`。画面只由时间决定。
5. 被 GSAP 改变 transform 的元素不要再写 CSS `transform`。
6. 资源路径写 `assets/...`，不带开头的 `/`。
7. 字体：中文用 `"EV Sans"`，等宽用 `"JetBrains Mono"`。HyperFrames 只识别内联样式里的字体名，`index.html` 已为 EVKit 的等宽类声明好；自己写等宽文字时加 `class="ev-mono"`。
8. 场景内时间从 0 开始；场景时长由配音决定，时间轴短于它就停在最后一帧。动画结束状态要在场景结束前落地。
9. 元素 id 带场景前缀，整个页面里不能重名。

## 检查和查看

- `ev.py hf <dir> -- lint`：写的过程中随时跑。
- `ev.py hf <dir> -- check --json`：交付前的关卡（运行时、版式、安全区、遮挡、字号、阅读时长）。
- `ev.py hf <dir> -- snapshot --at 12.5,30 --no-end`：看指定时刻；`--review` 看每场开头和中间以及切场接缝。
- `ev.py keyframes <dir>`：从成片截每场关键帧。
- `ev.py hf <dir> -- preview`：浏览器里实时预览和拖时间轴。
