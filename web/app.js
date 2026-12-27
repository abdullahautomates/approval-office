// The page: plays back a year that Mesa simulated, day by day.
import { DIRECTOR, DONE, EMPLOYEE, MANAGER, MISTAKE, Office } from "./office3d.js";

const $ = (id) => document.getElementById(id);
const SPEEDS = { "1×": 0.7, "4×": 2.8, "16×": 11.2 }; // workdays per second
const FIRST_YEAR = 69; // close to the 200-year averages in all four situations
const NOTHING = { managerPile: 0, directorPile: 0, done: 0, wait: 0, caught: 0, missed: 0, trust: [] };
const calm = matchMedia("(prefers-reduced-motion: reduce)");

const state = { settings: {}, seed: FIRST_YEAR, story: null, year: null, position: 0, playing: false, speed: "4×", asked: 0 };
let setup, office, chart, lastFrame = 0, frameWaiting = false, shownDay = -1, startedDay = -1;

// ---------- playing ----------

const dayData = (day) => (day > 0 ? state.year.days[day - 1] : NOTHING);

/** Ask for one more frame. When nobody asks, nothing is drawn. */
function wake() {
  if (frameWaiting || document.hidden) return;
  frameWaiting = true;
  requestAnimationFrame(frame);
}

function frame(now) {
  frameWaiting = false;
  const milliseconds = lastFrame ? now - lastFrame : 0;
  const seconds = Math.min(milliseconds / 1000, 0.1);
  lastFrame = now;
  if (state.playing) {
    if (milliseconds) office.watchSpeed(milliseconds);
    state.position = Math.min(setup.days, state.position + seconds * SPEEDS[state.speed]);
    if (state.position >= setup.days) setPlaying(false);
  }
  if (state.year) showPosition();
  if (office.visible && (state.playing || office.needsDraw)) {
    office.draw(state.position, seconds, { still: !state.playing || calm.matches });
  }
  if (state.playing || (office.visible && office.needsDraw)) wake();
  else lastFrame = 0;
}

function showPosition() {
  const day = Math.floor(state.position), part = state.position - day;
  if (day !== shownDay) showNumbers(day);
  if (day >= setup.days) return;
  if (state.playing && day !== startedDay) startDay(day);
  // During a day, papers land on the pile first, and then the pile is worked on
  const before = dayData(day), after = state.year.days[day];
  const flow = after.flow ??= countFlow(after);
  const landed = Math.min(1, part / 0.45), worked = Math.min(1, Math.max(0, (part - 0.4) / 0.45));
  const pile = (now, then, arrived) => now + arrived * landed - (now + arrived - then) * worked;
  office.setPile(MANAGER, pile(before.managerPile, after.managerPile, flow[MANAGER]));
  office.setPile(DIRECTOR, pile(before.directorPile, after.directorPile, flow[DIRECTOR]));
}

function countFlow(day) {
  const arrived = { [MANAGER]: 0, [DIRECTOR]: 0 };
  for (const [, , ...stops] of day.moves) for (const stop of stops) if (stop in arrived) arrived[stop]++;
  return arrived;
}

/** Send off every paper that moves on this day. */
function startDay(day) {
  startedDay = day;
  const today = state.year.days[day], pace = SPEEDS[state.speed];
  office.setAttendance(today.managersIn);
  const nobody = !today.managersIn.some(Boolean);
  const covered = nobody && state.settings.backup_limit > 0;
  office.setLabel("manager", covered ? "Backup today" : nobody ? "Manager away" : state.settings.managers > 1 ? "Managers" : "Manager", nobody && !covered ? "alert" : "");
  if (calm.matches) return;
  const length = Math.max(0.34, 0.3 * pace); // never quicker than the eye can follow
  const starts = { [EMPLOYEE]: 0, [MANAGER]: 0.4, [DIRECTOR]: 0.66, [MISTAKE]: 0.6 };
  today.moves.forEach(([number, ...path], i) => {
    const [sender, large] = state.year.requests[number];
    for (let step = 1; step < path.length; step++) {
      const start = day + starts[path[step - 1]] + ((i % 12) / 12) * 0.24;
      office.send(path[step - 1], path[step], { sender: Math.max(sender, 0), large, start, length });
    }
  });
  if (today.missed > dayData(day).missed) office.flashMistake(day + 0.55);
}

