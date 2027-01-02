# 画面组件（EVKit）

`ev.py build` 把 `templates/kit/ev-kit.js`、`ev-kit.css` 拷到工程 `assets/kit/` 并在 `index.html` 里加载，场景里用 `window.EVKit`。

每个组件在调用时立刻生成 DOM（默认隐藏），方法把动画加到场景的暂停时间轴 `tl` 上的某个时刻。坐标都相对于舞台盒子（768 x 600，hero 768 x 440）。时间用 `timing.json` 里的 cue 秒数（场景草稿顶部注释里有）。

## 场景骨架

```html
<template>
  <style> #root { position: absolute; inset: 0; } </style>
  <div id="root" data-composition-id="pointer" data-width="1080" data-height="1920">
    <div id="pointer-stage" class="ev-stage"></div>
  </div>
  <script>
    const tl = gsap.timeline({ paused: true });
    const K = window.EVKit;
    const stage = document.querySelector("#pointer-stage");
    const DUR = 10.95;                       // 场景时长（草稿里已填好）
    // …组件和动画…
    K.enter(tl, stage);                      // 入场转场：不写种类 = 风格包按场景轮换
    K.exit(tl, stage, null, DUR);            // 离场转场（最后一场可以不写）
    window.__timelines["pointer"] = tl;
  </script>
</template>
```

## gitGraph：提交图

```js
const G = K.gitGraph(stage, { x0: 70, y0: 650, colW: 220, laneH: 220, r: 70,
  lanes: { main: 0, feature: -1 }, colors: { main: "#4f8cff", feature: "#ff7a45" },
  commits: [ { id: "c1", label: "C1", col: 0, lane: "main" },
             { id: "c2", label: "C2", col: 1, lane: "main", parent: "c1" },
             { id: "c4", label: "C4", col: 3, lane: "feature", parent: "c3" } ] });
G.show(["c1", "c2"]);              // 上一场已有的提交：直接显示
G.commit(tl, "c4", 2.0);           // 连线从父提交画过来，节点弹出（新分支车道上就是“长出来”）
G.ref("main", "c3", { visible: true });   // 分支标签，多个标签在同一提交上自动往上叠
G.ref("feature", "c3");
G.branch(tl, "feature", 4.3);      // 标签从上方落下
G.move(tl, "feature", "c4", 4.3);  // 标签滑到另一个提交，两边的标签自动重新叠放
G.head("main");                    // HEAD 贴在某个分支标签左边
G.showHead(tl, 3.8);
G.checkout(tl, "feature", 9.9);    // HEAD 移到另一个分支
G.highlight(tl, "c3", 5.0);        // 提交高亮一次；highlightRef(tl, "main", t) 高亮标签
```

## flow：流程图 / 架构图

```js
const F = K.flow(stage, {
  nodes: [ { id: "c", label: "浏览器", icon: "user", x: 160, y: 120 },
           { id: "s", label: "服务器", icon: "server", x: 600, y: 120 },
           { id: "d", label: "数据库", icon: "db", x: 600, y: 420, color: "#3ddc97" } ],
  edges: [ { from: "c", to: "s", label: "HTTPS 请求" }, { from: "s", to: "d" } ] });
F.node(tl, "c", 0.5); F.node(tl, "s", 1.0);
F.edge(tl, 0, 1.4);                // 箭头画出来（带标签）
F.packet(tl, 0, 2.0, { d: 0.8 });  // 一个小圆点沿箭头跑过去（数据在流动）
F.focus(tl, "s", 3.0);             // 节点高亮一次
```

节点 `x`/`y` 是中心点；默认 240 x 110，可设 `w`/`h`。

## steps：编号步骤

```js
const S = K.steps(stage, { items: [ { title: "生成密钥", desc: "客户端随机数" }, { title: "交换", desc: "…" } ], h: 112, gap: 22 });
S.reveal(tl, 0, 1.0);  S.reveal(tl, 1, 3.2);
S.focus(tl, 1, 5.0);   // 其他步骤变暗，这一步高亮
```

## compare：左右对比

```js
const C = K.compare(stage, { h: 330,
  a: { title: "复制整个项目", icon: "copy", rows: ["所有文件再拷一份", "项目越大越慢"] },
  b: { title: "只写一个指针", icon: "pointer", rows: ["一个很小的文件", "*瞬间*完成"] } });
C.reveal(tl, "a", 0.2); C.reveal(tl, "b", 0.9);
C.verdict(tl, "a", false, 4.6);    // 打叉并变暗
C.verdict(tl, "b", true, 5.0);     // 打勾
```

卡片标题不超过 7 个字。

## code：代码块 / 终端

```js
const code = K.code(stage, { x: 0, y: 0, w: 768, title: "terminal",
  lines: ["$ git merge feature", "{c:Fast-forward}"] });   // {k:关键字} {s:字符串} {c:注释}
code.el.style.opacity = 0;  K.T.rise(tl, code.el, 0.3);
code.type(tl, 0, 0.6, 18);  // 打字机，18 字/秒，返回打完的时刻
code.show(tl, 1, 2.0);      // 整行出现
code.highlight(tl, 1, 2.5); // 黄色高亮行
```

