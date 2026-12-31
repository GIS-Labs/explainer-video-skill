# explainer-video-skill

一个 Claude Code skill：把一个知识、工具、软件或技术主题，做成发小红书和抖音的 9:16 中文讲解短视频。

流程：主题 → 讲解脚本 → 分镜 → 图表和动画画面 → 中文配音和字幕 → 1080x1920 MP4 → 封面图 → 小红书、抖音的标题、简介和话题标签。

- 画面底座：[HyperFrames](https://github.com/heygen-com/hyperframes)（HeyGen 开源，HTML/CSS/GSAP 渲染成视频）
- 配音：[edge-tts](https://github.com/rany2/edge-tts)，免费、不用密钥，默认音色“晓晓”（zh-CN-XiaoxiaoNeural）
- 字幕：按配音的逐词时间自动断句，放在两个平台界面都不遮挡的区域
- 中文字体：自动用 Noto Sans SC 做子集打包进工程，渲染不依赖系统字体
- 不自动发布，最后由你手动上传

样片：`examples/git-branch`（“Git 分支是怎么工作的”，约 68 秒）。

## 安装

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
| FFmpeg（含 ffprobe） | 任意近期版本 | Windows `winget install Gyan.FFmpeg`；macOS `brew install ffmpeg`；Linux `apt install ffmpeg` |
| Python | 3.10+ | https://python.org |
| edge-tts、fonttools、brotli | 见 requirements.txt | `pip install edge-tts fonttools brotli` |
| 中文字体 | Noto Sans SC | 自动查找本机；没有就首次 build 时下载（约 17 MB，OFL 授权）。也可以 `EV_FONT=<字体文件>` 指定 |

HyperFrames 不用手动装：脚本通过 `npx hyperframes@0.10.84` 调用固定版本，第一次渲染时会自动下载 headless Chrome。

edge-tts 需要联网（调用微软的在线语音服务）。

## 新机器从安装到出片

```bash
# 1. 装依赖（以 Windows 为例；macOS/Linux 换成 brew/apt）
winget install OpenJS.NodeJS.LTS
winget install Gyan.FFmpeg
pip install edge-tts fonttools brotli

# 2. 装 skill
npx skills add GIS-Labs/explainer-video-skill

# 3. 打开 Claude Code，直接说：
#    “用 explainer-video 做一条讲 HTTPS 握手的讲解视频，发小红书和抖音”
```

Claude 会按 SKILL.md 的流程走：先给你看脚本，确认后生成配音、画面，渲染出 `out/video.mp4`、`out/cover-9x16.png`、`out/cover-3x4.png`、`out/xiaohongshu.md`、`out/douyin.md`。

### 手动跑一遍（不经过 Claude，用样片验证环境）

```bash
git clone https://github.com/GIS-Labs/explainer-video-skill
cd explainer-video-skill
EV="python skills/explainer-video/scripts/ev.py"

$EV doctor                         # 检查环境，全部 ✓ 再继续
$EV voice  examples/git-branch     # 生成配音、时间轴、字幕
$EV render examples/git-branch     # 拼工程、检查、渲染 -> out/video.mp4
$EV cover  examples/git-branch     # 封面 -> out/cover-9x16.png、out/cover-3x4.png
```

在作者的 Windows 笔记本上，68 秒样片的配音约 20 秒，delivery 画质渲染约 1 分钟。

## 命令

| 命令 | 作用 |
| --- | --- |
| `ev.py doctor` | 检查 Node、FFmpeg、edge-tts、fonttools、中文字体 |
| `ev.py init <dir> --title T` | 新建工程（script.json、封面模板、目录） |
| `ev.py voice <dir>` | 每个场景合成配音，写 timing.json（场景时长、cue 时间、字幕分组） |
| `ev.py build <dir>` | 生成 index.html、字幕合成、场景草稿、中文字体子集 |
| `ev.py render <dir> [--quality draft\|looks\|delivery]` | build + check + 渲染 + 校验，输出 out/video.mp4 |
| `ev.py cover <dir>` | 渲染封面，输出 9:16 和 3:4 两张 PNG |
| `ev.py hf <dir> -- <args>` | 用固定版本调用 HyperFrames CLI（如 `-- preview`、`-- snapshot --review`） |

## 目录

```
.claude-plugin/              插件和 marketplace 清单
skills/explainer-video/
  SKILL.md                   流程说明（Claude 读这个）
  references/                脚本写法、竖屏版式和安全区、HyperFrames 规则、封面和文案、常见问题
  scripts/ev.py              配音、时间轴、字幕、字体、拼装、渲染
  templates/                 场景草稿、封面模板
examples/git-branch/         样片工程（配音和 MP4 不入库，跑 voice/render 重新生成）
```

## 暂不包含

- 更自然的配音（CosyVoice、ElevenLabs 等）
- 背景音乐
- 自动发布

## 许可

MIT。Noto Sans SC 字体为 SIL Open Font License；HyperFrames 为 Apache-2.0。