function showNumbers(day) {
  shownDay = day;
  const now = dayData(day), waiting = now.managerPile + now.directorPile;
  $("day").textContent = day;
  $("scrub").value = day;
  $("n-wait").textContent = now.wait.toFixed(now.wait < 10 ? 2 : 1);
  $("n-waiting").textContent = waiting.toLocaleString("en-US");
  $("n-caught").textContent = now.caught;
  $("n-missed").textContent = now.missed;
  $("missed-box").classList.toggle("bad", now.missed > 0);
  office.setLabel("managerPile", `${now.managerPile} waiting`, now.managerPile > 20 ? "alert" : "count");
  office.setLabel("directorPile", `${now.directorPile} waiting`, "count");
  office.setLabel("done", `${now.done.toLocaleString("en-US")} answered`, "minor");
  office.setDone(now.done);
  chart.show(day);
  showTrust(now.trust);
}

function setPlaying(playing) {
  if (playing && state.position >= setup.days) jump(0);
  state.playing = playing;
  $("play").textContent = playing ? "❚❚" : state.position >= setup.days ? "↻" : "▶";
  $("play").setAttribute("aria-label", playing ? "Pause" : "Play");
  office.needsDraw = true;
  wake();
}

function jump(day) {
  state.position = day;
  startedDay = -1;
  office.clear();
  if (day < setup.days) office.setAttendance(state.year.days[day].managersIn);
  if (!state.playing) $("play").textContent = day >= setup.days ? "↻" : "▶";
  wake();
}

// ---------- loading a year ----------

async function getJson(address) {
  const reply = await fetch(address);
  const data = await reply.json();
  if (!reply.ok) throw new Error(data.error || "The office didn't answer.");
  return data;
}

async function loadYear({ play = true } = {}) {
  const ticket = ++state.asked;
  try {
    const year = await getJson(`/api/year?${new URLSearchParams({ ...state.settings, seed: state.seed })}`);
    if (ticket !== state.asked) return; // a newer choice was made meanwhile
    state.year = year;
    $("notice").textContent = "";
    office.prepare(state.settings);
    office.setLabel("gate", state.settings.auto_share > 0 ? "Instant yes" : "", "good");
    office.setLabel("manager", state.settings.managers > 1 ? "Managers" : "Manager");
    // Above the manager who sits furthest back, so that it hides nobody
    office.moveLabel("manager", [3.2, 2.6, state.settings.managers > 1 ? -2.7 : 0.4, "above"]);
    chart.load(year.days);
    fillTable(year.days);
    shownDay = -1;
    jump(0);
    setPlaying(play && !calm.matches);
  } catch (error) {
    if (ticket !== state.asked) return;
    state.playing = false;
    $("notice").textContent = `Couldn't load this year. ${error.message} Is start.sh still running?`;
  }
}

function chooseStory(story) {
  state.settings = { ...story.settings };
  state.story = story;
  showStory();
  showControls();
  loadYear();
}

function showStory() {
  const { story } = state;
  for (const button of $("stories").children) button.setAttribute("aria-pressed", String(button.textContent === story?.name));
  $("story-text").textContent = story ? story.text : "Your own rules.";
  $("long-run").textContent = story
    ? `200-year average: ${story.longRun.wait} days of waiting and ${story.longRun.missed} missed mistakes a year.`
    : "One year is partly luck. Try a different year to see how much.";
}

// ---------- controls ----------

const percent = new Set(["mistake_rate", "away_chance", "auto_share"]);
const isCheck = (name) => name === "check_later" || name === "earned_trust";
let changeTimer;

function buildControls() {
  for (const [name, control] of Object.entries(setup.controls)) {
    const label = document.createElement("label"), input = document.createElement("input");
    input.name = name;
    if (isCheck(name)) {
      label.className = "check";
      input.type = "checkbox";
      label.append(input, control.label);
    } else {
      Object.assign(input, { type: "range", min: control.min, max: control.max, step: control.step });
      label.append(control.label, document.createElement("output"), input);
    }
    $("controls").append(label);
  }
  $("controls").addEventListener("input", ({ target }) => {
    state.settings[target.name] = target.type === "checkbox" ? Number(target.checked) : Number(target.value);
    state.story = null;
    showStory();
    showControls();
    clearTimeout(changeTimer);
    changeTimer = setTimeout(loadYear, 180);
  });
  $("controls").addEventListener("submit", (event) => event.preventDefault());
}

function showControls() {
  for (const input of $("controls").querySelectorAll("input")) {
    const value = state.settings[input.name];
    if (input.type === "checkbox") {
      input.checked = Boolean(value);
      input.closest("label").classList.toggle("unused", !state.settings.auto_share);
      continue;
    }
    input.value = value;
    input.previousElementSibling.textContent = percent.has(input.name) ? `${Math.round(value * 100)}%` : value;
  }
}

function showRules(open) {
  $("rules").classList.toggle("open", open);
  $("rules").inert = !open;
  $("open-rules").setAttribute("aria-expanded", String(open));
  (open ? $("close-rules") : $("open-rules")).focus();
}

// ---------- trust meters ----------

