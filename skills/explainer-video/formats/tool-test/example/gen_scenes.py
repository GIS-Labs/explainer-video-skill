"""Writes the main visual of every scene of ep-ollama from timing.json (cue times) — rerun after `ev.py voice`."""
import json
import os
import re
import sys

P = sys.argv[1] if len(sys.argv) > 1 else "ep-ollama"
T = json.load(open(os.path.join(P, "timing.json"), encoding="utf8"))
S = {s["id"]: s for s in json.load(open(os.path.join(P, "script.json"), encoding="utf8"))["scenes"]}
TM = {s["id"]: s for s in T["scenes"]}


def wrap(sid, body, exit_=True):
    sc, tm = S[sid], TM[sid]
    dur = round(tm["duration"], 3)
    cues = tm["cues"]
    # cue constants usable in the body as C["词"]
    cjs = json.dumps({k: round(v, 2) for k, v in cues.items()}, ensure_ascii=False)
    hero = " hero" if sc.get("hero") else ""
    ex = "    K.exit(tl, stage, null, DUR);\n" if exit_ else ""
    head = "\n".join(f"       {k}: {v:.2f}s" for k, v in cues.items())
    out = f'''<!--
  Scene: {sid}   slot {dur}s
  Cue times (scene-local seconds, from timing.json):
{head}
  Narration: {sc["narration"]}
  Visual:    {sc["visual"]}
-->
<template>
  <style>
    #root {{ position: absolute; inset: 0; }}
  </style>
  <div id="root" data-composition-id="{sid}" data-width="1080" data-height="1920">
    <div id="{sid}-stage" class="ev-stage{hero}"></div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    const K = window.EVKit;
    const stage = document.querySelector("#{sid}-stage");
    const DUR = {dur};
    const C = {cjs};
    const box = (x, y, w, hh) => K.css(K.h("div", "", stage), {{ position: "absolute", left: x + "px", top: y + "px", width: w + "px", height: hh + "px" }});
{body}
    K.enter(tl, stage);
{ex}    window.__timelines["{sid}"] = tl;
  </script>
</template>
'''
    open(os.path.join(P, "compositions", f"{sid}.html"), "w", encoding="utf8").write(out)


# 1 hook (hero stage 800 x 650; below stage y 140 keep x 60-740)
wrap("hook", '''
    const Cm = K.compare(box(60, 10, 680, 470), { w: 680, h: 470,
      a: { title: "云端 AI", icon: "globe", rows: ["要联网才能用", "对话传到云端"] },
      b: { title: "Ollama", icon: "terminal", rows: ["下好就*离线用*", "对话*留在本机*"] } });
    stage.querySelectorAll(".ev-cmp .row").forEach((r) => K.css(r, { fontSize: "38px", padding: "20px 18px" }));
    stage.querySelectorAll(".ev-cmp .head").forEach((r) => K.css(r, { fontSize: "44px", marginBottom: "10px" }));
    Cm.reveal(tl, "a", 0.3);
    Cm.reveal(tl, "b", C["不花钱"]);
    Cm.verdict(tl, "a", false, C["Ollama"]);
    Cm.verdict(tl, "b", true, C["Ollama"] + 0.4);
    const tip = K.callout(stage, { x: 60, y: 520, w: 680, center: true, icon: "terminal", text: "装好以后：*两条命令*", tone: "blue" });
    K.T.pop(tl, tip, Math.min(C["两条命令"] - 0.2, DUR - 2.2));
''')

# 2 install: real screenshot of ollama.com/download (1440 x 900, CSS px; body text ~14px, code 15px)
wrap("install", '''
    const SRC = "assets/shots/ollama-download.png";
    const W = K.window(stage, { src: SRC, iw: 1440, ih: 900, y: 30, w: 800, title: "ollama.com/download", font: 15 });
    K.T.rise(tl, W.el, 0.1);
    // OS tabs (macOS / Linux / Windows)
    const A = W.closeup(tl, [432, 300, 212, 34], 1.15, { y: 0, w: 680, font: 13 });
    A.mark(tl, [560, 302, 76, 30], Math.max(1.9, C["都能装"] - 0.4));
    const os3 = K.callout(stage, { x: 60, y: 300, w: 680, center: true, icon: "check", text: "三种系统*都能装*", tone: "good" });
    K.T.pop(tl, os3, Math.max(1.9, C["都能装"] - 1.0));
    // the one-line install command: 14px mono in the screenshot; 360px crop at 950 wide -> ~37px, kept above y 780
    const B = K.shot(stage, { src: SRC, iw: 1440, ih: 900, r: [46, 362, 360, 40], y: 150, w: 950, font: 14 });
    B.show(tl, C["一行命令"] - 0.3);
    B.mark(tl, [48, 364, 356, 36], C["一行命令"] + 0.5);
    const alt = K.callout(stage, { x: 60, y: 430, w: 680, center: true, icon: "file", text: "也可以*下载安装包*", tone: "blue" });
    K.T.pop(tl, alt, C["一行命令"] + 1.2);
    const free = K.callout(stage, { x: 60, y: 560, w: 680, center: true, icon: "check", text: "开源 · 本机用*不要钱*", tone: "good" });
    K.T.pop(tl, free, Math.min(C["开源的"], DUR - 2.2));
''')

