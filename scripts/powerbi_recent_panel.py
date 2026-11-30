"""Build the five recent snapshot rows shown on the Power BI landing page."""

from datetime import datetime, timezone


def timestamp(value):
    return datetime.fromisoformat(value).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M")


def build(payload):
    def add(domain, records, observed_key, reading, status):
        if not records:
            return {"Domain": domain, "Reading": None, "Source UTC": None, "Status": "No snapshot"}
        row = records[-1]
        return {
            "Domain": domain,
            "Reading": reading(row),
            "Source UTC": timestamp(row[observed_key]),
            "Status": status(row),
        }

    return [
        add("Seismic Activity", payload["seismic_recent_snapshot"], "provider_generated_utc",
            lambda row: f"{row['event_count']:,} events", lambda row: "Past-day USGS feed"),
        add("Weather", payload["weather_recent"], "observed_utc",
            lambda row: f"{row['temperature_c']:g} °C" if row["temperature_c"] is not None else "Temperature unavailable",
            lambda row: "Central Park station"),
        add("Coastal Water Levels", payload["coastal_recent"], "time_utc",
            lambda row: f"{row['height_m']:.3f} m above {row['datum']}", lambda row: row["quality_status"]),
        add("River Discharge", payload["river_recent"], "time_utc",
            lambda row: f"{row['discharge_cfs']:,g} ft³/s", lambda row: row["approval_status"]),
        add("Energy", payload["energy_recent"], "hour_ending_utc",
            lambda row: f"{row['demand_mw']:,g} MW", lambda row: "Published hourly CSV"),
    ]
