"""Educational brief contract, independent of the existing tech renderer."""
from curiosity_evidence import screen
from topic_rotation import ROTATION
import re

BEATS=("hook","context","explanation","example","takeaway","cta")
PROMPT="""Create an original 30–60 second educational Hindi/Hinglish short.
Use a calm, clear Indian male delivery, Devanagari spoken text, natural pauses,
and approximately 80–120 spoken words. Open with a curiosity question.
Explain the mechanism with a meaningful visual example and finish naturally.
For hypothetical scenarios distinguish assumptions from established facts.
Use only supplied evidence; never invent numbers or imply uncertain history is fact.
Each factual sentence must reference a supplied claim ID. Provide synchronized
visual instructions and captions for each narration phrase. Return six beats:
hook, context, explanation, example, takeaway, cta."""

def validate(brief, documents):
    categories={category:emoji for emoji,category in ROTATION}
    emoji=categories[brief["category"]]
    title=brief["title"]
    if not title.startswith(emoji+" ") or not title.endswith(" #Shorts") or len(title)>100 or "?" not in title:
        raise ValueError("Invalid curiosity title")
    if tuple(s["beat"] for s in brief["scenes"])!=BEATS:
        raise ValueError("Invalid scene sequence")
    claims=brief["claims"]
    screen(claims,documents)
    ids={c["id"] for c in claims}
    if len(ids)!=len(claims):
        raise ValueError("Duplicate claim ID")
    words=0
    for scene in brief["scenes"]:
        if not scene["speech"]:
            raise ValueError("Empty scene")
        for phrase in scene["speech"]:
            if not all(phrase.get(k,"").strip() for k in ("text","caption","visual")):
                raise ValueError("Missing synchronized content")
            if not set(phrase["claim_ids"])<=ids:
                raise ValueError("Unknown claim ID")
            if scene["beat"] not in ("hook","cta") and not phrase["claim_ids"]:
                raise ValueError("Missing evidence reference")
            words+=len(phrase["text"].split())
    if not 80<=words<=120:
        raise ValueError(f"Narration outside word target: actual {words} whitespace-separated words; required 80–120; target 100; adjust by {100-words:+d} words")
    return "requires_semantic_review_and_render_test"
