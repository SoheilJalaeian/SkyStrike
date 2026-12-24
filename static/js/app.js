import { initMap } from "./map.js";

const $ = id => document.getElementById(id);
const page = document.body.dataset.page;
const systems = {adsb: "ADS-B", flight_control: "Flight controls", communications: "Communications"};
const interval = Number(document.body.dataset.interval);
const text = (id, value) => { $(id).textContent = value; };
const entries = obj => Object.entries(obj);
const clock = () => text("utc", new Date().toISOString().slice(11, 19) + " UTC");
clock();
setInterval(clock, 1000);

let snapshot, timer, notification, busy = false, serial = 0;
let updateMap, inspection, previousLog;
const plane = () => snapshot.aircraft[snapshot.current_aircraft];

function node(tag, value, className = "") {
  const el = document.createElement(tag);
  el.className = className;
  el.textContent = value;
  return el;
}

function notify(message, error = false) {
  clearTimeout(notification);
  text("toast", message);
  $("toast").classList.toggle("error", error);
  $("toast").hidden = false;
  notification = setTimeout(() => { $("toast").hidden = true; }, 4000);
}

async function api(path, data) {
  const response = await fetch("/api/" + path, {
    method: data ? "POST" : "GET", signal: AbortSignal.timeout(8000),
    ...(data && {headers: {"Content-Type": "application/json"}, body: JSON.stringify(data)}),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.message || "Request failed");
  return result;
}

function connection(ok) {
  text("online", ok ? "Connected" : "Reconnecting");
  $("online").classList.toggle("offline", !ok);
  if ($("live")) $("live").hidden = !ok;
}

async function refresh() {
  const token = ++serial;
  clearTimeout(timer);
  try {
    const range = page === "analytics" ? "?minutes=" + $("window").value : "";
    const data = await api("fleet_status" + range);
    if (serial !== token) return;
    snapshot = data;
    if (page === "dashboard") render();
    if (page === "analytics") analytics();
    document.querySelector("main").inert = false;
    connection(true);
  } catch (error) {
    if (serial === token) {
      connection(false);
      console.error(error);
    }
  } finally {
    if (token === serial) timer = setTimeout(refresh, interval);
  }
}

async function change(path, body) {
  if (busy) return;
  busy = true;
  document.body.classList.add("saving");
  ++serial;
  clearTimeout(timer);
  try {
    const result = await api(path, body);
    if (result.message) notify(result.message);
  } catch (error) {
    notify(error.message, true);
  } finally {
    await refresh();
    busy = false;
    document.body.classList.remove("saving");
  }
}

function render() {
  const {aircraft, current_aircraft: id, fleet_summary: summary, analytics: stats} = snapshot;
  const item = plane();
  const ids = Object.keys(aircraft);
  text("tracked", summary.total_aircraft);
  text("active", summary.active_threats);
  text("protected", summary.defense_systems_active);
  $("protected").append(node("small", " / 4"));
  text("health", Math.round(stats.uptime_percentage) + "%");
  text("enabled", summary.defense_systems_active + " enabled");
  text("index", (ids.indexOf(id) + 1) + " / " + ids.length);
  text("callsign", item.callsign);
  text("model", item.model);
  text("status", item.is_compromised ? "Threat" : "Normal");
  $("status").classList.toggle("danger", item.is_compromised);
  $("recover").hidden = !item.is_compromised;
  $("jet").className = id;
  text("alt", item.adsb.altitude.toLocaleString("en-US"));
  $("alt").append(node("small", " ft"));
  text("speed", item.adsb.speed);
  $("speed").append(node("small", " kts"));
  text("hdg", String(item.adsb.heading).padStart(3,"0") + "°");
  for (const button of document.querySelectorAll("[data-system]")) {
    const fault = item[button.dataset.system].compromised;
    const state = button.querySelector("span");
    state.textContent = fault ? "Compromised" : "Normal";
    state.classList.toggle("danger", fault);
  }
  if (!$("target").options.length) {
    for (const [key, aircraft] of entries(snapshot.aircraft)) {
      $("target").add(new Option(aircraft.callsign + " · " + aircraft.model, key));
    }
    $("target").add(new Option("Entire fleet", "fleet"));
  }
  for (const [key, defense] of entries(snapshot.defense_systems)) {
    if (!$(key)) {
      const row = node("label", defense.name);
      const control = node("input", "");
      control.type = "checkbox";
      control.role = "switch";
      control.id = key;
      control.onchange = () => change("defense", {system:key, enabled:control.checked});
      row.append(control);
      $("defenses").append(row);
    }
    $(key).checked = defense.enabled;
    $(key).parentElement.title = defense.alerts_triggered + " responses since fleet reset";
  }
  if ($("info").open) showReadings();
  updateMap(aircraft, id);
  const log = JSON.stringify(snapshot.threat_log);
  if (previousLog !== log) renderLog();
  previousLog = log;
}

function filtered() {
  return snapshot.threat_log.filter(e => !$("filter").value || e.kind === $("filter").value).reverse();
}

function renderLog() {
  const list = filtered();
  $("log").replaceChildren(...list.map(e => {
    const row = node("div", "", "event");
    const aircraft = snapshot.aircraft[e.aircraft_id];
    const label = e.kind === "threat" && e.resolved ? "resolved" : e.kind;
    row.append(node("time", e.timestamp.slice(11,19)), node("span", label, "type " + label),
      node("span", (aircraft ? aircraft.callsign + " · " : "") + e.description));
    if (e.kind === "threat") {
      const details = node("details", "");
      const header = node("summary", "");
      header.append(row);
      const responses = e.responses.map(key => snapshot.defense_systems[key].name);
      details.append(header, node("p", [systems[e.system], e.severity + " severity",
        responses.length ? responses.join(", ") : "No defense response"].join(" · ")));
      return details;
    }
    return row;
  }));
  if (!list.length) $("log").append(node("p", "No matching events."));
  $("export").disabled = !list.length;
  $("clear").disabled = !snapshot.threat_log.length;
}

function download() {
  const rows = filtered().map(e => [e.timestamp, e.kind, snapshot.aircraft[e.aircraft_id]?.callsign,
    e.system, e.description, e.severity, e.resolved, e.responses.join(" / ")]);
  rows.unshift(["UTC", "Type", "Aircraft", "System", "Event", "Severity", "Resolved", "Responses"]);
  const csv = rows.map(row => row.map(value => '"' + String(value ?? "").replaceAll('"','""') + '"').join(",")).join("\r\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([csv], {type:"text/csv;charset=utf-8"}));
  link.download = "skystrike-events.csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

function showReadings() {
  const {id, key} = inspection;
  const aircraft = snapshot.aircraft[id];
  text("info-title", aircraft.callsign + " · " + (systems[key] || "Recovery"));
  $("countermeasures").hidden = Boolean(key);
  if (!key) {
    const disabled = {
      backup_navigation: !aircraft.adsb.compromised,
      isolate_systems: !aircraft.communications.compromised && !aircraft.flight_control.compromised,
      emergency_protocol: !aircraft.is_compromised,
    };
    for (const button of document.querySelectorAll("[data-action]")) {
      button.disabled = disabled[button.dataset.action];
    }
  }
  $("simulate-system").hidden = !key;
  $("repair").hidden = !key || !aircraft[key].compromised;
  const {adsb:a, communications:c, flight_control:f} = aircraft;
  const rows = {
    adsb: {Latitude:a.latitude + "°", Longitude:a.longitude + "°", Altitude:a.altitude + " ft", Speed:a.speed + " kts", Heading:a.heading + "°"},
    communications: {Frequency:c.frequency + " MHz", Signal:c.signal_strength + "%", Message:c.last_message},
    flight_control: {Throttle:f.throttle + "%", Aileron:f.aileron + "°", Rudder:f.rudder + "°", Elevator:f.elevator + "°", Controls:f.frozen ? "Frozen" : "Responsive"},
  };
  const data = key ? {Status:aircraft[key].status, ...rows[key]} :
    Object.fromEntries(entries(systems).map(([k,v]) => [v, aircraft[k].status]));
  $("readout").replaceChildren(...entries(data).map(([label, value]) => {
    const row = node("div", label);
    row.append(node("strong", value));
    return row;
  }));
}

function inspect(key) {
  inspection = {id:snapshot.current_aircraft, key};
  showReadings();
  $("info").showModal();
}

function chooseScenario() {
  const fleet = $("target").value === "fleet";
  $("system-field").hidden = fleet;
  const system = fleet ? "fleet" : $("system").value;
  for (const option of $("attack").options) {
    option.disabled = option.hidden = option.dataset.sys !== system;
  }
  $("attack").value = $("attack").querySelector("option:not(:disabled)").value;
}

function simulate(id, key = "adsb") {
  $("target").value = id;
  $("system").value = key;
  chooseScenario();
  $("simulation").showModal();
}

function confirmAction(title, description, endpoint) {
  text("confirm-title", title);
  text("warning", description);
  const dialog = $("confirm");
  dialog.returnValue = "";
  dialog.onclose = () => { if (dialog.returnValue === "yes") change(endpoint, {}); };
  dialog.showModal();
}

function setup() {
  function select(aircraft_id) {
    if (aircraft_id !== snapshot.current_aircraft) change("select_aircraft", {aircraft_id});
  }
  updateMap = initMap(select);
  function step(dir) {
    const ids = Object.keys(snapshot.aircraft);
    select(ids[(ids.indexOf(snapshot.current_aircraft) + dir + ids.length) % ids.length]);
  }
  $("next").onclick = () => step(1);
  $("prev").onclick = () => step(-1);
  $("reset").onclick = () => confirmAction("Reset fleet?", "Restore all aircraft, re-enable defenses and reset their counters. The event log will be kept.", "reset_all");
  $("clear").onclick = () => confirmAction("Clear event log?", "Delete all recorded events and their analytics. Active threats will remain.", "clear_log");
  $("export").onclick = download;
  $("filter").onchange = renderLog;
  $("run").onclick = () => simulate(snapshot.current_aircraft);
  $("target").onchange = $("system").onchange = chooseScenario;
  $("cancel").onclick = () => $("simulation").close();
  $("scenario").onsubmit = e => {
    e.preventDefault();
    const aircraft_id = $("target").value, key = $("attack").value;
    $("simulation").close();
    if (aircraft_id === "fleet") change("fleet_attack", {attack_scenario:key});
    else change("simulate_attack", {aircraft_id, system:$("system").value, attack_type:key});
  };
  $("dismiss").onclick = () => $("info").close();
  for (const button of document.querySelectorAll("[data-system]")) {
    button.onclick = () => inspect(button.dataset.system);
  }
  $("recover").onclick = () => inspect(null);
  $("simulate-system").onclick = () => {
    $("info").close();
    simulate(inspection.id, inspection.key);
  };
  $("repair").onclick = () => {
    $("info").close();
    change("reset_system", {aircraft_id:inspection.id, system:inspection.key});
  };
  for (const button of document.querySelectorAll("[data-action]")) {
    button.onclick = () => {
      $("info").close();
      change("activate_countermeasure", {aircraft_id:inspection.id, countermeasure:button.dataset.action});
    };
  }
}

function analytics() {
  const {analytics: stats, fleet_summary: summary, aircraft} = snapshot;
  text("total", stats.total_attacks_simulated);
  text("detected", stats.detected);
  text("active", summary.active_threats);
  text("health", stats.uptime_percentage + "%");
  for (const [id, count] of [["coverage", stats.detected], ["resolution", stats.resolved]]) {
    const total = stats.total_attacks_simulated;
    const pct = total ? Math.round(100 * count / total) : 0;
    $(id).setAttribute("stroke-dasharray", pct + " 100");
    text(id + "-value", total ? pct + "%" : "—");
  }
  function bars(id, labels, counts) {
    const rows = entries(labels).map(([key, label]) => {
      const row = node("div", label);
      const bar = document.createElement("progress");
      bar.max = stats.total_attacks_simulated || 1;
      bar.value = counts[key] || 0;
      bar.setAttribute("aria-label", label);
      row.append(bar, node("strong", bar.value));
      return row;
    });
    $(id).replaceChildren(...rows);
  }
  bars("by-system", systems, stats.system_breakdown);
  const monitors = entries(snapshot.defense_systems).map(([k, v]) => [k, v.name]);
  bars("by-monitor", Object.fromEntries(monitors), stats.monitor_breakdown);
  bars("by-plane", Object.fromEntries(entries(aircraft).map(([k,v]) => [k, v.callsign])), stats.aircraft_breakdown);
  bars("by-level", {critical:"Critical",high:"High",medium:"Medium"}, stats.severity_distribution);
  $("advice").replaceChildren(...stats.recommendations.map(message => node("p", message)));
}

if (page === "dashboard") setup();
if (page === "analytics") $("window").onchange = refresh;
if (page === "dashboard" || page === "analytics") {
  document.querySelector("main").inert = true;
  refresh();
} else {
  $("online").hidden = true;
}
