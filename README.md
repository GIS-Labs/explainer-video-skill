# explainer-video-skill

一个 Claude Code skill：把一个知识、工具、软件或技术主题，做成发小红书和抖音的 9:16 中文讲解短视频。

流程：主题 → 口语化脚本 → 分镜 → 图解动画 → 中文配音和字幕 → 1080x1920 MP4 → 每场关键帧自检 → 封面图 → 小红书、抖音共用的一份文案（标题、正文、话题）。

- **画面**：[HyperFrames](https://github.com/heygen-com/hyperframes)（HeyGen 开源，HTML/CSS/GSAP 渲染成视频）+ 自带的可复用组件库 EVKit：提交图、流程图、对比、步骤、代码块、大数字、提示卡片；做产品介绍时还有截图窗口、镜头推近、放大镜、标注气泡、前后对比和容量条。每个场景都有会动的主视觉和转场。
- **版式**：一套写死的设计规范（字号层级、栅格、配色、圆角阴影），背景、章节标签、标题、字幕、进度条自动生成；安全区按抖音、小红书普通作品的实际遮挡高度设置，并有自动版面审核（文字不出安全区、主视觉以画面中线居中、宽度 ≥ 680px、竖直空带 ≤ 15%）。
- **配音**：两个本地引擎可选（需要 NVIDIA 显卡）：[CosyVoice](https://github.com/FunAudioLLM/CosyVoice)（Fun-CosyVoice3-0.5B）和 B 站的 [IndexTTS-2.5](https://github.com/index-tts/index-tts)；每个场景整段合成，自带 7 个音色预设（来自 AISHELL-3，Apache-2.0）和轻度去齿音；没有显卡时退回 [edge-tts](https://github.com/rany2/edge-tts)。
- **字幕**：CosyVoice 不给逐字时间，用 Whisper 识别 + 原文对齐补上；识别结果和原文对不上的句子会自动重合成。
- **中文字体**：Noto Sans SC 按用到的字做子集打包进工程，渲染不依赖系统字体。
- 4 套风格包（科技深色 / 清新浅色的纸卡贴纸 / 手绘白板的边讲边画 / 快节奏大字的一幕一句话），每套打包配色背景、字体、版式、转场动效、背景音乐（旁白 4 套统一）；按主题自动推荐，`script.json` 的 `style` 可指定，风格内的强调色、版式、转场、音乐按视频轮换。详见 `skills/explainer-video/references/styles.md`。
- 品牌层 + 栏目模板：`brands/<账号>/` 固定一个账号的配色、背景、封面版式、音色和片尾（先有「智境行者」）；`formats/<栏目>/` 沉淀可复用的栏目（脚本结构、节奏、封面和文案写法、示例脚本），按 draft → candidate → stable / retired 管理。`script.json` 写 `brand` / `format` 启用，不写照旧出片。详见 `skills/explainer-video/references/formats.md`。
- 按风格包配一首 CC0 背景音乐（说话时自动压低约 12 dB，整片 -14 LUFS），同时输出只有人声的版本；不自动发布，最后由你手动上传。

样片：`examples/git-branch`（“Git 分支是怎么工作的”，约 71 秒）。

## 安装 skill

二选一：

```bash
# 方式一：skills CLI（装到 ~/.claude/skills）
npx skills add GIS-Labs/explainer-video-skill

# 方式二：Claude Code 插件
claude plugin marketplace add GIS-Labs/explainer-video-skill
claude plugin install explainer-video@gis-labs-explainer-video
```

## 依赖

| 依赖 | 版本 | 安装 |
| --- | --- | --- |
| Node.js | 22.19+ | https://nodejs.org |
| FFmpeg（含 ffprobe） | 近期版本 | Windows `winget install Gyan.FFmpeg`；macOS `brew install ffmpeg`；Linux `apt install ffmpeg` |
| Python | 3.10+ | https://python.org |
| Python 包 | 见 requirements.txt | `pip install edge-tts fonttools brotli jieba` |
| 中文字体 | Noto Sans SC | 自动查找本机；没有就首次 build 时下载（约 17 MB，OFL）。也可 `EV_FONT=<字体文件>` 指定 |
| CosyVoice（推荐） | Fun-CosyVoice3-0.5B | 见下一节；不装则用 edge-tts |

HyperFrames 不用手动装：脚本通过 `npx hyperframes@0.10.84` 调用固定版本，第一次渲染时自动下载 headless Chrome。

## 安装 CosyVoice（本地配音）

需要：NVIDIA 显卡（推理约占 6–8 GB 显存，24 GB 的卡很宽裕）、约 12 GB 磁盘、`git`、[uv](https://docs.astral.sh/uv/getting-started/installation/)（用来建 Python 3.10 环境，不影响系统 Python）。

```bash
python skills/explainer-video/scripts/setup_cosyvoice.py
```

它会依次：

1. 克隆 FunAudioLLM/CosyVoice 到 `~/.cache/explainer-video/cosyvoice`（`EV_COSYVOICE_HOME` 可改位置）
2. 用 uv 建 Python 3.10 虚拟环境
3. 装 PyTorch 2.8 **CUDA 12.8** 版（RTX 50 系列 / Blackwell 只能用 cu128 及以上；更老的卡可加 `--cuda cu126`）和推理依赖
4. 从 ModelScope 下载 Fun-CosyVoice3-0.5B（约 9 GB）
5. 预下载 Whisper medium（约 1.5 GB，用来对齐字幕）
6. 合成一句测试语音

### 音色预设和出处

CosyVoice 是“照着一段参考录音说话”（零样本克隆），所以音色由参考录音决定。仓库自带 7 段参考录音（`skills/explainer-video/assets/voices/`），都按“不尖锐”挑选（输出基频不超过 235 Hz）：

| 预设 | 音色 | 基频中位数 | 来源 |
| --- | --- | --- | --- |
| `calm-male` | 沉稳男声 | 129 Hz | AISHELL-3 说话人 SSB0434 |
| `tech-male` | 讲解男声 | 132 Hz | AISHELL-3 说话人 SSB0609 |
| `young-male` | 年轻男声 | 146 Hz | AISHELL-3 说话人 SSB0629 |
| `warm-female` | 温和女声（中低音） | 183 Hz | AISHELL-3 说话人 SSB0341 |
| `soft-female` | 温柔女声（年轻） | 210 Hz / 227 Hz* | AISHELL-3 说话人 SSB0482 |
| `bright-female`（默认） | 元气女声（年轻） | 212 Hz / 213 Hz* | AISHELL-3 说话人 SSB0786 |
| `sweet-female` | 甜美女声（年轻） | 219 Hz / 210 Hz* | AISHELL-3 说话人 SSB0700 |

\* 年轻女声的基频是合成后实测值，前一个是 CosyVoice（带一句温和指令“请用自然、亲切的语气讲解。”），后一个是 IndexTTS-2.5（情绪向量只给 0.15 的“开心”）。

- 出处：[AISHELL-3](https://www.openslr.org/93/)（希尔贝壳，218 人中文普通话朗读语料，录音棚录制），Hugging Face 镜像 https://huggingface.co/datasets/AISHELL/AISHELL-3 ，许可 **Apache License 2.0**，允许使用、修改和再分发。每段由同一说话人的 2–3 句原始录音拼接，去掉首尾静音、响度归一；具体文件名和原文写在 `voices.json` 里。
- 自动下载：`voices.json` 记着每段录音的下载地址（GitHub Release [`voices-v1`](https://github.com/GIS-Labs/explainer-video-skill/releases/tag/voices-v1)，备用地址是仓库 raw 文件）和 SHA-256。配音、`ev.py voices`、`ev.py doctor`、两个 setup 脚本用到某个音色时，先找 `assets/voices/`，再找 `~/.cache/explainer-video/voices/`（`EV_CACHE` 可改）；都没有或校验不一致就自动下载，下载后再校验一次，存到 `assets/voices/`（不可写时存到缓存目录）。所以只拷了文本文件的 skill 副本（如导入到 Multica 团队 skill 列表）也能出片。手动补齐：`python skills/explainer-video/scripts/voices.py`。
- 默认引擎 CosyVoice3 + 默认音色 `bright-female`，是在 6 段盲听（CosyVoice3 / IndexTTS-2.5 × 3 个年轻女声）里选出来的；合成时只带一句指令“请用自然、亲切的语气讲解。”。
- CosyVoice 官方示例里的提示音（`zero_shot_prompt.wav`）基频约 261 Hz，是高音女声，听感偏尖，所以不再作为默认音色。
- 试听：`python skills/explainer-video/scripts/ev.py voices --engine cosyvoice|indextts --out auditions [--presets a,b] [--instruct "…"]`，同一段约 16 秒、4 句的旁白整段合成，每个预设出一段 MP3，并打印语速。
- 换音色：`script.json` 里写 `"voice": {"preset": "tech-male"}`（两个引擎通用）；用自己的录音就在对应引擎下写 `prompt_wav`（CosyVoice 还要 `prompt_text`），录音的许可要允许这样使用。

### 后处理

配音合成后默认过一道很轻的 FFmpeg 滤镜：去齿音（`deesser`，强度 0.25，只在有明显齿音时起作用）+ 9 kHz 以上衰减 1.5 dB，目标是不尖、但保留气息感。`script.json` 的 `voice.post` 可调强度或关闭（`{"enabled": false}`）。

### 合成方式

- 每个场景的旁白整段送进模型，由模型自己断句、换气；不逐句合成再拼接。
- 不事后变速：语速就是模型和参考音本身的语速。想快一点就换语速快的参考音。
- 合成后用 Whisper 听一遍，识别结果和原文差太多就整段重合成；字幕和画面的时间点由 Whisper 的逐字时间对齐回原文得到。

装好后 `ev.py doctor` 会显示 `✓ CosyVoice`。选引擎：`script.json` 里写 `"voice": {"engine": "cosyvoice"}`（或 `indextts`、`edge`），也可以设环境变量 `EV_TTS_ENGINE`；`auto` 按默认引擎、另一个本地引擎、edge-tts 的顺序找已安装的。

## 安装 IndexTTS-2.5（本地配音，可选）

B 站开源的 [IndexTTS](https://github.com/index-tts/index-tts)，2.5 版支持中文，音色和情绪可以分开控制。需要 NVIDIA 显卡（bf16 推理约 8–10 GB 显存）、约 12 GB 磁盘、`git`、`uv`。

```bash
python skills/explainer-video/scripts/setup_indextts.py
```

它会：克隆仓库到 `~/.cache/explainer-video/indextts`（`EV_INDEXTTS_HOME` 可改）→ `uv sync`（项目自带 PyTorch 2.8 + CUDA 12.8 的配置，RTX 50 系列可直接用）→ 在同一环境装 Whisper → 从 Hugging Face 下载 IndexTTS-2.5（约 5 GB）→ 合成一句测试语音。旧版用 `--model IndexTTS-2`。

用它：`"voice": {"engine": "indextts"}`。情绪默认只给一点“开心”：`"indextts": {"emo_vector": [0.15, 0, 0, 0, 0, 0, 0, 0]}`（8 维依次是开心、愤怒、悲伤、害怕、厌恶、忧郁、惊讶、平静），`[]` 关闭。模型许可见其仓库的 LICENSE（bilibili IndexTTS 许可，不随本仓库分发）。

在作者的 RTX 5090 Laptop 上，约 70 秒样片的配音（8 个场景，含 Whisper 质检）约 3 分钟。

## 新机器从安装到出片

```bash
# 1. 基础依赖（Windows 示例；macOS/Linux 换成 brew/apt）
winget install OpenJS.NodeJS.LTS
winget install Gyan.FFmpeg
winget install astral-sh.uv
pip install edge-tts fonttools brotli jieba

# 2. skill
npx skills add GIS-Labs/explainer-video-skill

# 3. 本地配音（有 NVIDIA 显卡时，约 20–40 分钟，主要是下载）
git clone https://github.com/GIS-Labs/explainer-video-skill
python explainer-video-skill/skills/explainer-video/scripts/setup_cosyvoice.py

# 4. 打开 Claude Code，直接说：
#    “用 explainer-video 做一条讲 HTTPS 握手的讲解视频，发小红书和抖音”
```

Claude 会按 SKILL.md 走：先给你看脚本，确认后配音、画面、渲染、截关键帧自检，最后产出 `out/video.mp4`、`out/first-frame-3x4.png`（首帧即封面的 3:4 预览）、`out/cover-9x16.png`、`out/cover-3x4.png`、`out/copy.md`（两个平台共用）、`out/keyframes.jpg`。

### 手动跑一遍样片（验证环境）

```bash
cd explainer-video-skill
EV="python skills/explainer-video/scripts/ev.py"

$EV doctor                          # 全部 ✓ 再继续
$EV voice     examples/git-branch   # 配音、时间轴、字幕
$EV render    examples/git-branch   # 拼工程、检查、渲染 -> out/video.mp4
$EV keyframes examples/git-branch   # 每场关键帧 -> out/keyframes.jpg
$EV cover     examples/git-branch   # 封面 = 成片第 0 帧 -> out/cover-9x16.png、out/cover-3x4.png
```

## 命令

| 命令 | 作用 |
| --- | --- |
| `ev.py doctor` | 检查 Node、FFmpeg、edge-tts、fonttools、CosyVoice、jieba、音色参考录音（缺了自动下载）、中文字体 |
| `ev.py init <dir> --title T [--style S] [--brand B] [--format F]` | 新建工程（script.json、封面模板、目录），按标题推荐风格包；`--brand` 用品牌层的风格和封面模板，`--format` 记下栏目 |
| `ev.py formats [主题]` | 列出品牌和栏目（状态、版本、用过几次）；给一个主题时匹配 candidate / stable 栏目 |
| `ev.py styles [主题]` | 列出风格包；给一个主题时推荐一套 |
| `ev.py voice <dir> [--force]` | 配音 + 时间轴：场景时长、cue 时间、字幕分组 |
| `ev.py build <dir>` | 生成背景、章节标签、标题、进度条、字幕、场景草稿、字体子集 |
| `ev.py render <dir> [--quality draft\|looks\|delivery]` | build + check + 渲染 + 校验 → out/video.mp4（带背景音乐）、out/video-voice-only.mp4 |
| `ev.py layout <dir>` | 版面审核：安全区、主视觉宽度、竖直空带 |
| `ev.py voices [--engine E] [--out DIR]` | 每个音色预设各出一段试听 MP3（cosyvoice 或 indextts） |
| `ev.py pace <dir> --scene ID [--targets 4.6,4.8,5.0]` | 把一场配音按几个整片语速各出一段试听（统一停顿 + speed 参数 + 必要时换种子/atempo），并打印每段用了哪些手段 |
| `ev.py keyframes <dir>` | 每场关键帧 → out/keyframes/、out/keyframes.jpg |
| `ev.py copy <dir\|copy.md>` | 文案校验：两平台共用的 out/copy.md，标题 ≤ 22 字（含栏目名和期数）、话题 ≤ 5 个 |
| `ev.py cover <dir> [--html]` | 封面 → 9:16 和 3:4 两张 PNG，默认取成片第 0 帧（首帧即封面）；`--html` 渲染 `cover/index.html` |
| `ev.py hf <dir> -- <args>` | 用固定版本调用 HyperFrames CLI（如 `-- preview`、`-- snapshot --at 12`） |

## 目录

```
.claude-plugin/                  插件和 marketplace 清单
skills/explainer-video/
  SKILL.md                       流程（Claude 读这个）
  references/                    脚本写法、设计规范、组件 API、HyperFrames 规则、封面和文案、常见问题
  scripts/ev.py                  配音、时间轴、字幕、字体、拼装、渲染、关键帧
  scripts/setup_cosyvoice.py     一键安装本地 CosyVoice
  scripts/tts_cosyvoice.py       CosyVoice 合成（在 CosyVoice 环境里运行）
  scripts/tts_indextts.py        IndexTTS 合成（在 IndexTTS 环境里运行）
  scripts/tts_common.py          两个引擎共用：Whisper 质检和逐字时间
  scripts/voices.py              音色参考录音：校验，缺了自动下载
  scripts/setup_indextts.py      一键安装本地 IndexTTS-2.5
  scripts/styles.py              风格包：加载、按主题推荐、风格内轮换、字体下载校验
  scripts/formats.py             品牌层和栏目：加载、合并进 script.json、按主题匹配栏目
  brands/<账号>/                 品牌层：brand.json、brand.css（背景）、cover.html（封面版式）、brand.md
  formats/<栏目>/                栏目：meta.json（状态、版本、记录、视频清单）、format.md、example/script.json
  assets/styles/styles.json      风格包定义；templates/styles/<名称>.css 是各自的样式
  assets/fonts/fonts.json        风格包字体清单（许可证、来源、SHA-256）
  templates/kit/                 EVKit 组件库（ev-kit.js）和设计规范样式（ev-kit.css）
  templates/                     场景草稿、封面模板
examples/git-branch/             样片工程（配音和 MP4 不入库，跑 voice/render 重新生成）
```

## 背景音乐

曲目和许可（`skills/explainer-video/assets/music/music.json`），全部 CC0 1.0（公共领域，可商用，不要求署名），文件未修改：

| 曲目 | 作者 | 风格包 | 来源 |
| --- | --- | --- | --- |
| Keeping Cool（`keeping-cool`）、Windows Down（`windows-down`） | Holizna | 科技深色 | [OpenGameArt: Lo-Fi and Chill (Collection)](https://opengameart.org/content/lo-fi-and-chill-collection) |
| So Broke（`so-broke`） | Holizna | 清新浅色 | 同上 |
| Apple Cider（`apple-cider`） | Zane Little Music | 清新浅色 | [OpenGameArt: Apple Cider](https://opengameart.org/content/apple-cider) |
| Foggy Headed（`foggy-headed`）、Snow Drift（`snow-drift`） | Holizna | 手绘白板 | [OpenGameArt: Lo-Fi and Chill (Collection)](https://opengameart.org/content/lo-fi-and-chill-collection) |
| The Rush（`the-rush`） | tebruno99 | 快节奏大字 | [OpenGameArt: The Rush](https://opengameart.org/content/the-rush) |
| Signal Pursuit（`signal-pursuit`） | vitalezzz | 快节奏大字 | [OpenGameArt: Signal Pursuit](https://opengameart.org/content/signal-pursuit) |

- 音频不在仓库里，首次使用时从 Release [music-v1](https://github.com/GIS-Labs/explainer-video-skill/releases/tag/music-v1) / [music-v2](https://github.com/GIS-Labs/explainer-video-skill/releases/tag/music-v2) 下载，校验 SHA-256。
- 风格包字体（思源黑体、霞鹜文楷、站酷快乐体、得意黑，均为 SIL OFL 1.1）同样首次使用时从 Release [fonts-v1](https://github.com/GIS-Labs/explainer-video-skill/releases/tag/fonts-v1) 下载校验，每条视频只内嵌用到的字。
- 只收明确可商用、不要求署名的曲目；来源不明的曲子不收。`script.json` 的 `music.track` 可以换成自己的文件（版权自负），`"music": {"enabled": false}` 关闭。

## 暂不包含

- 自动发布

## 许可

MIT。音色参考录音来自 AISHELL-3（Apache-2.0）；背景音乐均为 CC0 1.0（见上表）；Noto Sans SC、LXGW WenKai、ZCOOL KuaiLe、Smiley Sans 为 SIL Open Font License 1.1；HyperFrames 为 Apache-2.0；CosyVoice 为 Apache-2.0（单独安装，不随本仓库分发）。
