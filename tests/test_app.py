import unittest
from datetime import UTC, datetime, timedelta

from app import create_app
from services.attack_service import FLEET_SCENARIOS, SCENARIOS


class ExerciseTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True, "MAX_LOG_ENTRIES": 100})
        self.client = self.app.test_client()

    def snapshot(self, suffix=""):
        return self.client.get("/api/fleet_status" + suffix).get_json()

    def post(self, path, **params):
        response = self.client.post("/api/" + path, json=params)
        self.assertEqual(response.status_code, 200, response.text)
        return response.get_json()

    def run_card(self, key, **extra):
        return self.post("simulate_attack", system=SCENARIOS[key].system, attack_type=key, **extra)

    def test_pages_and_api(self):
        for path in [
            "/",
            "/analytics",
            "/documentation",
            "/health",
            "/api/defense_status",
            "/api/system_status",
            "/api/config",
            "/api/threat_analysis",
        ]:
            with self.subTest(path=path):
                result = self.client.get(path)
                self.assertEqual(result.status_code, 200)
                self.assertIn("Content-Security-Policy", result.headers)
        self.assertEqual(self.client.get("/missing").status_code, 404)
        self.assertEqual(self.client.get("/api/missing").json["status"], "error")
        self.assertEqual(self.client.get("/api/reset_all").status_code, 405)

    def test_every_scenario_changes_and_restores_telemetry(self):
        baseline = self.snapshot()["aircraft"]
        self.assertEqual(len(SCENARIOS), 12)
        for key, item in SCENARIOS.items():
            with self.subTest(key=key):
                self.run_card(key)
                result = self.snapshot()
                system = result["aircraft"]["aircraft_1"][item.system]
                self.assertTrue(system["compromised"])
                for field, expected in item.changes.items():
                    self.assertEqual(system[field], expected)
                self.assertEqual(result["aircraft"]["aircraft_2"], baseline["aircraft_2"])
                self.assertEqual(result["fleet_summary"]["active_threats"], 1)
                self.assertEqual(result["analytics"]["uptime_percentage"], 88.89)
                self.assertEqual(
                    result["threat_log"][-1]["responses"], ["intrusion_detection", item.monitor]
                )
                self.post("reset_system", system=item.system)
                restored = self.snapshot()
                before = baseline["aircraft_1"][item.system].copy()
                after = restored["aircraft"]["aircraft_1"][item.system].copy()
                before.pop("last_update")
                after.pop("last_update")
                self.assertEqual(after, before)
                self.assertTrue(restored["threat_log"][-2]["resolved"])
                self.assertEqual(restored["fleet_summary"]["active_threats"], 0)

    def test_fleet_drills_and_reset(self):
        for preset in FLEET_SCENARIOS:
            with self.subTest(preset=preset):
                self.post("fleet_attack", attack_scenario=preset)
                state = self.snapshot()
                self.assertEqual(state["fleet_summary"]["compromised_aircraft"], 3)
                self.assertEqual(state["fleet_summary"]["active_threats"], 3)
                self.post("reset_all")
                state = self.snapshot()
                self.assertTrue(all(e["resolved"] for e in state["threat_log"]))
                self.assertEqual(state["fleet_summary"]["active_threats"], 0)
                self.assertEqual(state["analytics"]["uptime_percentage"], 100)
        self.assertEqual(self.snapshot()["analytics"]["total_attacks_simulated"], 9)

    def test_repeated_threats_and_scoped_recovery(self):
        self.run_card("spoof_altitude")
        self.run_card("spoof_location")
        self.run_card("jam_radio")
        self.run_card("freeze_controls")
        state = self.snapshot()
        self.assertEqual(state["fleet_summary"]["active_threats"], 3)
        self.assertEqual(state["analytics"]["total_attacks_simulated"], 4)
        self.assertEqual(state["analytics"]["threat_level"], "CRITICAL")
        self.post("activate_countermeasure", countermeasure="backup_navigation")
        self.assertEqual(self.snapshot()["fleet_summary"]["active_threats"], 2)
        self.post("activate_countermeasure", countermeasure="isolate_systems")
        self.assertEqual(self.snapshot()["fleet_summary"]["active_threats"], 0)
        self.run_card("jam_radio")
        self.post("activate_countermeasure", countermeasure="emergency_protocol")
        self.assertEqual(self.snapshot()["fleet_summary"]["active_threats"], 0)

    def test_selection_is_per_browser_and_state_is_per_app(self):
        other = self.app.test_client()
        self.post("select_aircraft", aircraft_id="aircraft_3")
        self.run_card("spoof_altitude", parameters={"altitude": 20000})
        self.assertEqual(
            self.client.get("/api/system_status").json["systems"]["adsb"]["altitude"], 20000
        )
        state = other.get("/api/fleet_status").json
        self.assertEqual(state["current_aircraft"], "aircraft_1")
        self.assertTrue(state["aircraft"]["aircraft_3"]["is_compromised"])
        fresh = create_app({"TESTING": True}).test_client().get("/api/fleet_status").json
        self.assertEqual(fresh["fleet_summary"]["active_threats"], 0)

    def test_monitors_and_detection(self):
        for name in ["intrusion_detection", "backup_systems"]:
            self.post("defense", system=name, enabled=False)
        self.run_card("jam_radio")
        self.run_card("spoof_altitude")
        state = self.snapshot()
        self.assertEqual(state["analytics"]["detected"], 1)
        self.assertEqual(state["fleet_summary"]["defense_systems_active"], 2)
        self.post("reset_all")
        for defense in self.snapshot()["defense_systems"].values():
            self.assertTrue(defense["enabled"])
            self.assertEqual(defense["alerts_triggered"], 0)

    def test_retention_and_clearing_do_not_repair(self):
        self.client = create_app({"TESTING": True, "MAX_LOG_ENTRIES": 2}).test_client()
        self.run_card("spoof_altitude")
        self.run_card("jam_inputs")
        self.run_card("jam_radio")
        self.assertEqual(len(self.snapshot()["threat_log"]), 2)
        self.assertEqual(self.post("clear_log")["cleared_count"], 2)
        state = self.snapshot()
        self.assertEqual(state["threat_log"], [])
        self.assertEqual(state["fleet_summary"]["active_threats"], 3)
        self.assertEqual(state["analytics"]["total_attacks_simulated"], 0)

    def test_time_windows(self):
        self.run_card("spoof_altitude")
        event = self.app.extensions["fleet"].log[-1]
        event["timestamp"] = (datetime.now(UTC) - timedelta(minutes=8)).isoformat()
        self.run_card("jam_radio")
        self.assertEqual(self.snapshot("?minutes=5")["analytics"]["total_attacks_simulated"], 1)
        self.assertEqual(self.snapshot("?minutes=30")["analytics"]["total_attacks_simulated"], 2)
        self.assertEqual(self.snapshot("?minutes=5")["fleet_summary"]["active_threats"], 2)
        result = self.client.get("/api/threat_analysis").json["analysis"]
        self.assertEqual(result["total_recent_threats"], 1)
        self.assertEqual(len(result["recommendations"]), 2)

    def test_invalid_input_never_mutates_fleet(self):
        before = self.snapshot()
        bad_requests = [
            ("simulate_attack", []),
            ("simulate_attack", {"system": "flight_control", "attack_type": "spoof_altitude"}),
            ("simulate_attack", {"system": "adsb", "attack_type": []}),
            (
                "simulate_attack",
                {"system": "adsb", "attack_type": "spoof_location", "parameters": {"latitude": 95}},
            ),
            (
                "simulate_attack",
                {
                    "system": "adsb",
                    "attack_type": "spoof_altitude",
                    "parameters": {"altitude": True},
                },
            ),
            (
                "simulate_attack",
                {
                    "system": "communications",
                    "attack_type": "inject_message",
                    "parameters": {"message": " "},
                },
            ),
            ("defense", {"system": "encryption", "enabled": "false"}),
            ("fleet_attack", {"attack_scenario": "unknown"}),
            ("select_aircraft", {"aircraft_id": "aircraft_0"}),
            ("activate_countermeasure", {"countermeasure": "unknown"}),
            ("reset_system", {"system": "__dict__"}),
        ]
        for route, payload in bad_requests:
            with self.subTest(route=route, payload=payload):
                response = self.client.post("/api/" + route, json=payload)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json["status"], "error")
        self.assertEqual(self.client.post("/api/reset_all", data="{}").status_code, 415)
        self.assertEqual(
            self.client.post("/api/clear_log", json={"x": "a" * 17000}).status_code, 413
        )
        self.assertEqual(before, self.snapshot())


if __name__ == "__main__":
    unittest.main()
