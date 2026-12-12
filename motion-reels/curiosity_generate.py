"""Generate review-only educational drafts from supplied evidence."""
import json
import os
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from curiosity_editorial import PROMPT, BEATS, validate

BASE="https://generativelanguage.googleapis.com/v1beta/"
def request(path, payload=None):
    headers={"x-goog-api-key":os.environ["GEMINI_API_KEY"],"Content-Type":"application/json"}
    with urlopen(Request(BASE+path,data=None if payload is None else json.dumps(payload).encode(),headers=headers),timeout=120) as response:
        return json.load(response)

def generate(topic, category, claims, documents):
    models=request("models").get("models",[])
    names=[m["name"] for m in models if "generateContent" in m.get("supportedGenerationMethods",[]) and "flash" in m["name"] and not any(x in m["name"] for x in ("image","audio","tts","live"))]
    names.sort(key=lambda n:("3.1-flash-lite" not in n, "preview" in n, "latest" in n, "lite" not in n,n))
    shape={"category":category,"title":"category emoji + question? #Shorts","scenes":[{"beat":b,"speech":[{"text":"Hindi narration","caption":"Hindi caption","visual":"specific animation","claim_ids":["claim ID"]}]} for b in BEATS]}
    prompt=PROMPT+"\n"+json.dumps({"topic":topic,"category":category,"claims":claims,"shape":shape},ensure_ascii=False)
    for name in names[:5]:
        for attempt in range(2):
            try:
                result=request(name+":generateContent",{"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"responseMimeType":"application/json","maxOutputTokens":8192,"responseSchema":{"type":"OBJECT","properties":{"title":{"type":"STRING"},"scenes":{"type":"ARRAY","items":{"type":"OBJECT","properties":{"beat":{"type":"STRING"},"speech":{"type":"ARRAY","items":{"type":"OBJECT","properties":{"text":{"type":"STRING"},"caption":{"type":"STRING"},"visual":{"type":"STRING"},"claim_ids":{"type":"ARRAY","items":{"type":"STRING"}}},"required":["text","caption","visual","claim_ids"]}}},"required":["beat","speech"]}}},"required":["title","scenes"]}}})
                brief=json.loads(result["candidates"][0]["content"]["parts"][0]["text"])
                brief["category"]=category
                brief["claims"]=claims
                brief["topic"]=topic
                validate(brief,documents)
                return brief
            except HTTPError as e:
                print(name,e.code,flush=True)
                if e.code==404: break
                time.sleep(60*(attempt+1) if e.code==429 else 5)
            except (ValueError,KeyError,IndexError,TypeError,TimeoutError) as e:
                print(name,"draft rejected",type(e).__name__,str(e)[:200],flush=True)
                time.sleep(5)
    raise RuntimeError("No valid draft; publishing prohibited")
