"""Recovery and reporting for the simulated fleet."""

from collections import Counter
from datetime import UTC, datetime, timedelta

from models import SYSTEMS, new_defenses, new_fleet, now
from services.attack_service import LEVELS

COUNTERMEASURES = {
    "emergency_protocol": ("Restore aircraft", tuple(SYSTEMS)),
    "isolate_systems": (
        "Isolate and restore controls & radio",
        ("flight_control", "communications"),
    ),
    "backup_navigation": ("Use backup navigation", ("adsb",)),
}


def recover(fleet, plane, keys, description):
    original = new_fleet()[plane.aircraft_id]
    for key in keys:
        setattr(plane, key, original.system(key))
    plane.last_update = now()
    for event in fleet.log:
        if event["aircraft_id"] == plane.aircraft_id and event["system"] in keys:
            event["resolved"] = True
    fleet.record("recovery", description, plane.aircraft_id)


def reset_all(fleet):
    fleet.aircraft = new_fleet()
    fleet.defenses = new_defenses()
    for event in fleet.log:
        event["resolved"] = True
    fleet.record("recovery", "Fleet restored to baseline")


def recorded_threats(fleet, minutes):
    cutoff = (
        (datetime.now(UTC) - timedelta(minutes=minutes)).isoformat(timespec="milliseconds")
        if minutes
        else ""
    )
    return [e for e in fleet.log if e["kind"] == "threat" and e["timestamp"] >= cutoff]


def recommendations(fleet):
    actions = [f"{plane.callsign} · Restore {SYSTEMS[key]}" for plane, key, _ in fleet.active()]
    actions.extend(f"Enable {d['name']}" for d in fleet.defenses.values() if not d["enabled"])
    return actions or ["All systems nominal. No recovery needed."]


def report(fleet, minutes=0):
    active = fleet.active()
    total = len(fleet.aircraft) * len(SYSTEMS)
    available = round(100 * (total - len(active)) / total, 2)
    level = max((level for _, _, level in active), default="low", key=LEVELS.index)
    threats = recorded_threats(fleet, minutes)
    detected = sum(bool(event["responses"]) for event in threats)
    summary = {
        "total_aircraft": len(fleet.aircraft),
        "compromised_aircraft": len({plane.aircraft_id for plane, _, _ in active}),
        "active_threats": len(active),
        "defense_systems_active": sum(m["enabled"] for m in fleet.defenses.values()),
    }
    analytics = {
        "total_attacks_simulated": len(threats),
        "defense_activations": sum(len(e["responses"]) for e in threats),
        "detected": detected,
        "monitor_breakdown": Counter(m for event in threats for m in event["responses"]),
        "resolved": sum(event["resolved"] for event in threats),
        "recommendations": recommendations(fleet),
        "uptime_percentage": available,
        "threat_level": level.upper(),
        "system_breakdown": Counter(e["system"] for e in threats),
        "aircraft_breakdown": Counter(e["aircraft_id"] for e in threats),
        "severity_distribution": Counter(e["severity"] for e in threats),
    }
    return summary, analytics


def analyze(fleet):
    _, stats = report(fleet, minutes=5)
    counts = stats["aircraft_breakdown"]
    return {
        "analysis_window": "5 minutes",
        "total_recent_threats": stats["total_attacks_simulated"],
        "aircraft_breakdown": counts,
        "system_breakdown": stats["system_breakdown"],
        "severity_distribution": stats["severity_distribution"],
        "high_risk_aircraft": [aid for aid, count in counts.items() if count >= 3],
        "threat_level": stats["threat_level"],
        "recommendations": stats["recommendations"],
    }
