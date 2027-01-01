# 风格包（style packs）

一个风格包把一条视频的长相打包在一起：配色和背景、字体、版式和组件样式、转场和动效、背景音乐。场景文件基本不用改，换 `style` 就换整套外观。

**旁白不属于风格包**：4 套都用同一套旁白（顶层 `voice`，默认元气女声 `bright-female`、总语速 6.0 字/秒），风格包不覆盖音色和语速。

- 数据：`assets/styles/styles.json`（每套一项）
- 样式：`templates/styles/<名称>.css`（分节：`index` 背景和组件、`chrome` 章节标签/标题/进度条、`captions` 字幕、`cover` 封面）
- 加载和推荐：`scripts/styles.py`（`ev.py` 在读 `script.json` 时套用）
- 字体清单：`assets/fonts/fonts.json`；音乐清单：`assets/music/music.json`

## 第一批 4 套

| 名称 | 中文名 | 适合 | 版式 | 标题字体 / 正文 / 字幕 | 动效 | 音乐 |
| --- | --- | --- | --- | --- | --- | --- |
| `tech` | 科技深色 | 技术原理、开发工具、软件测评 | 深蓝渐变 + 光晕 + 平移网格；标题、主视觉、字幕三段 | 思源黑体 Black / 思源黑体 / 思源黑体 | 弹出；转场 zoom、push、left、rise、iris | Keeping Cool、Windows Down（lo-fi） |
| `fresh` | 清新浅色 | 软件推荐、效率技巧、教程 | **卡片堆叠 / 贴纸风**：主视觉放在两张叠放、略微倾斜的纸卡上，带胶带和圆形贴纸；卡片、提示条各自歪一点、贴一条胶带 | 霞鹜文楷 / 思源黑体 / 思源黑体 | 部件轻轻落下（`drop`）；转场 fall（纸卡落下）、flip（翻页）、slide | So Broke（原声吉他）、Apple Cider |
| `whiteboard` | 手绘白板 | 概念科普、知识讲解 | **真手绘**：所有描边是抖动、不闭合、粗细两道的手绘线（框、圆圈、连线、标签），标题强调词手绘圈注/下划线/荧光笔，章节标签和字幕是手绘框 | 站酷快乐体 / 霞鹜文楷 / 霞鹜文楷 | **边讲边画**：部件出现时由笔画逐段描出，一支马克笔跟着笔尖走，画完内容再出现；标题逐字写出；转场 wipe、page、fade | Foggy Headed、Snow Drift（钢琴） |
| `bold` | 快节奏大字 | 清单类（“5 个神器”）、热点 | **一幕一句话**：不画场景标题，主视觉是 `K.punch` 大字（140–200px、3 行左右铺满半屏），一句话讲完硬切下一句；最多一个关键词标签；顶部黄条、底部红条 | 站酷庆科黄油体 / 思源黑体 / 思源黑体 Black | 硬切（cut）、slam、whip | The Rush、Signal Pursuit（电子） |

颜色含义在 4 套里一致：`--primary` 主体对象，`--accent` 强调和新出现的对象，`--good` / `--bad` / `--warn` 对、错、提醒。

## 怎么选

- `ev.py init <dir> --title "..."`：按标题推荐一套写进 `script.json` 的 `style`，并打印理由；`--style <名称>` 直接指定。
- `ev.py styles "<主题>"`：列出所有风格包，并给这个主题推荐一套（按关键词打分，清单句式如“5 个”“三款”权重最高；同分时按 bold → fresh → whiteboard → tech 取）。
- 任务里写了 `style: <名称>` 就照写；也接受中文名（`"style": "清新浅色"`）。`"style": "auto"` 每次 build 都按标题、topic、one_idea 推荐。
- `script.json` 没有 `style` 时沿用原来的样子（`tech`），老工程重渲不会变样。

## 风格内变化（避免每条都一样）

