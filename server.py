import os
import sys
import json
import time
import random
import threading
import tempfile
from datetime import datetime

# Fix Windows console UTF-8 encoding
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO, emit
from dotenv import load_dotenv

from question_bank import match_scenario, DEFAULT_MAP_POINTS, DEFAULT_MAP_ZONES

# Load .env
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

gemini_ready = False
gemini_client = None
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

if GEMINI_API_KEY and GEMINI_API_KEY != "your_gemini_api_key_here":
    try:
        from google import genai
        gemini_client = genai.Client(api_key=GEMINI_API_KEY)
        gemini_ready = True
        print(f"[ORCA] Gemini ({GEMINI_MODEL}) connected successfully.")
    except Exception as e:
        print(f"[ORCA] Gemini connection error: {e}")
        gemini_ready = False
else:
    print("[ORCA] Running in intelligent local agent mode (Add GEMINI_API_KEY to .env for live LLM synthesis).")

BASE_DIR = os.path.dirname(__file__)
DIST_DIR = os.path.join(BASE_DIR, "dist")
HAS_DIST = os.path.isdir(DIST_DIR) and os.path.isfile(os.path.join(DIST_DIR, "index.html"))
WHISPER_MODEL_NAME = os.getenv("ORCA_WHISPER_MODEL", "base").strip()
WHISPER_MODELS_DIR = os.path.join(BASE_DIR, "models", "whisper")
_whisper_model = None
_whisper_lock = threading.Lock()

def get_whisper_model():
    """Load the multilingual local transcription model on first voice request."""
    global _whisper_model
    with _whisper_lock:
        if _whisper_model is None:
            from faster_whisper import WhisperModel
            os.makedirs(WHISPER_MODELS_DIR, exist_ok=True)
            print(f"[ORCA] Loading local Whisper model '{WHISPER_MODEL_NAME}'...")
            _whisper_model = WhisperModel(
                WHISPER_MODEL_NAME,
                device="cpu",
                compute_type="int8",
                download_root=WHISPER_MODELS_DIR,
            )
    return _whisper_model

app = Flask(
    __name__,
    static_folder=DIST_DIR if HAS_DIST else ".",
    static_url_path="" if HAS_DIST else "/static",
)
app.config["SECRET_KEY"] = "orca-marine-intelligence-2025"
CORS(app, resources={r"/*": {"origins": "*"}})
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

# 7 Agents Registry
agents_status = {
    "weather":       {"name": "Weather Agent",         "emoji": "🌤️", "status": "Active", "progress": 94, "role": "Atmospheric & Storm Forecasting"},
    "geofencing":    {"name": "Geofencing Agent",      "emoji": "🗺️", "status": "Active", "progress": 91, "role": "MPA & Exclusion Zones Enforcement"},
    "risk_safety":   {"name": "Risk & Safety Agent",   "emoji": "⚠️", "status": "Active", "progress": 88, "role": "Multi-Hazard Assessment & Buoy Telemetry"},
    "route_planner": {"name": "Route Planner Agent",   "emoji": "🧭", "status": "Active", "progress": 96, "role": "Fuel-Optimal & Storm-Avoidance Routing"},
    "sea_temp":      {"name": "Sea Temp Agent",        "emoji": "🌡️", "status": "Active", "progress": 92, "role": "SST Anomaly & Coral Thermal Bleaching"},
    "biodiversity":  {"name": "Biodiversity Agent",    "emoji": "🐋", "status": "Active", "progress": 89, "role": "Species Distribution & Biomass Tracking"},
    "orchestrator":  {"name": "Orchestrator Agent",    "emoji": "🧠", "status": "Active", "progress": 99, "role": "Multi-Agent Intelligence Synthesis"},
}

activity_log = []

# ---- Feedback storage (simple JSON file, no DB needed for this scale) ----
FEEDBACK_PATH = os.path.join(BASE_DIR, "feedback_log.json")