function buildTrust() {
  $("trust").style.setProperty("--line-at", `${setup.trustLine * 100}%`);
  for (const kind of setup.kinds) {
    const row = document.createElement("li");
    row.innerHTML = `<span></span><span class="meter"><i></i></span><span></span>`;
    row.firstChild.textContent = kind[0].toUpperCase() + kind.slice(1);
    $("trust").append(row);
  }
}

function showTrust(trust) {
  const on = state.settings.earned_trust && state.settings.auto_share > 0;
  $("trust").classList.toggle("off", !on);
  $("trust-note").textContent = on
    ? "A type that fills past the line gets an instant yes."
    : "Nothing uses these right now. Pick Earned trust to switch them on.";
  [...$("trust").children].forEach((row, i) => {
    const [level, looks, trusted] = trust[i] ?? [0, 0, 0];
    const learning = looks < setup.looksNeeded;
    row.className = learning ? "" : trusted ? "trusted" : "risky";
    row.querySelector("i").style.transform = `scaleX(${level})`;
    row.lastChild.textContent = learning ? `${looks} of ${setup.looksNeeded} looks` : trusted ? (on ? "Instant yes" : "Trusted") : "Manager first";
  });
}

// ---------- chart ----------

function niceTop(value) {
  const size = 10 ** Math.floor(Math.log10(Math.max(value, 8)));
  return [1, 2, 4, 5, 8, 10].map((n) => n * size).find((n) => n >= Math.max(value, 8));
}

class Chart {
  constructor(holder) {
    this.holder = holder;
    this.tip = Object.assign(document.createElement("div"), { id: "tip", hidden: true });
    new ResizeObserver(() => this.days && this.load(this.days)).observe(holder);
    holder.addEventListener("pointermove", (event) => this.point(event));
    holder.addEventListener("pointerleave", () => this.point(null));
  }

  load(days) {
    this.days = days;
    this.point(null);
    const width = this.holder.clientWidth, height = this.holder.clientHeight;
    if (width < 160) return; // not laid out yet
    const edge = (this.edge = { left: 34, right: width - 74, top: 10, bottom: height - 26 });
    const top = niceTop(Math.max(...days.map((d) => Math.max(d.managerPile, d.directorPile))));
    this.x = (day) => edge.left + (day / days.length) * (edge.right - edge.left);
    this.y = (count) => edge.bottom - (count / top) * (edge.bottom - edge.top);
    const line = (key) => `M${this.x(0)},${this.y(0)}` + days.map((d, i) => `L${this.x(i + 1).toFixed(1)},${this.y(d[key]).toFixed(1)}`).join("");
    const rule = (n) => `<line x1="${edge.left}" x2="${edge.right}" y1="${this.y(n)}" y2="${this.y(n)}" stroke="#e3e6e0"/><text x="${edge.left - 8}" y="${this.y(n) + 4}" text-anchor="end">${n}</text>`;
    const tick = (day) => `<text x="${this.x(day)}" y="${height - 6}" text-anchor="middle">${day ? day : "Day 0"}</text>`;
    this.holder.innerHTML = `<svg role="img" aria-label="Requests waiting for the manager and the director on each day">
      <defs><clipPath id="so-far"><rect x="0" y="-10" width="0" height="${height + 20}"/></clipPath></defs>
      ${[0, top / 2, top].map(rule).join("")}${[0, 50, 100, 150, 200, 250].map(tick).join("")}
      <g clip-path="url(#so-far)" fill="none" stroke-width="2" stroke-linejoin="round">
        <path d="${line("directorPile")}" stroke="#7d8780" stroke-dasharray="5 4"/>
        <path d="${line("managerPile")}" stroke="#1c211e"/>
      </g>
      <text class="name" data-key="managerPile"></text><text data-key="directorPile"></text>
      <line class="cross" y1="${edge.top}" y2="${edge.bottom}" stroke="#7d8780" visibility="hidden"/>
    </svg>`;
    this.holder.append(this.tip);
    this.clip = this.holder.querySelector("clipPath rect");
    this.names = [...this.holder.querySelectorAll("[data-key]")];
    this.cross = this.holder.querySelector(".cross");
    this.show(this.day ?? 0);
  }

  show(day) {
    this.day = day;
    if (!this.clip) return;
    this.clip.setAttribute("width", this.x(day) + 1);
    const now = dayData(day), heights = this.names.map((name) => this.y(now[name.dataset.key]));
    // Keep the two names apart when the lines meet
    if (Math.abs(heights[0] - heights[1]) < 16) {
      const upper = now.managerPile >= now.directorPile ? 0 : 1;
      heights[upper] = Math.min(heights[upper], this.edge.bottom - 14);
      heights[1 - upper] = heights[upper] + 16;
    }
    this.names.forEach((name, i) => {
      name.setAttribute("x", this.x(day) + 8);
      name.setAttribute("y", heights[i] + 4);
      name.textContent = i ? "Director" : "Manager";
    });
  }

