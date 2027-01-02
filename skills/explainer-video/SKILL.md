---
name: explainer-video
description: 制作知识、工具、软件、技术类的中文讲解短视频和产品介绍/推荐视频（9:16 竖屏），发小红书和抖音。从一个主题出发，依次产出口语化讲解脚本、分镜、图解动画画面（HyperFrames + 可复用组件：提交图、流程图、对比、步骤、代码块；产品介绍用的截图窗口、局部放大、标注气泡、前后对比）、本地 CosyVoice 中文配音和逐句字幕、1080x1920 MP4、封面图、两个平台的标题/简介/话题标签。用户说“做个讲解视频”“把 X 讲成一条短视频”“给 X 做个推荐/介绍视频”“出一条小红书/抖音视频”时使用。
---

# 讲解视频（小红书 / 抖音竖屏）

固定流程：主题 → 选栏目（和品牌层）→ 选风格包 → 口语化脚本 → 分镜 → 图解动画 → 配音和字幕 → 渲染 → 关键帧自检 → 封面 → 文案。

- 创作部分（脚本、分镜、每个场景的主视觉、封面、文案）由你来写。
- 机械部分（配音、对时间轴、字幕、背景、章节标签、标题、进度条、中文字体、拼装、渲染、校验、截关键帧）交给 `scripts/ev.py`，不要手写。
- 底座是 HyperFrames（HTML 渲染成视频）。版本固定在 `ev.py` 的 `HF_VERSION`，一律用 `ev.py hf <dir> -- <命令>` 调用。
- 不自动发布。按风格包配一首免版税的背景音乐（可关），同时输出一版只有人声的视频。最后把 MP4、封面、文案交给用户手动上传。

下文 `EV` 指 `python <本 skill 目录>/scripts/ev.py`。

## 0. 环境

`EV doctor`，任何一项 ✗ 都把提示原样告诉用户。

- 必需：Node 22.19+、FFmpeg、`pip install edge-tts fonttools brotli jieba`。
- 配音：有 NVIDIA 显卡时用本地引擎，二选一或都装：CosyVoice（`python scripts/setup_cosyvoice.py`）、IndexTTS-2.5（`python scripts/setup_indextts.py`），各约 12 GB；都没装就退回 edge-tts。`script.json` 的 `voice.engine` 或环境变量 `EV_TTS_ENGINE` 指定 `cosyvoice` / `indextts` / `edge`。

## 0.5 选栏目（脚本之前，必读 `references/formats.md`）

账号按栏目沉淀模板：`brands/<账号>/` 是品牌层（配色、背景、封面版式、音色、片尾，每期不变），`formats/<栏目>/` 是栏目层（适用选题、每场做什么、时长节奏、封面和文案写法、示例脚本，带 `status` / 版本 / 修改记录 / 视频清单）。任务没提账号和栏目时跳过这一步，照旧出片。

1. 任务点名了栏目 → 直接用它（不管状态）。没点名 → `EV formats "<选题>"`，只在 status 为 **candidate / stable** 的栏目里匹配，匹配到就按它的 `format.md` 写脚本、做封面和文案。
2. 匹配不到 → 设计新版式，建 `formats/<新名>/`（`meta.json` status=draft、version 0.1.0；`format.md`；这期脚本放 `example/script.json`），交付评论里说明新建了哪个栏目、结构是什么。
3. 账号有品牌层就用：`EV init <dir> --title "..." --brand <账号> --format <栏目>`（script.json 写 `"brand"` / `"format"`；品牌的风格包、配色、封面模板、音色自动生效，script.json 里写的值优先）。现有品牌：`zhijing-xingzhe`「智境行者」。
4. 交付后在栏目 `meta.json` 的 `videos` 记一条。用户验收通过 → 升为 candidate；candidate 再复用一次且数据不低于账号平均 → stable，数据差 → retired。每次改状态都要改 skill、升版本号、推 main、同步团队 skill。
5. 起号阶段栏目总数不超过 5 个（不含 retired），`EV formats` 会打印在用数量。

## 1. 脚本（必读 `references/script.md`）

- 一条视频只讲一个点（`one_idea`），用一个具体例子从头走到尾。45–75 秒，6–9 个场景。
- **口语化**：像跟朋友聊天。短句（一句不超过 15 字），多用“你”“其实”“那……呢？”，用句号和问号制造停顿；不用书面语和长定语。
- 第一句就是钩子，最后一句用一句话收住那个点。

