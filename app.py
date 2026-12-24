"""SkyStrike local aviation exercise server."""

import os
import secrets

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from api.routes import api
from models import SYSTEMS, FleetManager
from services.attack_service import FLEET_SCENARIOS, SCENARIOS
from services.defense_service import COUNTERMEASURES


def create_app(settings=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.getenv("SESSION_SECRET") or secrets.token_hex(32),
        SESSION_COOKIE_SAMESITE="Strict",
        MAX_CONTENT_LENGTH=16384,
        MAX_LOG_ENTRIES=int(os.getenv("MAX_LOG_ENTRIES", "1000")),
        UPDATE_INTERVAL=int(os.getenv("UPDATE_INTERVAL", "3000")),
    )
    app.config.update(settings or {})
    if not 1 <= app.config["MAX_LOG_ENTRIES"] <= 10000 or app.config["UPDATE_INTERVAL"] < 1000:
        raise ValueError("Use 1–10000 log entries and a polling interval of at least 1000 ms")
    fleet = FleetManager(app.config["MAX_LOG_ENTRIES"])
    app.extensions["fleet"] = fleet
    app.register_blueprint(api)
    app.json.sort_keys = False

    @app.get("/")
    def dashboard():
        return render_template(
            "index.html",
            systems=SYSTEMS,
            scenarios=SCENARIOS,
            presets=FLEET_SCENARIOS,
            actions=COUNTERMEASURES,
        )

    @app.get("/analytics")
    def analytics():
        return render_template("analytics.html")

    @app.get("/documentation")
    def documentation():
        return render_template("documentation.html")

    @app.get("/health")
    def health():
        with fleet.lock:
            return jsonify(
                status="healthy",
                metrics={
                    "total_aircraft": len(fleet.aircraft),
                    "threat_log_entries": len(fleet.log),
                    "active_defenses": sum(d["enabled"] for d in fleet.defenses.values()),
                },
            )

    @app.errorhandler(HTTPException)
    def http_error(error):
        if request.path.startswith("/api/"):
            response = error.get_response()
            response.data = app.json.dumps({"status": "error", "message": error.description})
            response.content_type = "application/json"
            return response
        return render_template("error.html", error=error), error.code

    @app.after_request
    def headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        )
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    return app


app = create_app()

if __name__ == "__main__":
    app.run(port=int(os.getenv("PORT", "5000")))
