"""Retrieve live source text; provenance alone is not semantic verification."""
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
from curiosity_evidence import HOSTS, screen
import re

class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts=[]
        self.skip=0
    def handle_starttag(self, tag, attrs):
        if tag in ("script","style"): self.skip+=1
    def handle_endtag(self, tag):
        if tag in ("script","style"): self.skip=max(0,self.skip-1)
    def handle_data(self, data):
        if not self.skip: self.parts.append(data)

def fetch(url):
    p=urlsplit(url)
    if p.scheme!="https" or p.hostname not in HOSTS: raise ValueError("Unapproved source")
    with urlopen(Request(url,headers={"User-Agent":"KatariaVerseResearch/1.0"}),timeout=30) as r:
        final=urlsplit(r.geturl())
        if final.scheme!="https" or final.hostname not in HOSTS: raise ValueError("Unapproved redirect")
        raw=r.read(2000000).decode("utf-8",errors="replace")
    parser=Text()
    parser.feed(raw)
    return " ".join(" ".join(parser.parts).split())

def black_hole_evidence():
    url="https://science.nasa.gov/universe/black-holes/"
    document=fetch(url)
    sentences=re.split(r"(?<=[.!?])\s+",document)
    matches=[s for s in sentences if 40<=len(s)<=350 and "light" in s.lower() and "escape" in s.lower() and ("black hole" in s.lower() or "gravity" in s.lower())]
    if not matches: raise ValueError("No matching live source excerpt")
    quote=matches[0]
    claims=[dict(id="c1",source=url,quote=quote,statement=quote)]
    screen(claims,{url:document})
    return claims,{url:document}
