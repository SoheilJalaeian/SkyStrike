"""Synthetic telemetry. All state belongs to one in-memory exercise."""

from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from threading import RLock


def now():
    return datetime.now(UTC).isoformat(timespec="milliseconds")


SYSTEMS = {"adsb": "ADS-B", "flight_control": "Flight controls", "communications": "Communications"}
DEFENSES = {
    "intrusion_detection": "Intrusion detection",
    "data_validation": "Data validation",
    "encryption": "Encryption",
    "backup_systems": "Backup systems",
}


@dataclass
class Aircraft:
    aircraft_id: str
    callsign: str
    model: str
    origin: str
    destination: str
    adsb: dict
    flight_control: dict
    communications: dict
    last_update: str = field(default_factory=now)

    def system(self, key):
        if key not in SYSTEMS:
            raise ValueError("Unknown aircraft system")
        return getattr(self, key)

    def to_dict(self):
        affected = any(self.system(key)["compromised"] for key in SYSTEMS)
        return asdict(self) | {
            "is_compromised": affected,
            "overall_status": "compromised" if affected else "normal",
        }


def new_fleet():
    flights = [
        (
            "aircraft_1",
            "AAL123",
            "Boeing 737-800",
            "ORD",
            "BOS",
            41.78,
            -79.75,
            35000,
            65,
            450,
            75,
            121.5,
            85,
        ),
        (
            "aircraft_2",
            "UAL456",
            "Airbus A320",
            "MSP",
            "IAD",
            43.35,
            -86.65,
            32000,
            125,
            420,
            70,
            122.8,
            90,
        ),
        (
            "aircraft_3",
            "DLH789",
            "Boeing 777-300",
            "JFK",
            "ATL",
            39.25,
            -73.55,
            41000,
            230,
            480,
            80,
            118.5,
            88,
        ),
    ]
    fleet = {}
    for (
        aid,
        call,
        model,
        origin,
        dest,
        lat,
        lon,
        alt,
        hdg,
        speed,
        throttle,
        freq,
        signal,
    ) in flights:
        ok = {"status": "normal", "compromised": False, "severity": None, "last_update": now()}
        fleet[aid] = Aircraft(
            aid,
            call,
            model,
            origin,
            dest,
            dict(ok, latitude=lat, longitude=lon, altitude=alt, heading=hdg, speed=speed),
            dict(ok, aileron=0, elevator=0, rudder=0, throttle=throttle),
            dict(ok, frequency=freq, signal_strength=signal, last_message="All systems nominal"),
        )
    return fleet


def new_defenses():
    return {
        key: {"name": name, "enabled": True, "alerts_triggered": 0, "last_alert": None}
        for key, name in DEFENSES.items()
    }


class FleetManager:
    def __init__(self, limit):
        self.lock = RLock()
        self.aircraft = new_fleet()
        self.defenses = new_defenses()
        self.log = deque(maxlen=limit)
        self.record("system", "Simulator initialized")
        self.record("defense", "All four defense systems enabled")
        self.record("system", "Fleet connected · 3 aircraft online")

    def record(
        self, kind, description, aircraft_id=None, system=None, severity="info", responses=()
    ):
        self.log.append(
            {
                "timestamp": now(),
                "kind": kind,
                "description": description,
                "aircraft_id": aircraft_id,
                "system": system,
                "severity": severity,
                "resolved": kind != "threat",
                "responses": list(responses),
            }
        )

    def active(self):
        return [
            (plane, key, plane.system(key)["severity"])
            for plane in self.aircraft.values()
            for key in SYSTEMS
            if plane.system(key)["compromised"]
        ]
