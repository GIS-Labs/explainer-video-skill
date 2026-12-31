# 常见问题

| 现象 | 处理 |
| --- | --- |
| `ev.py doctor` 说找不到 FFmpeg | Windows：`winget install Gyan.FFmpeg`（装完不用重开终端，ev.py 会自己找到 winget 的安装目录）；macOS：`brew install ffmpeg`；Linux：`apt install ffmpeg`。也可以设置 `HYPERFRAMES_FFMPEG_PATH` / `HYPERFRAMES_FFPROBE_PATH` |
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
