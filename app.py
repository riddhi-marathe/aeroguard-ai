import math

from flask import Flask, jsonify, render_template, request

from config import Config
from models.database import add_community_pledge, create_community_post, init_db, list_community_posts, log_chat
from services.ai_service import generate_response
from services.aqi_service import AirQualityError, get_air_quality


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    init_db(app.config["DATABASE_PATH"])

    @app.get("/")
    def index():
        return _render_page("Today", "today")

    @app.get("/planner")
    def planner():
        return _render_page("Daily planner", "planner")

    @app.get("/home-air")
    def home_air():
        return _render_page("Home air", "home-air")

    @app.get("/impact")
    def impact():
        return _render_page("Impact simulator", "impact")

    @app.get("/community")
    def community():
        return _render_page("Neighborhood board", "community")

    @app.get("/assistant")
    def assistant():
        return _render_page("Ask AeroGuard", "assistant")

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "gemini_configured": bool(app.config["GEMINI_API_KEY"])})

    @app.get("/api/air-quality")
    def air_quality():
        location = request.args.get("location", "").strip()
        if not location or len(location) > 100:
            return jsonify({"error": "Enter a location with no more than 100 characters."}), 400
        try:
            return jsonify(get_air_quality(location, app.config["AQI_API_KEY"]))
        except AirQualityError as error:
            return jsonify({"error": str(error)}), 503

    @app.post("/api/advice")
    def advice():
        payload = request.get_json(silent=True) or {}
        location = _text(payload.get("location"), 100)
        commute = _text(payload.get("commute"), 40)
        outdoor_time = _text(payload.get("outdoor_time"), 40)
        household = payload.get("household", [])
        if not location or not commute or not outdoor_time:
            return jsonify({"error": "Location, commute, and outdoor time are required."}), 400
        if not isinstance(household, list) or len(household) > 8:
            return jsonify({"error": "Choose up to eight household considerations."}), 400
        household = [_text(item, 40) for item in household if isinstance(item, str)]
        try:
            conditions = get_air_quality(location, app.config["AQI_API_KEY"])
        except AirQualityError as error:
            return jsonify({"error": str(error)}), 503

        prompt = (
            "Create a concise, practical family air-quality plan for today. Use the supplied measured "
            "conditions, any hourly forecast, commute, household needs, and outdoor time. Include safer timing "
            "only when supported by forecast data; otherwise say that hourly timing is unavailable. Include indoor steps, "
            "and one lower-emission alternative. Be cautious and never diagnose or promise safety. "
            "If someone has symptoms, advise following their clinician's plan.\n"
            f"Conditions: {conditions}\nCommute: {commute}\nHousehold considerations: {household}\n"
            f"Usual outdoor time: {outdoor_time}"
        )
        result = _ai_or_local(prompt, _local_plan(conditions, commute, household, outdoor_time), app)
        return jsonify({"conditions": conditions, "advice": result})

    @app.post("/api/chat")
    def chat():
        payload = request.get_json(silent=True) or {}
        message = _text(payload.get("message"), 1000)
        location = _text(payload.get("location"), 100)
        if not message:
            return jsonify({"error": "Write a question before sending."}), 400

        conditions = None
        if location:
            try:
                conditions = get_air_quality(location, app.config["AQI_API_KEY"])
            except AirQualityError:
                conditions = None
        prompt = (
            "You are AeroGuard, a cautious family air-quality information assistant. Answer clearly in "
            "plain language, distinguish general guidance from measured data, and do not diagnose or "
            "guarantee that an activity is safe. For urgent breathing difficulty, recommend emergency "
            "care. Encourage users with health conditions to follow their clinician's plan.\n"
            f"Current measured conditions, if available: {conditions or 'not available'}.\n"
            f"Question: {message}"
        )
        fallback = (
            "I can't reach the AI assistant right now. Check the latest local air-quality reading, "
            "reduce strenuous outdoor activity when pollution is high, and follow your clinician's "
            "advice for existing conditions. If breathing becomes difficult, seek urgent medical care."
        )
        answer = _ai_or_local(prompt, fallback, app)
        if app.config.get("DATABASE_ENABLED"):
            log_chat(app.config["DATABASE_PATH"], message, answer)
        return jsonify({"answer": answer, "conditions": conditions})

    @app.post("/api/impact-explanation")
    def impact_explanation():
        payload = request.get_json(silent=True) or {}
        co2_kg = _number(payload.get("co2_kg"))
        money_inr = _number(payload.get("money_inr"))
        pm25_grams = _number(payload.get("pm25_grams"))
        if any(value is None or value < 0 for value in (co2_kg, money_inr, pm25_grams)):
            return jsonify({"error": "Impact estimates must be non-negative numbers."}), 400
        equivalent_km = round(co2_kg / 0.18, 1)
        prompt = (
            "Explain this family's monthly transport-impact estimate in one or two friendly sentences. "
            "Use only the supplied assumptions. Do not claim a measured change in neighborhood AQI, "
            "do not invent tree equivalents, and label the result as an estimate.\n"
            f"Estimated CO2 avoided: {co2_kg} kg; estimated fuel cost avoided: INR {money_inr}; "
            f"estimated tailpipe PM2.5 emissions avoided: {pm25_grams} g; equivalent solo-car distance "
            f"under the same 0.18 kg CO2/km assumption: {equivalent_km} km."
        )
        fallback = (
            f"Your choices could avoid about {co2_kg:g} kg of CO2 and ₹{money_inr:,.0f} in fuel each month. "
            f"That is similar to avoiding roughly {equivalent_km:g} km of solo petrol driving under the same estimate; "
            f"the model also estimates about {pm25_grams:g} g less tailpipe PM2.5 emissions, not a change to measured AQI."
        )
        return jsonify({"explanation": _ai_or_local(prompt, fallback, app)})

    @app.get("/api/community")
    def community_posts():
        city = _text(request.args.get("city"), 100)
        if not city:
            return jsonify({"error": "Enter a city to view its neighborhood board."}), 400
        return jsonify({"posts": list_community_posts(app.config["DATABASE_PATH"], city)})

    @app.post("/api/community")
    def create_post():
        payload = request.get_json(silent=True) or {}
        city = _text(payload.get("city"), 100)
        kind = _text(payload.get("kind"), 20)
        message = _text(payload.get("message"), 280)
        author = _text(payload.get("author"), 40) or "Neighbor"
        if not city or not message:
            return jsonify({"error": "City and a message are required."}), 400
        if kind not in {"alert", "pledge"}:
            return jsonify({"error": "Choose an alert or a community pledge."}), 400
        post = create_community_post(app.config["DATABASE_PATH"], city, kind, author, message)
        return jsonify({"post": post}), 201

    @app.post("/api/community/<int:post_id>/pledge")
    def pledge_to_post(post_id):
        if not add_community_pledge(app.config["DATABASE_PATH"], post_id):
            return jsonify({"error": "That community post no longer exists."}), 404
        return jsonify({"ok": True})

    return app


