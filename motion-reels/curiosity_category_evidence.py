"""Curated source candidates; semantic audit remains mandatory before rendering."""
import re
from curiosity_live_evidence import fetch
from curiosity_evidence import screen

SOURCES = {
    "Amazing Science Facts": [("Antimatter","https://home.cern/science/physics/antimatter","antimatter"),("Higgs boson","https://home.cern/science/physics/higgs-boson","higgs")],
    "Human Psychology & Body": [("Stress","https://www.nimh.nih.gov/health/publications/so-stressed-out-fact-sheet","stress"),("Depression","https://www.nimh.nih.gov/health/topics/depression","depression")],
    "Space & Universe": [("Black holes","https://science.nasa.gov/universe/black-holes/","black hole"),("Stars","https://science.nasa.gov/universe/stars/","star")],
    "How Things Work": [("Particle accelerators","https://home.cern/science/accelerators","accelerator"),("Particle detectors","https://home.cern/science/experiments/how-detector-works","detector")],
    "What If Scenarios": [("Sea level rise scenario","https://oceanservice.noaa.gov/facts/sealevel.html","sea level"),("Ocean acidification scenario","https://oceanservice.noaa.gov/facts/acidification.html","carbon dioxide")],
    "Hidden History & Mysteries": [("History of CERN","https://home.cern/about/who-we-are/our-history","cern"),("History of the web","https://home.cern/science/computing/birth-web","web"),("History of Hubble","https://science.nasa.gov/mission/hubble/overview/","hubble"),("Apollo 11 history","https://www.nasa.gov/mission/apollo-11/","apollo")],
    "Amazing World Facts": [("Ocean depth","https://oceanservice.noaa.gov/facts/oceandepth.html","ocean"),("Ocean tides","https://oceanservice.noaa.gov/facts/tides.html","tide")],
}

def collect(category, excluded=()):
    excluded={x.casefold().strip() for x in excluded}
    results=[]
    for topic,url,keyword in SOURCES[category]:
        if topic.casefold() in excluded:
            continue
        try:
            document=fetch(url)
            sentences=re.split(r"(?<=[.!?])\s+",document)
            matches=[s for s in sentences if 55<=len(s)<=350 and keyword in s.casefold() and s.endswith(".")]
            if not matches:
                raise ValueError("No matching excerpt")
            claims=[dict(id=f"c{i+1}",source=url,quote=q,statement=q) for i,q in enumerate(dict.fromkeys(matches[:3]))]
            screen(claims,{url:document})
            results.append(dict(topic=topic,category=category,claims=claims,status="provenance_screened_semantic_review_pending"))
        except (OSError,ValueError) as error:
            print(f"Source unavailable: {topic}: {type(error).__name__}: {error}")
    if not results:
        raise ValueError(f"No live evidence for {category}")
    return results