每套准备了 3 种强调色、3 种版式、3 套转场轮换，外加 2 首音乐。没指定时按标题的哈希挑（同一条视频每次 build 结果一样，不同视频大概率不同）；`ev.py build` 会打印这次挑中的组合，想固定下来就写进 `script.json`：

```json
"style": { "name": "fresh", "accent": 2, "layout": 1, "transitions": 3, "track": 2 }
```

- `accent`：强调色组合（如 fresh 的 薄荷+珊瑚 / 天蓝+蜜桃 / 薰衣草+樱粉）
- `layout`：版式位置（背景构图和标题装饰，如光晕位置、顶部色带、标题荧光笔、圈出强调词、白板边框）。一律保持以 x = 540 居中，不影响安全区和版面审核
- `transitions`：转场序列，场景按顺序轮换，相邻场景不同
- `track`：背景音乐第几首
- 编号从 1 开始。

## 每项参数都能单独覆盖

写在 `style` 对象里（只改这一项，其余沿用风格包）：

| 键 | 说明 |
| --- | --- |
| `theme` | 颜色变量，如 `{"primary": "#e0452b"}`；也可以用顶层 `theme`（优先级最高） |
| `fonts` | `{"title": "zcool-kuaile", "body": "noto-sans-sc", "caption": "lxgw-wenkai"}`，取值见 `assets/fonts/fonts.json` |
| `type` | `h1` / `hero`（标题字号）、`title_weight`、`caption` / `caption_weight`（字幕字号、字重）、`radius` |
| `reveal` | 部件出现方式：`pop` / `float` / `drop` / `slam` / `draw` |
| `sketch` | `true` = 手绘描边 + 马克笔（白板） |
| `paper` | `true` = 叠放纸卡、胶带、贴纸（清新） |
| `title_in` | 标题入场：`blur` / `float` / `write` / `slam` |
| `transition_list` | 自定义转场序列，如 `["wipe", "fade"]` |
| `background` / `drift` | 背景类型（由样式表决定）/ 背景层整片平移的距离 `[x, y]` |

音乐用顶层字段覆盖：`"music": {"track": "keeping-cool", "gain": -7}` 或 `"music": {"enabled": false}`。音色和语速只认顶层 `voice`（风格包不设），4 套默认一样。

## 场景文件怎么写才能跟着风格包走

- 转场写 `K.enter(tl, stage)` 和 `K.exit(tl, stage, null, DUR)`，不写具体种类，由风格包按场景轮换。写了具体种类（如 `"zoom"`）就固定用它。
- 颜色写 `"var(--primary)"` / `"var(--accent)"`，不要写死十六进制：`gitGraph` 的 `colors`、`flow` 节点和连线的 `color`、`packet` 的 `color` 都认这种写法；要在 JS 里拿到具体颜色用 `K.tone("primary", 0.5)`。
- 部件出现用 `K.T.pop` / `rise` / `slide` 或组件自带的方法，风格包会自动换成对应的动效（白板由笔描出来、清新的卡片落下来、大字砸进来）；某个部件不想跟随，传 `{ plain: true }`。
- 白板：组件会自动加手绘描边（`K.sketch`），连线自动变成手绘线；自己画的元素想要手绘框，调 `K.sketch(el, { color, shape: "circle" })`，出现时用 `K.T.drawIn`。
- 清新：舞台上的叠放纸卡、胶带、贴纸在 `K.enter` 时自动加上；组件自动歪一点、贴胶带。
- 快节奏大字：每一场的主视觉写成 `K.punch(stage, { shots: [{ at, text: "新建分支\n*一秒*\n都不用", tag }] }).play(tl)`，每条 3 行左右、每行 3–5 个字，`at` 用旁白的 cue 时间，一句讲完立刻切下一句；这一套不画 `title`（封面仍用）。
- 浅色风格里，截图窗口、终端仍然是深色面板（和产品深色主题截图一致），不用改。

## 素材版权

