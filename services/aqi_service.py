from urllib.parse import quote

import requests


class AirQualityError(Exception):
    """Raised when no air-quality provider can return usable data."""


def get_air_quality(location, api_key=""):
    if api_key:
        try:
            return _from_waqi(location, api_key)
        except (AirQualityError, requests.RequestException):
            pass
    try:
        return _from_open_meteo(location)
    except (AirQualityError, requests.RequestException) as error:
        raise AirQualityError("Live air-quality data is unavailable for that location. Please try a nearby city.") from error


def _from_waqi(location, api_key):
    url = f"https://api.waqi.info/feed/{quote(location, safe='')}/"
    response = requests.get(url, params={"token": api_key}, timeout=8)
    response.raise_for_status()
    payload = response.json()
    if payload.get("status") != "ok":
        raise AirQualityError("The AQI provider did not recognize that location.")
    data = payload.get("data", {})
    iaqi = data.get("iaqi", {})
    result = _result(
        data.get("city", {}).get("name", location),
        _number(data.get("aqi")),
        _nested_number(iaqi, "pm25"),
        _nested_number(iaqi, "pm10"),
        "World Air Quality Index",
    )
    coordinates = data.get("city", {}).get("geo", [])
    if len(coordinates) == 2:
        try:
            result["hourly"] = _hourly_forecast(coordinates[0], coordinates[1])
        except requests.RequestException:
            result["hourly"] = []
    return result


def _from_open_meteo(location):
    geocode = requests.get(
        "https://geocoding-api.open-meteo.com/v1/search",
        params={"name": location, "count": 1, "language": "en", "format": "json"},
        timeout=8,
    )
    geocode.raise_for_status()
    places = geocode.json().get("results", [])
    if not places:
        raise AirQualityError("We couldn't find that location. Try a city or postal code.")
    place = places[0]
    response = requests.get(
        "https://air-quality-api.open-meteo.com/v1/air-quality",
        params={
            "latitude": place["latitude"],
            "longitude": place["longitude"],
            "current": "us_aqi,european_aqi,pm2_5,pm10",
            "hourly": "us_aqi",
            "forecast_days": 1,
            "timezone": "auto",
        },
        timeout=8,
    )
    response.raise_for_status()
    payload = response.json()
    current = payload.get("current", {})
    if not current:
        raise AirQualityError("The AQI provider returned no current readings.")
    aqi = _number(current.get("us_aqi"))
    label = ", ".join(part for part in (place.get("name"), place.get("admin1"), place.get("country")) if part)
    result = _result(label or location, aqi, _number(current.get("pm2_5")), _number(current.get("pm10")), "Open-Meteo")
    result["hourly"] = _hourly_preview(payload.get("hourly", {}), current.get("time"))
    return result


def _hourly_forecast(latitude, longitude):
    response = requests.get(
        "https://air-quality-api.open-meteo.com/v1/air-quality",
        params={"latitude": latitude, "longitude": longitude, "hourly": "us_aqi", "forecast_days": 1, "timezone": "auto"},
        timeout=8,
    )
    response.raise_for_status()
    payload = response.json()
    return _hourly_preview(payload.get("hourly", {}), payload.get("current", {}).get("time"))


def _hourly_preview(hourly, current_time):
    times = hourly.get("time", [])
    values = hourly.get("us_aqi", [])
    if not times or not values:
        return []
    start = times.index(current_time) if current_time in times else 0
    upcoming = [
        {"time": time.rsplit("T", 1)[-1], "aqi": _number(value)}
        for time, value in zip(times[start:start + 12], values[start:start + 12])
        if _number(value) is not None
    ]
    return sorted(upcoming, key=lambda item: item["aqi"])[:3]


def _result(location, aqi, pm25, pm10, source):
    if aqi is None:
        raise AirQualityError("The AQI provider returned no AQI reading.")
    return {
        "location": location,
        "aqi": aqi,
        "pm25": pm25,
        "pm10": pm10,
        "category": _category(aqi),
        "source": source,
    }


def _category(aqi):
    if aqi <= 50:
        return "Good"
    if aqi <= 100:
        return "Moderate"
    if aqi <= 150:
        return "Unhealthy for sensitive groups"
    if aqi <= 200:
        return "Unhealthy"
    if aqi <= 300:
        return "Very unhealthy"
    return "Hazardous"


def _number(value):
    try:
        numeric = float(value)
        return round(numeric, 1) if numeric >= 0 else None
    except (TypeError, ValueError):
        return None


def _nested_number(values, key):
    value = values.get(key, {})
    return _number(value.get("v")) if isinstance(value, dict) else None