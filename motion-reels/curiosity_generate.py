"""Generate review-only educational drafts from supplied evidence."""
import json
import os
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from curiosity_editorial import PROMPT, BEATS, validate

from topic_rotation import ROTATION

BASE="https://generativelanguage.googleapis.com/v1beta/"
def request(path, payload=None):
    headers={"x-goog-api-key":os.environ["GEMINI_API_KEY"],"Content-Type":"application/json"}
    with urlopen(Request(BASE+path,data=None if payload is None else json.dumps(payload).encode(),headers=headers),timeout=120) as response:
        return json.load(response)

def generate(topic, category, claims, documents, audit_feedback=""):
    models=request("models").get("models",[])
    names=[m["name"] for m in models if "generateContent" in m.get("supportedGenerationMethods",[]) and "flash" in m["name"] and not any(x in m["name"] for x in ("image","audio","tts","live"))]
    names.sort(key=lambda n:("3.1-flash-lite" not in n, "preview" in n, "latest" in n, "lite" not in n,n))
    emoji={c:e for e,c in ROTATION}[category]
    shape={"category":category,"title":emoji+" Hindi curiosity question? #Shorts","scenes":[{"beat":b,"speech":[{"text":"Hindi narration","caption":"Hindi caption","visual":"specific animation","claim_ids":["claim ID"]}]} for b in BEATS]}
    prompt=PROMPT+"\n"+json.dumps({"topic":topic,"category":category,"claims":claims,"shape":shape},ensure_ascii=False)
    feedback="Use only facts directly supported by exact evidence excerpts. Avoid unsupported analogies and additional facts. "+audit_feedback
    for name in names[:3]:
        for attempt in range(2):
            try:
                result=request(name+":generateContent",{"contents":[{"parts":[{"text":prompt+"\nUse exactly this title prefix: "+emoji+" and suffix: #Shorts. Count whitespace-separated words in text fields only, excluding captions and visual instructions. Target 100 total: hook 12, context 18, explanation 25, example 20, takeaway 17, CTA 8 words. "+feedback}]}],"generationConfig":{"responseMimeType":"application/json","maxOutputTokens":8192,"responseSchema":{"type":"OBJECT","properties":{"title":{"type":"STRING"},"scenes":{"type":"ARRAY","items":{"type":"OBJECT","properties":{"beat":{"type":"STRING"},"speech":{"type":"ARRAY","items":{"type":"OBJECT","properties":{"text":{"type":"STRING"},"caption":{"type":"STRING"},"visual":{"type":"STRING"},"claim_ids":{"type":"ARRAY","items":{"type":"STRING"}}},"required":["text","caption","visual","claim_ids"]}}},"required":["beat","speech"]}}},"required":["title","scenes"]}}})
                brief=json.loads(result["candidates"][0]["content"]["parts"][0]["text"])
                title=brief["title"].strip().removesuffix("#Shorts").strip()
                title=title.removeprefix(emoji).strip()
                title=title.rstrip(" ?？")
                if title:
                    brief["title"]=emoji+" "+title+"? #Shorts"
                brief["category"]=category
                brief["claims"]=claims
                brief["topic"]=topic
                validate(brief,documents)
                return brief
            except HTTPError as e:
                print(name,e.code,flush=True)
                if e.code in (400,403,404,429): break
                time.sleep(5*(attempt+1))
            except (ValueError,KeyError,IndexError,TypeError,TimeoutError) as e:
                print(name,"draft rejected",type(e).__name__,str(e)[:200],flush=True)
                feedback="Use only supplied evidence. "+audit_feedback+" Correct previous validation error: "+str(e)[:300]
                if "Narration outside word target" in str(e):
                    feedback+=" Rewrite the previous narration to approximately 100 words, preserving supported facts and six beats. Previous draft: "+json.dumps(brief["scenes"],ensure_ascii=False)
                time.sleep(2)
    raise RuntimeError("No valid draft; publishing prohibited")
