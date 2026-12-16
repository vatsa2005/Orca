# ORCA Backend — Marine Intelligence Platform

Backend API for **ORCA**, a multilingual, role-aware marine intelligence platform built with **FastAPI**. It orchestrates specialized AI agents to deliver sea-state forecasts, Potential Fishing Zone (PFZ) advisories, Exclusive Economic Zone (EEZ) geospatial data, and voice-to-text transcription.

---

## Features

- **Multi-Agent Orchestration (SSE Streaming):** Coordinates an **Orchestrator**, **Meteorology Agent**, and **Spatial Agent** via Groq (`langchain-groq`) using a custom reasoning/tool-calling loop streamed over Server-Sent Events (`text/event-stream`).
- **Marine Weather Forecasting:** Fetches 24-hour hourly wave height forecasts (average and maximum) from the [Open-Meteo Marine API](https://open-meteo.com/).
- **Potential Fishing Zone (PFZ) Advisories:** Scrapes coastal fishery advisories from [INCOIS](https://incois.gov.in/) using headless Chromium (`playwright`) by zone name, sector ID (`SEC001`–`SEC014`), or user coordinates.
- **EEZ Boundary GeoJSON:** Queries a PostgreSQL/PostGIS `maritime_boundaries` table (`mrgid = 8480`) and serves simplified GeoJSON features.
- **Multilingual Translation & Speech-to-Text:** Integrates **Sarvam AI** for audio transcription (`POST /api/v1/speech`) and translating final agent responses into the user's requested language (with LLM translation fallback).
- **Role-Aware Context:** Adapts orchestration prompts based on user roles (`PUBLIC_USER`, `FISHERMAN`, `RESEARCHER`, `NGO`, `AQUACULTURE_OPERATOR`, `MARITIME_OPERATOR`, `REGULATOR`, `ADMIN`, `DATA_PROVIDER`).

---

## Architecture

### System Overview

```mermaid
flowchart LR
    Client["Client (Web / Mobile / Voice)"]

    subgraph API["FastAPI Backend (/api/v1)"]
        SpeechRoute["POST /speech"]
        AgentRoute["POST /agent (SSE Stream)"]
        EEZRoute["GET /eez_boundaries"]
        PFZRoute["GET /pfz/{zone}"]
        AuthRoute["GET /auth (Stub)"]

        Orchestrator["Orchestrator Agent (Groq LLM)"]
        MeteoAgent["Meteorology Agent (Groq LLM)"]
        SpatialAgent["Spatial Agent (Groq LLM)"]
        Translator["Response Translator (Sarvam AI / Groq Fallback)"]
    end

    subgraph External["External APIs & Data Sources"]
        SarvamSTT["Sarvam AI Speech-to-Text"]
        SarvamTrans["Sarvam AI Translation"]
        OpenMeteo["Open-Meteo Marine API"]
        INCOIS["INCOIS PFZ Portal (Playwright Chromium)"]
        PostGIS["PostgreSQL + PostGIS (maritime_boundaries)"]
    end

    Client -->|"Audio Upload"| SpeechRoute --> SarvamSTT
    Client -->|"ChatRequest (prompt, role, lang, lat, long)"| AgentRoute --> Orchestrator
    Client --> EEZRoute --> PostGIS
    Client --> PFZRoute --> INCOIS
    Client --> AuthRoute

    Orchestrator -->|"call_meteorology_agent"| MeteoAgent -->|"get_marine_weather_forecast"| OpenMeteo
    Orchestrator -->|"call_spatial_agent"| SpatialAgent -->|"get_pfz_by_location"| INCOIS
    Orchestrator -->|"Non-English lang"| Translator --> SarvamTrans
```

### Multi-Agent & SSE Streaming Flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Orchestrator
    participant S as Sub-Agents
    participant T as External Tools
    participant Tr as Sarvam AI Translate

    C->>O: POST /api/v1/agent (prompt, role, lang, lat, long)
    Note over O: Enriches prompt with lat/long context and user role

    loop ReAct Reasoning Loop (max 5 iterations)
        O-->>C: SSE event (type: "thought")
        O-->>C: SSE event (type: "status", calling sub-agent)
        O->>S: Delegate prompt + role
        loop Sub-Agent Loop (max 5 iterations)
            S-->>C: Forwarded SSE event (type: "thought")
            S-->>C: Forwarded SSE event (type: "status")
            S->>T: Fetch wave forecast or PFZ advisory
            T-->>S: JSON / Table result
        end
        S-->>O: Return sub-agent final summary as tool_result
    end

    opt lang not in ["english", "en", "en-in"]
        O->>Tr: Translate final response (en-IN -> lang)
        Tr-->>O: Translated text (fallback to Groq LLM on error)
    end

    O-->>C: SSE event (type: "final", content)
```

---

## Project Structure

```text
backend/
├── main.py                                      # FastAPI app initialization & /api/v1 router setup
├── pyproject.toml                               # Project metadata and dependencies
├── uv.lock                                      # Locked dependency tree
├── prompts/
│   └── system_prompts.py                        # System prompts for Orchestrator, Meteorology, and Spatial agents
├── schema/
│   └── chat_model.py                            # Pydantic request schema (ChatRequest)
├── routes/
│   ├── agent.py                                 # POST /api/v1/agent (SSE streaming endpoint)
│   ├── auth.py                                  # GET /api/v1/auth (placeholder)
│   ├── speech.py                                # POST /api/v1/speech (audio transcription)
│   └── internal_tools/
│       ├── eez_boundaries.py                    # GET /api/v1/eez_boundaries
│       └── pfz.py                               # GET /api/v1/pfz/{zone}
└── services/
    ├── agent_service.py                         # Shared ReAct-style <thought>/<tool_call>/<final> agent loop
    ├── auth_service.py                          # Auth handler stub
    ├── db_connection_service.py                 # PostgreSQL / PostGIS connection helper
    ├── extract_tool.py                          # JSON extraction helper for <tool_call> tags
    ├── orchestrator.py                          # Orchestrator setup & Sarvam/LLM translation
    ├── stt_sarvam.py                            # Sarvam AI speech-to-text service
    └── internal_tools/
        ├── eez_boundaries_service.py            # PostGIS query returning EEZ GeoJSON Feature
        ├── execute_meteorology_agent.py         # Meteorology sub-agent runner
        ├── execute_spatial_agent.py             # Spatial sub-agent runner
        ├── open_meteo.py                        # Open-Meteo marine API client
        └── pfz_service.py                       # INCOIS Playwright scraper & zone mapping
```

---

## Prerequisites

- **Python** `>= 3.11`
- **[uv](https://docs.astral.sh/uv/)** (recommended for dependency management via `uv.lock`)
- **PostgreSQL with PostGIS** (required for `/api/v1/eez_boundaries`, expecting a `maritime_boundaries` table with `geoname`, `wkb_geometry`, and `mrgid`)
- **API Keys:**
  - [Groq](https://console.groq.com/) API key
  - [Sarvam AI](https://www.sarvam.ai/) API subscription key

---

## Setup & Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/vatsa2005/Orca.git
   cd Orca
   ```

2. **Install dependencies:**
   ```bash
   uv sync
   ```

3. **Install Playwright Chromium browser:**
   ```bash
   uv run playwright install chromium
   ```

4. **Configure environment variables:**
   Create a `.env` file in the project root (never commit `.env` to version control):

   ```env
   GROQ_API_KEY=your_groq_api_key
   SARVAM_API_KEY=your_sarvam_api_key
   DATABASE_URL=postgresql://user:password@host/dbname?sslmode=require
   ```

   Alternatively, if `DATABASE_URL` is omitted, `services/db_connection_service.py` reads individual PostgreSQL variables:

   ```env
   DB_NAME=your_postgres_db_name
   DB_USER=your_postgres_user
   DB_PASSWORD=your_postgres_password
   DB_HOST=your_postgres_host
   DB_PORT=5432
   DB_SSLMODE=require
   ```

5. **Run the development server:**
   ```bash
   uv run fastapi dev main.py
   ```
   Or using Uvicorn directly:
   ```bash
   uv run uvicorn main:app --reload
   ```
   Once running, interactive API docs are available at `http://127.0.0.1:8000/docs`.

---

## API Reference

All API routes are prefixed with `/api/v1` (except the root health check).

### `GET /`
Basic health check returning `{"msg": "hlo wrld"}`.

---

### `POST /api/v1/agent`
Runs the multi-agent orchestrator and streams reasoning steps, tool statuses, and the final (optionally translated) answer via **Server-Sent Events (SSE)**.

**Request Body (`application/json`):**
```json
{
  "prompt": "Is it safe to go fishing today?",
  "role": "FISHERMAN",
  "lang": "hi-IN",
  "lat": 12.97,
  "long": 74.82
}
```

| Field | Type | Description |
| :--- | :--- | :--- |
| `prompt` | `string` | User question or instruction |
| `role` | `string` | User role (e.g., `FISHERMAN`, `MARITIME_OPERATOR`, `RESEARCHER`, `PUBLIC_USER`) |
| `lang` | `string` | Target response language code (e.g., `en-IN`, `hi-IN`, `ta-IN`, `ml-IN`) |
| `lat` | `float` | User latitude |
| `long` | `float` | User longitude |

**SSE Event Payloads:**
- `thought` — Agent reasoning output
- `status` — Tool execution notification (e.g., `"Calling call_meteorology_agent..."`)
- `final` — Final response content (translated when `lang` is not English)
- `error` — Error or loop-timeout notification

**Example:**
```bash
curl -N -X POST http://127.0.0.1:8000/api/v1/agent \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Check wave height and fishing zones near me","role":"FISHERMAN","lang":"en-IN","lat":12.5,"long":74.8}'
```

---

### `POST /api/v1/speech`
Transcribes an uploaded audio file using Sarvam AI Speech-to-Text.

**Request (`multipart/form-data`):**
- `file`: Audio file upload

**Response (`200 OK`):**
```json
{
  "transcript": "..."
}
```

---

### `GET /api/v1/eez_boundaries`
Fetches simplified Exclusive Economic Zone boundary geometry (`mrgid = 8480`) from PostGIS as a GeoJSON `Feature`.

---

### `GET /api/v1/pfz/{zone}`
Fetches Potential Fishing Zone advisory table data from INCOIS for a coastal zone name or sector ID (`SEC001`–`SEC014`).

**Supported Zone Names:**
`gujarat` (`SEC001`), `maharashtra` (`SEC002`), `goa` (`SEC003`), `karnataka` (`SEC004`), `kerala` (`SEC005`), `south tamilnadu` (`SEC006`), `north tamilnadu` (`SEC007`), `south andhra pradesh` (`SEC008`), `north andhra pradesh` (`SEC009`), `odisha` / `orissa` (`SEC010`), `west bengal` (`SEC011`), `andaman` (`SEC012`), `nicobar` (`SEC013`), `lakshadweep` (`SEC014`).

**Example:**
```bash
curl http://127.0.0.1:8000/api/v1/pfz/kerala
```

---

### `GET /api/v1/auth`
Placeholder authentication route (currently returns a stub response).

---

## Current Limitations & WIP Notes

- `GET /api/v1/auth` is currently a stub (`services/auth_service.py`).
- Some tools described in `prompts/system_prompts.py` (`get_wind_stress`, `check_cyclone_potential`, and `check_imbl_distance`) are not yet implemented/wired into `available_tools` in `execute_meteorology_agent.py` and `execute_spatial_agent.py`.
- `get_pfz_by_location` uses an approximate coordinate-to-state mapping and includes a fallback dataset for Kerala (`SEC005`) if INCOIS returns no table data.
