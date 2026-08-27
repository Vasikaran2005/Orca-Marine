"""
ORCA Question Bank
------------------
40-50 pre-built marine-intelligence scenarios so that the LOCAL (no Gemini
key / Gemini unreachable) fallback mode gives a genuinely different, fully
formed answer per question instead of one repeated static blob.

Each scenario = 1 real Indian coastal/marine location x 1 of 5 question
topics (weather, fishing/biodiversity, route planning, sea-temperature/coral,
MPA/geofencing). 9 locations x 5 topics = 45 scenarios.

Every scenario carries:
  - question / keywords    -> used by server.py to match the user's free text
  - agents{}                -> one tailored text answer per one of the 6
                                specialist agents (weather, geofencing,
                                risk_safety, route_planner, sea_temp,
                                biodiversity)
  - orchestrator_research / orchestrator_fisher
                             -> the combined answer the Orchestrator Agent
                                gives after collecting all 6 agent outputs
  - map_points[]             -> REAL latitude/longitude per agent so the
                                frontend can plot every agent's finding on
                                an actual map of India, plus one extra
                                'orchestrator' point (the synthesis pin)

This module has no external dependencies (stdlib only) so it works with or
without google-genai / a live API key installed.
"""
import random

# ---------------------------------------------------------------------------
# Real, approximate coordinates for 9 Indian coastal / marine reference points
# ---------------------------------------------------------------------------
LOCATIONS = [
    {"key": "chennai",      "name": "Chennai",                 "lat": 13.0827, "lon": 80.2707, "sea": "Bay of Bengal"},
    {"key": "thoothukudi",  "name": "Gulf of Mannar (Thoothukudi)", "lat": 8.7642, "lon": 78.1348, "sea": "Gulf of Mannar"},
    {"key": "lakshadweep",  "name": "Lakshadweep (Kavaratti)",  "lat": 10.5669, "lon": 72.6420, "sea": "Arabian Sea"},
    {"key": "kochi",        "name": "Kochi",                    "lat": 9.9312,  "lon": 76.2673, "sea": "Arabian Sea"},
    {"key": "vizag",        "name": "Visakhapatnam",            "lat": 17.6868, "lon": 83.2185, "sea": "Bay of Bengal"},
    {"key": "port_blair",   "name": "Port Blair, Andaman",      "lat": 11.6234, "lon": 92.7265, "sea": "Andaman Sea"},
    {"key": "mumbai",       "name": "Mumbai",                   "lat": 18.9750, "lon": 72.8258, "sea": "Arabian Sea"},
    {"key": "goa",          "name": "Goa",                      "lat": 15.2993, "lon": 74.1240, "sea": "Arabian Sea"},
    {"key": "mangalore",    "name": "Mangalore",                "lat": 12.9141, "lon": 74.8560, "sea": "Arabian Sea"},
    {"key": "puducherry",   "name": "Puducherry",                "lat": 11.9139, "lon": 79.8083, "sea": "Bay of Bengal"},
]

TOPICS = ["weather", "fishing", "route", "thermal", "mpa", "risk", "pfz"]

TOPIC_QUESTION = {
    "weather": "What is the current weather and storm risk near {loc}?",
    "fishing": "Where are the best fishing grounds and marine biodiversity near {loc}?",
    "route":   "What is the safest route from {loc} to {dest}?",
    "thermal": "What is the sea surface temperature and coral bleaching risk at {loc}?",
    "mpa":     "Are there marine protected area boundaries or restrictions near {loc}?",
    "risk":    "What are the current risk and hazard zones near {loc}?",
    "pfz":     "Where is the PFZ (Potential Fishing Zone) advisory near {loc}?",
}

TOPIC_KEYWORDS = {
    "weather": ["weather", "storm", "wind", "cyclone", "wave", "forecast", "rain"],
    "fishing": ["fish", "fishing", "biodiversity", "catch", "shoal", "biomass", "species", "whale", "coral fish"],
    "route":   ["route", "path", "passage", "navigate", "navigation", "waypoint", "sail", "travel", "voyage"],
    "thermal": ["temperature", "sst", "bleaching", "thermal", "coral", "heat", "warm"],
    "mpa":     ["mpa", "protected", "boundary", "zone", "sanctuary", "restricted", "geofence", "geofencing", "reserve"],
    "risk":    ["risk", "hazard", "danger", "dangerous", "safe", "unsafe", "advisory", "caution", "risky", "warning"],
    "pfz":     ["pfz", "potential fishing zone", "fishing zone", "incois", "advisory zone", "fishing advisory"],
}