所有音乐和字体都能免费商用、不要求署名；文件不放进 git，首次使用时从 GitHub Release 下载并校验 SHA-256（音乐 `music-v1` / `music-v2`，字体 `fonts-v1`，Release 里附了字体的 OFL 许可证原文）。交付时写明用到的曲目名、作者、来源链接和许可证。

| 音乐 | 作者 | 许可证 | 来源 |
| --- | --- | --- | --- |
| Keeping Cool、Windows Down、So Broke、Foggy Headed、Snow Drift | Holizna | CC0 1.0 | https://opengameart.org/content/lo-fi-and-chill-collection |
| Apple Cider | Zane Little Music | CC0 1.0 | https://opengameart.org/content/apple-cider |
| The Rush | tebruno99 | CC0 1.0（作者希望保留 ID3 标签，文件未改动） | https://opengameart.org/content/the-rush |
| Signal Pursuit | vitalezzz | CC0 1.0 | https://opengameart.org/content/signal-pursuit |

| 字体 | 许可证 | 来源 |
| --- | --- | --- |
| 思源黑体（Noto Sans SC，可变字重） | SIL OFL 1.1 | https://github.com/google/fonts/tree/main/ofl/notosanssc |
| 霞鹜文楷 Medium（LXGW WenKai） | SIL OFL 1.1（附加许可允许子集化后用于网页/视频内嵌） | https://github.com/lxgw/LxgwWenKai |
| 站酷快乐体（ZCOOL KuaiLe） | SIL OFL 1.1 | https://github.com/google/fonts/tree/main/ofl/zcoolkuaile |
| 站酷庆科黄油体（ZCOOL QingKe HuangYou） | SIL OFL 1.1 | https://github.com/google/fonts/tree/main/ofl/zcoolqingkehuangyou |

- 每条视频只内嵌用到的字（fontTools 子集，WOFF2），不分发完整字体。
- `python scripts/styles.py --fonts` 预先下载并校验所有字体；`ev.py doctor` 显示本地已有几套。

## 现有规则全部沿用

画面居中（540 ± 12px）、横屏截图用局部特写、字号不小于 28px、语速一致性、防卡顿（突兀起音/收尾、数字静音）、背景音乐说话时自动压低、两版 -14 LUFS、示例数据标注，4 套风格包都一样，`ev.py render` 照常做 HyperFrames check、版面审核和音频自检。

## 新增一套风格包

1. 在 `styles.json` 加一项：`label`、`fits`、`keywords`（推荐用）、`theme`（下表的变量都要给）、`fonts`、`type`、`background`、`drift`、`reveal`、`title_in`、`sketch` / `paper`（可选）、`music.tracks`（1–2 首，先加进 `music.json`）、`variants`（`accent` / `layout` / `transitions` 各 2–3 种）。
2. 写 `templates/styles/<名称>.css`：`index` 节定义 `#ground`（底色和色块）、`#grid`（装饰层，会整片平移）、`#vignette`（遮罩或边框）和组件覆盖；`chrome` / `captions` / `cover` 节按需。版式变体用 `.lay-0` / `.lay-1` / `.lay-2` 开头的选择器，build 时只保留选中的那一种（HyperFrames 会把子合成的样式限定在合成内部，所以不能靠根节点上的 class）。
3. 新字体先放进 Release `fonts-v1`，在 `fonts.json` 登记许可证、来源和 SHA-256；只收能免费商用的。
4. 用同一个样片主题出一条，过 check、版面审核和音频自检。

主题变量：`bg` `bg2` `ink` `muted` `dim` `primary` `accent` `good` `bad` `warn` `panel` `panel-solid` `line` `row-bg` `shadow` `code-bg` `code-dot` `node-bg` `on-fill`（主色/强调色块上的字）`on-warn`（黄色块上的字）`cap-bg` `cap-ink` `cap-line` `cap-shadow`（字幕框）`title-ink` `title-shadow` `prog-track`。
