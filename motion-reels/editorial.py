"""Editorial contract shared by reel drafts and the render pipeline."""
import re
from urllib.parse import urlsplit

BEATS = ("hook", "tool", "method", "result", "terms", "cta")
PACING = {
    "hook": (1.04, 160), "tool": (1.02, 145), "method": (1.00, 145),
    "result": (1.03, 130), "terms": (1.02, 145), "cta": (1.02, 135),
}
PRONUNCIATION = {
    "MarkItDown": "मार्क इट डाउन", "PDF": "पी डी एफ", "DOCX": "डॉक एक्स",
    "PPTX": "पी पी टी एक्स", "OCR": "ओ सी आर", "API": "ए पी आई",
    "AI": "ए आई", "Markdown": "मार्कडाउन", "GitHub": "गिटहब",
    "CLI": "सी एल आई", "Python": "पाइथन", "JSON": "जे सॉन",
}
CAPTION_TERMS = {
    **{pronunciation: term for term, pronunciation in PRONUNCIATION.items()},
    "माइक्रोसॉफ्ट": "Microsoft", "व्हिस्पर": "Whisper", "ओलामा": "Ollama",
    "हैंड ब्रेक": "HandBrake", "एफ एफ एम पेग": "FFmpeg",
    "वर्ड": "Word", "पावरपॉइंट": "PowerPoint", "एम डी": "MD",
}
CAPTION_PATTERN = re.compile(r"(?<!\w)(?:" + "|".join(
    map(re.escape, sorted(CAPTION_TERMS, key=len, reverse=True))
) + r")(?!\w)")


def display_caption(text: str, authored: str) -> str:
    """Prefer edited Hindi captions and preserve old English-only dialogue."""
    if re.search(r"[\u0900-\u097f]", authored) or not re.search(r"[\u0900-\u097f]", text):
        return authored
    return CAPTION_PATTERN.sub(lambda match: CAPTION_TERMS[match.group()], text)


EDITORIAL_PROMPT = """Write an original Hindi/Hinglish Indian tech creator reel
around one real viewer problem and one practical example. Use these six beats in
order: hook, tool, method, result, terms, cta. Use a question or a visible
problem upfront. Name the tool, demonstrate the exact steps and specific output,
then explain the verified free terms or limits. Finish with a natural action
tied to the demo. Aim for 85–108 spoken words. Keep the delivery warm, calm and practical. Each short caption must match the spoken phrase. Write spoken Hindi in Devanagari
and pronunciation-friendly technical terms; write caption Hindi in Devanagari. Keep exact commands, filenames and
tool names in their original English spelling. Use short conversational clauses,
meaningful punctuation, and no filler, hype, unsupported metrics or claims.
Use only the supplied verified facts. If facts conflict or free terms are
unclear, do not claim the tool is free. Return the provided JSON shape only."""


def speech_parts(phrase):
    if isinstance(phrase, dict):
        return phrase["text"], phrase["caption"]
    text, caption = phrase
    return text, caption


def validate_brief(brief):
    """Validate editorial coverage and source identifiers for revised briefs."""
    if "editorial" not in brief:
        return  # Existing hand-written briefs remain renderable.
    scenes = brief["scenes"]
    if tuple(scene.get("beat") for scene in scenes) != BEATS:
        raise ValueError("Use the six editorial beats in order.")
    sources = brief.get("sources", [])
    for source in sources:
        url = urlsplit(source)
        if url.scheme != "https" or not url.hostname:
            raise ValueError(f"Require an HTTPS evidence URL: {source}")
    editorial = brief["editorial"]
    if not editorial.get("example") or not editorial.get("free_terms"):
        raise ValueError("Include a concrete example and verified free terms.")
    cited_beats = set()
    for claim in editorial.get("claims", []):
        if not claim.get("statement") or claim.get("source") not in sources:
            raise ValueError("Each factual claim needs a statement and listed source.")
        cited_beats.add(claim.get("beat"))
    if not {"tool", "method", "terms"} <= cited_beats:
        raise ValueError("Cite capability, usage and free terms before rendering.")
    for scene in scenes:
        if not scene.get("speech"):
            raise ValueError(f"Missing narration for {scene['beat']}")
        for phrase in scene["speech"]:
            text, caption = speech_parts(phrase)
            if not text.strip() or not caption.strip():
                raise ValueError("Narration and its caption must both contain text.")