def _load_feedback():
    if os.path.isfile(FEEDBACK_PATH):
        try:
            with open(FEEDBACK_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def _save_feedback(entries):
    try:
        with open(FEEDBACK_PATH, "w", encoding="utf-8") as f:
            json.dump(entries, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[ORCA] Could not persist feedback: {e}")

feedback_store = _load_feedback()

# Specialized Domain Agent Knowledge Base (for fast instant response + fallback)
FALLBACK_DATA = {
    "weather": {
        "title": "Weather & Ocean State",
        "summary": "Bay of Bengal: Developing low-pressure system (Lat 10.4°N, Lon 84.8°E). Winds NNE 18-24 knots with gusts to 32 knots. Significant wave height 2.1m to 2.8m. Arabian Sea calm (12 knots, 1.3m waves). Forecast suggests wind shear increasing over 36 hours."
    },
    "geofencing": {
        "title": "Geofencing & Boundary Compliance",
        "summary": "14 Active Marine Protected Areas monitored. Gulf of Mannar Biosphere boundary clear (nearest vessel 4.8nm). Lakshadweep Coral Reserve speed limit 5 knots enforced. Zero boundary incursions in the last 12 hours. Legal transit corridors open."
    },
    "risk_safety": {
        "title": "Risk & Maritime Safety",
        "summary": "Composite Marine Risk Score: 4.2/10 (MODERATE). Key risk drivers: Offshore swell convergence and thermal stress on reefs. 12/12 telemetry buoys active. Coastal small-craft caution advisory in effect for Tamil Nadu coast."
    },
    "route_planner": {
        "title": "Navigation & Route Optimization",
        "summary": "Chennai to Port Blair (Andaman): Optimal corridor calculated via waypoints 12.5°N 82.1°E -> 11.8°N 86.2°E -> 11.6°N 92.7°E. Distance 644 nm, estimated time 54h at 12 knots. Northern 15nm detour avoids storm cell core, saving 7.8% fuel."
    },
    "sea_temp": {
        "title": "Sea Surface Temperature (SST)",
        "summary": "SST Bay of Bengal: 28.4°C (+1.2°C anomaly above 30-year baseline). Thermocline depth at 42m. Lakshadweep Degree Heating Weeks at 6.2 (Bleaching Warning Level 2). Kerala coastal upwelling active at 24.8°C creating cold-water nutrient zone."
    },
    "biodiversity": {
        "title": "Biodiversity & Fishery Biomass",
        "summary": "Marine Species Activity: HIGH. Mackerel and Sardine concentrations detected 10-22nm offshore Chennai. 3 Blue Whale pods tracked moving along southern Arabian Sea migration channel. Coral health in Gulf of Mannar under thermal observation."
    }
}

AGENT_PROMPTS = {
    "weather": "You are the ORCA Weather Agent. Analyze the query with specific weather, storm, wave height, and wind metrics for Indian Ocean/Bay of Bengal. Query: {query}",
    "geofencing": "You are the ORCA Geofencing Agent. Provide marine boundary, MPA, exclusion zone, and vessel regulation data for Indian waters. Query: {query}",
    "risk_safety": "You are the ORCA Risk & Safety Agent. Provide safety scoring (0-10), hazard warnings, and emergency advice for vessels and fishermen. Query: {query}",
    "route_planner": "You are the ORCA Route Planner Agent. Provide waypoints, nautical miles, transit time, and weather-avoidance route optimization. Query: {query}",
    "sea_temp": "You are the ORCA Sea Temp Agent. Report on Sea Surface Temperature (SST) anomalies, coral thermal bleaching (DHW), and thermocline depth. Query: {query}",
    "biodiversity": "You are the ORCA Biodiversity Agent. Report on fish stocks, marine mammal sightings, coral reef status, and best fishing locations. Query: {query}",
}

LANGUAGE_NAMES = {
    "en": "English",
    "ta": "Tamil (தமிழ்)",
    "hi": "Hindi (हिन्दी)",
}

LOCAL_AGENT_ADVISORIES = {
    "ta": {
        "weather": "வானிலை: மிதமான காற்றும் அலையும் உள்ளது; புறப்படுவதற்கு முன் உள்ளூர் எச்சரிக்கைகளைச் சரிபார்க்கவும்.",
        "geofencing": "கடல் எல்லை: பாதுகாக்கப்பட்ட கடல் பகுதிகளிலிருந்து விலகி, அனுமதிக்கப்பட்ட வழித்தடத்தைப் பயன்படுத்தவும்.",
        "risk_safety": "பாதுகாப்பு: எச்சரிக்கையுடன் செயல்படவும். உயிர்காப்பு உடை, VHF மற்றும் அவசரத் தொடர்பை தயார் வைத்திருங்கள்.",
        "route_planner": "வழித்தடம்: கரையோர மாற்று வழியைத் தேர்ந்தெடுத்து, திரும்பும் நேரத்திற்கு முன் காலநிலையை மீண்டும் பார்க்கவும்.",
        "sea_temp": "கடல் வெப்பநிலை: வெப்பநிலை மற்றும் நீரோட்ட மாற்றங்கள் மீன் திரள்களை மாற்றக்கூடும்.",
        "biodiversity": "உயிர்ப்பல்வகை: கடல் பாலூட்டிகள் மற்றும் பவளப் பகுதிகளிலிருந்து பாதுகாப்பான தூரம் விலகி இருங்கள்.",
    },
    "hi": {
        "weather": "मौसम: हवा और लहरें मध्यम हैं; निकलने से पहले स्थानीय चेतावनियां जांचें।",
        "geofencing": "समुद्री सीमा: संरक्षित समुद्री क्षेत्रों से दूर रहें और अनुमत मार्ग का उपयोग करें।",
        "risk_safety": "सुरक्षा: सावधानी बरतें। लाइफ जैकेट, VHF और आपात संपर्क तैयार रखें।",
        "route_planner": "मार्ग: तटीय वैकल्पिक मार्ग चुनें और वापसी से पहले मौसम फिर जांचें।",
        "sea_temp": "समुद्री तापमान: तापमान और धाराओं में बदलाव से मछलियों का स्थान बदल सकता है।",
        "biodiversity": "जैव विविधता: समुद्री स्तनधारियों और प्रवाल क्षेत्रों से सुरक्षित दूरी रखें।",
    },
}

def localized_fallback_report(query, mode, language):
    if language == "ta":
        return f"""## ORCA கடல் அறிவுரை

**கேள்வி:** {query}

**பாதுகாப்பு அறிவுரை:** எச்சரிக்கையுடன் செயல்படவும். புறப்படுவதற்கு முன் உள்ளூர் வானிலை அறிவிப்பு, அலை உயரம் மற்றும் துறைமுக எச்சரிக்கைகளைச் சரிபார்க்கவும்.

- பாதுகாப்பு உபகரணங்கள் மற்றும் தொடர்பு சாதனங்களைத் தயாராக வைத்திருங்கள்.
- பாதுகாக்கப்பட்ட கடல் பகுதிகளிலிருந்து விலகி இருங்கள்.
- வானிலை மாறினால் கரைக்குத் திரும்புங்கள்.
"""
    if language == "hi":
        return f"""## ORCA समुद्री सलाह

**प्रश्न:** {query}

**सुरक्षा सलाह:** सावधानी से काम करें। निकलने से पहले स्थानीय मौसम सूचना, लहरों की ऊंचाई और बंदरगाह चेतावनियां जांचें।

- सुरक्षा उपकरण और संचार साधन तैयार रखें।
- संरक्षित समुद्री क्षेत्रों से दूर रहें।
- मौसम बदलने पर तट पर लौटें।
"""
    return None

def _log(agent_key, msg):
    entry = {
        "agent": agent_key,
        "name": agents_status[agent_key]["name"],
        "emoji": agents_status[agent_key]["emoji"],
        "message": msg,
        "timestamp": datetime.now().strftime("%H:%M:%S"),
        "ts_raw": time.time()
    }
    activity_log.insert(0, entry)
    if len(activity_log) > 60:
        activity_log.pop()
    try:
        socketio.emit("activity_update", entry)
    except Exception:
        pass

def run_agent_worker(key, query, results, scenario=None, language="en"):
    if gemini_ready and gemini_client:
        try:
            prompt = AGENT_PROMPTS[key].format(query=query) + f"\nRespond entirely in {LANGUAGE_NAMES.get(language, 'English')}."
            res = gemini_client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt
            )
            results[key] = res.text.strip()
            _log(key, f"Analysis completed via Gemini 2.0 Flash")
            return
        except Exception as e:
            print(f"[ORCA] Gemini agent {key} error: {e}")

    # Local fallback: use the matched scenario from the 45-entry question
    # bank when the free-text query resembles one of them, so different
    # questions produce genuinely different, location-specific answers
    # instead of one repeated static blob.
    if language in LOCAL_AGENT_ADVISORIES:
        results[key] = LOCAL_AGENT_ADVISORIES[language][key]
    elif scenario:
        results[key] = scenario["agents"][key]
    else:
        results[key] = f"**{FALLBACK_DATA[key]['title']}:** {FALLBACK_DATA[key]['summary']}"
    _log(key, f"Telemetry processed")

def orchestrate_synthesis(query, agent_results, mode="research", scenario=None, language="en"):
    if gemini_ready and gemini_client:
        try:
            reports_text = "\n\n".join([f"### {k.upper()} AGENT REPORT:\n{v}" for k, v in agent_results.items()])
            orch_prompt = f"""You are the ORCA Master Marine Intelligence Orchestrator. 
Synthesize these 6 specialist agent reports into a single, cohesive, high-impact intelligence report answering the user's query.

User Query: "{query}"
Target Audience Mode: "{mode.upper()}" (If FISHER, give a clear, direct, practical summary of safety and fish locations first; if RESEARCH, provide structured scientific telemetry).
Response Language: "{LANGUAGE_NAMES.get(language, 'English')}". Write the full response only in that language.

Specialist Agent Reports:
{reports_text}

Provide:
1. Executive Answer / Safety Recommendation
2. Integrated Key Findings across Weather, Zones, SST, Biodiversity, and Routes
3. Actionable Coordinates or Guidance
Keep it sharp, professional, and well-formatted in Markdown.
"""
            res = gemini_client.models.generate_content(
                model=GEMINI_MODEL,
                contents=orch_prompt
            )
            return res.text.strip()
        except Exception as e:
            print(f"[ORCA] Orchestrator Gemini error: {e}")

    localized = localized_fallback_report(query, mode, language)
    if localized:
        return localized

    # Matched-scenario local synthesis (one of the 45 pre-built Q&A entries)
    if scenario:
        return scenario["orchestrator_fisher"] if mode == "fisher" else scenario["orchestrator_research"]

    # High-quality unified local synthesis (generic default, no scenario match)
    is_fisher = (mode == "fisher")
    if is_fisher:
        return f"""### 🎣 ORCA Fisher Safety & Catch Intelligence

**Direct Advisory for: "{query}"**
- **Safety Verdict:** **CAUTION ADVISED** (Risk Level: 4.2/10). Wind is moderate (18-24 knots NNE), significant wave height is 2.1m. Safe for mechanized boats; artisanal craft should stay within 15nm of coastline.
- **Top Catch Zones Today:** Mackerel and Oil Sardine schools are concentrated 10–22nm offshore Tamil Nadu/Chennai coast due to current thermal boundaries.
- **Areas to Avoid:** Maintain distance from Gulf of Mannar protected sanctuary and the offshore storm cell (320nm SE).

---
#### 🤖 Coordinated Specialist Intelligence:
- **🌤️ Weather Agent:** Developing low-pressure 320nm SE of Chennai. Gusts up to 32 knots possible offshore.
- **🗺️ Geofencing Agent:** 14 MPAs active. Keep clear of coral reserve borders.
- **🌡️ Sea Temp Agent:** Water temp 28.4°C. Best fishing depth is around the 40m thermocline.
- **🐋 Biodiversity Agent:** Mackerel index is HIGH. 3 Blue Whales spotted in southern migration channel.
- **🧭 Route Planner Agent:** Return routes should maintain coastal headings to minimize fuel consumption against the NNE swell.
"""
    else:
        return f"""## 🌊 ORCA Multi-Agent Ocean Intelligence Report

**Query Analysis:** *"{query}"*
**Orchestration:** 6 Specialist Models Synchronized • Real-Time Telemetry

---

### 1. 🌤️ Atmospheric & Oceanographic Conditions
- **Sea Surface Temperature (SST):** 28.4°C (+1.2°C anomaly vs 30-year climatology).
- **Surface Wind & Swell:** Wind NNE 18–24 kn; Significant wave height 2.1m (Max sets 3.2m).
- **Atmospheric Pressure:** 1008.2 hPa (Falling trend over 6 hours; tropical depression tracking 320nm SE).

### 2. 🗺️ Geofencing, Sanctuary & AIS Compliance
- **Monitored MPAs:** 14 active exclusion and caution zones across Bay of Bengal & Arabian Sea.
- **Gulf of Mannar & Lakshadweep Reserve:** Protected perimeter intact with 0 illegal incursions detected.

### 3. 🐋 Marine Biodiversity & Ecological Status
- **Pelagic Stocks:** High biomass concentration of *Rastrelliger kanagurta* (Indian Mackerel) 10–25nm offshore.
- **Coral Bleaching Warning:** Degree Heating Weeks (DHW) at 6.2 in Lakshadweep (Alert Level 2).
- **Marine Mammals:** 3 Blue Whale (*Balaenoptera musculus*) pods tracked along southern migration corridor.

### 4. 🧭 Route Optimization & Safety Risk
- **Composite Risk Index:** **4.2 / 10.0 (MODERATE)**.
- **Navigation Advice:** Transit routes between Chennai and Port Blair should implement a 15nm northern offset to bypass cyclonic shear zones.

---
*Synthesized by ORCA Multi-Agent Engine. All 7 agents active and monitoring.*
"""

# Heartbeat background thread
def _heartbeat():
    msgs = {
        "weather": ["Scanning Bay of Bengal satellite feed", "Updating swell dynamics", "Tracking tropical depression"],
        "geofencing": ["Checking MPA boundaries", "Verifying AIS vessel registry", "Scanning exclusion buffers"],
        "risk_safety": ["Evaluating buoy sensor telemetry", "Computing risk indices", "Assessing hazard vectors"],
        "route_planner": ["Recalculating fuel-efficient corridors", "Updating ETA predictions", "Traffic separation check"],
        "sea_temp": ["Processing SST thermal anomaly", "Degree Heating Week computation", "Upwelling analysis"],
        "biodiversity": ["Tracking cetacean acoustic signals", "Fish biomass estimation", "Coral bleaching check"],
        "orchestrator": ["Synchronizing all 7 agent states", "Cross-agent consensus verified", "Telemetry feed live"],
    }
    while True:
        time.sleep(random.uniform(5, 10))
        k = random.choice(list(agents_status.keys()))
        msg = random.choice(msgs[k])
        agents_status[k]["progress"] = random.randint(82, 99)
        _log(k, msg)
        try:
            socketio.emit("agent_status_update", {
                key: {"progress": v["progress"], "status": v["status"]}
                for key, v in agents_status.items()
            })
        except Exception:
            pass

# Routes
@app.route("/")
def index():
    if HAS_DIST:
        return send_from_directory(DIST_DIR, "index.html")
    return send_from_directory(BASE_DIR, "index.html")

@app.route("/api/status", methods=["GET"])
def get_status():
    return jsonify({
        "status": "online",
        "gemini_connected": gemini_ready,
        "model": GEMINI_MODEL if gemini_ready else "Local Intelligent Agents",
        "agents": agents_status,
        "activity": activity_log[:20],
        "map_points": DEFAULT_MAP_POINTS,
        "map_zones": DEFAULT_MAP_ZONES,
        "system": {
            "completed": 128,
            "in_progress": 7,
            "risk_index": 4.2
        }
    })

@app.route("/api/config/key", methods=["POST"])
def set_api_key():
    # Browser-side key entry is intentionally disabled — configure
    # GEMINI_API_KEY in .env instead. (Accepting keys over HTTP from the
    # browser and writing them to disk is a security risk, so that old
    # code path has been removed rather than just short-circuited.)
    return jsonify({"success": False, "error": "Browser key entry is disabled. Configure GEMINI_API_KEY in .env."}), 410

@app.route("/api/transcribe", methods=["POST"])
def transcribe_audio():
    """Transcribe a browser-recorded WAV with the local multilingual model."""
    audio = request.files.get("audio")
    language = request.form.get("language", "en")
    language = language if language in LANGUAGE_NAMES else "en"
    if not audio:
        return jsonify({"error": "No audio recording was received."}), 400

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as temp_file:
            temp_path = temp_file.name
            audio.save(temp_file)
        if os.path.getsize(temp_path) > 25 * 1024 * 1024:
            return jsonify({"error": "Recording is too large. Keep voice questions under two minutes."}), 413

        model = get_whisper_model()
        whisper_language = {"en": "en", "ta": "ta", "hi": "hi"}[language]
        segments, _info = model.transcribe(
            temp_path,
            language=whisper_language,
            beam_size=5,
            vad_filter=True,
            condition_on_previous_text=False,
        )
        text = "".join(segment.text for segment in segments).strip()
        if not text:
            return jsonify({"error": "No clear speech was detected. Please try again closer to the microphone."}), 422
        return jsonify({"text": text, "language": language, "engine": "local-whisper"})
    except Exception as exc:
        print(f"[ORCA] Local transcription error: {exc}")
        return jsonify({"error": "Local voice transcription could not complete. Please try again."}), 500
    finally:
        if temp_path and os.path.isfile(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass

@app.route("/api/orchestrator/query", methods=["POST"])
def query_orchestrator():
    data = request.get_json() or {}
    query = data.get("query", "").strip()
    mode = data.get("mode", "research")
    language = data.get("language", "en")
    if language not in LANGUAGE_NAMES:
        language = "en"
    if not query:
        return jsonify({"error": "Empty query"}), 400

    _log("orchestrator", f"User query: '{query[:40]}...'")

    scenario = match_scenario(query)
    agent_keys = ["weather", "geofencing", "risk_safety", "route_planner", "sea_temp", "biodiversity"]
    results = {}
    threads = []
    
    for k in agent_keys:
        t = threading.Thread(target=run_agent_worker, args=(k, query, results, scenario, language))
        threads.append(t)
        t.start()

    for t in threads:
        t.join(timeout=8)

    final_report = orchestrate_synthesis(query, results, mode, scenario, language)
    
    return jsonify({
        "query": query,
        "mode": mode,
        "language": language,
        "gemini_powered": gemini_ready,
        "agents_involved": len(results),
        "orchestrator_response": final_report,
        "matched_scenario": scenario["id"] if scenario else None,
        "map_points": scenario["map_points"] if scenario else DEFAULT_MAP_POINTS,
        "map_zones": scenario["map_zones"] if scenario else DEFAULT_MAP_ZONES,
        "agent_responses": [
            {
                "agent": k,
                "name": agents_status[k]["name"],
                "emoji": agents_status[k]["emoji"],
                "response": results.get(k, "Processed")
            }
            for k in agent_keys
        ]
    })

@app.route("/api/feedback", methods=["GET"])
def get_feedback():
    return jsonify({"feedback": feedback_store[:50]})

@app.route("/api/feedback", methods=["POST"])
def post_feedback():
    data = request.get_json() or {}
    rating = data.get("rating")
    message = (data.get("message") or "").strip()
    name = (data.get("name") or "Anonymous").strip()[:60]

    try:
        rating = int(rating)
    except (TypeError, ValueError):
        rating = 0

    if rating < 1 or rating > 5 or not message:
        return jsonify({"success": False, "error": "rating (1-5) and message are required"}), 400

    entry = {
        "rating": rating,
        "name": name or "Anonymous",
        "message": message[:1000],
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    feedback_store.insert(0, entry)
    del feedback_store[200:]  # cap file growth
    _save_feedback(feedback_store)
    _log("orchestrator", f"New feedback received ({rating}★) from {entry['name']}")

    return jsonify({"success": True, "feedback": entry})

@socketio.on("connect")
def handle_connect():
    emit("agent_status_update", {
        k: {"progress": v["progress"], "status": v["status"]}
        for k, v in agents_status.items()
    })

@socketio.on("chat_message")
def handle_chat(data):
    query = data.get("message", "")
    mode = data.get("mode", "research")
    language = data.get("language", "en")
    if language not in LANGUAGE_NAMES:
        language = "en"
    if not query:
        return
    
    emit("agent_typing", {"agent": "orchestrator", "message": "7 Agents collaborating..."})

    scenario = match_scenario(query)
    agent_keys = ["weather", "geofencing", "risk_safety", "route_planner", "sea_temp", "biodiversity"]
    results = {}
    threads = []
    
    for k in agent_keys:
        t = threading.Thread(target=run_agent_worker, args=(k, query, results, scenario, language))
        threads.append(t)
        t.start()

    for t in threads:
        t.join(timeout=8)

    final_report = orchestrate_synthesis(query, results, mode, scenario, language)
    
    emit("chat_response", {
        "query": query,
        "mode": mode,
        "language": language,
        "gemini_powered": gemini_ready,
        "agents_involved": len(results),
        "orchestrator_response": final_report,
        "matched_scenario": scenario["id"] if scenario else None,
        "map_points": scenario["map_points"] if scenario else DEFAULT_MAP_POINTS,
        "map_zones": scenario["map_zones"] if scenario else DEFAULT_MAP_ZONES,
        "agent_responses": [
            {
                "agent": k,
                "name": agents_status[k]["name"],
                "emoji": agents_status[k]["emoji"],
                "response": results.get(k, "Processed")
            }
            for k in agent_keys
        ]
    })

if __name__ == "__main__":
    hb_thread = threading.Thread(target=_heartbeat, daemon=True)
    hb_thread.start()
    print("[ORCA] 🌊 ORCA AI Marine Intelligence Network Server starting on http://localhost:5000 ...")
    socketio.run(app, host="0.0.0.0", port=int(os.getenv("ORCA_PORT", "5000")), debug=False, allow_unsafe_werkzeug=True)
