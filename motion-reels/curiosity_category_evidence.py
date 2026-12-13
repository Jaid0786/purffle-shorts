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

# Additional official-source candidates; live screening is required.
for category, candidates in {
  "Amazing Science Facts": [
    [
      "Dark matter",
      "https://science.nasa.gov/universe/dark-matter/",
      "dark matter"
    ],
    [
      "Dark energy",
      "https://science.nasa.gov/universe/dark-energy/",
      "dark energy"
    ],
    [
      "Neutrinos",
      "https://home.cern/science/physics/neutrinos",
      "neutrino"
    ],
    [
      "Cosmic rays",
      "https://home.cern/science/physics/cosmic-rays",
      "cosmic"
    ],
    [
      "Standard Model",
      "https://home.cern/science/physics/standard-model",
      "standard model"
    ]
  ],
  "Human Psychology & Body": [
    [
      "Anxiety",
      "https://www.nimh.nih.gov/health/topics/anxiety-disorders",
      "anxiety"
    ],
    [
      "Bipolar disorder",
      "https://www.nimh.nih.gov/health/topics/bipolar-disorder",
      "bipolar"
    ],
    [
      "ADHD",
      "https://www.nimh.nih.gov/health/topics/attention-deficit-hyperactivity-disorder-adhd",
      "adhd"
    ],
    [
      "OCD",
      "https://www.nimh.nih.gov/health/topics/obsessive-compulsive-disorder-ocd",
      "ocd"
    ],
    [
      "PTSD",
      "https://www.nimh.nih.gov/health/topics/post-traumatic-stress-disorder-ptsd",
      "ptsd"
    ]
  ],
  "Space & Universe": [
    [
      "Mars",
      "https://science.nasa.gov/mars/",
      "mars"
    ],
    [
      "Jupiter",
      "https://science.nasa.gov/jupiter/",
      "jupiter"
    ],
    [
      "Saturn",
      "https://science.nasa.gov/saturn/",
      "saturn"
    ],
    [
      "Neptune",
      "https://science.nasa.gov/neptune/",
      "neptune"
    ],
    [
      "Uranus",
      "https://science.nasa.gov/uranus/",
      "uranus"
    ],
    [
      "Mercury",
      "https://science.nasa.gov/mercury/",
      "mercury"
    ],
    [
      "Venus",
      "https://science.nasa.gov/venus/",
      "venus"
    ]
  ],
  "How Things Work": [
    [
      "GPS",
      "https://oceanservice.noaa.gov/facts/gps.html",
      "gps"
    ],
    [
      "Sonar",
      "https://oceanservice.noaa.gov/facts/sonar.html",
      "sonar"
    ],
    [
      "Radar",
      "https://oceanservice.noaa.gov/facts/radar.html",
      "radar"
    ],
    [
      "Satellites",
      "https://oceanservice.noaa.gov/facts/satellites.html",
      "satellite"
    ],
    [
      "Superconductivity",
      "https://home.cern/science/engineering/superconductivity",
      "superconduct"
    ]
  ],
  "What If Scenarios": [
    [
      "Coral bleaching scenario",
      "https://oceanservice.noaa.gov/facts/coral_bleach.html",
      "bleach"
    ],
    [
      "Ocean oxygen loss scenario",
      "https://oceanservice.noaa.gov/facts/hypoxia.html",
      "oxygen"
    ],
    [
      "Algal bloom scenario",
      "https://oceanservice.noaa.gov/facts/habharm.html",
      "algal"
    ],
    [
      "Storm surge scenario",
      "https://oceanservice.noaa.gov/facts/stormsurge-stormtide.html",
      "surge"
    ],
    [
      "Ocean current change scenario",
      "https://oceanservice.noaa.gov/facts/conveyor.html",
      "current"
    ]
  ],
  "Hidden History & Mysteries": [
    [
      "apollo-8 mission history",
      "https://www.nasa.gov/mission/apollo-8/",
      "apollo"
    ],
    [
      "apollo-12 mission history",
      "https://www.nasa.gov/mission/apollo-12/",
      "apollo"
    ],
    [
      "apollo-13 mission history",
      "https://www.nasa.gov/mission/apollo-13/",
      "apollo"
    ],
    [
      "apollo-15 mission history",
      "https://www.nasa.gov/mission/apollo-15/",
      "apollo"
    ],
    [
      "apollo-17 mission history",
      "https://www.nasa.gov/mission/apollo-17/",
      "apollo"
    ],
    [
      "voyager mission history",
      "https://www.nasa.gov/mission/voyager/",
      "voyager"
    ]
  ],
  "Amazing World Facts": [
    [
      "Ocean salt",
      "https://oceanservice.noaa.gov/facts/whysalty.html",
      "salt"
    ],
    [
      "Ocean color",
      "https://oceanservice.noaa.gov/facts/oceanblue.html",
      "blue"
    ],
    [
      "Ocean pressure",
      "https://oceanservice.noaa.gov/facts/pressure.html",
      "pressure"
    ],
    [
      "Ocean trenches",
      "https://oceanservice.noaa.gov/facts/marianatrench.html",
      "trench"
    ],
    [
      "Ocean sound",
      "https://oceanservice.noaa.gov/facts/sound.html",
      "sound"
    ],
    [
      "Ocean waves",
      "https://oceanservice.noaa.gov/facts/wavesinocean.html",
      "wave"
    ]
  ]
}.items():
    SOURCES[category].extend(candidates)

SOURCES["Amazing Science Facts"].extend([
    ("Subatomic particles","https://home.cern/science/physics/subatomic-particles/","quarks"),
    ("Fundamental forces","https://home.cern/science/physics/standard-model/","force"),
    ("Doubly charmed particle","https://home.cern/lhcb-collaboration-discovers-new-proton-particle/","quark"),
])
SOURCES["How Things Work"].extend([
    ("Lidar mapping","https://oceanservice.noaa.gov/facts/lidar.html","lidar"),
    ("Remote sensing","https://oceanservice.noaa.gov/facts/remotesensing.html","sensor"),
    ("Acoustic backscatter","https://oceanservice.noaa.gov/facts/backscatter.html","backscatter"),
])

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