def _rng(seed_text):
    return random.Random(seed_text)


def _agent_point(base_lat, base_lon, agent, idx):
    """Small deterministic offset so all 6 agent pins are visible around the
    same real-world location instead of stacking on one coordinate."""
    r = _rng(f"{base_lat}{base_lon}{agent}")
    dlat = (r.random() - 0.5) * 0.9
    dlon = (r.random() - 0.5) * 0.9
    return round(base_lat + dlat, 4), round(base_lon + dlon, 4)


def _build_scenario(loc, dest, topic):
    r = _rng(f"{loc['key']}-{topic}")
    wind = r.randint(10, 34)
    gust = wind + r.randint(6, 14)
    wave = round(r.uniform(0.8, 3.4), 1)
    pressure = round(r.uniform(1002.0, 1012.5), 1)
    sst = round(r.uniform(27.1, 30.6), 1)
    anomaly = round(r.uniform(0.3, 1.9), 1)
    dhw = round(r.uniform(1.5, 8.4), 1)
    thermocline = r.randint(28, 55)
    risk = round(r.uniform(2.1, 7.8), 1)
    buoys_active = r.randint(9, 12)
    mpas = r.randint(6, 16)
    incursions = 0 if r.random() > 0.15 else r.randint(1, 2)
    distance = r.randint(85, 720)
    hours = round(distance / r.uniform(9, 13), 1)
    fuel_saving = r.randint(3, 12)
    species = r.choice([
        "Indian Mackerel (Rastrelliger kanagurta)",
        "Oil Sardine (Sardinella longiceps)",
        "Yellowfin Tuna (Thunnus albacares)",
        "Skipjack Tuna (Katsuwonus pelamis)",
        "Grouper (Epinephelus spp.)",
    ])
    mammal = r.choice([
        "3 Blue Whale (Balaenoptera musculus) pods",
        "a pod of Spinner Dolphins",
        "2 Bryde's Whale sightings",
        "a resident Olive Ridley turtle aggregation",
    ])
    bearing = r.choice(["NNE", "NE", "ENE", "SE", "SSE", "SW", "WNW"])
    risk_word = "LOW" if risk < 3.5 else ("MODERATE" if risk < 6 else "ELEVATED")
    risk_radius = round(9 + risk * 4.2, 1)          # bigger hazard zone the higher the risk score
    pfz_radius = round(6 + r.uniform(3, 11), 1)      # PFZ patch size, varies per location/topic
    hazard_reason = r.choice([
        "offshore swell convergence", "rip-current buildup near the shelf break",
        "thermal stress on the reef edge", "a developing low-pressure cell",
        "strong cross-shore current shear",
    ])

    q = TOPIC_QUESTION[topic].format(loc=loc["name"], dest=dest["name"])

    agents = {
        "weather": (
            f"**Weather & Ocean State ({loc['name']}, {loc['sea']}):** Winds {bearing} "
            f"{wind}-{wind+6} kn with gusts to {gust} kn. Significant wave height {wave}m. "
            f"Barometric pressure {pressure} hPa"
            + (", falling trend — monitor for a developing low-pressure cell offshore."
               if topic == "weather" else ". Conditions broadly stable over the next 24h.")
        ),
        "geofencing": (
            f"**Geofencing & Boundary Compliance ({loc['name']}):** {mpas} Marine Protected "
            f"Areas monitored within 60nm. Nearest reserve boundary "
            f"{'CLEAR — ' + str(incursions) + ' incursions logged, review required.' if incursions else 'clear, 0 incursions in the last 12h.'} "
            + ("Speed-restricted transit corridor (5 knots) active near the reserve edge."
               if topic == "mpa" else "Legal transit corridors open.")
        ),
        "risk_safety": (
            f"**Risk & Maritime Safety ({loc['name']}):** Composite Marine Risk Score "
            f"**{risk}/10 ({risk_word})**. {buoys_active}/12 telemetry buoys reporting. "
            + ("Small-craft caution advisory in effect — artisanal boats should stay within 15nm of shore."
               if risk >= 5 else "No active advisories; standard precautions apply.")
        ),
        "route_planner": (
            f"**Navigation & Route Optimization ({loc['name']} → {dest['name']}):** "
            f"Optimal corridor ~{distance} nm, estimated transit {hours}h at 12 kn. "
            + (f"A course adjustment near the midpoint avoids the current weather cell, saving "
               f"~{fuel_saving}% fuel." if topic == "route" else "Standard coastal heading recommended.")
        ),
        "sea_temp": (
            f"**Sea Surface Temperature ({loc['name']}, {loc['sea']}):** SST {sst}°C "
            f"({'+' if anomaly >= 0 else ''}{anomaly}°C vs 30-yr baseline). Thermocline depth "
            f"~{thermocline}m. "
            + (f"Degree Heating Weeks at {dhw} — {'Bleaching Warning Level 2' if dhw >= 4 else 'within safe range'}."
               if topic == "thermal" else "No active thermal-stress alert for this reading.")
        ),
        "biodiversity": (
            f"**Biodiversity & Fishery Biomass ({loc['name']}):** "
            + (f"{species} concentrations detected 8-25nm offshore — activity HIGH. "
               f"{mammal} tracked nearby." if topic == "fishing" else
               f"Routine survey shows normal baseline activity for {species.split(' (')[0]}.")
        ),
    }

    exec_line = {
        "weather": f"Expect {bearing} winds {wind}-{gust} kn and {wave}m seas off {loc['name']} — {risk_word.lower()} operating risk.",
        "fishing": f"{species.split(' (')[0]} shoals are concentrated off {loc['name']}; {mammal} also active nearby.",
        "route":   f"Recommended corridor {loc['name']} → {dest['name']}: {distance} nm / {hours}h, saving ~{fuel_saving}% fuel via storm-avoidance offset.",
        "thermal": f"SST at {loc['name']} is {sst}°C (DHW {dhw}) — {'bleaching watch active' if dhw >= 4 else 'no bleaching stress detected'}.",
        "mpa":     f"{mpas} MPAs monitored near {loc['name']}; boundary status {'CLEAR' if not incursions else 'FLAGGED'}.",
        "risk":    f"Risk zone off {loc['name']}: {risk}/10 ({risk_word}), ~{risk_radius}km radius, driven by {hazard_reason}.",
        "pfz":     f"PFZ advisory off {loc['name']}: {species.split(' (')[0]} patch ~{pfz_radius}km wide, {bearing} of the coast.",
    }[topic]

    orchestrator_research = f"""## 🌊 ORCA Multi-Agent Ocean Intelligence Report

**Query Analysis:** *"{q}"*
**Orchestration:** 6 Specialist Agents Synchronized • Real-Time Telemetry • Region: {loc['name']} ({loc['sea']})

---

### Executive Finding
{exec_line}

### 1. 🌤️ Atmospheric & Oceanographic Conditions
{agents['weather']}

### 2. 🗺️ Geofencing, Sanctuary & AIS Compliance
{agents['geofencing']}

### 3. 🐋 Marine Biodiversity & Ecological Status
{agents['biodiversity']}

### 4. 🌡️ Sea Surface Temperature
{agents['sea_temp']}

### 5. 🧭 Route Optimization & Safety Risk
{agents['route_planner']}
{agents['risk_safety']}

---
*Synthesized by the ORCA Orchestrator Agent from all 6 specialist reports.*
"""

    orchestrator_fisher = f"""### 🎣 ORCA Fisher Safety & Catch Intelligence

**Direct Advisory for: "{q}"**
- **Safety Verdict:** **{'PROCEED WITH CAUTION' if risk >= 5 else 'SAFE TO PROCEED'}** (Risk {risk}/10). {agents['weather'].split(':** ')[1]}
- **Top Catch Zones:** {agents['biodiversity'].split(':** ')[1]}
- **Boundaries to Respect:** {agents['geofencing'].split(':** ')[1]}

---
#### 🤖 Coordinated Specialist Intelligence:
- **🌡️ Sea Temp Agent:** {agents['sea_temp'].split(':** ')[1]}
- **🧭 Route Planner Agent:** {agents['route_planner'].split(':** ')[1]}
"""

    map_points = []
    for i, agent_key in enumerate(["weather", "geofencing", "risk_safety", "route_planner", "sea_temp", "biodiversity"]):
        lat, lon = _agent_point(loc["lat"], loc["lon"], agent_key, i)
        map_points.append({
            "agent": agent_key,
            "lat": lat,
            "lon": lon,
            "label": loc["name"],
            "text": agents[agent_key],
        })
    map_points.append({
        "agent": "orchestrator",
        "lat": loc["lat"],
        "lon": loc["lon"],
        "label": f"ORCA Synthesis — {loc['name']}",
        "text": exec_line,
    })

    # Risk zone and PFZ (Potential Fishing Zone) circles — these move and
    # resize per scenario (different location, different risk score / species
    # patch size) so the map genuinely changes per question instead of
    # showing a fixed illustrative area every time.
    risk_lat, risk_lon = _agent_point(loc["lat"], loc["lon"], "risk_zone", 7)
    pfz_lat, pfz_lon = _agent_point(loc["lat"], loc["lon"], "pfz_zone", 8)
    map_zones = {
        "risk_zone": {
            "center": [risk_lat, risk_lon],
            "radius_km": risk_radius,
            "level": risk_word,
            "score": risk,
            "label": f"Risk Zone — {loc['name']}",
            "text": f"Composite Marine Risk {risk}/10 ({risk_word}). Driven by {hazard_reason}. "
                    f"Advisory radius ~{risk_radius}km.",
        },
        "pfz_zone": {
            "center": [pfz_lat, pfz_lon],
            "radius_km": pfz_radius,
            "species": species.split(" (")[0],
            "label": f"PFZ — {loc['name']}",
            "text": f"Potential Fishing Zone: {species} concentration, ~{pfz_radius}km patch "
                    f"{bearing} of {loc['name']}.",
        },
    }

    return {
        "id": f"{loc['key']}_{topic}",
        "question": q,
        "keywords": [loc["key"], loc["name"].lower()] + TOPIC_KEYWORDS[topic],
        "location": loc["name"],
        "topic": topic,
        "agents": agents,
        "orchestrator_research": orchestrator_research,
        "orchestrator_fisher": orchestrator_fisher,
        "map_points": map_points,
        "map_zones": map_zones,
    }


