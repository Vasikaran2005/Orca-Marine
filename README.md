# ORCA Marine Intelligence — Live Risk/PFZ Zones + Right-Side Agent Sequence

## What changed in this pass
1. **Fixed: map wasn't changing for "risk" or "PFZ zone" questions.** Root
   cause — the 45-scenario question bank only recognized weather / fishing /
   route / thermal / mpa topics. Any query containing "risk" or "PFZ" scored
   zero keyword matches, silently fell back to one static default map, and
   never changed no matter what you asked. Added two new topics (`risk`,
   `pfz`) with their own keywords, so the bank now covers 63 scenarios
   (9 locations × 7 topics).
2. **Risk zones and PFZ zones are now real shaded areas on the map, not just
   pins.** Every scenario carries a `map_zones` object — a `risk_zone`
   circle (radius scales with that question's actual computed risk score,
   colored green/amber/red for LOW/MODERATE/ELEVATED) and a `pfz_zone`
   circle (Potential Fishing Zone patch sized/positioned per species and
   location). Both move, resize, and recolor per question — confirmed with
   a scripted check that "risk near Chennai", "PFZ near Kochi", "dangerous
   to fish off Mumbai", etc. all produce different centers and radii.
   `map_zones` now flows through `/api/status`, `/api/orchestrator/query`,
   and the `chat_message` socket event.
3. **All 6 agents now answer on the right side, one by one.** New
   `AgentSequencePanel.jsx` replaces the old single-agent `AgentDetail.jsx`.
   It lists all 6 specialists' full answers to your latest question, each
   revealed with a staggered slide-in animation that replays on every new
   query. Click a card (or a node on the brain radar) to highlight it.
4. **Removed the redundant agent-answer grids.** The 6-agent breakdown used
   to be duplicated three times (inline in the chat bubble, in the
   Cross-Agent Synthesis panel, and nowhere useful on the right). The chat
   now shows just the Orchestrator's executive answer plus a pointer to the
   right-side panel; the synthesis panel keeps only its sync-level bar
   chart.
5. **Visual pass.** Shared "glass panel" treatment (gradient top edge, soft
   shadow, hover lift) across all panels, gradient app title, a legend for
   the two zone types on the map, and a slow pulse on the risk-zone circle
   so it reads as "live hazard" versus the static PFZ zone.

---

# ORCA Marine Intelligence — Map fix + Unified Orchestrator Chat

## What changed in this pass
1. **Fixed "no map showing."** The most likely cause: `leaflet` was added
   as a new dependency last pass but never installed —
   **run `npm install` again** before `npm run dev`. On top of that,
   `RegionalMap.jsx` is now hardened against the actual React bug class that
   causes a blank Leaflet map even when the library *is* installed:
   - Guards against React `StrictMode`'s dev-only mount→cleanup→mount
     double-invoke (a very common cause of a Leaflet map silently failing
     to appear, or throwing "Map container is already initialized").
   - Calls `map.invalidateSize()` shortly after init and on window resize,
     which fixes the classic "map renders at 0 height" symptom when the
     container's CSS wasn't fully laid out yet at init time.
   - If Leaflet still fails to initialize for any reason, the panel now
     falls back to a plain-text list of every agent's real coordinates and
     finding, so you always see the data even if the map itself can't render.
2. **One Orchestrator chat message = all 6 agents, in one place.**
   New `OrchestratorChat.jsx` replaces the old separate `QueryConsole` +
   `BrainOutput` split. Ask a question and you get a single chat bubble from
   "ORCA Orchestrator" containing: the executive answer, then all 6
   specialist agents (weather, geofencing, risk & safety, route planner,
   sea temperature, biodiversity) as inline cards inside that same message
   — a real scrollable chat thread, not scattered panels. `BrainOutput.jsx`
   and `QueryConsole.jsx` were removed (superseded).
3. **Sample output image** — see `orca-sample-output.png` alongside this
   zip for a mockup of the resulting layout (chat thread with all 6 agents
   in one message, plus the real India map with pins).

---

# ORCA Marine Intelligence — Real India Map + 45-Scenario Question Bank

