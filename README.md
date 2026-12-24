<div align="center">
  <img src="static/img/mark.svg" alt="" width="62">
  <h1>SkyStrike</h1>
  <p><strong>An interactive aviation incident simulator</strong></p>
  <p>Python 3.11+ &nbsp; · &nbsp; Flask &nbsp; · &nbsp; JavaScript &nbsp; · &nbsp; SVG</p>
  <p><a href="https://github.com/SoheilJalaeian/SkyStrike/releases/latest">Latest release</a> &nbsp; · &nbsp; <a href="#run-locally">Quick start</a> &nbsp; · &nbsp; <a href="docs/guided-exercise.md">Guided exercise</a> &nbsp; · &nbsp; <a href="docs/analytics.png">Analytics</a> &nbsp; · &nbsp; <a href="docs/mobile.png">Mobile view</a></p>
  <a href="https://github.com/SoheilJalaeian/SkyStrike/actions/workflows/tests.yml"><img alt="SkyStrike checks" src="https://github.com/SoheilJalaeian/SkyStrike/actions/workflows/tests.yml/badge.svg?branch=main"></a>
</div>

![SkyStrike dashboard showing three simulated flights over the Great Lakes and the Northeast](docs/dashboard.png)

What happens to a fleet dashboard when one aircraft suddenly reports an altitude of 5,000 feet? Pick a flight, change a simulated reading and watch the map, health indicators and event log respond. Restore the affected system and compare the outcome with a fleet-wide exercise.

SkyStrike runs on synthetic data. All twelve scenarios change local Python objects. The simulator has no connection to aircraft, flight feeds or radio hardware.

## Run locally