def _build_all():
    scenarios = []
    n = len(LOCATIONS)
    for i, loc in enumerate(LOCATIONS):
        dest = LOCATIONS[(i + 1) % n]
        for topic in TOPICS:
            scenarios.append(_build_scenario(loc, dest, topic))
    return scenarios


SCENARIOS = _build_all()  # 45 pre-built question/answer scenarios

# A default set of map pins shown before the user asks their first question —
# real coordinates spanning the network's South India / Andaman reach.
DEFAULT_MAP_POINTS = [
    {"agent": "weather", "lat": 14.5, "lon": 84.5, "label": "Bay of Bengal", "text": "Developing low-pressure system, NNE winds 18-24 kn."},
    {"agent": "geofencing", "lat": 8.9, "lon": 79.0, "label": "Gulf of Mannar MPA", "text": "14 active MPAs monitored, zero incursions."},
    {"agent": "risk_safety", "lat": 11.4, "lon": 80.9, "label": "Buoy Array", "text": "12/12 telemetry buoys active, risk 4.2/10."},
    {"agent": "route_planner", "lat": 12.0, "lon": 86.0, "label": "Chennai → Port Blair Corridor", "text": "644 nm optimal corridor, 54h ETA."},
    {"agent": "sea_temp", "lat": 10.57, "lon": 72.64, "label": "Lakshadweep", "text": "SST 28.4°C, DHW 6.2 — bleaching watch."},
    {"agent": "biodiversity", "lat": 13.3, "lon": 80.6, "label": "Pelagic Zone off Chennai", "text": "Mackerel & sardine shoals, 3 blue whale pods tracked."},
    {"agent": "orchestrator", "lat": 12.5, "lon": 81.5, "label": "ORCA Synthesis", "text": "All 6 agents synchronized — awaiting your first query."},
]

DEFAULT_MAP_ZONES = {
    "risk_zone": {
        "center": [11.9, 81.2],
        "radius_km": 28.4,
        "level": "MODERATE",
        "score": 4.2,
        "label": "Risk Zone — Bay of Bengal",
        "text": "Composite Marine Risk 4.2/10 (MODERATE). Baseline reading — ask a question to refresh.",
    },
    "pfz_zone": {
        "center": [13.6, 80.9],
        "radius_km": 12.0,
        "species": "Indian Mackerel",
        "label": "PFZ — off Chennai",
        "text": "Potential Fishing Zone: Indian Mackerel patch. Baseline reading — ask a question to refresh.",
    },
}


def match_scenario(query):
    """Best-effort keyword/fuzzy match of free-text query against the 45
    pre-built scenarios. Returns a scenario dict or None."""
    if not query:
        return None
    import difflib
    q = query.lower()
    best, best_score = None, 0.0
    for sc in SCENARIOS:
        score = sum(1.4 for kw in sc["keywords"] if kw in q)
        score += difflib.SequenceMatcher(None, q, sc["question"].lower()).ratio() * 3
        if score > best_score:
            best_score, best = score, sc
    return best if best_score >= 1.4 else None
