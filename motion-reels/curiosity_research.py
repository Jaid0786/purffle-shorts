"""Discover candidate evidence; discovery is not factual verification."""
import json
import re
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from topic_rotation import daily_category

QUERIES = {
    "Amazing Science Facts": "physics chemistry science",
    "Human Psychology & Body": "human brain psychology physiology",
    "Space & Universe": "astronomy planets stars",
    "How Things Work": "engineering machines technology",
    "What If Scenarios": "physics hypothetical thought experiment",
    "Hidden History & Mysteries": "archaeology ancient history",
    "Amazing World Facts": "geography natural world",
}
def discover(category):
    query = QUERIES[category]
    url = "https://en.wikipedia.org/w/api.php?" + urlencode({"action":"query","list":"search","srsearch":query,"srlimit":30,"format":"json"})
    with urlopen(Request(url,headers={"User-Agent":"KatariaVerseResearch/1.0 (educational topic discovery)"}),timeout=30) as response:
        rows=json.load(response)["query"]["search"]
    return [{"topic":r["title"],"category":category,"source":"https://en.wikipedia.org/?curid="+str(r["pageid"]),"status":"requires_independent_verification"} for r in rows]

def select(candidates, category, previous=()):
    normalize=lambda s: " ".join(re.findall(r"\w+",s.casefold()))
    seen={normalize(s) for s in previous}
    selected=[]
    for row in candidates:
        key=normalize(row["topic"])
        if row["category"]!=category or not key or key in seen:
            continue
        seen.add(key)
        selected.append(row)
        if len(selected)==5:
            return selected
    raise ValueError("Insufficient distinct candidates; do not publish")

if __name__=="__main__":
    category=daily_category()["category"]
    print(json.dumps(select(discover(category),category),ensure_ascii=False,indent=2))
