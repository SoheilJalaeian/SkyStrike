"""JSON interface. Parse requests before acquiring the shared exercise lock."""

from functools import wraps

from flask import Blueprint, current_app, jsonify, request, session
from werkzeug.exceptions import BadRequest

from models import SYSTEMS
from services.attack_service import FLEET_SCENARIOS, SCENARIOS, simulate, validate_parameters
from services.defense_service import COUNTERMEASURES, analyze, recover, report, reset_all

api = Blueprint("api", __name__, url_prefix="/api")


def endpoint(path, method="GET"):
    def decorate(handler):
        @api.route(path, methods=[method])
        @wraps(handler)
        def view():
            data = request.get_json() if method == "POST" else {}
            if not isinstance(data, dict):
                raise BadRequest("Expected a JSON object")
            fleet = current_app.extensions["fleet"]
            with fleet.lock:
                result = handler(fleet, data)
                return jsonify(status="success", **result)

        return view

    return decorate


def choice(data, field, options):
    value = data.get(field)
    if not isinstance(value, str) or value not in options:
        raise BadRequest(f"Invalid or missing {field}")
    return value


def selected():
    return session.get("current_aircraft", "aircraft_1")


def target(fleet, data):
    key = choice({"aircraft_id": selected()} | data, "aircraft_id", fleet.aircraft)
    return fleet.aircraft[key]


@endpoint("/fleet_status")
def fleet_status(fleet, data):
    minutes = request.args.get("minutes", "0")
    if minutes not in {"0", "5", "30", "60"}:
        raise BadRequest("Unsupported reporting window")
    summary, analytics = report(fleet, int(minutes))
    return {
        "aircraft": {key: plane.to_dict() for key, plane in fleet.aircraft.items()},
        "current_aircraft": selected(),
        "defense_systems": fleet.defenses,
        "threat_log": list(fleet.log),
        "fleet_summary": summary,
        "analytics": analytics,
    }


@endpoint("/system_status")
def system_status(fleet, data):
    return {
        "systems": target(fleet, data).to_dict(),
        "current_aircraft": selected(),
        "aircraft_fleet": {k: p.to_dict() for k, p in fleet.aircraft.items()},
        "defense_systems": fleet.defenses,
        "threat_log": list(fleet.log)[-10:],
    }


@endpoint("/select_aircraft", "POST")
def select_aircraft(fleet, data):
    key = choice(data, "aircraft_id", fleet.aircraft)
    session["current_aircraft"] = key
    return {"aircraft": fleet.aircraft[key].to_dict()}


@endpoint("/simulate_attack", "POST")
def simulate_attack(fleet, data):
    plane = target(fleet, data)
    key = choice(data, "attack_type", SCENARIOS)
    if SCENARIOS[key].system != data.get("system"):
        raise BadRequest("Scenario does not match the selected system")
    try:
        changes = validate_parameters(key, data.get("parameters", {}))
    except ValueError as exc:
        raise BadRequest(str(exc)) from exc
    message = simulate(fleet, plane, key, changes)
    session["current_aircraft"] = plane.aircraft_id
    return {"message": message, "aircraft": plane.callsign, "attack_vector": key}


@endpoint("/fleet_attack", "POST")
def fleet_attack(fleet, data):
    key = choice(data, "attack_scenario", FLEET_SCENARIOS)
    name, scenarios = FLEET_SCENARIOS[key]
    for plane, scenario in zip(fleet.aircraft.values(), scenarios, strict=True):
        simulate(fleet, plane, scenario)
    return {"message": f"{name} simulated across the fleet"}


@endpoint("/reset_system", "POST")
def reset_system(fleet, data):
    plane = target(fleet, data)
    system = choice(data, "system", SYSTEMS)
    message = f"{SYSTEMS[system]} restored"
    recover(fleet, plane, (system,), message)
    return {"message": message, "aircraft": plane.to_dict()}


@endpoint("/activate_countermeasure", "POST")
def countermeasure(fleet, data):
    plane = target(fleet, data)
    key = choice(data, "countermeasure", COUNTERMEASURES)
    label, systems = COUNTERMEASURES[key]
    recover(fleet, plane, systems, label)
    return {"message": f"{plane.callsign} · Recovery complete", "aircraft": plane.to_dict()}


@endpoint("/reset_all", "POST")
def reset_fleet(fleet, data):
    reset_all(fleet)
    return {"message": "Fleet restored to baseline", "reset_count": len(fleet.aircraft)}


@endpoint("/clear_log", "POST")
def clear_log(fleet, data):
    count = len(fleet.log)
    fleet.log.clear()
    return {"message": "Event log cleared", "cleared_count": count}


@endpoint("/defense_status")
def defense_status(fleet, data):
    return {"defense_systems": fleet.defenses, "fleet_summary": report(fleet)[0]}


@endpoint("/defense", "POST")
def change_defense(fleet, data):
    monitor = fleet.defenses[choice(data, "system", fleet.defenses)]
    enabled = data.get("enabled")
    if not isinstance(enabled, bool):
        raise BadRequest("enabled must be a boolean")
    if enabled != monitor["enabled"]:
        monitor["enabled"] = enabled
        fleet.record("defense", f"{monitor['name']} {'enabled' if enabled else 'disabled'}")
    return {"defense_systems": fleet.defenses}


@endpoint("/threat_analysis")
def threat_analysis(fleet, data):
    return {"analysis": analyze(fleet)}


@endpoint("/config")
def configuration(fleet, data):
    return {
        "configuration": {
            "simulator": {
                "update_interval": current_app.config["UPDATE_INTERVAL"],
                "max_threat_log_entries": fleet.log.maxlen,
            }
        }
    }