# 3 pull: terminal with the real output, then two measured numbers
wrap("pull", '''
    const code = K.code(stage, { x: 0, y: 0, w: 800, title: "终端 · 本机实测",
      lines: ["$ ollama pull qwen3:4b-instruct", "pulling manifest", "pulling 3e4cb1417446: 100%  2.5 GB", "verifying sha256 digest", "{c:success}"] });
    code.el.style.fontSize = "30px";
    code.el.style.opacity = 0;
    K.T.rise(tl, code.el, 0.2);
    const done = code.type(tl, 0, C["ollama pull"] - 0.3, 16);
    code.show(tl, 1, Math.min(done + 0.2, C["小模型"]));
    code.show(tl, 2, C["小模型"] + 0.2);
    code.show(tl, 3, C["两点五个G"] - 0.4);
    code.show(tl, 4, C["两点五个G"]);
    code.highlight(tl, 2, C["两点五个G"]);
    const mk = (x, v, l) => K.card(stage, { x, y: 390, w: 330, title: v, sub: l });
    const c1 = mk(60, "*2.5* GB", "下载体积");
    const c2 = mk(410, "*3* 分 *32* 秒", "下载用时");
    [c1, c2].forEach((c) => { K.css(c.querySelector("h3"), { fontSize: "52px", justifyContent: "center", textAlign: "center" }); K.css(c.querySelector(".sub"), { textAlign: "center" }); });
    K.T.rise(tl, c1, C["两点五个G"] + 0.1);
    K.T.rise(tl, c2, C["三分半"]);
    const tag = K.sampleTag(stage, "本机实测", { left: "60px", top: "600px" });
    tl.set(tag, { opacity: 0 }, 0);
    K.T.fade(tl, tag, C["三分半"] + 0.3);
    const tip = K.callout(stage, { x: 60, y: 660, w: 680, center: true, icon: "globe", text: "网速不同，用时*也不同*", tone: "blue" });
    K.T.pop(tl, tip, Math.min(C["三分半"] + 1.2, DUR - 2.2));
''')

# 4 run: terminal chat with the real reply
wrap("run", '''
    const code = K.code(stage, { x: 0, y: 0, w: 800, title: "终端 · 本机实测",
      lines: ["$ ollama run qwen3:4b-instruct", "{k:>>>} 帮我写一句周一早上给同事的问候，", "    轻松一点，20字以内", "{s:早！周一快乐，今天也要元气满满！}"] });
    code.el.style.fontSize = "32px";
    code.el.style.opacity = 0;
    K.T.rise(tl, code.el, 0.2);
    code.type(tl, 0, C["ollama run"] - 0.3, 16);
    code.type(tl, 1, C["周一早上"] - 1.2, 14);
    code.show(tl, 2, C["周一早上"] + 0.1);
    code.show(tl, 3, C["周一早上"] + 0.6);
    code.highlight(tl, 3, C["马上回了"] + 0.1);
    const tag = K.sampleTag(stage, "本机真实输出", { left: "60px", top: "400px" });
    tl.set(tag, { opacity: 0 }, 0);
    K.T.fade(tl, tag, C["马上回了"] + 0.2);
    const tip = K.callout(stage, { x: 60, y: 480, w: 680, center: true, icon: "lock", text: "对话在*本机*算，不上传", tone: "good" });
    K.T.pop(tl, tip, C["打字聊天"]);
    const sp = K.callout(stage, { x: 60, y: 620, w: 680, center: true, icon: "bolt", text: "已载入时回这句：*0.09* 秒", tone: "blue" });
    K.T.pop(tl, sp, Math.min(C["马上回了"] - 0.2, DUR - 3.0));
''')