长哈希、长路径把字号调到 28px：`code.el.style.fontSize = "28px"`。

## stat：大数字

```js
const st = K.stat(stage, { value: 41, unit: "字节", label: "一个分支文件的大小", x: 0, y: 160, w: 768 });
st.count(tl, 9.7);   // 从 0 数到 41
```

## callout / card：提示条、卡片

```js
const tip = K.callout(stage, { x: 184, y: 160, w: 400, center: true, icon: "check", text: "复制的文件：*0* 个", tone: "good" });
K.T.pop(tl, tip, 7.2);                       // tone: 默认橙 | good 绿 | blue 蓝
const card = K.card(stage, { x: 34, y: 60, w: 700, title: "分支 = *指针*", icon: "pointer", sub: "一个 41 字节的小文件" });
K.T.rise(tl, card, 1.1);
```

## 产品介绍：截图窗口、局部放大、标注气泡、前后对比

截图区域 `[x, y, w, h]` 一律用**截图原图的像素**量（1920x1200 的截图就按 1920x1200 量），组件自己换算成舞台坐标。

### shot / closeup：局部特写（产品场景的主画面）

```js
// 开头整窗闪 1 秒，然后区域从窗口里飞出来铺满宽度，窗口退场
const A = W.closeup(tl, [200, 195, 370, 320], 1.15, { y: 60, w: 680 });  // 不给 x 就水平居中；默认宽 950（只放在 y 780 以上）
A.mark(tl, [285, 318, 200, 82], 3.3);                                // 坐标照样用截图原图像素
A.hide(tl, 5.0);
// 不经过窗口，直接出一块特写
const B = K.shot(stage, { src, r: [150, 540, 470, 200], y: 100, w: 680 });  // 跨过 y 780 的特写最宽 680
B.show(tl, 5.2);
B.mark(tl, [150, 690, 450, 44], 6.4, { spot: true });
K.note(stage, { ..., to: B.at(372, 728) });                          // 引线指向特写里的点
// 宽表格：名称列和数值列拼起来，中间一条虚线
W.closeup(tl, [195, 415, 1390, 265], 1.15, { y: 200, cols: [[195, 725], [1490, 1585]] });
```

- 选项：`r`（裁切区域）、`cols`（只取这几段横向范围，同一批行）、`x`/`y`/`w`、`gap`（拼接间距）、`font`（截图正文原始字号，默认 20）、`label`、`sample`、`samplePos`、`read: false`（点缀，不检查字号）。
- 字号：成片字号 = `font` × 特写宽度 ÷ 裁切宽度。20px 正文：950 宽时裁切宽度不超过约 670px，680 宽时不超过约 480px。
- `K.window` 不给 x 时也水平居中。
- 每个截图元素带一个字号探针，`ev.py layout` 在每场关键帧读它，成片字号小于 28px 就报错。

### window：桌面窗口外框 + 截图

```js
const W = K.window(stage, { src: "assets/shots/clean-dark.jpg", iw: 1920, ih: 1200,  // 原图尺寸（默认 1920x1200）
  x: 0, y: 250, w: 800, title: "diskmate · 清理", sample: true });  // os: "mac" 换成三个圆点；vh 只露上面一截
K.T.rise(tl, W.el, 0.1);
W.zoom(tl, [126, 280, 510, 470], 3.4);           // 镜头推近：这块区域填满窗口（pad 留边，max 限制倍数）
W.closeup(tl, [130, 190, 505, 330], 1.15, { y: 110 });  // 局部特写，见上一节；窗口随之退场
W.mark(tl, [270, 310, 230, 110], 4.0);           // 黄框框出一块，随镜头移动；{ spot: true } 压暗其余部分
W.loupe(tl, [700, 232, 560, 72], 2.25, { x: 8, y: 0 });  // 放大镜：这块从窗口里飞出来，变成可读大小的卡片
W.reset(tl, 7.0);                                 // 镜头拉回全图
W.at(372, 688);                                   // 截图上一点在舞台上的坐标（按当前镜头），给 note 的引线用
```

- `loupe` 选项：`x`/`y`（舞台坐标，默认窗口正上方居中）、`scale`（默认 1.4 倍原图）或 `w`（按宽度缩放）、`label`、`sample`、`mark: false`（不同时框出原位置）。原图约 20px 的界面字，1.4 倍后约 28px，刚好可读。
- 镜头、框、放大镜都按调用顺序算坐标：先 `zoom` 再 `mark` / `at()`，得到的就是推近后的位置。

### note：功能标注气泡

```js
const N = K.note(stage, { x: 120, y: 120, w: 560, icon: "clock", text: "按现在的速度*估算*", to: W.at(372, 688) });
N.show(tl, 7.65);   // 引线端点先出现，线画过去，气泡弹出
N.hide(tl, 9.0);    // tone: 默认黄 | good 绿 | blue 蓝
```

