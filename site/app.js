/* Interactive page for the coordinated headway analysis. All numbers come from data.js,
   which scripts/export_web.py writes from the analysis CSVs. The mean wait shown during the
   animation is recomputed here with the same formula as src/nyiregy/coordination.py. */
(() => {
  "use strict";
  const D = window.DATA;
  const WIN = { am_peak: "Reggeli csúcs", midday: "Napközben", pm_peak: "Délutáni csúcs" };
  const f1 = (x) => new Intl.NumberFormat("hu-HU", { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(x);
  const f0 = (x) => new Intl.NumberFormat("hu-HU", { maximumFractionDigits: 0 }).format(x);
  const hhmm = (m) => {
    const r = Math.round(m);
    return `${String(Math.floor(r / 60)).padStart(2, "0")}:${String(r % 60).padStart(2, "0")}`;
  };
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const byWin = Object.fromEntries(D.summary.map((r) => [r.window, r]));
  const ALL = byWin.all;
  const tip = document.getElementById("tip");
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function showTip(evt, html) {
    tip.innerHTML = html;
    tip.hidden = false;
    const x = Math.min(evt.clientX + 14, window.innerWidth - tip.offsetWidth - 8);
    tip.style.left = `${x}px`;
    tip.style.top = `${evt.clientY + 14}px`;
  }
  const hideTip = () => { tip.hidden = true; };

  function shiftText(m) {
    if (m === 0) return "nem mozdul";
    return m > 0 ? `${m} perccel később` : `${-m} perccel korábban`;
  }

  /* ---------- waiting-time maths (same as coordination.mean_wait_s) ---------- */
  function meanWait(deps, w0, w1) {
    const d = [...deps].sort((a, b) => a - b);
    const after = d.filter((x) => x >= w1);
    if (!after.length) return NaN;
    const inside = d.filter((x) => x > w0 && x < w1);
    const starts = [w0, ...inside];
    const ends = [...inside, w1];
    const nxt = [...inside, after[0]];
    let tot = 0;
    for (let i = 0; i < starts.length; i++) {
      tot += ((nxt[i] - starts[i]) ** 2 - (nxt[i] - ends[i]) ** 2) / 2;
    }
    return tot / (w1 - w0);
  }
  function sawPoints(deps, w0, w1) {
    const d = [...deps].sort((a, b) => a - b);
    const inside = d.filter((x) => x > w0 && x < w1);
    const after = d.find((x) => x >= w1);
    const pts = [[w0, 0]];
    let prev = w0;
    [...inside, after].forEach((n, i) => {
      const end = i < inside.length ? inside[i] : w1;
      pts.push([prev, n - prev], [end, n - end]);
      prev = end;
    });
    pts.push([w1, 0]);
    return pts;
  }

  /* ---------- line colours: fixed slots per corridor, in line-number order ---------- */
  function lineColours(unit) {
    const m = {};
    unit.lines.forEach((ln, i) => { m[ln] = i < 7 ? `var(--s${i + 1})` : "var(--s0)"; });
    return m;
  }

  /* ---------- timeline component ---------- */
  function Timeline(el, legendEl, big) {
    let unit = null;
    let progress = 0;
    let anim = null;
    const W = big ? 920 : 540, L = big ? 118 : 92, R = 12;
    const rowH = big ? 118 : 96;
    const H = rowH * 2 + 34;

    function render() {
      if (!unit) return;
      const [w0, w1] = D.meta.windows[unit.w];
      const cols = lineColours(unit);
      const x = (t) => L + ((t - w0) / (w1 - w0)) * (W - L - R);
      const before = unit.deps.map(([t]) => t);
      const after = unit.deps.map(([t, li]) => t + D.offset_by_line[li] * progress);
      const rows = [
        { label: "Ma", deps: before, cls: "saw-before", y: rowH - 6 },
        { label: "Eltolással", deps: after, cls: "saw-after", y: rowH * 2 - 6 },
      ];
      const maxH = Math.max(...rows.flatMap((r) => sawPoints(r.deps, w0, w1).map((p) => p[1])), 10);
      const ys = (rowH - 34) / maxH;
      let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Indulások és várakozás idővonalon">`;
      const step = w1 - w0 > 150 ? 30 : 15;
      for (let t = w0; t <= w1 + 0.01; t += step) {
        svg += `<line class="tick" x1="${x(t)}" x2="${x(t)}" y1="8" y2="${H - 22}"/>`;
        svg += `<text x="${x(t)}" y="${H - 6}" text-anchor="middle">${hhmm(t)}</text>`;
      }
      rows.forEach((r) => {
        const pts = sawPoints(r.deps, w0, w1).map(([t, h]) => `${x(t).toFixed(1)},${(r.y - h * ys).toFixed(1)}`);
        svg += `<polygon class="${r.cls}" points="${pts.join(" ")}"/>`;
        svg += `<line class="axis" x1="${L}" x2="${W - R}" y1="${r.y}" y2="${r.y}"/>`;
        const mw = meanWait(r.deps, w0, w1);
        const my = r.y - mw * ys;
        svg += `<line class="mean" x1="${L}" x2="${W - R}" y1="${my}" y2="${my}"/>`;
        svg += `<text class="row-label" x="0" y="${r.y - 26}">${r.label}</text>`;
        svg += `<text class="mean-label" x="0" y="${r.y - 8}">átlag ${f1(mw)} perc</text>`;
        r.deps.forEach((t, i) => {
          if (t < w0 || t > w1) return;
          const li = unit.deps[i][1];
          const ln = D.lines[li];
          svg += `<circle data-i="${i}" data-row="${r.label}" cx="${x(t).toFixed(1)}" cy="${r.y}" r="${big ? 7 : 5.5}" style="fill:${cols[ln] || "var(--s0)"}"/>`;
        });
      });
      svg += "</svg>";
      el.innerHTML = svg;
      el.querySelectorAll("circle").forEach((c) => {
        c.addEventListener("mousemove", (e) => {
          const i = +c.dataset.i;
          const [t, li] = unit.deps[i];
          const off = D.offset_by_line[li];
          showTip(e, `<b>${esc(D.lines[li])}. vonal</b><br>ma ${hhmm(t)}, eltolva ${hhmm(t + off)}<br>${shiftText(off)}`);
        });
        c.addEventListener("mouseleave", hideTip);
      });
    }

    function renderLegend() {
      if (!legendEl || !unit) return;
      const cols = lineColours(unit);
      legendEl.innerHTML = unit.lines.map((ln) => {
        const off = D.offset_by_line[D.lines.indexOf(ln)];
        return `<span class="chip"><span class="dot" style="background:${cols[ln]}"></span><b>${esc(ln)}</b> ${shiftText(off)}</span>`;
      }).join("");
    }

    return {
      set(u, p = 0) { unit = u; progress = p; if (anim) cancelAnimationFrame(anim); render(); renderLegend(); },
      play(btn) {
        if (!unit) return;
        if (reduceMotion) { progress = 1; render(); return; }
        if (anim) cancelAnimationFrame(anim);
        const t0 = performance.now(), dur = 2600;
        if (btn) btn.disabled = true;
        progress = 0;
        const tick = (now) => {
          const k = Math.min(1, (now - t0) / dur);
          progress = k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2;
          render();
          if (k < 1) anim = requestAnimationFrame(tick);
          else { anim = null; if (btn) btn.disabled = false; }
        };
        anim = requestAnimationFrame(tick);
      },
    };
  }

  function unitTitle(u) { return `${esc(u.from)} → ${esc(u.to)}`; }
  function unitSub(u) {
    const [w0, w1] = D.meta.windows[u.w];
    return `${WIN[u.w]} ${hhmm(w0)} és ${hhmm(w1)} között, ${u.n} indulás ${u.lines.length} vonallal. ` +
      `Átlagos várakozás ${f1(u.wb)} helyett ${f1(u.wa)} perc (egyenletes követésnél ${f1(u.even)}). ` +
      `Leghosszabb szünet ${f0(u.gb)} helyett ${f0(u.ga)} perc.`;
  }

  /* ---------- text slots and tiles ---------- */
  const dateText = new Intl.DateTimeFormat("hu-HU", { year: "numeric", month: "long", day: "numeric" })
    .format(new Date(`${D.meta.date}T12:00:00`));
  const slots = { maxShift: ALL.max_shift_min, date: dateText, trips: f0(D.meta.trips_day), lines: D.meta.line_numbers };
  document.querySelectorAll("[data-k]").forEach((el) => { el.textContent = slots[el.dataset.k]; });

  const maxGain = Math.max(...D.units.map((u) => u.gain));
  const tiles = [
    [`${f1(ALL.excess_removed_pct)}%`, "kevesebb többletvárakozás a közös szakaszokon, a három idősávot együtt nézve"],
    [`${f1(byWin.midday.excess_removed_pct)}%`, "napközben, amikor a menetrend ütemes"],
    [`${f1(ALL.mean_wait_before_min)} <small>→</small> ${f1(ALL.mean_wait_after_min)} <small>perc</small>`,
      `átlagos várakozás a vizsgált szakaszokon; egy-egy szakaszon legfeljebb ${f1(maxGain)} perccel kevesebb`],
    [`${ALL.chained_peak_vehicles_before} <small>→</small> ${ALL.chained_peak_vehicles_after}`,
      `becsült csúcsidei busz; a jármű-km (${f0(ALL.vehicle_km_after)}) és a járatszám (${f0(ALL.trips_after)}) nem változik`],
  ];
  document.getElementById("tiles").innerHTML = tiles
    .map(([v, k]) => `<div class="tile"><div class="v">${v}</div><div class="k">${k}</div></div>`).join("");

  /* ---------- hero ---------- */
  const heroUnit = D.units[D.example];
  document.getElementById("hero-title").innerHTML = unitTitle(heroUnit);
  document.getElementById("hero-sub").innerHTML = unitSub(heroUnit);
  const hero = Timeline(document.getElementById("hero-timeline"), document.getElementById("hero-legend"), true);
  hero.set(heroUnit, 0);
  const heroBtn = document.getElementById("hero-play");
  heroBtn.addEventListener("click", () => hero.play(heroBtn));
  new IntersectionObserver((entries, obs) => {
    if (entries.some((e) => e.isIntersecting)) { hero.play(heroBtn); obs.disconnect(); }
  }, { threshold: 0.6 }).observe(document.getElementById("hero-timeline"));

  /* ---------- map ---------- */
  const COLOURS = [
    [2, "#3dd6a3", "legalább 2 perccel kevesebb"],
    [1, "#25b386", "1-2 perccel kevesebb"],
    [0.25, "#17785b", "kicsit kevesebb"],
    [-0.25, "#6b7a90", "nagyjából változatlan"],
    [-1, "#8e4d45", "kicsit több"],
    [-2, "#c8604e", "1-2 perccel több"],
    [-Infinity, "#ef7a64", "legalább 2 perccel több"],
  ];
  const gainColour = (g) => COLOURS.find(([t]) => g >= t)[1];
  document.getElementById("map-legend").innerHTML = "Várakozás változása: " + COLOURS
    .map(([, c, label]) => `<span><span class="sw" style="background:${c}"></span> ${label}</span>`).join("");

  if (!window.L) {
    document.getElementById("map").innerHTML = '<p class="note" style="padding:20px">A térkép nem töltődött be (internetkapcsolat szükséges hozzá).</p>';
  }
  const map = window.L ? L.map("map", { scrollWheelZoom: false, zoomControl: true }) : null;
  if (map) {
  // data-tiles="off" on #map draws the network on a plain background (used where the page's
  // security policy allows no third-party images, for example on optifindlabs.com).
  if (document.getElementById("map").dataset.tiles === "off") {
    map.attributionControl.setPrefix(false).addAttribution("Menetrend: KTI GTFS (CC0)");
  } else {
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> közreműködők (ODbL) | Menetrend: KTI GTFS (CC0)',
    }).addTo(map);
  }
  const tmax = Math.max(...D.network.map((n) => n.t));
  const base = L.layerGroup(D.network.map((n) => L.polyline(n.c, {
    color: "#4a6390", weight: 1 + 3 * n.t / tmax, opacity: 0.7, interactive: false,
  }))).addTo(map);
  map.fitBounds(L.featureGroup(D.features.map((c) => L.polyline(c))).getBounds(), { padding: [20, 20] });

  const panel = Timeline(document.getElementById("panel-timeline"), document.getElementById("panel-legend"), false);
  const panelBtn = document.getElementById("panel-play");
  panelBtn.addEventListener("click", () => panel.play(panelBtn));
  let win = "midday";
  let shared = null;
  let selectedFeature = heroUnit.f;
  let highlight = null;

  function unitsOf(f, w) { return D.units.map((u, i) => [u, i]).filter(([u]) => u.f === f && u.w === w); }

  function selectUnit(i) {
    const u = D.units[i];
    document.getElementById("panel-title").innerHTML = unitTitle(u);
    document.getElementById("panel-sub").innerHTML = unitSub(u);
    panel.set(u, 1);
    const dirs = unitsOf(u.f, u.w);
    document.getElementById("panel-dirs").innerHTML = dirs.length > 1 ? dirs.map(([d, j]) =>
      `<button type="button" data-u="${j}" class="${j === i ? "active" : ""}">${esc(d.from)} felől</button>`).join("") : "";
    document.querySelectorAll("#panel-dirs button").forEach((b) => b.addEventListener("click", () => selectUnit(+b.dataset.u)));
    if (highlight) highlight.remove();
    highlight = L.polyline(D.features[u.f], { color: "#ffffff", weight: 14, opacity: 0.35, interactive: false }).addTo(map);
    shared.bringToFront();
  }

  function drawWindow() {
    if (shared) shared.remove();
    const s = byWin[win];
    document.getElementById("window-stats").innerHTML =
      `<span><b>${s.segment_windows}</b> értékelt közös szakasz</span>` +
      `<span>átlagos várakozás <b>${f1(s.mean_wait_before_min)}</b> helyett <b>${f1(s.mean_wait_after_min)}</b> perc</span>` +
      `<span>többletvárakozás <b>${f1(s.excess_removed_pct)}%</b>-kal kevesebb</span>` +
      `<span><b>${s.improved_1min_plus}</b> szakaszon legalább 1 perccel jobb, <b>${s.worse_1min_plus}</b> szakaszon legalább 1 perccel rosszabb</span>`;
    const layers = [];
    D.features.forEach((coords, f) => {
      const us = unitsOf(f, win);
      if (!us.length) return;
      const g = us.reduce((a, [u]) => a + u.gain, 0) / us.length;
      const line = L.polyline(coords, { color: gainColour(g), weight: 6, opacity: 0.95, lineCap: "round" });
      line.bindTooltip(`${esc(us[0][0].from)} ↔ ${esc(us[0][0].to)}<br>` + us.map(([u]) =>
        `${esc(u.from)} felől: ${f1(u.wb)} helyett ${f1(u.wa)} perc`).join("<br>"), { sticky: true });
      line.on("click", () => { selectedFeature = f; selectUnit(us[0][1]); });
      layers.push([Math.abs(g), line]);
    });
    layers.sort((a, b) => a[0] - b[0]);
    shared = L.featureGroup(layers.map((l) => l[1])).addTo(map);
    let us = unitsOf(selectedFeature, win);
    if (!us.length) {
      const best = D.units.map((u, i) => [u, i]).filter(([u]) => u.w === win).sort((a, b) => b[0].gain - a[0].gain)[0];
      selectedFeature = best[0].f;
      us = unitsOf(selectedFeature, win);
    }
    selectUnit(us.sort((a, b) => b[0].gain - a[0].gain)[0][1]);
  }
  document.querySelectorAll(".toolbar button").forEach((b) => b.addEventListener("click", () => {
    document.querySelectorAll(".toolbar button").forEach((x) => x.classList.toggle("active", x === b));
    win = b.dataset.w;
    drawWindow();
  }));
  drawWindow();
  }

  /* ---------- offsets chart ---------- */
  (() => {
    const rows = D.offsets;
    const W = 920, H = 250, L0 = 128, R0 = 10, top = 20, mid = 110, unit = 16;
    const bw = (W - L0 - R0) / rows.length;
    let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Eltolás vonalanként">`;
    [-5, 0, 5].forEach((v) => {
      svg += `<line class="tick" style="stroke:var(--grid)" x1="${L0}" x2="${W - R0}" y1="${mid - v * unit}" y2="${mid - v * unit}"/>`;
    });
    svg += `<text x="0" y="${mid - 5 * unit + 4}">5 perccel később</text>`;
    svg += `<text x="0" y="${mid + 4}">0</text>`;
    svg += `<text x="0" y="${mid + 5 * unit + 4}">5 perccel korábban</text>`;
    rows.forEach((r, i) => {
      const cx = L0 + bw * i + bw / 2;
      const v = r.offset_min;
      const h = Math.abs(v) * unit;
      const y = v > 0 ? mid - h : mid;
      const col = v > 0 ? "var(--green)" : "var(--ink-3)";
      if (v !== 0) svg += `<rect data-i="${i}" x="${cx - bw * 0.32}" y="${y}" width="${bw * 0.64}" height="${h}" rx="3" style="fill:${col}"/>`;
      else svg += `<rect data-i="${i}" x="${cx - bw * 0.32}" y="${mid - 1}" width="${bw * 0.64}" height="2" style="fill:var(--axis)"/>`;
      svg += `<rect data-i="${i}" x="${L0 + bw * i}" y="${top}" width="${bw}" height="${H - top - 10}" style="fill:transparent"/>`;
      svg += `<text class="lbl" x="${cx}" y="${H - 16}" text-anchor="end" transform="rotate(-55 ${cx} ${H - 16})">${esc(r.line)}</text>`;
    });
    svg += "</svg>";
    const el = document.getElementById("offsets");
    el.innerHTML = svg + `<div class="legend"><span class="chip"><span class="dot" style="background:var(--green)"></span>később indul</span>` +
      `<span class="chip"><span class="dot" style="background:var(--ink-3)"></span>korábban indul</span></div>`;
    el.querySelectorAll("rect[data-i]").forEach((b) => {
      b.addEventListener("mousemove", (e) => {
        const r = rows[+b.dataset.i];
        showTip(e, `<b>${esc(r.line)}. vonal</b><br>${shiftText(r.offset_min)}<br>${r.trips_day} járat naponta`);
      });
      b.addEventListener("mouseleave", hideTip);
    });
  })();

  /* ---------- resources ---------- */
  const ok = '<span class="ok">✓ nem több</span>';
  const resRows = [
    ["Járatok naponta", f0(ALL.trips_before), f0(ALL.trips_after)],
    ["Jármű-km naponta", f1(ALL.vehicle_km_before), f1(ALL.vehicle_km_after)],
    ["Jármű-óra naponta (menetidő)", f1(ALL.vehicle_hours_before), f1(ALL.vehicle_hours_after)],
    ["Busz, alsó korlát", ALL.lower_bound_vehicles_before, ALL.lower_bound_vehicles_after],
    ["Busz, járatláncolással", ALL.chained_peak_vehicles_before, ALL.chained_peak_vehicles_after],
  ];
  document.getElementById("resources").innerHTML =
    `<div class="viz-title">Ma és eltolással</div><div class="viz-sub">5 perces fordulóidő, 300 m-es végállomás-sugár</div>` +
    resRows.map(([k, b, a]) => `<div class="res-row"><span class="k">${k}</span><span class="v">${b} → ${a}</span>${ok}</div>`).join("");
  document.getElementById("fleet").innerHTML =
    `<table><caption>Buszszám-becslés minden paraméterkombinációra (előtte → utána)</caption>` +
    `<thead><tr><th>Fordulóidő</th><th>Sugár</th><th>Alsó korlát</th><th>Láncolással</th><th></th></tr></thead><tbody>` +
    D.fleet.map((r) => `<tr><td>${f0(r.min_layover_min)} perc</td><td>${f0(r.link_radius_m)} m</td>` +
      `<td>${r.lower_bound_before} → ${r.lower_bound_after}</td><td>${r.chained_peak_before} → ${r.chained_peak_after}</td>` +
      `<td>${r.excess_vehicles === 0 ? "✓" : "több"}</td></tr>`).join("") + "</tbody></table>";

  /* ---------- sensitivity ---------- */
  (() => {
    const rows = D.sensitivity;
    const vmax = Math.max(...rows.flatMap((r) => [r.all_excess_removed_pct, r.all_excess_removed_pct_without_fleet_limit])) * 1.1;
    const bar = (v, cls) => `<div class="bar ${cls}" style="width:${(100 * v) / vmax}%"></div>`;
    document.getElementById("sensitivity").innerHTML =
      `<p class="section-lead">A többletvárakozás csökkenése a három idősávot együtt nézve. Világoszöld: buszszám-korláttal, ` +
      `ahogy a javaslat készült. Sötétzöld: korlát nélkül, csak összehasonlításként.</p><div class="sens">` +
      rows.map((r) => `<div class="lab">±${r.max_shift_min} perc</div><div>${bar(r.all_excess_removed_pct, "")}` +
        `<div style="height:4px"></div>${bar(r.all_excess_removed_pct_without_fleet_limit, "light")}</div>` +
        `<div><b>${f1(r.all_excess_removed_pct)}%</b><br><span class="lab">${f1(r.all_excess_removed_pct_without_fleet_limit)}%</span></div>`).join("") +
      "</div>";
  })();
  /* ---------- reveal sections on scroll ---------- */
  const io = new IntersectionObserver((entries) => entries.forEach((e) => {
    if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
  }), { threshold: 0.12 });
  document.querySelectorAll(".reveal").forEach((el) => io.observe(el));
})();