## What changed in this pass
1. **Real map, not an illustration.** `RegionalMap.jsx` is now a live
   [Leaflet](https://leafletjs.com) map with real OpenStreetMap/CARTO tiles,
   centered on India. It's no longer a hand-drawn SVG with guessed x/y pin
   positions.
2. **All 6 agents + the Orchestrator plot on the map with live text.** Every
   query returns `map_points`: one real lat/lon per specialist agent
   (weather, geofencing, risk & safety, route planner, sea temperature,
   biodiversity) plus one gold "Orchestrator" pin showing the combined
   answer. Click any pin to read that agent's actual finding in a popup.
3. **A 45-entry question bank (`question_bank.py`) so different questions
   give different answers.** 9 real Indian coastal/marine locations
   (Chennai, Gulf of Mannar, Lakshadweep, Kochi, Visakhapatnam, Port Blair,
   Mumbai, Mangalore, Puducherry) × 5 topics (weather/storm, fishing &
   biodiversity, route planning, sea-temp & coral bleaching, MPA
   boundaries) = 45 pre-built scenarios. Each one has all 6 agent answers,
   an Orchestrator synthesis (Research and Fisher modes), and 7 real map
   points. Your typed question is matched against this bank by keyword +
   fuzzy text match — no match falls back to the previous generic reading.
   This local mode works with **or without** a Gemini API key; when a key
   *is* configured, Gemini still answers live and the question-bank map
   points are used to place the pins.

## How the Orchestrator agent works now
The Orchestrator still does exactly what it did before — it fires all 6
specialist agents in parallel threads, waits for their reports, and
synthesizes one combined answer — but that combined answer, and each
agent's individual answer, is now also plotted at a real geographic point
on the India map (`/api/orchestrator/query` and the `chat_message` socket
event both return `map_points` alongside `orchestrator_response` and
`agent_responses`).

---

# ORCA Marine Intelligence — Orchestrator Visualization Update

## What you asked for
All 6 specialist agents feeding into the orchestrator, with the combined
result shown as **maps and graphs**, plus a **rotating globe** showing the
network's reach from South India out to the rest of the world.

## What I found
You'd already built all three pieces in a previous pass — they just weren't
plugged into the app:

| Component | What it does | Status before | Status now |
|---|---|---|---|
| `OrchestratorAnalytics.jsx` | Bar-style sync graph for all 6 agents + a card grid showing each agent's actual finding side by side | Built, never imported | Wired into `App.jsx`, rendered under the Brain Output panel |
| `RegionalMap.jsx` | SVG operations map of South India (Arabian Sea / Bay of Bengal) with live pins per agent | Built, never imported | Wired into `App.jsx`, new "viz row" |
| `GlobeOcean.jsx` | Rotating 3D globe (Three.js) with South India as the origin point and animated arcs reaching the Pacific, Atlantic, and Southern Ocean | Built, never imported | Wired into `App.jsx`, same new row |

None of these had any CSS either — `dashboard.css` had zero rules for
`.synthesis-panel`, `.agent-mini-card`, `.map-panel`, `.globe-panel`, etc. —
so even if they'd been imported they'd have rendered as unstyled walls of
text. I added the full stylesheet section for all three, matching your
existing abyss/cyan/violet design system.

## Layout now
```
┌─────────────────────────────┬───────────────┐
│ Brain Orchestrator (network) │ Agent Detail  │
│ Brain Output (synthesized)   │ Activity Feed │
│ Cross-Agent Synthesis        │               │
│  → bar graph, all 6 agents   │               │
│  → 6 finding cards           │               │
│ Query Console                │               │
├───────────────────────────────────────────────┤
│ Regional Ops Map (SVG)  │  Global Reach Globe  │
├───────────────────────────────────────────────┤
│ Boat Planner             │ Feedback           │
└─────────────────────────────────────────────────┘
```

## Also fixed while I was in there
- `vite.config.js` still had the proxy target hardcoded to port `5000`
  while `.env` sets `ORCA_PORT=5001` — live socket updates would silently
  fail on `npm run dev`. Now it reads `ORCA_PORT` from `.env` directly.
- `App.jsx` hardcoded the socket connection to `http://127.0.0.1:5000` in
  dev mode, bypassing the Vite proxy entirely and pointing at the wrong
  port. It now connects same-origin like the `/api/status` fetch already
  did, so it always matches whatever port the backend is actually on.

## One honest limitation
`RegionalMap`'s pin positions and `GlobeOcean`'s destination points are
**illustrative, hand-placed coordinates** — not derived from the live agent
text. Wiring the map to plot real coordinates would mean having Gemini (or
your fallback text) return structured lat/lon per finding instead of free
text, then parsing that into pin positions. That's a genuinely separate
feature — say the word and I'll build the structured-output path for it
next, rather than quietly faking precision the data doesn't have.

## Running it
Same as before — nothing changed here:
```bash
pip install -r requirements.txt
cp .env  # already has your key placeholder — fill in a real Gemini key if you want live mode
python server.py        # backend on http://127.0.0.1:5001

# separate terminal
npm install
npm run dev              # frontend on http://localhost:5173
```
