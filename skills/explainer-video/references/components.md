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
    K.enter(tl, stage, "left", 0);           // 入场转场
    K.exit(tl, stage, "zoom", DUR);          // 离场转场（最后一场可以不写）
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

## 基础动画 `K.T`

`pop`（弹出）、`fade`（模糊淡入）、`rise`（上浮）、`slide`（横移入）、`out`（模糊淡出）、`dim`（变暗）、`draw`（SVG 路径描线）、`ring`（一次性高亮环）。签名都是 `(tl, 元素, 时刻, 选项)`。

## 转场 `K.enter` / `K.exit`

`zoom`、`push`、`left`、`rise`、`iris`。相邻场景换着用，3–5 种轮换。

## 图标

`K.icon(name)` 返回内联 SVG；组件的 `icon` 参数用同一套名字：folder、file、copy、branch、commit、pointer、check、x、terminal、server、user、lock、bolt、clock、db、globe、bulb、eye。

## 写法要点

- 文本里 `*词*` 会变成强调色。
- 一个画面元素只在一个场景文件里；下一场要接着用同一张图，就在下一场用相同参数重建，并用 `show` / `visible: true` 直接显示上一场留下的状态。
- 组件不够用时，可以在场景里直接写 HTML/SVG，样式用 `ev-kit.css` 里的变量和 `.ev-card` 等类，保持同一套规范。
