# AeroGuard AI Workspace

## Project Status

- [x] Verify project instructions file exists in `.github`.
- [x] Confirm requirements: Flask, Python, Google AI Studio Gemini, and live AQI.
- [x] Scaffolded the Flask app and responsive dashboard in the workspace root.
- [x] Added separate connected pages for Today, Planner, Home Air, Impact, Community, and Ask AI.
- [x] Added AQI lookup, forecast-aware planning, indoor guidance, impact simulator, SQLite neighborhood board, and assistant chat.
- [x] Required extensions: none for this project setup.
- [x] Installed Python dependencies and verified with 13 passing unit tests.
- [x] No VS Code task is needed; run the app with `python app.py`.
- [x] Started the updated local app at `http://127.0.0.1:5001`; port 5000 was already occupied.
- [x] README documents setup, environment variables, API routes, and limitations.

## Project Conventions

- Keep Gemini and AQI provider credentials in `.env`; never expose them in browser code.
- Use `GEMINI_API_KEY` from Google AI Studio. Use WAQI when `AQI_API_KEY` is set and Open-Meteo otherwise.
- Preserve graceful no-key behavior and keep medical guidance cautious and informational.
- Run tests with `python -m unittest discover -s tests -v`.
