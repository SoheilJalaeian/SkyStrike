// The bundled regional map uses the same equirectangular projection as the markers.
const project = (lat, lon) => [(lon + 80) * 40, (41.4 - lat) * 53];
const $ = id => document.getElementById(id);
const cities = [
  ["Chicago", 41.88, -87.63], ["Detroit", 42.33, -83.05], ["Toronto", 43.65, -79.38],
  ["New York", 40.71, -74.01], ["Boston", 42.36, -71.06], ["Pittsburgh", 40.44, -80],
  ["Philadelphia", 39.95, -75.16], ["Washington", 38.9, -77.04], ["Cleveland", 41.5, -81.69],
  ["Montreal", 45.5, -73.57], ["Ottawa", 45.42, -75.7], ["Indianapolis", 39.77, -86.16],
  ["Cincinnati", 39.1, -84.51], ["Columbus", 39.96, -83], ["Nashville", 36.16, -86.78],
  ["Charlotte", 35.22, -80.84], ["St. Louis", 38.63, -90.2], ["Albany", 42.65, -73.76],
  ["Richmond", 37.54, -77.43], ["Quebec", 46.81, -71.2], ["Minneapolis", 44.98, -93.27],
  ["Portland", 43.66, -70.26], ["Buffalo", 42.89, -78.87], ["Milwaukee", 43.04, -87.91],
];
const planeIcon = '<svg viewBox="0 0 40 40" aria-hidden="true"><path fill="currentColor" d="M20 1c2 0 3 4 3 6v8l15 10v4l-15-5-1 9 5 4v2l-7-2-7 2v-2l5-4-1-9-15 5v-4l15-10V7c0-2 1-6 3-6"/></svg>';

