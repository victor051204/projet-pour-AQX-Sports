/* Training tab and tab switching. Uses the chart helpers of app.js through window.Charts. */
{
const $ = id => document.getElementById(id);
const { chart, render, frame, axes, path, band, hit, kg, panel } = Charts;

/* name, lab curve, smallest usual step in kg */
const EXERCISES = {
  Barbell: [["Bench press", "bench", 2.5], ["Back squat", "general", 2.5], ["Deadlift", "general", 2.5], ["Front squat", "general", 2.5], ["Overhead press", "general", 2.5], ["Bent-over row", "general", 2.5], ["Romanian deadlift", "general", 2.5], ["Hip thrust", "general", 2.5], ["Incline bench press", "general", 2.5], ["Barbell curl", "general", 2.5]],
  "Dumbbells (weight of one)": [["Dumbbell bench press", "general", 2], ["Incline dumbbell press", "general", 2], ["Dumbbell shoulder press", "general", 2], ["Dumbbell row", "general", 2], ["Dumbbell curl", "general", 1], ["Hammer curl", "general", 1], ["Lateral raise", "general", 1], ["Bulgarian split squat", "general", 2]],
  "Machines and cables (weight shown)": [["Leg press", "legpress", 5], ["Chest press machine", "general", 5], ["Lat pulldown", "general", 5], ["Cable row", "general", 5], ["Leg extension", "general", 5], ["Leg curl", "general", 5], ["Machine fly", "general", 5], ["Triceps pushdown", "general", 2.5], ["Calf raise", "general", 5]],
};
const TESTED = new Set(["Back squat", "Chest press machine", "Leg extension"]);
const ALL = Object.fromEntries(Object.values(EXERCISES).flat().map(e => [e[0], e]));
$("tr-exercise").innerHTML = Object.entries(EXERCISES).map(([g, es]) => `<optgroup label="${g}">${es.map(e => `<option>${e[0]}</option>`).join("")}</optgroup>`).join("");

const FIELDS = ["exercise", "w", "reps", "left", "target", "keep", "step"], STORE = "next-set-v1";
const EXAMPLES = [
  { exercise: "Overhead press", w: 50, reps: 8, left: "0", target: 5, keep: "0", step: "2.5" },
  { exercise: "Lat pulldown", w: 55, reps: 10, left: "2", target: 12, keep: "2", step: "5" },
  { exercise: "Dumbbell curl", w: 14, reps: 10, left: "0", target: 8, keep: "1", step: "1" },
];
const values = () => Object.fromEntries(FIELDS.map(f => [f, $("tr-" + f).value]));
const fill = v => FIELDS.forEach(f => { if (v[f] !== undefined) $("tr-" + f).value = v[f]; });
const plural = n => `${n} rep${n === 1 ? "" : "s"}`;

function check(v) {
  const w = Number(v.w), reps = Number(v.reps), target = Number(v.target), left = +v.left, keep = +v.keep, whole = n => Number.isInteger(n) && n >= 1;
  if (!(w >= Training.MIN_KG && w <= 500)) return w > 0 && w < Training.MIN_KG ? "Below 5 kg, the next weight up is too big a jump for this tool to judge. Add reps first." : "Enter the weight you lifted, between 5 and 500 kg.";
  if (!whole(reps)) return "Enter how many reps you did, as a whole number.";
  if (!whole(target)) return "Enter how many reps you want next, as a whole number.";
  if (reps + left > Training.MAX_REPS) return `Past ${Training.MAX_REPS} possible reps, endurance matters more than strength. Use a heavier set.`;
  if (target + keep > Training.MAX_REPS) return `Aim for ${Training.MAX_REPS - keep} reps or fewer. Past that, endurance matters more than strength.`;
  return { curve: ALL[v.exercise][1], name: v.exercise, w, reps, left, target, keep, step: +v.step };
}

let state = null, sample = true;
const ui = panel("tr-");
function update() {
  const v = values(), s = check(v);
  $("tr-sample").hidden = !sample;
  try { localStorage.setItem(STORE, JSON.stringify({ ...v, sample })); } catch { /* private browsing */ }
  if (typeof s === "string") { ui.bad(s, v.w === ""); return; }
  const a = Training.advise(s), n = a.next, call = Training.loadable(n, s.step);
  state = { s, a };
  const leave = s.keep ? `, stopping ${plural(s.keep)} short of failure` : ", going to failure";
  $("tr-lead").textContent = `${s.name}: ${plural(s.target)}${leave}`;
  $("tr-call").textContent = kg(call); $("tr-lb").textContent = `${Math.round(call * 2.20462)} lb`;
  const r = x => x.toFixed(x < 30 ? 1 : 0), span = x => r(x.lo) === r(x.hi) ? "" : ` (plausible range ${r(x.lo)} to ${r(x.hi)} kg)`;
  $("tr-verdict").textContent = `Best estimate ${r(n.w)} kg${span(n)}, rounded to a step of ${kg(s.step)} kg. ` +
    (Math.abs(call - s.w) < 0.01 ? "Keep the same weight." : `That is ${kg(Math.abs(call - s.w))} kg ${call > s.w ? "more" : "less"} than your last set.`) +
    (call < 0.97 * n.lo ? " Your weight step is too big to match the estimate, so this should feel easier than planned." : "");
  $("tr-max").textContent = s.reps + s.left === 1 ? "You just did your one-rep max, so there is nothing to estimate." : `Estimated one-rep max: ${r(a.max.w)} kg${span(a.max)}.`;
  const wide = (n.hi - n.lo) / n.w > 0.12;
  $("tr-note").textContent = (wide ? "The range is wide because this set is far from the one you entered, or the weight is light. Start at the low end. " : "") +
    (s.curve === "general" ? (TESTED.has(s.name) ? "Lab tests include this exercise, but the curve used is the average across exercises." : "This uses the average lab curve across exercises. The study has no separate curve for this one.") : "This uses a lab curve made for this exercise." + (s.curve === "legpress" ? " It is poorly known for heavy weights, so the true range is wider." : ""));
  const keepRows = a.rows.filter(x => [1, 3, 5, 6, 8, 10, 12, 15, 20, s.target].includes(x.reps));
  $("tr-options").tBodies[0].innerHTML = keepRows.map(x => `<tr${x.reps === s.target ? ' class="best"' : ""}><td>${x.reps}</td><td>${kg(Training.loadable(x, s.step))} kg</td><td>${r(x.w)} kg</td><td>${r(x.lo) === r(x.hi) ? "–" : `${r(x.lo)}–${r(x.hi)} kg`}</td></tr>`).join("");
  $("tr-other").textContent = s.keep ? `Leaving ${plural(s.keep)}, like your next set.` : "Going to failure, like your next set.";
  ui.good(`${kg(call)} kg × ${s.target}`, `${kg(call)} kilos for ${plural(s.target)}.`);
  render($("tr-chart"));
}

chart($("tr-chart"), (W, H) => {
  if (!state) return "";
  const { s, a } = state, rows = a.rows, top = Math.max(...rows.map(r => r.hi), s.w), low = Math.min(...rows.map(r => r.lo), s.w);
  const unit = [1, 2, 5, 10, 20, 50, 100].find(u => (top - low) / u <= 6) || 100, y0 = Math.floor(low / unit) * unit, y1 = Math.ceil(top / unit) * unit;
  const f = frame(W, H, [1, rows.length], [y0, y1], { l: 62, r: 20, t: 14, b: 46 }), n = a.next, step = (W - 82) / (rows.length - 1);
  const ticks = []; for (let y = y0; y <= y1 + 1e-9; y += unit) ticks.push(y);
  const right = f.x(n.reps) > W - 150;
  return axes(f, rows.map(r => r.reps).filter(x => x === 1 || x % 5 === 0), ticks, x => x, y => `${kg(y)} kg`) +
    `<text x="${W - 20}" y="${H - 4}" text-anchor="end">Reps in the next set</text>` +
    band(f, rows, r => r.reps, r => r.lo, r => r.hi, "var(--ink)") +
    `<path d="${path(rows.map(r => [f.x(r.reps), f.y(r.w)]))}" fill="none" stroke="var(--ink)" stroke-width="3"/>` +
    `<circle cx="${f.x(n.reps)}" cy="${f.y(n.w)}" r="9" fill="var(--red)" stroke="var(--bg)" stroke-width="2"/>` +
    `<text class="strong" x="${f.x(n.reps) + (right ? -4 : 12)}" y="${f.y(n.hi) - 10 < 14 ? f.y(n.lo) + 20 : f.y(n.hi) - 10}" text-anchor="${right ? "end" : "start"}">${n.reps} × ${n.w.toFixed(n.w < 30 ? 1 : 0)} kg</text>` +
    rows.map(r => hit(f.x(r.reps) - step / 2, 0, step, H - 46, `${plural(r.reps)}: ${r.w.toFixed(1)} kg\nRange ${r.lo.toFixed(1)} to ${r.hi.toFixed(1)} kg`)).join("");
});

$("tr-form").addEventListener("input", e => { if (e.target.id === "tr-exercise") { $("tr-step").value = ALL[e.target.value][2]; $("tr-w").value = ""; } sample = false; update(); });
$("tr-form").addEventListener("submit", e => e.preventDefault());
document.querySelectorAll("[data-tr]").forEach(b => b.addEventListener("click", () => { fill(EXAMPLES[b.dataset.tr]); sample = true; update(); }));
fill(EXAMPLES[0]);
try { const v = JSON.parse(localStorage.getItem(STORE)); if (v && ALL[v.exercise]) { fill(v); sample = v.sample !== false; } } catch { /* nothing saved */ }
update();

/* ---------- tabs, and the page behind the "Data and method" button ---------- */
const TABS = ["competition", "training"], HASH = { competition: "", training: "#train", method: "#method" };
let tab = "competition";
function show(name, focus) {
  if (name !== "method") tab = name;
  $("method").hidden = name !== "method";
  $("open-method").setAttribute("aria-pressed", name === "method");
  for (const t of TABS) {
    const on = t === name, b = $("tab-" + t);
    $(t).hidden = !on; b.setAttribute("aria-selected", on); b.tabIndex = t === tab ? 0 : -1;
    if (on && focus) b.focus();
  }
}
const go = (name, focus) => { history.pushState(null, "", HASH[name] || location.pathname + location.search); show(name, focus); };
function method(at) {
  go("method"); scrollTo(0, 0);
  if (at) $(at).scrollIntoView(); else $("method-title").focus({ preventScroll: true });
}
function fromHash() {
  const h = location.hash;
  show(h === "#train" ? "training" : h === "#method" || h.startsWith("#m-") ? "method" : "competition");
  if (h.startsWith("#m-")) document.getElementById(h.slice(1))?.scrollIntoView();
}
TABS.forEach((t, i) => {
  $("tab-" + t).addEventListener("click", () => go(t));
  $("tab-" + t).addEventListener("keydown", e => { if (["ArrowLeft", "ArrowRight"].includes(e.key)) { e.preventDefault(); go(TABS[1 - i], true); } });
});
const back = () => { go(tab); scrollTo(0, 0); $("open-method").focus({ preventScroll: true }); };
$("open-method").addEventListener("click", () => $("method").hidden ? method() : back());
$("close-method").addEventListener("click", back);
document.querySelectorAll("[data-method]").forEach(b => b.addEventListener("click", () => method(b.dataset.method)));
addEventListener("hashchange", fromHash); addEventListener("popstate", fromHash);
fromHash();
}
