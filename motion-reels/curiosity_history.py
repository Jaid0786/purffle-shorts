"""Local durable reservation ledger; caller must persist it across cloud runs."""
import hashlib
import json
import os
import re
from pathlib import Path

def normalize(value):
    return " ".join(re.findall(r"\w+",value.casefold()))

def reserve(path, day, topics):
    path=Path(path)
    history=json.loads(path.read_text()) if path.exists() else {}
    if day in history:
        raise ValueError("Day already reserved")
    if len(topics)!=5:
        raise ValueError("Exactly five topics required")
    seen={normalize(r["topic"]) for batch in history.values() for r in batch}
    hashes={r["script_sha256"] for batch in history.values() for r in batch}
    batch=[]
    for row in topics:
        key=normalize(row["topic"])
        script=normalize(row["script"])
        digest=hashlib.sha256(script.encode()).hexdigest()
        if not key or not script or key in seen or digest in hashes:
            raise ValueError("Empty or duplicate topic or script")
        if row.get("verification")!="verified":
            raise ValueError("Unverified candidate")
        seen.add(key)
        hashes.add(digest)
        batch.append({"topic":row["topic"],"script_sha256":digest,"status":"reserved"})
    history[day]=batch
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(history,ensure_ascii=False,indent=2))
    os.replace(tmp,path)
    return batch