# 5 speed: machine card + two bars (GPU vs CPU only), all measured
wrap("speed", '''
    const cfg = K.card(stage, { x: 0, y: 0, w: 800, title: "本机配置", icon: "server",
      body: "RTX 5090 笔记本 24G 显存<br>Core Ultra 9 275HX · 64G 内存" });
    K.css(cfg.querySelector("p"), { fontSize: "36px", lineHeight: "1.5" });
    K.T.rise(tl, cfg, Math.max(0.3, C["五零九零"] - 0.6));
    const q = K.callout(stage, { x: 60, y: 300, w: 680, center: true, icon: "file", text: "任务：分三点*讲一段话*", tone: "blue" });
    K.T.pop(tl, q, C["分三点"] - 0.2);
    const M1 = K.meter(stage, { x: 60, y: 430, w: 680, label: "用显卡", text: "", value: 0, max: 11 });
    const M2 = K.meter(stage, { x: 60, y: 580, w: 680, label: "只用处理器", text: "", value: 0, max: 11 });
    M1.show(tl, C["一点三秒"] - 0.6);
    M1.to(tl, C["一点三秒"] - 0.3, 1.3, "good", 0.5);
    M1.text(tl, C["一点三秒"] - 0.1, "*1.3* 秒");
    M2.show(tl, C["一点三秒"] + 1.2);
    M2.to(tl, C["十一秒"] - 1.2, 10.8, "warn", 1.2);
    M2.text(tl, Math.min(C["十一秒"], DUR - 2.2), "*10.8* 秒 · 含载入");
    const tag = K.sampleTag(stage, "本机实测", { left: "60px", top: "730px" });
    tl.set(tag, { opacity: 0 }, 0);
    K.T.fade(tl, tag, C["一点三秒"]);
''')

# 6 verdict: honest limits + who it suits
wrap("verdict", '''
    const top = K.callout(stage, { x: 0, y: 0, w: 800, center: true, icon: "x", text: "小模型比不上*云端大模型*" });
    K.T.pop(tl, top, C["比不上"] - 0.2);
    const Cm = K.compare(box(60, 130, 680, 440), { w: 680, h: 440,
      a: { title: "适合", icon: "check", rows: ["在意隐私", "想离线用", "爱折腾"] },
      b: { title: "先别急", icon: "x", rows: ["要答复杂问题", "内存 8G 以下"] } });
    stage.querySelectorAll(".ev-cmp .row").forEach((r) => K.css(r, { fontSize: "38px", padding: "18px 18px" }));
    Cm.reveal(tl, "b", C["比不上"] + 1.6);
    Cm.reveal(tl, "a", C["在意隐私"] - 0.3);
    Cm.verdict(tl, "a", true, C["在意隐私"] + 2.2);
    const mem = K.callout(stage, { x: 60, y: 620, w: 680, center: true, icon: "db", text: "本机实测：占 *7.6G* 显存", tone: "blue" });
    K.T.pop(tl, mem, C["七点六个G"] - 0.2);
    Cm.verdict(tl, "b", false, Math.min(C["很吃力"], DUR - 1.6));
''')

# 7 outro: summary card (stays to the end) + brand account card
wrap("outro", '''
    const sum = K.card(stage, { x: 60, y: 0, w: 680, title: "本地跑大模型 *3 步*", icon: "check" });
    const row = (n, s) => '<div style="display:flex;align-items:center;gap:16px;margin-top:16px;padding:12px 20px;border-radius:18px;background:var(--row-bg);font-size:36px;font-weight:800;white-space:nowrap">' +
      '<b style="color:var(--accent);font-size:38px">' + n + '</b><span>' + s + '</span></div>';
    const rows = [row(1, "装好 Ollama"), row(2, "ollama pull 模型名"), row(3, "ollama run 模型名")].map((hh) => { const d = K.h("div", "", sum, hh); return d; });
    const foot = K.h("div", "", sum, "本机实测：模型 2.5G · 显卡答一段 1.3 秒");
    K.css(foot, { marginTop: "18px", fontSize: "30px", color: "var(--muted)", whiteSpace: "nowrap" });
    rows.forEach((r) => tl.set(r, { opacity: 0 }, 0));
    tl.set(foot, { opacity: 0 }, 0);
    K.T.rise(tl, sum, Math.max(0.3, C["装好 Ollama"] - 0.5));
    K.T.fade(tl, rows[0], C["装好 Ollama"]);
    K.T.fade(tl, rows[1], C["pull 下模型"]);
    K.T.fade(tl, rows[2], C["run 开始聊"]);
    K.T.fade(tl, foot, C["run 开始聊"] + 0.8);
    const end = K.card(stage, { x: 60, y: 560, w: 680, title: "智境行者", body: "「工具实测」系列 · 下周继续实测", icon: "bulb" });
    K.css(end.querySelector("p"), { fontSize: "34px", whiteSpace: "nowrap" });
    K.T.rise(tl, end, C["关注我"]);
''', exit_=False)
print("ok")
