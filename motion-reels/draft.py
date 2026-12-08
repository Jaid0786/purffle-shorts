"""Draft a motion reel from verified facts using a local Ollama model."""
import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen

from editorial import BEATS, EDITORIAL_PROMPT, validate_brief

SHAPE = {
    "topic": "one specific task",
    "title": "short headline",
    "description": "specific user benefit",
    "hashtags": ["#AITools", "#HinglishTech"],
    "editorial": {"example": "one concrete example", "free_terms": "verified terms"},
    "scenes": [{
        "beat": beat,
        "kicker": "short scene label",
        "headline": "short on-screen headline",
        "panelLabel": "demo panel label",
        "cards": [{"icon": "TXT", "title": "concrete step", "detail": "visible result"}],
        "speech": [{"text": "छोटा बोला हुआ वाक्य।", "caption": "Roman Hinglish caption."}],
    } for beat in BEATS],
}


def draft(evidence: dict, model: str) -> dict:
    expected = {"tool", "method", "terms"}
    facts = evidence["claims"]
    if not expected <= {fact["beat"] for fact in facts}:
        raise ValueError("Provide verified capability, usage and free terms.")
    prompt = json.dumps({"verified_evidence": evidence, "output_shape": SHAPE}, ensure_ascii=False)
    request = Request(
        "http://127.0.0.1:11434/api/chat",
        data=json.dumps({
            "model": model, "stream": False, "format": "json",
            "messages": [{"role": "system", "content": EDITORIAL_PROMPT},
                         {"role": "user", "content": prompt}],
            "options": {"temperature": 0.35},
        }).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=180) as response:
        result = json.loads(json.load(response)["message"]["content"])
    result["sources"] = list(dict.fromkeys(fact["source"] for fact in facts))
    result["editorial"] = {
        "example": evidence["example"],
        "free_terms": evidence["free_terms"],
        "claims": facts,
    }
    for scene in result["scenes"]:
        scene["kind"] = "steps"
        if not 1 <= len(scene["cards"]) <= 3:
            raise ValueError("Use between one and three demo cards per scene.")
    validate_brief(result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--model", required=True, help="Name of an installed local Ollama model")
    args = parser.parse_args()
    brief = draft(json.loads(args.evidence.read_text()), args.model)
    args.output.write_text(json.dumps(brief, ensure_ascii=False, indent=2) + "\n")