def _render_page(title, active_page):
    return render_template("base.html", page_title=title, active_page=active_page)


def _text(value, maximum):
    if not isinstance(value, str):
        return ""
    return " ".join(value.strip().split())[:maximum]


def _number(value):
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def _ai_or_local(prompt, fallback, app):
    if not app.config["GEMINI_API_KEY"]:
        return fallback
    try:
        return generate_response(prompt, app.config["GEMINI_API_KEY"], app.config["GEMINI_MODEL"])
    except Exception:
        app.logger.exception("Gemini request failed")
        return fallback


def _local_plan(conditions, commute, household, outdoor_time):
    category = conditions["category"].lower()
    sensitive = [person for person in household if person.lower() in {"children", "older adults", "asthma or respiratory condition"}]
    guidance = "Keep strenuous outdoor activity brief and choose a lower-traffic route."
    if conditions["aqi"] is not None and conditions["aqi"] >= 101:
        guidance = "Move exercise indoors if possible, keep outdoor errands short, and avoid busy-road routes."
    if conditions["aqi"] is not None and conditions["aqi"] >= 151:
        guidance = "Prioritize indoor activities today; postpone nonessential outdoor time, especially for sensitive groups."
    household_note = f" Give extra attention to {', '.join(sensitive)}." if sensitive else ""
    commute_note = "Consider transit, carpooling, or combining errands where practical." if commute == "Driving alone" else "Keep using your lower-emission commute if it works for your day."
    forecast = conditions.get("hourly", [])
    timing_note = (
        f"If you can shift your usual {outdoor_time.lower()} outdoor time, the lowest modeled AQI in the next hours is around "
        + ", ".join(f"{item['time']} (AQI {item['aqi']})" for item in forecast)
        + ". Otherwise, keep outdoor activity brief and choose a lower-traffic route. Forecasts can change; check again before heading out."
        if forecast else "An hourly forecast is unavailable, so check the reading again before choosing an outdoor time."
    )
    return (
        f"Today's reading is {category} (AQI {conditions['aqi'] if conditions['aqi'] is not None else 'unavailable'}). "
        f"For your usual {outdoor_time} outdoor window: {guidance}{household_note} {timing_note}\n\n"
        f"Indoor: keep windows closed during nearby smoke or traffic peaks; ventilate when outdoor conditions improve, "
        "and damp-dust or wet-mop instead of dry sweeping.\n\n"
        f"Travel: {commute_note} This is general guidance, not a medical assessment."
    )


app = create_app()


if __name__ == "__main__":
    app.run(debug=app.config["DEBUG"], host="127.0.0.1", port=app.config["PORT"])