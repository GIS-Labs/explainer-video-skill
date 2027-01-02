import json, sys, time, urllib.request
MODEL="qwen3:4b-instruct"
def chat(prompt, opts=None, tag=""):
    body = {"model":MODEL,"messages":[{"role":"user","content":prompt}],"think":False,"stream":True,"options":opts or {}}
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat", data=json.dumps(body).encode(), headers={"Content-Type":"application/json"})
    t0=time.time(); first=None; text=""; last=None
    with urllib.request.urlopen(req) as r:
        for line in r:
            d=json.loads(line)
            c=d.get("message",{}).get("content","")
            if c and first is None: first=time.time()-t0
            text+=c
            if d.get("done"): last=d
    tot=time.time()-t0
    res = dict(tag=tag, prompt=prompt, text=text, first_token_s=round(first,2), wall_s=round(tot,2),
        load_s=round(last["load_duration"]/1e9,2), eval_count=last["eval_count"], eval_rate=round(last["eval_count"]/(last["eval_duration"]/1e9),1),
        prompt_rate=round(last["prompt_eval_count"]/(last["prompt_eval_duration"]/1e9+1e-9),1))
    print(json.dumps(res, ensure_ascii=False, indent=1)); return res
out=[]
mode=sys.argv[1]
P1="用大白话解释一下什么是大模型，三句话以内。"
P2="帮我写一句周一早上给同事的问候，轻松一点，20字以内。"
if mode=="gpu":
    out.append(chat(P1, tag="gpu-cold")); out.append(chat(P2, tag="gpu-warm")); out.append(chat(P1, tag="gpu-warm2"))
elif mode=="cpu":
    out.append(chat(P1, {"num_gpu":0}, tag="cpu-cold")); out.append(chat(P2, {"num_gpu":0}, tag="cpu-warm"))
json.dump(out, open(f"bench-{mode}.json","w",encoding="utf8"), ensure_ascii=False, indent=1)
if mode=="long":
    P3="用大白话给完全不懂技术的人讲讲：在自己电脑上跑大模型有什么好处？分三点，每点两句话。"
    r=[chat(P3, tag="gpu-long"), chat(P3, {"num_gpu":0}, tag="cpu-long")]
    json.dump(r, open("bench-long.json","w",encoding="utf8"), ensure_ascii=False, indent=1)
