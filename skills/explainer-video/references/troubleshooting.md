# 常见问题

| 现象 | 处理 |
| --- | --- |
| `ev.py doctor` 说找不到 FFmpeg | Windows：`winget install Gyan.FFmpeg`（装完不用重开终端，ev.py 会自己找到 winget 的安装目录）；macOS：`brew install ffmpeg`；Linux：`apt install ffmpeg`。也可以设置 `HYPERFRAMES_FFMPEG_PATH` / `HYPERFRAMES_FFPROBE_PATH` |
| `CosyVoice is not installed` | 跑 `python scripts/setup_cosyvoice.py`；暂时不想装就在 `script.json` 写 `"voice": {"engine": "edge"}` |
| CosyVoice 报 `TorchCodec is required` | torchaudio 版本太新（2.9+ 去掉了 soundfile 后端）：`uv pip install --python <venv>/python torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu128` |
| CosyVoice 报 `no kernel image` / CUDA 错误 | RTX 50 系列（Blackwell）必须用 CUDA 12.8 的 PyTorch（`--cuda cu128`，setup 默认）；更老的显卡可以用 cu126 |
| CosyVoice 很慢 | 第一次要加载模型（约 30 秒）；显存不足时会退到很慢的路径，关掉其他占显存的程序。CPU 也能跑但会慢十倍以上 |
| 终端里出现 `retry <scene> sentence N` | Whisper 听到的和原文对不上，自动重合成了这一句。三次都低时保留最好的一次；常见原因是英文词或很短的句子，可以改写那一句 |
| 听写匹配度很低，`heard:` 一栏是繁体字 | Whisper 偶尔用繁体输出。0.10.1 起听写先转成简体再比对（需要引擎 venv 里有 `zhconv`，新装自带）；旧安装补一下：`uv pip install --python ~/.cache/explainer-video/cosyvoice/.venv/Scripts/python.exe zhconv`（indextts 同理），再重跑 `ev.py voice` |
| 想换 CosyVoice 音色 | 先 `ev.py voices --out auditions` 试听 4 个预设，再在 `voice.cosyvoice.preset` 里选；自带音色用 `prompt_wav`（5–15 秒、无噪音、音源许可允许使用）+ `prompt_text`（原文） |
| `voice '<名字>' ... could not be downloaded` | skill 副本里没有参考录音，自动下载也失败（多半是网络）。照报错里的地址手动下载，放到报错给的路径（`assets/voices/` 或 `~/.cache/explainer-video/voices/`），SHA-256 要一致；或者重跑 `python scripts/voices.py` |
| 声音发尖、齿音重 | 加大 `voice.post.deess`（如 0.7）或 `high_cut_db`（如 -5）；换低一些的音色预设 |
| `layout audit` 报 text outside safe area | 把那段文字移回安全区（`design-system.md`）；舞台下半部分右边界是 880 |
| `layout audit` 报 main visual < 680px 或 empty band | 放大主视觉（提交图加大 `r`、`colW`），或把图往舞台下半部挪，填掉空带 |
| `layout audit` 报 main visual is centred at x …, not 540 | 元素按 x 540 居中：y 780 以下放在舞台内 x 60–740，y 780 以上最宽舞台内 x -75–875；`K.shot` / `K.window` 不给 x 会自动居中 |
| `flow` 图看着居中，`layout audit` 却报偏左 | `flow` 的连线层从舞台 x 0 画起，量出来的左边界是 0。节点本身对称时，建图后加一行 `F.edges[0].p.ownerSVGElement.style.width = "800px"`，让连线层和舞台同宽 |
| 背景音乐下载失败 | `python scripts/music.py` 重试；或按提示手动下载到 `~/.cache/explainer-video/music/`；或 `"music": {"enabled": false}` |
| `indextts is not installed` | 跑 `python scripts/setup_indextts.py`，或换 `"engine": "cosyvoice"` / `"edge"` |
| IndexTTS 打印 `Failed to load custom CUDA kernel for BigVGAN` | 无害：没装 ninja，自动退回 PyTorch 实现，只是略慢 |
| 声音假、太“演” | 去掉强语气指令；CosyVoice 用 `"instruct": ""` 或“请用自然、亲切的语气讲解。”，IndexTTS 把 `emo_vector` 调小或设为 `[]` |
| `edge-tts failed` | edge-tts 要联网访问微软的服务。重试一次；公司网络需要代理时设置 `HTTPS_PROXY` |
| 某个 cue 报 `not found in narration` | cue 必须是旁白里的原文（大小写不敏感），改成原文 |
| 字幕把一个词拆开、或断在奇怪的地方 | 在旁白里加 `|` 强制断开，或调 `caption_max_chars`，再跑 `voice` 和 `build` |
| 画面里出现方块字（缺字） | 新写的文字没进字体子集：再跑一次 `ev.py build`（render 会自动跑） |
| 没有本机中文字体、也下载不了 | 手动下载 Noto Sans SC（或任意中文 TTF/OTF），设置 `EV_FONT=<文件路径>` |
| 渲染时卡在“waiting for another render” | 同一账号同时只跑一个渲染，等前一个结束 |
| `check` 报 `outside_safe_zone` | 把文字移回主体区（见 `visual-style.md`） |
| `check` 报 `text_below_floor` | 阅读文字改到 28px 以上，或给纯装饰文字加 `data-layout-ignore` |
| `check` 报 `sweep_static` | 某段 3 秒以上画面没有变化：加一个随旁白出现的元素 |
| 渲染太慢 | 迭代用 `ev.py render <dir> --quality draft`；`hf <dir> -- render --start 20 --end 30` 只渲一段 |
| HyperFrames 想升级 | 改环境变量 `HYPERFRAMES_VERSION`，试通后再改 `ev.py` 里的默认值 |