`EV init <dir> --title "<主题>"` 建工程（按标题推荐风格包写进 `style`，任务指定了就加 `--style <名称>`），写 `<dir>/script.json`：每个场景有 `chapter`（章节标签）、`title`（屏幕标题，`*词*` 强调）、`narration`（旁白 = 字幕）、`cues`（旁白里要配画面的原词）、`visual`（画面怎么演），开场场景加 `"hero": true`。

写完先把脚本和每场画面一句话给用户过目；用户说“不用停”“直接出片”才跳过。

## 风格包（必读 `references/styles.md`）

每个风格包把配色和背景、字体、版式和组件样式、转场动效、背景音乐、默认音色和语速打包在一起。`script.json` 的 `style` 选一套：

| `style` | 中文名 | 适合 | 版式和动效 |
| --- | --- | --- | --- |
| `tech` | 科技深色 | 技术原理、开发工具、软件测评 | 深色光晕网格，原来的样子 |
| `fresh` | 清新浅色 | 软件推荐、效率技巧、教程 | 叠放纸卡、胶带、贴纸；卡片落下、翻页 |
| `whiteboard` | 手绘白板 | 概念科普、知识讲解 | 手绘描边，马克笔边讲边画 |
| `bold` | 快节奏大字 | 清单类（“5 个神器”）、热点 | 一幕一句话，`K.punch` 大字硬切 |

- 旁白不随风格包变：4 套都用顶层 `voice`（默认 `bright-female`、6.0 字/秒）。音乐按风格包（每套 2 首）。
- 任务写了 `style: <名称>` 就用它；没写就用 `EV init` / `EV styles "<主题>"` 的推荐，并在给用户过目脚本时说一句用的哪套、为什么。
- 同一套里强调色、版式、转场、音乐各有几种，按视频自动轮换；`EV build` 打印这次的组合，要固定就写 `"style": {"name": "fresh", "accent": 2, "layout": 1, "transitions": 3, "track": 2}`。
- 每项都能单独覆盖：`style.theme` / `fonts` / `type` / `reveal` / `title_in` / `transition_list`，音色语速音乐照旧用顶层 `voice` / `music`。
- 场景文件写 `K.enter(tl, stage)` / `K.exit(tl, stage, null, DUR)`（转场由风格包轮换）、颜色写 `"var(--primary)"` / `"var(--accent)"`；tech / fresh / whiteboard 之间换风格包不用改场景，bold 的主视觉改写成 `K.punch` 大字镜头。
- 没有 `style` 的老工程保持原样（tech）。

## 2. 配音和时间轴

`EV voice <dir>`：

- 默认：CosyVoice3 + 音色 `bright-female`（元气女声，盲听选定），所有风格包相同；`voice.preset` 可改。
- 本地引擎（CosyVoice / IndexTTS-2.5）：每个场景的旁白**整段**送进模型，由模型自己断句和停顿；不逐句拼接。所有场景用同一段参考音和同一个随机种子（`voice.seed`，默认 1986）。
- **语速一致（自动，`scripts/pacing.py`）**：每场单独合成，语速会忽快忽慢。语速分两项管：
  - 停顿：自然停顿保留原样，只把超过 180ms 的停顿缩短（句末到 160ms，逗号和其他到 120ms，听感轻快）。切点离每个字（Whisper 逐字时间）和停顿边缘都至少 40ms，绝不切进字里；每个接口做 15ms 等功率交叉淡化。
  - 不留数字静音：模型输出里的纯数字静音和接近无声的地方垫上约 -60dB 的底噪；每段配音首尾也是底噪，尾巴盖住换场间隔，所以换场时上一场最后一个字到下一场第一个字统一 400ms，中间也没有数字静音。
  - 突兀起音/收尾检查：从 < -55dB 在 10ms 内升到 > -30dB（或反过来）、语音之间出现纯数字静音，都算不通过。先用 60ms 的渐入渐出修，修不掉就换种子重合成。检查按 5 个相位扫描、按增益容差判断，所以片段过了，放进成片、编码后也能过。
  - 发音语速：去掉停顿后的字/秒（英文单词按音节估算，全大写缩写如 MCP、USB 按字母数计）。整片一个目标；每场偏差不超过 ±3%，每场内每句和本场平均值偏差不超过 ±10%（Whisper 逐字时间按句测；少于 6 个字的句子不单独算）。
  - 目标：默认 **6.0 字/秒**（整片总语速，含停顿；用户试听后选定，所有风格包相同），换算成发音语速目标。改成别的值写 `"voice": {"rate": 5.0}`（或 `voice.pace.target`）；`"auto"` 取各场发音语速中位数；用户说“某一场的速度刚好”时写 `"voice": {"pace": {"anchor": "<场景 id>"}}`，那一场原样保留，其余各场向它看齐。
  - 达标手段按顺序：先压长停顿 → 再用 CosyVoice 自带的 `speed` 参数（每场可不同，范围 0.85–1.35，算两轮）→ 换随机种子重合成（默认 3 个）→ 最后才用 atempo 微调，不超过 ±10%（语速很快时 speed 和 atempo 分摊，避免字音变形）（整场偏了就整场调，只有一句偏了就只调那一句）。不达标会自动重做，终端打印每场一张表（发音语速、偏差、句间最大偏差、总语速、突兀/静音个数、用了哪些手段），交付时贴给用户。
  - 改语速前先出试听：`EV pace <dir> --scene <最长的一场> --targets 4.6,4.8,5.0`，输出到 `out/pace-auditions/`，用户挑定后写进 `voice.pace.target` 再重出整片。实测 bright-female 本身的发音语速约 5.0 字/秒，光压停顿提速很少，主要靠 `speed` 参数。
