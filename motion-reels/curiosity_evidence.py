"""Evidence gate: exact excerpts establish provenance, not entailment."""
from urllib.parse import urlsplit
import re

HOSTS={"science.nasa.gov","www.nasa.gov","www.noaa.gov","oceanservice.noaa.gov","www.nih.gov","www.nimh.nih.gov","www.usgs.gov","www.si.edu","naturalhistory.si.edu","www.britannica.com","www.cern.ch","home.cern"}
def normalize(s):
    return " ".join(s.split()).casefold()

def screen(claims, documents):
    if not claims:
        raise ValueError("No claims")
    for claim in claims:
        url=claim["source"]
        parsed=urlsplit(url)
        if parsed.scheme!="https" or parsed.hostname not in HOSTS:
            raise ValueError("Unapproved evidence source")
        quote=normalize(claim["quote"])
        if len(quote)<30 or quote not in normalize(documents.get(url,"")):
            raise ValueError("Evidence excerpt missing")
        if not claim["statement"].strip():
            raise ValueError("Empty claim")
    return "evidence_screened_requires_semantic_review"
