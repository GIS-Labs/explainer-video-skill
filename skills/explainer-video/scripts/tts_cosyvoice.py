"""CosyVoice worker. Runs INSIDE the CosyVoice venv (set up by setup_cosyvoice.py), called by ev.py.

    <cosyvoice-venv-python> tts_cosyvoice.py jobs.json

jobs.json:
{
  "repo": ".../cosyvoice", "model_dir": ".../pretrained_models/Fun-CosyVoice3-0.5B",
  "prompt_wav": "...", "prompt_text": "...", "instruct": "" | "请用…",
  "speed": 1.1, "whisper_model": "small",
  "jobs": [{"id": "hook", "sentences": [{"text": "…", "pause": 0.25}], "wav": ".../hook.wav", "words": ".../hook.words.json"}]
}

For every job: synthesise sentence by sentence (exact sentence boundaries), join with the given
pauses, write the wav; then run Whisper on each sentence with the sentence as the initial prompt to
get per-character timings (CosyVoice gives none). ev.py aligns those to the script text.
"""
import difflib
import json
import os
import sys

import torch
import torchaudio


def main(cfg_path: str) -> None:
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    repo = cfg["repo"]
    sys.path.insert(0, repo)
    sys.path.insert(0, os.path.join(repo, "third_party", "Matcha-TTS"))
    os.chdir(repo)
    from cosyvoice.cli.cosyvoice import AutoModel  # noqa: E402
    import whisper  # noqa: E402

    model = AutoModel(model_dir=cfg["model_dir"])
    sr = model.sample_rate
    prompt_wav = cfg["prompt_wav"]
    prompt_text = cfg["prompt_text"]
    is_v3 = "CosyVoice3" in cfg["model_dir"] or "cosyvoice3" in cfg["model_dir"].lower()
    sys_prefix = "You are a helpful assistant."
    speed = float(cfg.get("speed", 1.0))
    instruct = cfg.get("instruct") or ""

    def synth(text: str, prompt_wav: str = prompt_wav, prompt_text: str = prompt_text, instruct: str = instruct) -> torch.Tensor:
        if instruct:
            ins = (sys_prefix + " " + instruct if is_v3 else instruct) + "<|endofprompt|>"
            gen = model.inference_instruct2(text, ins, prompt_wav, stream=False, speed=speed)
        else:
            pt = (sys_prefix + "<|endofprompt|>" + prompt_text) if is_v3 else prompt_text
            gen = model.inference_zero_shot(text, pt, prompt_wav, stream=False, speed=speed)
        return torch.cat([j["tts_speech"] for j in gen], dim=1)

    wmodel = whisper.load_model(cfg.get("whisper_model", "medium"), device="cuda" if torch.cuda.is_available() else "cpu")
    resample = torchaudio.transforms.Resample(sr, 16000)

    PUNCT = set("，。！？；：、,.!?;:“”\"'‘’（）()《》【】—…·~～ ")

    def norm(t):
        return [c for c in t.lower() if c not in PUNCT and not c.isspace()]

    def recognise(a, t0, dur, k):
        a16 = resample(a.unsqueeze(0))[0].float().numpy()
        # a neutral prompt keeps Whisper in simplified Chinese; prompting with the sentence itself
        # makes small models hallucinate
        res = wmodel.transcribe(a16, language="zh", word_timestamps=True, initial_prompt="以下是普通话的句子。",
                                condition_on_previous_text=False, fp16=torch.cuda.is_available())
        ws = []
        for seg in res.get("segments", []):
            for w in seg.get("words", []):
                wt = w["word"].strip()
                if wt:
                    ws.append({"text": wt, "start": round(t0 + max(0.0, w["start"]), 3),
                               "end": round(t0 + min(dur, w["end"]), 3), "sentence": k})
        return ws

    def trim(audio):
        a = audio[0]
        thr = 0.01 * a.abs().max()
        idx = (a.abs() > thr).nonzero()
        if len(idx):
            a = a[max(0, idx[0].item() - int(0.03 * sr)): idx[-1].item() + int(0.06 * sr)]
        return a

    for job in cfg["jobs"]:
        pieces, sentences, words, t = [], [], [], 0.0
        for s in job["sentences"]:
            k = len(sentences)
            best = None
            # QA: if what Whisper hears doesn't match the script, synthesise again (sampling differs)
            for attempt in range(int(cfg.get("retries", 3))):
                a = trim(synth(s["text"], job.get("prompt_wav", prompt_wav), job.get("prompt_text", prompt_text), job.get("instruct", instruct)))
                dur = a.shape[0] / sr
                ws = recognise(a, t, dur, k)
                ratio = difflib.SequenceMatcher(None, norm(s["text"]), norm("".join(w["text"] for w in ws)), autojunk=False).ratio()
                if best is None or ratio > best[0]:
                    best = (ratio, a, dur, ws)
                # English words are often misheard by Whisper, and short sentences give noisy
                # ratios: only a clear mismatch (< 0.6 on 6+ chars) means the TTS went wrong
                if ratio >= 0.6 or len(norm(s["text"])) < 6:
                    break
                print(f"retry {job['id']} sentence {k}: match {ratio:.2f}", flush=True)
            ratio, a, dur, ws = best
            pieces.append(a)
            sentences.append({"text": s["text"], "start": round(t, 3), "end": round(t + dur, 3), "match": round(ratio, 2)})
            words.extend(ws)
            t += dur
            pause = float(s.get("pause", 0.25))
            pieces.append(torch.zeros(int(pause * sr)))
            t += pause
        if pieces:
            pieces.pop()  # no trailing pause
        wav = torch.cat(pieces).unsqueeze(0)
        torchaudio.save(job["wav"], wav, sr)
        json.dump({"sentences": sentences, "words": words}, open(job["words"], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"ok {job['id']} {wav.shape[1] / sr:.2f}s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