- 合成后用 Whisper 听一遍：匹配度低于 0.9 就整段重合成；逐字时间由 Whisper + 原文对齐得到。压停顿、变速之后再听一遍成片配音（“成片听写”一栏）：低于 0.9 的场景自动换随机种子重新合成、重新对齐语速，最多 4 次（`voice.pace.relisten`）；仍不达标就报错停止，列出听错的句子（改写那几句或换音色），不会带着问题往下走。交付时如实列出听错的地方。
- 语气：CosyVoice 年轻女声预设只带一句温和的指令“请用自然、亲切的语气讲解。”；IndexTTS 情绪向量只给一点“开心”（0.15），其余为 0。不要加“活泼”“带笑意”这类强指令，听着假。
- 音色预设在 `assets/voices/voices.json`（7 个，来自 AISHELL-3，Apache-2.0）：`calm-male` 沉稳男声、`tech-male` 讲解男声、`young-male` 年轻男声、`warm-female` 温和女声，以及年轻女声 `soft-female` 温柔、`bright-female` 元气、`sweet-female` 甜美。`EV voices --engine <cosyvoice|indextts> --out <dir>` 用同一段旁白给每个预设出一段试听，让用户挑。参考录音（`.wav`）缺失时会按 `voices.json` 里的地址自动下载并校验 SHA-256，不用手动处理。
- 后处理默认开启但很轻：去齿音只在有明显齿音时起作用，9 kHz 以上最多 -1.5 dB，保留气息感（`voice.post` 可调或关闭）。
- edge-tts：直接拿逐词时间。
- 输出 `timing.json`：场景起止（画面跟着声音走）、每个 cue 在场景内的秒数（终端会打印）、字幕分组（按词断句，每组不超过 10 个字宽）。字幕断得不好，在旁白里加 `|` 强制断开。

## 3. 画面（必读 `references/design-system.md` 和 `references/components.md`）

`EV build <dir>` 按风格包生成：分层背景（科技深色是渐变 + 光晕 + 缓慢平移的网格，其余见 `styles.md`）、每场的章节标签和标题、字幕、底部分段进度条，并给没有画面的场景生成草稿 `compositions/<id>.html`（顶部注释里有时长和 cue 时间）。

你只写每个场景的**主视觉**，画在舞台盒子里（800x830，hero 800x650），竖直方向居中偏下：

- 每个场景必须有一个会动的主视觉，用图讲原理；文字只做标题和要点。不要做“标题页”。
- **首帧即封面**（见下方「首帧即封面」）：开场 hero 场景的主视觉第 0 帧就完整在位。
- 用 EVKit 组件：`gitGraph`（提交图、分支长出来、指针移动）、`flow`（流程/架构图，数据包沿箭头跑）、`compare`（对比打勾打叉）、`steps`（编号步骤）、`code`（终端打字）、`stat`（大数字）、`callout`/`card`（提示、结论卡片）。
- 产品介绍另有一套：`window`（桌面窗口外框 + 截图，局部特写 `closeup`、镜头推近 `zoom`、框选 `mark`、放大镜 `loupe`）、`shot`（局部特写）、`note`（功能标注气泡）、`beforeAfter`（前后对比，分割线扫过）、`meter`（容量条）。做法见下面「产品介绍」。
- 每个部件在旁白念到它的 cue 时刻出现；每 2–4 秒画面要有新变化。
- 每个场景用 `K.enter(tl, stage)` / `K.exit(tl, stage, null, DUR)` 转场，不写种类时由风格包轮换（相邻场景不同）。
- 相邻场景共用的图用相同参数重建，用 `show` / `visible: true` 直接显示上一场留下的状态，让观众觉得是同一张图在变化。

