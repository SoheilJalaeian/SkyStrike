"""Fixed scenario cards. Effects only change fields of synthetic records."""

from dataclasses import dataclass

from models import now


@dataclass(frozen=True)
class Scenario:
    name: str
    system: str
    severity: str
    monitor: str
    changes: dict


SCENARIOS = {
    "spoof_location": Scenario(
        "Location spoofing",
        "adsb",
        "high",
        "data_validation",
        {"latitude": 40.6, "longitude": -76.5},
    ),
    "spoof_altitude": Scenario(
        "Altitude spoofing", "adsb", "critical", "data_validation", {"altitude": 5000}
    ),
    "mitm_adsb": Scenario(
        "Altered flight data", "adsb", "critical", "encryption", {"heading": 145, "speed": 310}
    ),
    "replay_adsb": Scenario(
        "Position replay",
        "adsb",
        "high",
        "data_validation",
        {"altitude": 25000, "heading": 270, "speed": 350},
    ),
    "jam_inputs": Scenario(
        "Input jamming",
        "flight_control",
        "critical",
        "backup_systems",
        {"aileron": -45, "elevator": 30, "rudder": 20},
    ),
    "freeze_controls": Scenario(
        "Frozen controls", "flight_control", "high", "backup_systems", {"frozen": True}
    ),
    "mitm_control": Scenario(
        "Altered control inputs",
        "flight_control",
        "critical",
        "encryption",
        {"aileron": 15, "elevator": -10, "throttle": 90},
    ),
    "replay_control": Scenario(
        "Control replay",
        "flight_control",
        "high",
        "data_validation",
        {"aileron": -20, "elevator": 5, "rudder": 10, "throttle": 60},
    ),
    "inject_message": Scenario(
        "False message",
        "communications",
        "high",
        "data_validation",
        {"last_message": "Simulated message anomaly"},
    ),
    "jam_radio": Scenario(
        "Radio jamming",
        "communications",
        "critical",
        "backup_systems",
        {"signal_strength": 0, "last_message": "Signal lost"},
    ),
    "mitm_comm": Scenario(
        "Altered transmission",
        "communications",
        "critical",
        "encryption",
        {"signal_strength": 35, "last_message": "Unverified transmission"},
    ),
    "replay_comm": Scenario(
        "Message replay",
        "communications",
        "medium",
        "data_validation",
        {"last_message": "Previous transmission repeated", "frequency": 124.35},
    ),
}

# One preset per aircraft, in fleet order.
FLEET_SCENARIOS = {
    "coordinated_jamming": ("Coordinated jamming", ("jam_radio", "jam_radio", "jam_radio")),
    "adsb_spoofing_campaign": ("ADS-B anomalies", ("spoof_altitude", "replay_adsb", "mitm_adsb")),
    "multi_vector_assault": (
        "Mixed system failures",
        ("spoof_altitude", "freeze_controls", "jam_radio"),
    ),
}
LEVELS = ["low", "medium", "high", "critical"]


def validate_parameters(key, params):
    fields = {
        "spoof_location": {"latitude": 90, "longitude": 180},
        "spoof_altitude": {"altitude": 60000},
        "inject_message": {"message": None},
    }
    limits = fields.get(key, {})
    if not isinstance(params, dict) or params.keys() - limits.keys():
        raise ValueError("Unexpected scenario parameters")
    changes = {}
    for name, value in params.items():
        if name == "message":
            if not isinstance(value, str) or not value.strip() or len(value) > 200:
                raise ValueError("Use a message between 1 and 200 characters")
            changes["last_message"] = value.strip()
        elif name == "altitude":
            if type(value) is not int or not -1000 <= value <= 60000:
                raise ValueError("Altitude must be an integer from -1000 to 60000")
            changes[name] = value
        elif type(value) not in (int, float) or not -limits[name] <= value <= limits[name]:
            raise ValueError(f"Invalid {name}")
        else:
            changes[name] = value
    return changes


def simulate(fleet, plane, key, changes=None):
    scenario = SCENARIOS[key]
    target = plane.system(scenario.system)
    stamp = now()
    severity = max(target["severity"] or "low", scenario.severity, key=LEVELS.index)
    target.update(scenario.changes | (changes or {}))
    target.update(status="compromised", compromised=True, severity=severity, last_update=stamp)
    plane.last_update = stamp
    responses = []
    for name in ("intrusion_detection", scenario.monitor):
        monitor = fleet.defenses[name]
        if monitor["enabled"]:
            monitor["alerts_triggered"] += 1
            monitor["last_alert"] = stamp
            responses.append(name)
    fleet.record(
        "threat", scenario.name, plane.aircraft_id, scenario.system, scenario.severity, responses
    )
    return f"{plane.callsign} · {scenario.name} simulated"