Download and extract the ZIP from the [latest release](https://github.com/SoheilJalaeian/SkyStrike/releases/latest), or clone this repository. Open a terminal in the folder containing `main.py`.

Use Python 3.11 or newer. The dashboard includes its map, icons and fonts. Once Flask is installed, you can use it offline without an API key, database or frontend build.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

**macOS or Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

Open [127.0.0.1:5000](http://127.0.0.1:5000). Select **Run simulation**, choose **Entire fleet**, then **Mixed system failures**. Each flight will show a different fault. The [guided exercise](docs/guided-exercise.md) includes the expected values after each recovery.

## Explore the simulator

| View | What you can do |
| --- | --- |
| Airspace monitor | Select a callsign, pan, zoom, expand the map or hide flight paths, cities and grid lines. |
| Aircraft details | Inspect ADS-B readings, control surfaces and radio status. Restore individual systems or the aircraft. |
| Defense systems | Toggle four monitors to see which incidents get recorded as detected. |
| Event log | Expand incidents to inspect severity and responses. Filter the list and export the visible records as CSV. |
| Analytics | Compare outcomes, monitor activity, affected systems, flights and severity over the last 5, 30 or 60 minutes or the full retained log. |

<details>
<summary><strong>See the analytics dashboard during an exercise</strong></summary>

![Four simulated incidents, all detected, two resolved, with recovery recommendations](docs/analytics.png)

</details>

### How to read the numbers

- **Active threats** counts affected aircraft systems. Repeating an incident on the same system adds an event while the active count stays the same.
- **System health** is the percentage of the nine aircraft systems currently operating normally.
- **Detected** counts incidents that triggered at least one enabled monitor. Monitor behavior is an illustrative rule set. A response does not repair the aircraft.
- **Resolved** counts recorded incidents whose affected system has been restored. The selected time range applies to incident timestamps. Current health and outstanding faults always reflect the whole fleet.

## Architecture

```mermaid
flowchart LR
    UI["Dashboard and analytics"] <-->|JSON| API["Flask routes"]
    API --> Cards["Scenario presets"]
    API --> Recovery["Recovery and reporting"]
    Cards --> Fleet["In-memory fleet and event log"]
    Recovery <--> Fleet
    Fleet --> API
    Map["Local SVG and map layers"] --> UI
```

[Flask](app.py) creates one fleet per application instance. [API routes](api/routes.py) validate requests and serialize access to the fleet with a lock. The [scenario catalog](services/attack_service.py) provides the form options and defines telemetry changes. The [recovery service](services/defense_service.py) rebuilds baseline readings and computes analytics. The [map](static/js/map.js) projects the simulated coordinates onto a local vector map. Its arcs illustrate headings.

The dashboard polls every three seconds and refreshes after each action. Browser sessions keep separate aircraft selections. All clients on the same process share one exercise. **Reset fleet** preserves the event history. **Clear event log** removes history while preserving current faults. Restarting the process starts a new exercise.

### JSON interface

| Method | Path | Purpose or JSON fields |
| --- | --- | --- |
| GET | `/api/fleet_status` | Full snapshot. Optional `minutes` filters historical analytics with `0`, `5`, `30` or `60`. |
| GET | `/api/system_status` | Selected aircraft and recent events |
| GET | `/api/defense_status` | Monitor state and counters |
| GET | `/api/threat_analysis` | Five-minute incident breakdown and current recovery advice |
| GET | `/api/config` · `/health` | Public simulator settings and server status |
| POST | `/api/select_aircraft` | `aircraft_id` |
| POST | `/api/simulate_attack` | `system`, `attack_type`, optional `aircraft_id` and `parameters` |
| POST | `/api/fleet_attack` | `attack_scenario` |
| POST | `/api/defense` | `system` and boolean `enabled` |
| POST | `/api/reset_system` | `system` and optional `aircraft_id` |
| POST | `/api/activate_countermeasure` | `countermeasure` and optional `aircraft_id` |
| POST | `/api/reset_all` · `/api/clear_log` | Send `{}` for either operation |

Send POST bodies as `application/json`. The request limit is 16 KiB. For example, this body at `/api/simulate_attack` changes one synthetic altitude reading.

```json
{
  "aircraft_id": "aircraft_1",
  "system": "adsb",
  "attack_type": "spoof_altitude",
  "parameters": { "altitude": 5000 }
}
```

### Runtime settings

| Environment variable | Default | Meaning |
| --- | --- | --- |
| `PORT` | `5000` | Local HTTP port |
| `UPDATE_INTERVAL` | `3000` | Poll interval in milliseconds, minimum 1,000 |
| `MAX_LOG_ENTRIES` | `1000` | Retained events, from 1 to 10,000 |
| `SESSION_SECRET` | Random at startup | Optional signing secret for the aircraft selection cookie |

Keep the demo on loopback. It has no user authentication or durable storage. Multiple independent server processes would each maintain their own exercise.

## Verification

From the project root, run the regression suite with your environment's Python interpreter.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

[GitHub Actions](.github/workflows/tests.yml) runs the suite on Python 3.11 and 3.14 and syntax-checks both JavaScript modules. The optional [browser check](tests/browser_check.py) also exercises the dashboard, dialogs, CSV download, analytics and mobile layout against a temporary local server. It requires Google Chrome.

```powershell
.\.venv\Scripts\python.exe -m pip install playwright
.\.venv\Scripts\python.exe -m tests.browser_check
```

Set `CAPTURE_DOCS=1` in the environment before the browser check to regenerate the screenshots. On macOS or Linux, substitute `.venv/bin/python` for the Windows interpreter path.

## Graphics and data

The SkyStrike mark, passenger jet and interface icons are local SVGs. The regional map uses [Natural Earth public-domain vector data](https://www.naturalearthdata.com/about/terms-of-use/). [Inter](https://github.com/rsms/inter) is bundled under the [SIL Open Font License](static/fonts/OFL.txt).

<details>
<summary>Rebuild the map from source data</summary>

Download the 1:10m ZIP layers from [Natural Earth](https://www.naturalearthdata.com/downloads/) into one directory. Keep the `ne_10m_` filename prefix for `land`, `lakes`, `roads`, `rivers_lake_centerlines`, `admin_1_states_provinces_lines` and `admin_0_boundary_lines_land`.

```sh
python -m pip install pyshp shapely
python tools/build_map.py path/to/archives
```

The [builder](tools/build_map.py) clips and simplifies the geometry before writing `static/img/region.svg`. The app ships with this file, so the GIS dependencies are optional.

</details>