气泡文字在屏幕上至少停 2 秒（HyperFrames 的 `line_unread` 会检查）。

### beforeAfter：前后对比

```js
const BA = K.beforeAfter(stage, { x: 0, y: 150, w: 800, h: 430, sample: true,
  before: { label: "迁移前", html: "<div>…</div>" },     // html：面板内容，用 .ev-* 类；或 src：一张图
  after:  { label: "迁移后", html: "<div>…</div>" } });
BA.show(tl, 4.6);
BA.wipe(tl, 5.2, 1.2);   // 分割线从左扫到右，“之后”盖住“之前”
```

面板里的 `*词*` 不会自动变强调色，自己写 `<em class="ev-em">词</em>`。

### meter：容量条

```js
const M = K.meter(stage, { x: 0, y: 10, w: 800, label: "本地磁盘 (C:)", text: "还行", value: 58, max: 100 });
M.show(tl, 0.1);
M.to(tl, 0.75, 95, "bad");   // 填到 95，颜色变红（bad | warn | good | "" 蓝）
M.text(tl, 0.95, "*快满了*"); // 换掉右侧文字
```

### 示例数据标签

`window`、`loupe`、`beforeAfter` 传 `sample: true` 就会在右下角加“示例数据”；别处用 `K.sampleTag(容器, true, { right: "16px", top: "16px" })`。

## 基础动画 `K.T`

`pop`（弹出）、`fade`（模糊淡入）、`rise`（上浮）、`slide`（横移入）、`out`（模糊淡出）、`dim`（变暗）、`draw`（SVG 路径描线）、`drawIn`（从左往右描出整个元素）、`ring`（一次性高亮环）。签名都是 `(tl, 元素, 时刻, 选项)`。

`pop` / `rise` / `slide`（以及用它们的组件方法）跟着风格包的 `reveal` 变：白板 `draw` 描出来、清新 `float` 柔和浮上来、大字 `slam` 砸进来；选项里传 `plain: true` 保持原样。

## 转场 `K.enter` / `K.exit`

开场场景（片子的第一场）例外：第 0 帧是封面，`K.enter` 不做入场动画，舞台第 0 帧就在；场景脚本跑完后自动调用 `K.cover(tl)`，把按 cue 出现的部件放成最终状态、原 cue 时刻改成一次短高亮（中途会消失的部件保持原动画）。选项：`K.enter(tl, stage, kind, 0, { cover: false })` 关掉；`{ pulse: false }` 不加高亮；`{ until: 秒 }` 这个时刻之后的出现照常动画。没用 `K.enter` 的开场场景自己在末尾调 `K.cover(tl)`。

不写种类（或写 `"auto"`）时按风格包给这一场分配的转场，相邻场景不同：`K.enter(tl, stage)`、`K.exit(tl, stage, null, DUR)`。也可以指定：

- 科技深色：`zoom`、`push`、`left`、`rise`、`iris`
- 清新浅色：`float`、`bloom`、`slide`
- 手绘白板：`wipe`（像擦白板一样揭开/擦掉）、`page`、`fade`
- 快节奏大字：`slam`、`whip`、`drop`（入场 0.24–0.3 秒，离场 0.16 秒硬切）

## 风格包专用

- `K.punch(stage, { shots: [{ at, text, tag }], y, w, size })` → `.play(tl)`：快节奏大字的一句话镜头。`text` 用 `\n` 分行（每行 3–5 个字，3 行左右铺满半屏，字号自动 140–200px），`*词*` 垫主色块；`tag` 是一个小关键词标签（可省）；每条在 `at` 砸进来，下一条出现时被硬切掉。
- `K.sketch(el, { color, shape: "rect" | "circle", sw })`：给元素加手绘描边（白板风格包里组件会自动加）；`K.T.drawIn(tl, el, t)` 让笔把它描出来。
- `K.paper(el)`：把元素变成略歪、贴胶带的纸卡（清新风格包里组件会自动加）。

## 颜色 `K.tone` / `K.col`

场景里不要写死十六进制颜色，写 `"var(--primary)"` / `"var(--accent)"`：`gitGraph` 的 `colors`、`flow` 的节点和连线 `color`、`packet` 的 `color`、`ref` 的 `color` 都会解析成当前风格包的颜色。JS 里要具体值用 `K.tone("primary")`、`K.tone("accent", 0.5)`（带透明度），`K.col("var(--good)")`。

## 图标

`K.icon(name)` 返回内联 SVG；组件的 `icon` 参数用同一套名字：folder、file、copy、branch、commit、pointer、check、x、terminal、server、user、lock、bolt、clock、db、globe、bulb、eye。

## 写法要点

- 文本里 `*词*` 会变成强调色。
- 一个画面元素只在一个场景文件里；下一场要接着用同一张图，就在下一场用相同参数重建，并用 `show` / `visible: true` 直接显示上一场留下的状态。
- 组件不够用时，可以在场景里直接写 HTML/SVG，样式用 `ev-kit.css` 里的变量和 `.ev-card` 等类，保持同一套规范。