export function initMap(select) {
  const map = $("map");
  let fleet, current, drag, scale = 1, zoom = 1, cx = 0, cy = 0;
  const pins = new Map();
  const labels = cities.map(([name, lat, lon]) => {
    const el = document.createElement("span");
    el.textContent = name;
    $("cities").append(el);
    return [el, ...project(lat, lon)];
  });
  function pin(id) {
    if (!pins.has(id)) {
      const button = document.createElement("button");
      button.innerHTML = planeIcon + "<b></b>";
      button.onclick = () => select(id);
      pins.set(id, button);
      $("planes").append(button);
    }
    return pins.get(id);
  }

  function draw() {
    if (!fleet) return;
    const w = map.clientWidth, h = map.clientHeight;
    scale = Math.max(w / 1500, h / 1200, Math.min(w / (w < 520 ? 880 : 1000), h / 475) * zoom);
    const px = x => w / 2 + (x - cx) * scale;
    const py = y => h / 2 + (y - cy) * scale;
    $("world").style.transform = `translate(${px(-760)}px,${py(-614.8)}px) scale(${scale})`;
    const routes = [];
    // Reserve space for map controls and prioritize the selected aircraft.
    const blocked = [[0,h-60,248,h], [w-58,h-136,w,h]];
    const flights = Object.entries(fleet).sort(([a], [b]) => (b === current) - (a === current));
    const occupied = [];
    for (const [id, aircraft] of flights) {
      const {latitude, longitude, heading} = aircraft.adsb;
      const [mx, my] = project(latitude, longitude);
      const x = px(mx), y = py(my);
      const button = pin(id);
      button.title = `${aircraft.origin} → ${aircraft.destination} · ${aircraft.adsb.altitude.toLocaleString("en-US")} ft`;
      const selected = current === id;
      const warning = aircraft.is_compromised;
      const color = warning ? "#ff746e" : selected ? "#39f1df" : "#75b4ff";
      button.className = [selected ? "selected" : "", warning ? "warn" : ""].join(" ");
      button.setAttribute("aria-pressed", selected);
      button.setAttribute("aria-label", `Select ${aircraft.callsign}${warning ? ", threat" : ""}`);
      button.style.left = x + "px";
      button.style.top = y + "px";
      button.firstElementChild.style.transform = `rotate(${heading}deg)`;
      const tag = button.lastElementChild;
      tag.textContent = aircraft.callsign;
      // Keep coincident position reports individually selectable.
      const stacked = occupied.filter(([a,b]) => Math.hypot(a-x,b-y) < 70).length;
      occupied.push([x,y]);
      const top = stacked ? -39 - 29 * (stacked-1) : selected ? 55 : 47;
      const limit = y > h-180 ? w-84 : w-46;
      const offset = x < 0 || x > w ? 0 : Math.max(46, Math.min(x, limit)) - x;
      tag.style.top = top + "px";
      tag.style.left = offset + 20 + "px";
      const radius = selected ? 32 : 19;
      blocked.push([x-radius,y-radius,x+radius,y+radius],
        [x+offset-36,y+top-23,x+offset+36,y+top+7]);
      const path = `M-660 126 Q-290 0 0 0 Q300 0 660 110`;
      routes.push(`<g transform="translate(${x} ${y}) rotate(${heading-90})" fill="none" stroke="${color}">
        <path d="${path}" stroke-dasharray="6 6" opacity=".68" stroke-width="1.4"/>
        <path d="M-660 126 Q-290 0 0 0" stroke="url(#trail-${id})" stroke-width="2.4"/>
        <defs><linearGradient id="trail-${id}"><stop stop-color="${color}" stop-opacity="0"/>
        <stop offset="1" stop-color="${color}"/></linearGradient></defs></g>`);
    }
    for (const [el, x, y] of labels) {
      const left = px(x), top = py(y);
      const right = left + el.textContent.length * 6 + 10;
      const fits = left > 6 && right < w && top > 10 && top < h-10;
      el.hidden = !fits || blocked.some(([l,t,r,b]) =>
        left-4 < r && right > l && top-7 < b && top+7 > t);
      if (!el.hidden) {
        el.style.transform = `translate(${left}px,${top}px)`;
        blocked.push([left-4,top-7,right,top+7]);
      }
    }
    $("routes").innerHTML = routes.join("");
    $("out").disabled = zoom <= 0.75;
    $("in").disabled = zoom >= 4;
  }

  function center() {
    cx = 0; cy = 0; zoom = 1;
    draw();
  }
  $("in").onclick = () => { zoom = Math.min(4, zoom * 1.35); draw(); };
  $("out").onclick = () => { zoom = Math.max(0.75, zoom / 1.35); draw(); };
  $("recenter").onclick = center;
  map.onpointerdown = e => {
    if (e.target.closest("button") || e.button !== 0) return;
    map.setPointerCapture(e.pointerId);
    drag = [cx, cy, e.clientX, e.clientY];
  };
  map.onpointermove = e => {
    if (!drag) return;
    cx = Math.max(-480, Math.min(480, drag[0] + (drag[2] - e.clientX) / scale));
    cy = Math.max(-380, Math.min(380, drag[1] + (drag[3] - e.clientY) / scale));
    draw();
  };
  map.onlostpointercapture = () => { drag = null; };
  for (const [control, layer] of [["trails","routes"],["places","cities"],["gridlines","lines"]]) {
    $(control).onchange = () => $(layer).classList.toggle("off", !$(control).checked);
  }
  $("layers").onclick = () => { $("options").hidden = !$("options").hidden; };
  function expand(on) {
    $("airspace").classList.toggle("expanded", on);
    document.body.classList.toggle("locked", on);
    $("expand").title = on ? "Collapse map" : "Expand map";
    $("expand").setAttribute("aria-label", $("expand").title);
    $("expand").querySelector("use").setAttribute("href", "/static/img/icons.svg#" + (on ? "close" : "expand"));
  }
  $("expand").onclick = () => expand(!$("airspace").classList.contains("expanded"));
  document.addEventListener("click", e => {
    if (!e.target.closest("#options,#layers")) $("options").hidden = true;
  });
  document.addEventListener("keydown", e => {
    if (e.key === "Escape") { expand(false); $("options").hidden = true; }
  });
  new ResizeObserver(draw).observe(map);
  return (aircraft, id) => {
    const reset = id !== current;
    fleet = aircraft;
    current = id;
    if (reset) center();
    else draw();
  };
}