写完一批场景：`EV build <dir>`，`EV hf <dir> -- check --json --safe-zone off` 修掉所有 error 和 warning；`EV layout <dir>` 检查安全区、居中和填充（文字不出安全区、主视觉水平中心在 x 540 ± 12、主视觉宽度 ≥ 680px、竖直空带 ≤ 15%）；`EV hf <dir> -- snapshot --at <各场景 cue 后的时刻>` 看图。

### 产品介绍（推荐一款工具、软件）

讲的是“这个工具帮你解决什么”，不是原理。素材是产品现有截图，不录屏。

- **结构**：钩子说痛点（“C 盘又红了，却不敢删？”）→ 每个核心功能一场（3–5 场，每场一个功能、一张截图）→ 结尾说清怎么获取（开源/价格、去哪下载）。功能描述以产品当前版本的 README 为准，不夸大，没有的功能不说。
- **横屏截图不当主画面，主画面用局部特写**：横屏软件的整张截图塞进竖屏只占约三分之一高，字在手机上读不清。每场开头整窗只闪约 1 秒（交代“这是一个软件”），之后用 `W.closeup` 把关键区域裁出来铺满，字号换算到成片 ≥ 28px。宽特写（950px）放在 y 780 以上；跨过或低于 y 780 的特写最宽 680px（x 200–880，和右侧按钮列对称）。
- **截图**：拷到工程 `assets/shots/`。宽表格（名称列和数值列离得远）用 `cols` 把两列拼在一起特写；结尾页那种只做点缀的小窗口传 `read: false`。
- **每场的节奏**：整窗闪 1 秒 → `closeup` 飞出来铺满 → 念到功能时 `mark` 框出 → 要换一块就 `hide` 旧特写、`K.shot` 出新特写 → `note` 气泡说明意思 → 有“之前/之后”的功能（清理、迁移）用 `beforeAfter`。
- **版面审核会查**：关键帧上，截图里的正文换算到成片后小于 28px 就报错停下（截图正文字号用 `font` 告诉组件，默认 20px）。
- **示例数据**：截图里是示例数据时，凡是画面出现具体数字（截图、放大镜、前后对比、自己画的数字）都要带“示例数据”标签：`window` / `loupe` / `beforeAfter` 传 `sample: true`；文案里也要说明。
- 完整用法见 `references/components.md` 的「产品介绍」；排版见 `references/design-system.md` 的「产品截图」。

### 首帧即封面（所有品牌、所有栏目）

用户发布时常直接用视频画面当封面：小红书双列信息流取**首帧**居中 3:4（1080x1440，y 240–1680），全屏刷到的人看到的也是这一帧。所以：

1. 第 0 帧就是一张完整封面：栏目标签 + 期数、封面大标题、主视觉三者同时在位，不能有空舞台。
   - 标签：开场场景的 `chapter` 写栏目名，script.json 写 `"episode": N`，`EV build` 自动显示成 `「栏目」 · 第 N 期`（chapter 里已有“期”就不加）。
   - 大标题：开场场景的 `title` 就是封面大标题，写“看完能得到什么”，含主题关键词，和文案里的封面标题同一句。
   - 主视觉：开场场景照常用 `K.enter(tl, stage)`；`EV build` 把第一场标成封面场景，EVKit 让舞台第 0 帧就在位，并把按 cue 出现的部件全部放成最终状态，原来的 cue 时刻改成一次短高亮（旁白念到它时仍有变化）。中途出现又消失的部件（数据包、被替换的特写）保持原动画。要在 cue 上做别的变化（推近、打勾、变暗）照常写；个别场景确实不要这样写 `K.enter(tl, stage, kind, 0, { cover: false })`，整片关掉写 `"cover_frame": false`（不建议）。
2. 标签、标题、主视觉都放进 3:4 安全区 y 240–1680。
3. 不加静止的封面段：旁白从第 0 秒（lead_in 0.35 秒）开始讲钩子；主视觉从完整状态开始动（高亮、推进），不从空白淡入。
4. 第 0 帧不压字幕和进度条：第一句字幕在 0.35 秒后才出，进度条 0.35 秒起淡入（`EV build` 自动）。
5. 自检：`EV layout` 多查一帧 0 秒（标签、标题、主视觉都在，文字和主视觉在 y 240–1680 内，没有字幕），并输出 `out/first-frame-9x16.png`、`out/first-frame-3x4.png`；`EV render` 用成片真实的第 0 帧重出这两张。交付时附上 `first-frame-3x4.png`。
6. `cover-9x16.png` / `cover-3x4.png` 照常出，给单独上传封面时用：`EV cover` 默认直接取成片第 0 帧，和首帧一模一样。