  point(event) {
    const hide = () => { this.tip.hidden = true; this.cross?.setAttribute("visibility", "hidden"); };
    if (!event || !this.clip) return hide();
    const left = event.clientX - this.holder.getBoundingClientRect().left;
    const day = Math.round(((left - this.edge.left) / (this.edge.right - this.edge.left)) * this.days.length);
    if (day < 1 || day > this.day) return hide();
    const now = dayData(day), x = this.x(day);
    this.cross.setAttribute("x1", x);
    this.cross.setAttribute("x2", x);
    this.cross.setAttribute("visibility", "visible");
    this.tip.hidden = false;
    this.tip.innerHTML = `<b>Day ${day}</b><br>Manager: ${now.managerPile}<br>Director: ${now.directorPile}${now.managersIn.some(Boolean) ? "" : "<br>No manager in"}`;
    const flip = x + this.tip.offsetWidth + 16 > this.holder.clientWidth;
    this.tip.style.transform = `translate(${flip ? x - this.tip.offsetWidth - 12 : x + 12}px, 12px)`;
  }
}

function fillTable(days) {
  const rows = days.filter((_, i) => (i + 1) % 10 === 0).map((d, i) =>
    `<tr><td>${(i + 1) * 10}</td><td>${d.managerPile}</td><td>${d.directorPile}</td><td>${d.wait.toFixed(2)}</td><td>${d.missed}</td></tr>`);
  $("table").innerHTML = `<table><thead><tr><th>Day</th><th>Manager</th><th>Director</th><th>Average wait</th><th>Missed</th></tr></thead><tbody>${rows.join("")}</tbody></table>`;
}

// ---------- start ----------

async function start() {
  setup = await getJson("/api/setup");
  office = new Office($("office"), setup.employees);
  office.visible = true;
  office.addLabel("manager", [3.2, 2.6, 0.4, "above"], [3.2, 1.2, -3.9, "right"]);
  office.addLabel("managerPile", [-0.4, 2.3, 0.4, "above"], [-0.4, 0.5, 6.3, "left"]);
  office.addLabel("director", [10.4, 2.6, 0.4, "above"], [10.4, 1.9, -2.2, "right"]);
  office.addLabel("directorPile", [7.7, 0, 1.8, "below"], [7.7, 0.5, 2.2, "left"]);
  office.addLabel("employees", [-9.7, 2.2, -5.2, "above"]);
  office.addLabel("gate", [3.2, 2.5, -6, "above"]);
  office.addLabel("done", [15.8, 2.6, -2.6, "above"]);
  office.setLabel("director", "Director");
  office.setLabel("employees", "Employees", "minor");
  office.look.addEventListener("change", wake);
  chart = new Chart($("chart"));
  buildTrust();
  buildControls();

  for (const story of setup.stories) {
    const button = document.createElement("button");
    button.textContent = story.name;
    button.addEventListener("click", () => chooseStory(story));
    $("stories").append(button);
  }
  for (const speed of Object.keys(SPEEDS)) {
    const button = document.createElement("button");
    button.textContent = speed;
    button.addEventListener("click", () => {
      state.speed = speed;
      for (const other of $("speeds").children) other.setAttribute("aria-pressed", String(other === button));
    });
    button.setAttribute("aria-pressed", String(speed === state.speed));
    $("speeds").append(button);
  }
  $("scrub").max = setup.days;
  $("scrub").addEventListener("input", (event) => state.year && jump(Number(event.target.value)));
  $("play").addEventListener("click", () => state.year && setPlaying(!state.playing));
  $("open-rules").addEventListener("click", () => showRules(!$("rules").classList.contains("open")));
  $("close-rules").addEventListener("click", () => showRules(false));
  $("new-year").addEventListener("click", () => { state.seed = Math.floor(Math.random() * 1e6); loadYear(); });
  addEventListener("keydown", (event) => { if (event.key === "Escape" && $("rules").classList.contains("open")) showRules(false); });

  // Don't draw while nobody can see it
  new IntersectionObserver(([entry]) => { office.visible = entry.isIntersecting; office.needsDraw = true; wake(); }).observe($("office"));
  document.addEventListener("visibilitychange", () => { lastFrame = 0; wake(); });
  new ResizeObserver(wake).observe($("office"));
  window.approvalOffice = { office, state, report: () => office.report() };
  chooseStory(setup.stories[0]);
}

start().catch((error) => {
  console.error(error);
  $("notice").textContent = `The 3D office couldn't start. ${error.message}`;
});
