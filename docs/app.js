{
const $ = id => document.getElementById(id);
const M = DATA.model, R = DATA.results, LIFTS = ["Squat", "Bench", "Deadlift"];
const COLOR = { Squat: "var(--blue)", Bench: "var(--orange)", Deadlift: "var(--aqua)" };
const pc = (v, d = 0) => (100 * v).toFixed(d) + "%";
const kg = v => String(Math.round(v * 100) / 100);

/* ---------- small chart helper: everything is drawn at the real pixel width ---------- */
const charts = new Map();
function chart(svg, draw) { charts.set(svg, draw); sizes.observe(svg); render(svg); }
function render(svg) {
  const W = svg.clientWidth, H = svg.clientHeight;
  if (W && charts.has(svg)) { svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.innerHTML = charts.get(svg)(W, H); }
}
const sizes = new ResizeObserver(es => es.forEach(e => render(e.target)));
const frame = (W, H, [x0, x1], [y0, y1], m = { l: 42, r: 14, t: 10, b: 28 }) => ({
  x: v => m.l + (v - x0) / (x1 - x0) * (W - m.l - m.r), y: v => H - m.b - (v - y0) / (y1 - y0) * (H - m.t - m.b), W, H, m,
});
const axes = (f, xs, ys, fx, fy = v => pc(v)) =>
  ys.map(v => `<line x1="${f.m.l}" x2="${f.W - f.m.r}" y1="${f.y(v)}" y2="${f.y(v)}" stroke="var(--rule)"/><text x="${f.m.l - 7}" y="${f.y(v) + 5}" text-anchor="end">${fy(v)}</text>`).join("") +
  xs.map(v => `<text x="${f.x(v)}" y="${f.H - f.m.b + 21}" text-anchor="middle">${fx(v)}</text>`).join("");
const path = pts => pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1)).join("");
const band = (f, rows, x, lo, hi, c = "var(--blue)") => `<path d="${path([...rows.map(r => [f.x(x(r)), f.y(hi(r))]), ...rows.slice().reverse().map(r => [f.x(x(r)), f.y(lo(r))])])}Z" fill="${c}" fill-opacity=".22" stroke="${c}" stroke-opacity=".5"/>`;
const hit = (x, y, w, h, t) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="transparent" data-t="${t}"/>`;

window.Charts = { chart, render, frame, axes, path, band, hit, kg };

/* ---------- tooltip ---------- */
const tip = $("tip");
function showTip(e) {
  const t = e.target.closest?.("[data-t]");
  tip.hidden = !t;
  if (!t) return;
  tip.textContent = t.dataset.t;
  const b = tip.getBoundingClientRect();
  tip.style.left = Math.max(8, Math.min(innerWidth - b.width - 8, e.clientX + 14)) + "px";
  tip.style.top = (e.clientY - b.height - 12 < 8 ? e.clientY + 18 : e.clientY - b.height - 12) + "px";
}
addEventListener("pointermove", showTip); addEventListener("pointerdown", showTip);
addEventListener("scroll", () => { tip.hidden = true; }, { passive: true });

/* ---------- one sleeve, as on a loading chart: [kg, colour, height, width] in competition colours ---------- */
const PLATES = [[25, "#d3202e", 124, 25], [20, "#1f5fbf", 124, 22], [15, "#f7d417", 112, 20], [10, "#1f9a4d", 92, 19], [5, "#f4f3f0", 66, 19], [2.5, "#4b4b50", 54, 22], [1.25, "#b9bec4", 44, 22]];
function barbell(w) {
  let side = (w - 25) / 2, x = 96, s = "", said = ""; const count = [];
  const box = (x, width, h, fill) => `<rect x="${x}" y="${66 - h / 2}" width="${width}" height="${h}" rx="2" fill="${fill}"/>`;
  for (const [p, c, h, t] of PLATES) {
    let n = 0; const from = x;
    while (side >= p - 1e-6) { side -= p; n++; s += box(x, t, h, c) + `<rect x="${x + 3}" y="${66 - h / 2 + 4}" width="2" height="${h - 8}" fill="#fff" opacity=".28"/>`; x += t + 2; }
    if (n) { count.push(`${n} × ${p}`); said += `<text x="${(from + x - 2) / 2}" y="146" text-anchor="middle">${n > 1 ? n + "×" : ""}${p}</text>`; }
  }
  const svg = $("bar"), end = Math.max(330, x + 50);
  svg.setAttribute("viewBox", `0 0 ${end} 152`);
  svg.setAttribute("aria-label", `One side of the bar at ${kg(w)} kilos`);
  svg.innerHTML = box(0, 84, 9, "#a9adb2") + box(84, 10, 34, "#c9cdd1") + box(94, end - 94, 15, "#8d9297") + s + box(x, 17, 36, "#dfe2e5") + box(x + 17, 8, 20, "#a9adb2") + said;
  $("plates").textContent = w >= 25 ? `Each side: ${count.length ? count.join(", ") + " kg plus the collar" : "the collar only"}` : "";
}

/* ---------- form ---------- */
const FIELDS = ["w1", "w2", "bw", "prior", "sex", "equipment", "planned", "need"], RADIOS = ["lift", "k", "r1", "r2"], STORE = "next-attempt-v1";
const EXAMPLES = [
  { lift: "Squat", k: "3", w1: 180, r1: "1", w2: 190, r2: "1", bw: 83, prior: 195, sex: "M", equipment: "Raw", planned: "", need: "" },
  { lift: "Bench", k: "3", w1: 62.5, r1: "1", w2: 67.5, r2: "0", bw: 63, prior: 65, sex: "F", equipment: "Raw", planned: "", need: "" },
  { lift: "Deadlift", k: "3", w1: 230, r1: "1", w2: 245, r2: "1", bw: 93, prior: 250, sex: "M", equipment: "Raw", planned: "", need: 262.5 },
];
const radio = n => document.querySelector(`input[name=${n}]:checked`).value;
const values = () => Object.fromEntries([...FIELDS.map(i => [i, $(i).value]), ...RADIOS.map(n => [n, radio(n)])]);
let sample = true;
function fill(v) {
  for (const i of FIELDS) if (v[i] !== undefined) $(i).value = v[i];
  for (const n of RADIOS) { const e = document.querySelector(`input[name=${n}][value="${CSS.escape(String(v[n]))}"]`); if (e) e.checked = true; }
}

function check(v) {
  const n = i => v[i] === "" ? NaN : Number(v[i]), k = +v.k, made1 = v.r1 === "1";
  if (!(n("w1") >= 25 && n("w1") <= 600)) return "Enter the first attempt, between 25 and 600 kg.";
  if (k === 3 && !(n("w2") >= 25 && n("w2") <= 600)) return "Enter the second attempt, between 25 and 600 kg.";
  if (k === 3 && n("w2") < n("w1")) return "The second attempt cannot be lighter than the first.";
  if (k === 3 && made1 && n("w2") === n("w1")) return "After a made first attempt, the second has to be heavier.";
  if (!(n("bw") >= 30 && n("bw") <= 250)) return "Enter a bodyweight between 30 and 250 kg.";
  if (v.prior !== "" && !(n("prior") >= 20 && n("prior") <= 600)) return "Best before today should be between 20 and 600 kg, or empty.";
  const last = k === 3 ? n("w2") : n("w1"), madeLast = k === 3 ? v.r2 === "1" : made1;
  const s = { lift: v.lift, k, sex: v.sex, equipment: v.equipment, bw: n("bw"), prior: n("prior") || null, w1: n("w1"), made1, last, madeLast };
  if (v.planned !== "") {
    if (!(madeLast ? n("planned") > last : n("planned") >= last)) return madeLast ? `Your plan has to be heavier than the ${kg(last)} kg just made.` : `Your plan cannot be lighter than the ${kg(last)} kg just missed.`;
    const g = Engine.grid(M, s), top = g[g.length - 1];
    if (n("planned") > top) return `${kg(n("planned"))} kg is a bigger jump than 95% of those in the records. The tool cannot judge plans above ${kg(top)} kg here.`;
    s.planned = n("planned");
  }
  return s;
}

/* While someone is typing, keep the last answer on screen, dimmed. Explain a problem only after a pause. */
function panel(prefix) {
  const el = n => $(prefix + n);
  let timer, talk;
  const say = t => { clearTimeout(talk); talk = setTimeout(() => { el("say").textContent = t; }, 900); };
  el("stick").addEventListener("click", () => el("readout").scrollIntoView({ block: "start" }));
  new IntersectionObserver(([e]) => { el("stick").classList.toggle("off", e.isIntersecting || !e.boundingClientRect.height); }, { threshold: 0.2 }).observe(el("readout"));
  return {
    bad(text, empty) {
      clearTimeout(timer);
      el("answer").classList.add("stale"); el("detail").classList.add("stale");
      const show = () => { el("error").textContent = text; el("error").hidden = false; el("stick").textContent = text; say(text); };
      if (empty) { el("answer").hidden = el("detail").hidden = true; show(); } else timer = setTimeout(show, 600);
    },
    good(short, spoken) {
      clearTimeout(timer);
      el("error").hidden = true; el("answer").hidden = el("detail").hidden = false;
      el("answer").classList.remove("stale"); el("detail").classList.remove("stale");
      el("stick").textContent = short; say(spoken);
    },
  };
}
window.Charts.panel = panel;
document.addEventListener("focusin", e => { if (e.target.type === "number") e.target.select(); });

let state = null;
const ui = panel("");
function update() {
  const v = values();
  $("second").hidden = v.k === "2"; $("sample").hidden = !sample;
  $("moresum").textContent = `More details: ${$("sex").selectedOptions[0].text.toLowerCase()}, ${$("equipment").selectedOptions[0].text.toLowerCase()}`;
  try { localStorage.setItem(STORE, JSON.stringify({ ...v, sample })); } catch { /* private browsing */ }
  const s = check(v);
  if (typeof s === "string") { ui.bad(s, v.w1 === "" || (v.k === "3" && v.w2 === "")); return; }

  const a = state = Engine.advise(M, s), c = a.at(a.call), nobest = a.best === 0;
  const near = a.rows.filter(r => r.near), close = near.filter(r => c.value - r.value < 0.5);
  const need = v.need === "" ? null : Math.ceil(Number(v.need) / 2.5 - 1e-9) * 2.5;
  // On a third attempt with a weight to win, that weight is the headline; the average-kilos call comes second.
  const win = s.k === 3 && need > a.best && need >= a.grid[0] && need <= a.max, main = win ? a.at(need) : c;
  state.main = main;
  $("lead").textContent = win ? "To win" : nobest ? "Get a lift on the board" : "For the most kilos on average";
  $("call").textContent = kg(main.w); $("chance").textContent = pc(main.p);
  barbell(main.w);
  $("nextlabel").textContent = `${s.k === 3 ? "3rd" : "2nd"} attempt, call`; $("nextw").textContent = kg(main.w); $("nextp").textContent = `${pc(main.p)} make it`;
  const plan = s.planned ? "your plan" : "the usual call here";
  const range = r => Math.round(100 * r.lo) === Math.round(100 * r.hi) ? "" : `Plausible range ${Math.round(100 * r.lo)} to ${pc(r.hi)}. `;
  let text = range(main);
  if (win && need === a.call) text += "It is also the call for the most kilos on average.";
  else if (win && main.near) text += `If only the win counts, call it. It gives up ${(c.value - main.value).toFixed(1)} kg on average.`;
  else if (win) text += `If only the win counts, call it. It is far from ${plan}, so these odds are a rough guide.`;
  else if (Math.abs(a.call - a.planned) < 0.01) text += `It matches ${plan}.`;
  else text += `That is ${kg(Math.abs(a.call - a.planned))} kg ${a.call > a.planned ? "above" : "below"} ${plan}, ${kg(a.planned)} kg, made ${pc(a.at(a.planned).p)} of the time.`;
  if (nobest && !win) text += s.k === 3 ? " There is no good lift yet, so a miss here ends the day: securing one comes first." : " There is no good lift yet, so the advice puts getting one first.";
  $("verdict").textContent = text;

  const line = $("needline");
  line.hidden = need === null || !(need > 0);
  if (!line.hidden) {
    if (win) { line.textContent = `For the most kilos on average: ${kg(a.call)} kg, ${pc(c.p)} make it.`; line.hidden = need === a.call; }
    else if (need <= a.best) line.textContent = `You already have the ${kg(need)} kg you need.`;
    else if (need < a.grid[0]) line.textContent = `${kg(need)} kg is no longer allowed: the next call must be at least ${kg(a.grid[0])} kg, which covers what you need.`;
    else if (need > a.max) line.textContent = `You need ${kg(need)} kg. That is a bigger jump than 95% of those in the records, so there is no honest estimate.`;
    else {
      const t = a.at(need), cost = c.value - t.value;
      line.textContent = `To win you need ${kg(need)} kg: ${pc(t.p)} chance (${Math.round(100 * t.lo)} to ${pc(t.hi)})${s.k === 2 ? " on this attempt" : ""}. ` +
        (t.near ? (cost < 0.05 ? "It costs nothing on average, so take it." : `Calling it gives up ${cost.toFixed(1)} kg on average. If only the win counts, call it.`)
          : "It is far from your plan, so treat this as a rough guide. If only the win counts, it is still the call.");
    }
  }
  $("options").tBodies[0].innerHTML = near.map(r => `<tr${r.w === a.call ? ' class="best"' : ""}><td>${kg(r.w)} kg</td><td>${pc(r.p)}</td><td>${r.hi - r.lo < 0.005 ? (r.w === a.planned ? (s.planned ? "your plan" : "usual call") : "–") : Math.round(100 * r.lo) + "–" + pc(r.hi)}</td><td>${r.w === a.call ? "best" : c.value - r.value < 0.05 ? "under 0.1 kg" : (c.value - r.value).toFixed(1) + " kg"}</td></tr>`).join("");
  let note = close.length > 1 ? `Calls from ${kg(close[0].w)} to ${kg(close[close.length - 1].w)} kg are within half a kilo of each other on average. Let how the last lift looked decide between them.` : "Kilos given up are on average, against the best call.";
  note += " The range shows only how uncertain the cost of extra weight is, so there is none at the plan itself.";
  if (!s.madeLast) note += " After a miss, that cost is borrowed from lifters who made their last attempt.";
  if (nobest) note += " Without a good lift, the cost counts the whole total.";
  $("note").textContent = note;
  ui.good(`${kg(main.w)} kg · ${pc(main.p)} make it`, `${$("lead").textContent}: ${kg(main.w)} kilos, ${pc(main.p)} make it.`);
  render($("odds"));
}

/* ---------- charts ---------- */
chart($("odds"), (W, H) => {
  if (!state) return "";
  const a = state, rows = a.rows, near = rows.filter(r => r.near), x0 = rows[0].w, x1 = Math.max(a.max, x0 + 2.5);
  const f = frame(W, H, [x0, x1], [0, 1], { l: 46, r: 20, t: 14, b: 48 });
  const every = Math.ceil(rows.length / (W / 62)), cut = [near[0].w, near[near.length - 1].w];
  const c = a.main, dashed = sel => sel.length > 1 ? `<path d="${path(sel.map(r => [f.x(r.w), f.y(r.p)]))}" fill="none" stroke="var(--mute)" stroke-width="2" stroke-dasharray="4 5"/>` : "";
  const step = (W - 66) / Math.max(1, rows.length - 1), right = f.x(c.w) > W - 130;
  return axes(f, rows.filter((_, i) => i % every === 0).map(r => r.w), [0, .25, .5, .75, 1], v => kg(v)) + `<text x="${W - 20}" y="${H - 4}" text-anchor="end">Weight called, kg</text>` +
    band(f, near, r => r.w, r => r.lo, r => r.hi, "var(--ink)") + dashed(rows.filter(r => r.w <= cut[0])) + dashed(rows.filter(r => r.w >= cut[1])) +
    `<path d="${path(near.map(r => [f.x(r.w), f.y(r.p)]))}" fill="none" stroke="var(--ink)" stroke-width="3"/>` +
    `<circle cx="${f.x(c.w)}" cy="${f.y(c.p)}" r="9" fill="var(--red)" stroke="var(--bg)" stroke-width="2"/>` +
    `<text class="strong" x="${f.x(c.w) + (right ? -12 : 12)}" y="${f.y(c.p) - 12}" text-anchor="${right ? "end" : "start"}">${kg(c.w)} kg, ${pc(c.p)}</text>` +
    rows.map(r => hit(f.x(r.w) - step / 2, 0, step, H - 48, `${kg(r.w)} kg: ${pc(r.p)}\nRange ${Math.round(100 * r.lo)} to ${pc(r.hi)}`)).join("");
});

const panels = (id, cls) => LIFTS.map(l => { const d = document.createElement("div"); d.innerHTML = `<h3>${l}</h3>` + cls; $(id).append(d); return d; });
const P = Object.fromEntries(R.policy.map(p => [p.lift, p]));
panels("mislead", '<svg class="chart" role="img"></svg>').forEach((d, i) => {
  const p = P[LIFTS[i]], mid = p.actual.jump, svg = d.querySelector("svg");
  svg.setAttribute("aria-label", `${p.lift}: success by weight added, in the records and for the same lifters`);
  chart(svg, (W, H) => {
    const f = frame(W, H, [0, 12], [.3, .9]), rows = p.moved;
    return axes(f, [0, 2, 4, 6, 8, 10, 12], [.3, .5, .7, .9], v => `+${v}%`) + band(f, rows, r => mid + r.d, r => Math.min(r.low, r.high), r => Math.max(r.low, r.high)) +
      `<path d="${path(rows.map(r => [f.x(mid + r.d), f.y(r.central)]))}" fill="none" stroke="var(--blue)" stroke-width="2.5"/>` +
      p.observed.map(o => `<circle cx="${f.x(o.jump)}" cy="${f.y(o.made)}" r="4.5" fill="var(--orange)" stroke="var(--bg)" stroke-width="1.5"/>`).join("") +
      p.observed.map(o => `<circle cx="${f.x(o.jump)}" cy="${f.y(o.made)}" r="14" fill="transparent" data-t="Records, +${o.jump.toFixed(1)}%: ${pc(o.made)} made\n${o.n.toLocaleString("en-US")} attempts"/>`).join("") +
      rows.filter((_, j) => j % 5 === 0 && j !== 5).map(r => `<circle cx="${f.x(mid + r.d)}" cy="${f.y(r.central)}" r="14" fill="transparent" data-t="Same lifters at ${r.d > 0 ? "+" : "−"}${Math.abs(r.d)}% from their call: ${pc(r.central)} made"/>`).join("");
  });
});

const SHAPE = { Squat: "M-5 0a5 5 0 1 0 10 0a5 5 0 1 0 -10 0Z", Bench: "M-4.5 -4.5H4.5V4.5H-4.5Z", Deadlift: "M0 -6L5.8 4.5H-5.8Z" };
const mark = (l, x, y) => `<path transform="translate(${x} ${y})" d="${SHAPE[l]}" fill="${COLOR[l]}" stroke="var(--bg)" stroke-width="1.2"/>`;
const G = R.stakes.place;
$("placehead").textContent = "One lifter in five finishes within 5 kg of the next place";
$("placetext").textContent = "One more made attempt, or one plate step more, can be worth a place. Share of lifters below first who finished close behind the place above:";
$("placenote").textContent = `${G.n.toLocaleString("en-US")} results since 2015 in meets with all three lifts. A lifter entered in several divisions of a meet counts once. Of those within 5 kg, ${pc(G.near_missed)} had missed their last deadlift.`;
const C = Object.fromEntries(R.calibration.map(c => [c.lift, c]));
chart($("calib"), (W, H) => {
  const f = frame(W, H, [.3, 1], [.3, 1], { l: 46, r: 14, t: 24, b: 48 }), t = [.4, .6, .8, 1];
  return axes(f, t, t, v => pc(v)) + `<text x="0" y="12">Share made in 2026</text><text x="${W - 14}" y="${H - 2}" text-anchor="end">Odds given by the tool</text>` +
    `<line x1="${f.x(.3)}" y1="${f.y(.3)}" x2="${f.x(1)}" y2="${f.y(1)}" stroke="var(--mute)" stroke-width="1.5" stroke-dasharray="5 5"/>` +
    LIFTS.flatMap(l => C[l].p.map((p, i) => mark(l, f.x(p), f.y(C[l].made[i])) + `<circle cx="${f.x(p)}" cy="${f.y(C[l].made[i])}" r="12" fill="transparent" data-t="${l}: odds ${pc(p, 1)}, made ${pc(C[l].made[i], 1)}"/>`)).join("");
});
$("ntest").textContent = R.n_test.toLocaleString("en-US"); $("nlift").textContent = R.lifters_test.toLocaleString("en-US");

const barRow = (name, v, max, color, label, t = "") => `<div class="r"${t ? ` data-t="${t}"` : ""}><span>${name}</span><b>${label}</b><div class="t"><i class="${color}" style="width:${100 * v / max}%"></i></div></div>`;
$("auc").innerHTML = [["Average for that lift, attempt and last result", "base", "grey"], ["This tool", "ours", "blue"], ["Machine learning (boosted trees)", "gbm", "grey"]]
  .map(([n, k, c]) => barRow(n, R.scores[k].auc, 1, c, pc(R.scores[k].auc, 1))).join("");

panels("policy", '<div class="bars"></div>').forEach((d, i) => {
  const p = P[LIFTS[i]], T = p.rules.tool, B = p.rules["call+2.5kg"];
  d.querySelector(".bars").innerHTML = barRow("Their call + 2.5 kg", B.kilos.central, 8, "grey", `${B.kilos.central.toFixed(1)} kg`, `Made ${pc(B.make.central)}`) +
    barRow("Lifters", p.actual.model_kilos, 8, "orange", `${p.actual.model_kilos.toFixed(1)} kg`, `Made ${pc(p.actual.make)}`) +
    barRow("Tool", T.kilos.central, 8, "blue", `${T.kilos.central.toFixed(1)} kg`, `Made ${pc(T.make.central)}\nPlausible range ${T.kilos.high.toFixed(1)} to ${T.kilos.low.toFixed(1)} kg`);
});
$("place").innerHTML = [["2.5", "2.5 kg or less"], ["5", "5 kg or less"], ["10", "10 kg or less"]].map(([k, n]) => barRow(n, G.within[k], 1, "white", pc(G.within[k]))).join("");
panels("miss", '<div class="bars"></div>').forEach((d, i) => {
  const m = R.stakes.after_miss.find(x => x.lift === LIFTS[i]), n = v => `${v.toLocaleString("en-US")} attempts`;
  d.querySelector(".bars").innerHTML = barRow("Same weight again", m.same, 1, "grey", `${pc(m.same)} made`, n(m.n_same)) + barRow("Heavier", m.heavier, 1, "orange", `${pc(m.heavier)} made`, n(m.n_heavier));
});
const part = l => pc((P[l].rules["call+2.5kg"].kilos.central - P[l].actual.model_kilos) / (P[l].rules.tool.kilos.central - P[l].actual.model_kilos));
const gain = l => (P[l].rules.tool.kilos.central - P[l].actual.model_kilos).toFixed(1);
$("policytext").textContent = `The tool goes heavier in ${pc(P.Squat.vs_actual.heavier)} of squats, ${pc(P.Bench.vs_actual.heavier)} of bench presses and ${pc(P.Deadlift.vs_actual.heavier)} of deadlifts. The estimated gain per third attempt is ${gain("Squat")} kg, ${gain("Bench")} kg and ${gain("Deadlift")} kg. The price is more misses: squat success falls from ${pc(P.Squat.actual.make)} to ${pc(P.Squat.rules.tool.make.central)}. Simply adding 2.5 kg to the call already captures ${part("Squat")} of the gain on squat and ${part("Deadlift")} on deadlift, but only ${part("Bench")} on bench, where the tool often says to stay put.`;
const costs = LIFTS.map(l => P[l].breakeven), dearest = Math.max(...R.causal.filter(c => c.k === 3 && c.range).map(c => -c.range.high));
$("breakeven").textContent = `The advice does not hang on our exact estimate. Going heavier would stop paying only if one more percent cost about ${Math.round(Math.min(...costs))} to ${Math.round(Math.max(...costs))} points of success. The top of our range is ${dearest.toFixed(1)}.`;

/* ---------- the same numbers as tables ---------- */
const table = (head, rows) => `<table><thead><tr>${head.map(h => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
$("t-mislead").innerHTML = table(["Lift", "Weight added", "Made, in the records", "Attempts"], LIFTS.flatMap(l => P[l].observed.map(o => [l, `+${o.jump.toFixed(1)}%`, pc(o.made, 1), o.n.toLocaleString("en-US")]))) +
  table(["Lift", "Same lifters, moved by", "Best estimate", "Range"], LIFTS.flatMap(l => P[l].moved.filter((_, j) => j % 5 === 0).map(r => [l, `${r.d > 0 ? "+" : r.d < 0 ? "−" : ""}${Math.abs(r.d)}%`, pc(r.central, 1), `${pc(Math.min(r.low, r.high), 1)} to ${pc(Math.max(r.low, r.high), 1)}`])));
$("t-calib").innerHTML = table(["Lift", "Odds given", "Made in 2026"], LIFTS.flatMap(l => C[l].p.map((p, i) => [l, pc(p, 1), pc(C[l].made[i], 1)]))) +
  table(["Method", "Ranks a made attempt higher", "Log loss (lower is better)"], [["Average by situation", "base"], ["Weight added only", "jump"], ["This tool", "ours"], ["Boosted trees", "gbm"]].map(([n, k]) => [n, pc(R.scores[k].auc, 1), R.scores[k].logloss.toFixed(4)]));
$("t-policy").innerHTML = table(["Lift", "Who calls", "Median added", "Made", "Kilos gained", "Range"], LIFTS.flatMap(l => {
  const p = P[l], r = (n, x) => [l, n, `+${x.jump.toFixed(1)}%`, pc(x.make.central), x.kilos.central.toFixed(2), `${Math.min(x.kilos.low, x.kilos.high).toFixed(2)} to ${Math.max(x.kilos.low, x.kilos.high).toFixed(2)}`];
  return [r("Always add 2.5% to the last lift", p.rules["+2.5%"]), r("Their call + 2.5 kg", p.rules["call+2.5kg"]), [l, "Lifters", `+${p.actual.jump.toFixed(1)}%`, pc(p.actual.make), p.actual.model_kilos.toFixed(2), "–"], r("Tool", p.rules.tool)];
}));

/* ---------- start ---------- */
$("more").open = innerWidth > 900;
$("form").addEventListener("input", e => {
  if (e.target.name === "lift") for (const i of ["w1", "w2", "prior", "planned", "need"]) $(i).value = "";  // another lift, other weights
  sample = false; update();
});
$("form").addEventListener("submit", e => e.preventDefault());
document.querySelectorAll("[data-ex]").forEach(b => b.addEventListener("click", () => { fill(EXAMPLES[b.dataset.ex]); sample = true; $("more").open ||= b.dataset.ex === "2"; update(); }));
try { const v = JSON.parse(localStorage.getItem(STORE)); if (v) { fill(v); sample = v.sample !== false; } } catch { /* nothing saved */ }
update();
}