### 画面居中

- 所有元素以画面中线 x = 540 为中心。舞台在 x 140–940。
- y 780 以下右边有平台按钮列，这一段的元素左右各让 200px：x 200–880（舞台内 x 60–740），保持对称；字幕、进度条也在这一栏。
- y 780 以上不让按钮列，可以用到 x 65–1015（舞台内 x -75–875）。
- `EV layout` 逐场打印主视觉的左右边界和水平中心，偏离 540 超过 12px 报错。

## 4. 渲染和关键帧自检

- `EV render <dir>`：build（含字体子集）→ check + 版面审核（有 error 就停）→ delivery 画质渲染到 `out/video.mp4` → 核对分辨率、时长、音轨。
- 背景音乐（默认开）：渲染完先得到只有人声的版本，再把音乐混进去。音乐在停顿和转场时比人声低约 6–8dB，说话时约低 12dB（按人声包络自动压，80ms 起、120ms 回，短停顿里也能抬起来）；音乐本身削掉 100Hz 以下、3.5kHz 附近提 2.5dB，手机喇叭上也听得到，人声不动。混音后打印实测的相对音量，首尾淡入淡出；两版都统一到 -14 LUFS。输出 `out/video.mp4`（带音乐）和 `out/video-voice-only.mp4`（只有人声，方便在平台上选音乐）。人声轨照样做突兀起音/收尾和数字静音检查。
- 音乐配置：曲目默认由风格包挑（每套 1–2 首），可覆盖：`"music": {"enabled": true, "track": "keeping-cool", "gain": -6, "duck": 6, "lufs": -14}`。曲目清单在 `assets/music/music.json`，只收明确可商用、不要求署名的曲子（CC0），首次使用时从 GitHub Release `music-v1` / `music-v2` 下载并校验 SHA-256。`track` 也可以填自己的文件路径（版权自负）；不要音乐写 `"music": {"enabled": false}`。交付时写明曲目名、作者、来源链接和许可证。
- `EV keyframes <dir>`：每个场景截一张关键帧到 `out/keyframes/`，拼成 `out/keyframes.jpg`。**逐张对照 `design-system.md` 末尾的自检清单**，不合格就改了重渲。
- 首帧：看 `out/first-frame-3x4.png`（`EV render` 用成片第 0 帧生成）：标签 + 期数、大标题（含主题词）、主视觉都在，没有字幕；缩小到 1/4 标题还读得清。

## 5. 封面

首帧即封面（见「3. 画面」）。`EV render` 之后 `EV cover <dir>`：从成片第 0 帧输出 `out/cover-9x16.png`（抖音）和 `out/cover-3x4.png`（小红书，取中间 1080x1440），构图和首帧完全一致。缩到手机缩略图大小（约 1/4）也要看得清标题，看不清就改开场场景的标题或主视觉，重出片。

`EV cover <dir> --html` 改为渲染 `<dir>/cover/index.html`（旧做法：大标题两行 + 主视觉 + 答案提示），只在用户明确要一张和首帧不同的封面时用，标题和主视觉仍要和首帧一致。

## 6. 文案

按 `references/cover-and-copy.md` 写 `out/xiaohongshu.md` 和 `out/douyin.md`（标题、正文/简介、话题），两个平台风格不同。

## 交付

给用户：`out/video.mp4`（带背景音乐）、`out/video-voice-only.mp4`（只有人声）、首帧 3:4 预览 `out/first-frame-3x4.png`、两张封面、两份文案、`out/keyframes.jpg`（或 `out/keyframes/` 下每场一张），以及预览命令 `EV hf <dir> -- preview`。说明哪些内容是示意（如示例哈希值）。

## 参考

- `references/script.md`：口语化脚本写法、script.json 字段
- `references/formats.md`：品牌层和栏目模板（目录结构、选栏目、状态升降、合并规则）
- `references/styles.md`：风格包（4 套的样子、怎么选、风格内轮换、覆盖参数、素材版权、新增一套）
- `references/design-system.md`：版面、字号、颜色、形状、转场、自检清单
- `references/components.md`：EVKit 组件 API
- `references/hyperframes-rules.md`：合成规则、工程结构
- `references/cover-and-copy.md`：封面和平台文案
- `references/troubleshooting.md`：常见问题（CosyVoice、FFmpeg、字体、字幕）
