# AeroGuard AI

A family-focused air-quality dashboard that brings live local readings, practical indoor guidance, a personalized daily routine, and an AI question-and-answer assistant together in one place.

## Features

- Current US AQI, PM2.5, and PM10 by city or postal code. The app uses the World Air Quality Index (WAQI) when `AQI_API_KEY` is configured, then falls back to Open-Meteo's geocoding and air-quality services.
- A daily plan shaped by the selected commute, outdoor time, and household considerations. Gemini generates the plan when configured; a local, cautious fallback keeps the feature useful without a key.
- Budget-conscious indoor air habits and a family air-quality chat assistant.
- A commute impact simulator with immediate CO2, INR fuel-cost, and tailpipe PM2.5 emissions estimates, plus an optional Gemini explanation.
- A city-scoped neighborhood board for resident alerts and community pledges, persisted in SQLite with pledge counts.
- Optional SQLite chat history, disabled by default.

## Pages

- `/` - today's AQI overview and links to the tools.
- `/planner` - family daily routine based on current conditions.
- `/home-air` - practical indoor air habits.
- `/impact` - interactive commute impact simulator.
- `/community` - neighborhood alerts and shared pledges.
- `/assistant` - air-quality question and answer.

The selected city is kept in browser local storage and shared between pages. No account is required; neighborhood posts are visible to anyone using the same city name on this app instance.

## Requirements

- Python 3.10 or newer
- A Google AI Studio API key for Gemini-powered planning and chat. Get a key from Google AI Studio; the key is only used by the Flask server.
- An optional WAQI API token. Without it, live readings use Open-Meteo, which does not require an API key.

## Setup

From the project root, create and activate a virtual environment:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set `GEMINI_API_KEY` to your own key. Leave `AQI_API_KEY` blank to use the Open-Meteo fallback. Never commit `.env` or paste secret keys into browser JavaScript.

Start the app:

```powershell
python app.py
```

Open `http://127.0.0.1:5000`. The app's health endpoint is `http://127.0.0.1:5000/api/health`.

## Tests

```powershell
python -m unittest discover -s tests -v
```

Tests use a mocked AQI service and do not require API keys or network access.

## Configuration

| Variable | Purpose | Default |
| --- | --- | --- |
| `GEMINI_API_KEY` | Google AI Studio key for Gemini | Empty; local advice fallback |
| `GEMINI_MODEL` | Gemini model name | `gemini-2.5-flash` |
| `AQI_API_KEY` | Optional WAQI token | Empty; Open-Meteo provider |
| `FLASK_SECRET_KEY` | Flask secret key | Development-only placeholder |
| `DATABASE_ENABLED` | Store chat exchanges in SQLite | `false` |
| `DATABASE_PATH` | SQLite database location | `aeroguard.db` |
| `FLASK_DEBUG` | Enable Flask debug mode | `false` |
| `PORT` | Local server port | `5000` |

## API

- `GET /api/health` reports app status and whether Gemini is configured.
- `GET /api/air-quality?location=...` returns current conditions.
- `POST /api/advice` accepts `location`, `commute`, `outdoor_time`, and a `household` string array.
- `POST /api/chat` accepts `message` and an optional `location`.
- `POST /api/impact-explanation` accepts `co2_kg`, `money_inr`, and `pm25_grams`.
- `GET /api/community?city=...` lists up to 50 posts for a city; `POST /api/community` creates an `alert` or `pledge`.
- `POST /api/community/<id>/pledge` increments a community pledge count.

## Notes and limitations

Air-quality readings depend on the selected provider, its station or model coverage, and update cadence. AQI scales can differ by provider; the Open-Meteo path uses US AQI. The simulator uses demonstration assumptions of 0.18 kg CO₂/km, ₹8 fuel/km, and 0.015 g tailpipe PM2.5/km; actual travel, prices, fleet mix, and emissions vary substantially. Estimated tailpipe emissions are not a prediction of neighborhood PM2.5 concentration or AQI. Community posts are resident-submitted and unverified; do not post personal information. Neither readings nor generated content replace public-health guidance or advice from a qualified clinician. For urgent breathing difficulty, seek emergency care.