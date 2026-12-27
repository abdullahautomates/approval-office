// The 3D office. It only draws: every movement comes from the year Mesa recorded.
//
// Built to stay fast. Everything that repeats is one instanced draw call, shadows are
// painted, not computed, nothing is drawn while nothing moves, and the resolution
// drops by itself on a slow computer.
import * as THREE from "three";
import { OrbitControls } from "./vendor/OrbitControls.js";

const [EMPLOYEE, MANAGER, DIRECTOR, DONE, MISTAKE] = [0, 1, 2, 3, 4];
const COLOR = {
  floor: 0xc9cfc7, pad: 0xb9c1b7, wall: 0xe4e8e2, wood: 0xcbb79b, dark: 0x2b312d,
  metal: 0xaeb5ae, screen: 0x3a423d, paper: 0xffffff, green: 0x1f7a55, orange: 0xd2691e,
  leaf: 0x4b8c68, pot: 0xb9bfb7,
};
const SHIRTS = [0x8a958d, 0xb8bfb6, 0x6f7a72, 0xd3d6cf, 0x9aa79d, 0x59635c];
const SKINS = [0xf0cdb0, 0xd9a883, 0xb27d57, 0x8a5a3b, 0x6b432b];
const HAIR = [0x2a211c, 0x4a3426, 0x7b5a3a, 0x1d1d1f, 0x9c7a4d, 0x6e6a66];

const MANAGER_DESKS = [[3.2, 0.4], [3.2, -2.7], [3.2, 3.5]];
const BACKUP_DESK = [-0.4, 4.6];
const DIRECTOR_DESK = [10.4, 0.4];
const PILE = { [MANAGER]: [-0.4, 0.4], [DIRECTOR]: [7.7, 0.4] };
const SHELF = [15.8, -2.6];
const GATE = [3.2, -6];
const FLOOR = { left: -16.4, right: 19.4, back: -7.8, front: 6.8, wall: 2 };
const PERSON = 1.18; // size of a person and a desk
const SHEET = 0.045; // height of one paper in a pile
const STACK = 30; // papers in one stack
const MAX_FLYING = 260;

const SIDES = { above: "-50%, -100%", below: "-50%, 0", left: "-100%, -50%", right: "0, -50%" };

const clamp = (x, low = 0, high = 1) => Math.min(high, Math.max(low, x));
const ease = (t) => (t < 0.5 ? 2 * t * t : 1 - (2 - 2 * t) ** 2 / 2);
const wobble = (n) => ((Math.sin(n * 127.1) * 43758.5453) % 1 + 1) % 1;

/** Join shapes into one, so that a whole desk or person is a single draw. */
function join(parts) {
  const position = [], normal = [], color = [];
  const tint = new THREE.Color();
  for (const [shape, x, y, z, hex, turn = 0, tilt = 0] of parts) {
    const flat = shape.index ? shape.toNonIndexed() : shape;
    flat.applyMatrix4(new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(tilt, turn, 0)).setPosition(x, y, z));
    position.push(...flat.attributes.position.array);
    normal.push(...flat.attributes.normal.array);
    tint.setHex(hex ?? 0xffffff);
    for (let i = 0; i < flat.attributes.position.count; i++) color.push(tint.r, tint.g, tint.b);
    shape.dispose();
  }
  const joined = new THREE.BufferGeometry();
  joined.setAttribute("position", new THREE.Float32BufferAttribute(position, 3));
  joined.setAttribute("normal", new THREE.Float32BufferAttribute(normal, 3));
  joined.setAttribute("color", new THREE.Float32BufferAttribute(color, 3));
  return joined;
}

const box = (w, h, d) => new THREE.BoxGeometry(w, h, d);
const tube = (top, bottom, h, sides = 12) => new THREE.CylinderGeometry(top, bottom, h, sides);
const ball = (r, a = 14, b = 10) => new THREE.SphereGeometry(r, a, b);

// Everything below faces +z until it is turned.
const deskShape = () => join([
  [box(1.7, 0.08, 0.85), 0, 0.78, 0.62, COLOR.wood],
  [box(0.07, 0.76, 0.75), -0.78, 0.38, 0.62, COLOR.metal],
  [box(0.07, 0.76, 0.75), 0.78, 0.38, 0.62, COLOR.metal],
  [box(0.62, 0.4, 0.04), 0, 1.05, 0.84, COLOR.screen, 0, 0.18],
  [box(0.62, 0.03, 0.36), 0, 0.835, 0.6, COLOR.metal],
  [box(0.56, 0.08, 0.52), 0, 0.5, -0.12, COLOR.dark],
  [box(0.56, 0.62, 0.07), 0, 0.86, -0.4, COLOR.dark],
  [tube(0.04, 0.04, 0.46, 8), 0, 0.25, -0.12, COLOR.metal],
  [tube(0.28, 0.3, 0.05, 10), 0, 0.03, -0.12, COLOR.dark],
]);
const bodyShape = () => join([
  [new THREE.CapsuleGeometry(0.24, 0.36, 4, 12), 0, 0.96, -0.08],
  [new THREE.CapsuleGeometry(0.075, 0.36, 3, 8), -0.31, 0.95, 0.1, undefined, 0, 0.95],
  [new THREE.CapsuleGeometry(0.075, 0.36, 3, 8), 0.31, 0.95, 0.1, undefined, 0, 0.95],
]);
const skinShape = () => join([
  [ball(0.215), 0, 1.56, -0.04],
  [tube(0.08, 0.09, 0.14, 8), 0, 1.35, -0.06],
  [ball(0.075, 8, 6), -0.31, 0.86, 0.36],
  [ball(0.075, 8, 6), 0.31, 0.86, 0.36],
]);
const hairShape = () => join([
  [new THREE.SphereGeometry(0.235, 14, 8, 0, Math.PI * 2, 0, Math.PI * 0.52), 0, 1.585, -0.07, undefined, 0, -0.28],
]);

/** A flat colored patch on the floor. */
const patch = (x, z, w, d, hex, y = 0.012) => [new THREE.PlaneGeometry(w, d).rotateX(-Math.PI / 2), x, y, z, hex];

function scenery() {
  const { left, right, back, front, wall } = FLOOR;
  const width = right - left, depth = front - back, x = (left + right) / 2, z = (back + front) / 2;
  const parts = [
    [box(width, 0.4, depth), x, -0.2, z, COLOR.floor],
    patch(-9.6, 0.5, 11.8, 11.4, COLOR.pad),
    patch(1.4, 0.9, 6.6, 10.6, COLOR.pad),
    patch(9.2, 0.4, 5.6, 5.4, COLOR.pad),
    [box(width, wall, 0.2), x, wall / 2, back, COLOR.wall],
    [box(0.2, wall, depth), left, wall / 2, z, COLOR.wall],
    // a low table for each pile
    [box(2.6, 0.45, 4.2), PILE[MANAGER][0], 0.23, PILE[MANAGER][1], COLOR.wood],
    [box(1.8, 0.45, 2.3), PILE[DIRECTOR][0], 0.23, PILE[DIRECTOR][1], COLOR.wood],
    // shelf for finished requests
    ...[0.12, 1.12, 2.12].map((y) => [box(5.3, 0.1, 1.6), SHELF[0], y, SHELF[1], COLOR.wood]),
    ...[-2.6, 2.6].flatMap((dx) => [-0.72, 0.72].map((dz) =>
      [box(0.1, 2.2, 0.1), SHELF[0] + dx, 1.1, SHELF[1] + dz, COLOR.metal])),
  ];
  for (const [px, pz] of [[-15.3, -6.8], [-5, -6.8], [18.4, -6.8], [18.4, 5.7], [6.1, 5.7]]) {
    parts.push([tube(0.42, 0.32, 0.6), px, 0.3, pz, COLOR.pot]);
    for (let i = 0; i < 5; i++) {
      parts.push([new THREE.ConeGeometry(0.2, 1.3, 6), px + Math.cos(i * 1.26) * 0.2, 1.15, pz + Math.sin(i * 1.26) * 0.2,
        i % 2 ? COLOR.leaf : COLOR.green, i, 0.28]);
    }
  }
  return join(parts);
}

const laneShape = () => join([
  patch(6.2, GATE[1], 20.5, 1, 0x9cc7b0),
  [box(0.18, 2, 0.18), GATE[0], 1, GATE[1] - 0.8, COLOR.green],
  [box(0.18, 2, 0.18), GATE[0], 1, GATE[1] + 0.8, COLOR.green],
  [box(0.18, 0.18, 1.78), GATE[0], 2.05, GATE[1], COLOR.green],
]);

function shadowTexture() {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 64;
  const pen = canvas.getContext("2d");
  const fade = pen.createRadialGradient(32, 32, 4, 32, 32, 32);
  fade.addColorStop(0, "rgba(30,40,34,.34)");
  fade.addColorStop(1, "rgba(30,40,34,0)");
  pen.fillStyle = fade;
  pen.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(canvas);
}

const FLOOR_CORNERS = [FLOOR.left, FLOOR.right].flatMap((x) =>
  [[x, -0.4, FLOOR.front], [x, 0.9, FLOOR.front], [x, -0.4, FLOOR.back], [x, FLOOR.wall + 0.5, FLOOR.back]]);

export class Office {
  constructor(holder, employees) {
    this.holder = holder;
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    holder.prepend(this.renderer.domElement);
    this.scene = new THREE.Scene();
    this.camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 1, 120);
    this.middle = new THREE.Vector3(1.5, 0, -0.5);
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0xb4bdb3, 2.0));
    const sun = new THREE.DirectionalLight(0xffffff, 1.7);
    sun.position.set(6, 16, 12);
    this.scene.add(sun);

    this.look = new OrbitControls(this.camera, this.renderer.domElement);
    Object.assign(this.look, {
      enableDamping: false, enablePan: false, enableZoom: false,
      minPolarAngle: 0.5, maxPolarAngle: 1.25, minAzimuthAngle: -0.6, maxAzimuthAngle: 1.3,
    });
    this.look.target.copy(this.middle);
    this.look.addEventListener("change", () => { this.labelsMoved = true; this.needsDraw = true; });
    // Let a finger scroll the page up and down, and turn the office sideways
    this.renderer.domElement.style.touchAction = "pan-y";

    this.solid = new THREE.MeshLambertMaterial({ vertexColors: true });
    this.scene.add(new THREE.Mesh(scenery(), this.solid));
    this.lane = new THREE.Mesh(laneShape(), this.solid);
    this.scene.add(this.lane);
    this.buildPeople(employees);
    this.buildPapers();
    this.buildRing();
    this.labels = new Map();
    this.flying = [];
    this.quality = Math.min(devicePixelRatio || 1, 1.75);
    this.times = [];
    this.frames = 0;
    new ResizeObserver(() => this.resize()).observe(holder);
    this.resize();
  }

  instanced(shape, count, material = this.solid) {
    const mesh = new THREE.InstancedMesh(shape, material, count);
    mesh.frustumCulled = false;
    this.scene.add(mesh);
    return mesh;
  }

  buildPeople(employees) {
    const rows = 5;
    this.people = [];
    for (let i = 0; i < employees; i++) {
      const x = -14.6 + Math.floor(i / rows) * 2.45, z = -4 + (i % rows) * 2.25;
      this.people.push({ x, z, turn: Math.PI / 2, shirt: SHIRTS[(i * 7) % SHIRTS.length], shown: 1, target: 1, desk: 1 });
    }
    this.managers = MANAGER_DESKS.map(([x, z]) => this.addPerson(x, z, COLOR.green));
    this.backup = this.addPerson(...BACKUP_DESK, COLOR.leaf);
    this.director = this.addPerson(...DIRECTOR_DESK, COLOR.dark);

    const count = this.people.length;
    this.desks = this.instanced(deskShape(), count);
    this.bodies = this.instanced(bodyShape(), count);
    this.skins = this.instanced(skinShape(), count);
    this.hairs = this.instanced(hairShape(), count);
    const shade = new THREE.MeshBasicMaterial({ map: shadowTexture(), transparent: true, depthWrite: false });
    this.shadows = this.instanced(new THREE.PlaneGeometry(3, 2.7).rotateX(-Math.PI / 2), count, shade);
    const tint = new THREE.Color();
    this.people.forEach((person, i) => {
      person.index = i;
      this.bodies.setColorAt(i, tint.setHex(person.shirt));
      this.skins.setColorAt(i, tint.setHex(SKINS[(i * 3 + 1) % SKINS.length]));
      this.hairs.setColorAt(i, tint.setHex(HAIR[(i * 5 + 2) % HAIR.length]));
    });
    this.dummy = new THREE.Object3D();
    this.placeDesks();
  }

  addPerson(x, z, shirt) {
    const person = { x, z, turn: -0.35, shirt, shown: 0, target: 0, desk: 1 };
    this.people.push(person);
    return person;
  }

  placeDesks() {
    const { dummy } = this;
    dummy.rotation.set(0, 0, 0);
    this.people.forEach((person, i) => {
      dummy.scale.setScalar(person.desk * PERSON || 1e-4);
      dummy.position.set(person.x, 0, person.z);
      dummy.rotation.y = person.turn;
      dummy.updateMatrix();
      this.desks.setMatrixAt(i, dummy.matrix);
      dummy.position.y = 0.03;
      dummy.updateMatrix();
      this.shadows.setMatrixAt(i, dummy.matrix);
    });
    this.desks.instanceMatrix.needsUpdate = this.shadows.instanceMatrix.needsUpdate = true;
  }

  buildPapers() {
    const sheet = () => new THREE.BoxGeometry(0.66, 0.036, 0.86);
    const material = new THREE.MeshLambertMaterial({ color: 0xffffff });
    this.flight = this.instanced(sheet(), MAX_FLYING, material);
    this.flight.count = 0;
    this.flight.setColorAt(0, new THREE.Color(1, 1, 1)); // make room for colors
    this.piles = {
      [MANAGER]: { mesh: this.instanced(sheet(), 12 * STACK, material), columns: 3, rows: 4, count: 0 },
      [DIRECTOR]: { mesh: this.instanced(sheet(), 4 * STACK, material), columns: 2, rows: 2, count: 0 },
    };
    for (const pile of Object.values(this.piles)) pile.mesh.count = 0;
    this.fillPile(MANAGER);
    this.fillPile(DIRECTOR);
    // One box on the shelf for every 60 finished requests
    this.boxes = this.instanced(join([
      [box(0.66, 0.6, 0.62), 0, 0.3, 0, 0xd8c7ab], [box(0.68, 0.1, 0.64), 0, 0.62, 0, COLOR.green],
    ]), 42);
    const { dummy } = this;
    dummy.rotation.set(0, 0, 0);
    dummy.scale.setScalar(1);
    for (let i = 0; i < 42; i++) {
      const level = Math.floor(i / 14), spot = i % 14;
      dummy.position.set(SHELF[0] - 2.15 + (spot % 7) * 0.72, 0.17 + level, SHELF[1] + (spot < 7 ? 0.36 : -0.36));
      dummy.updateMatrix();
      this.boxes.setMatrixAt(i, dummy.matrix);
    }
    this.boxes.count = 0;
  }

  /** Work out where every paper in a pile lies. Later only the count changes. */
  fillPile(place) {
    const { mesh, columns, rows } = this.piles[place];
    const [x, z] = PILE[place], { dummy } = this;
    dummy.scale.setScalar(1);
    for (let i = 0; i < columns * rows * STACK; i++) {
      const stack = Math.floor(i / STACK);
      // Fill the middle rows first
      const order = Math.floor(stack / columns), row = (rows === 4 ? [1, 2, 0, 3] : [0, 1])[order];
      dummy.position.set(
        x + ((stack % columns) - (columns - 1) / 2) * 0.78 + (wobble(i) - 0.5) * 0.05,
        0.48 + (i % STACK) * SHEET,
        z + (row - (rows - 1) / 2) * 1.0 + (wobble(i + 9) - 0.5) * 0.05,
      );
      dummy.rotation.set(0, (wobble(i + 5) - 0.5) * 0.24, 0);
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);
    }
    mesh.instanceMatrix.needsUpdate = true;
  }

  buildRing() {
    this.ring = new THREE.Mesh(
      new THREE.RingGeometry(0.8, 1, 40).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ color: COLOR.orange, transparent: true, depthWrite: false }),
    );
    this.ring.position.set(SHELF[0], 0.05, SHELF[1] + 2.4);
    this.ring.visible = false;
    this.scene.add(this.ring);
  }

  /** `narrow` is another place for the label, used on a phone. */
  addLabel(name, wide, narrow = wide) {
    const element = document.createElement("div");
    element.className = "tag";
    this.holder.append(element);
    this.labels.set(name, { element, wide, narrow, text: "" });
    this.labelsMoved = true;
  }

  moveLabel(name, wide) {
    this.labels.get(name).wide = wide;
    this.labelsMoved = this.needsDraw = true;
  }

  setLabel(name, text, tone = "") {
    const label = this.labels.get(name);
    if (label.text === text && label.tone === tone) return;
    Object.assign(label, { text, tone });
    label.element.textContent = text;
    label.element.className = `tag ${tone}`;
    label.element.hidden = !text;
    this.needsDraw = true;
  }

  /** Set up the desks for a year with these settings. */
  prepare(settings) {
    this.managers.forEach((person, i) => {
      person.desk = i < settings.managers ? 1 : 0;
      person.shown = person.target = person.desk;
    });
    this.backup.desk = settings.backup_limit > 0 ? 1 : 0;
    this.backup.shown = this.backup.target = 0;
    this.director.shown = this.director.target = 1;
    this.lane.visible = settings.auto_share > 0;
    this.placeDesks();
    this.clear();
  }

  clear() {
    this.flying.length = 0;
    this.flight.count = 0;
    this.ringStart = null;
    this.ring.visible = false;
    for (const person of this.people) person.hop = -9;
    this.needsDraw = true;
  }

  setAttendance(managersIn) {
    managersIn.forEach((isIn, i) => { this.managers[i].target = isIn; });
    this.backup.target = this.backup.desk && !managersIn.some(Boolean) ? 1 : 0;
    this.needsDraw = true;
  }

  /** Send a paper on its way. Times are in workdays. */
  send(from, to, { sender = 0, large = 0, start, length }) {
    if (this.flying.length >= MAX_FLYING) return;
    const spot = (place) => {
      if (place === EMPLOYEE) { const p = this.people[sender]; return [p.x + 0.5, 1.1, p.z]; }
      if (place === MISTAKE || place === DONE) return [SHELF[0] + (wobble(start * 91) - 0.5) * 4, 1.2, SHELF[1] + 0.7];
      const [x, z] = PILE[place];
      return [x, 0.5 + Math.min(this.piles[place].count, STACK) * SHEET, z];
    };
    const instant = from === EMPLOYEE && to === DONE;
    this.flying.push({
      a: spot(from), b: spot(to), start, length: instant ? length * 1.7 : length, instant,
      size: large ? 1.45 : 1, color: from === MISTAKE ? COLOR.orange : instant ? COLOR.green : COLOR.paper,
      spin: wobble(start * 37) * 2 - 1,
    });
    if (from === EMPLOYEE) this.people[sender].hop = start;
  }

  flashMistake(day) { this.ringStart = day; }

  setPile(place, count) {
    const pile = this.piles[place];
    count = Math.max(0, Math.round(count));
    if (pile.count === count) return;
    pile.count = count;
    pile.mesh.count = Math.min(count, pile.columns * pile.rows * STACK);
    this.needsDraw = true;
  }

  setDone(count) {
    const boxes = Math.min(42, Math.ceil(count / 60));
    if (this.boxes.count !== boxes) { this.boxes.count = boxes; this.needsDraw = true; }
  }

  movePapers(day) {
    const { dummy, flight } = this, tint = (this.tint ??= new THREE.Color());
    let shown = 0;
    this.flying = this.flying.filter((paper) => day < paper.start + paper.length);
    for (const paper of this.flying) {
      const t = (day - paper.start) / paper.length;
      if (t < 0) continue;
      const { a, b } = paper, s = ease(t);
      let x = a[0] + (b[0] - a[0]) * s, z = a[2] + (b[2] - a[2]) * s;
      let y = a[1] + (b[1] - a[1]) * s + Math.sin(Math.PI * s) * 2;
      if (paper.instant) {
        // Out to the lane, through the gate, along the lane, and in to the shelf
        const out = clamp(t / 0.3), back = clamp((t - 0.72) / 0.28);
        x = a[0] + (b[0] - a[0]) * t;
        z = a[2] + (GATE[1] - a[2]) * ease(out) + (b[2] - GATE[1]) * ease(back);
        y = 1.1 + Math.sin(Math.PI * t) * 0.25;
      }
      dummy.position.set(x, y, z);
      dummy.rotation.set(Math.sin(t * 6) * 0.25, paper.spin * t * 3, Math.sin(t * 5) * 0.2);
      dummy.scale.setScalar(paper.size);
      dummy.updateMatrix();
      flight.setMatrixAt(shown, dummy.matrix);
      flight.setColorAt(shown++, tint.setHex(paper.color));
    }
    flight.count = shown;
    if (shown) flight.instanceMatrix.needsUpdate = flight.instanceColor.needsUpdate = true;
  }

  movePeople(day, seconds, still) {
    const { dummy } = this;
    this.people.forEach((person, i) => {
      const gap = person.target - person.shown;
      person.shown = still || Math.abs(gap) < 0.01 ? person.target : person.shown + gap * Math.min(1, seconds * 9);
      const hop = clamp((day - person.hop) / 0.22);
      const breath = still ? 0 : Math.sin(day * 5 + i * 1.7) * 0.012;
      dummy.position.set(person.x, breath + Math.sin(Math.PI * hop) * 0.2, person.z);
      dummy.rotation.set(0, person.turn + (still ? 0 : Math.sin(day * 2.1 + i) * 0.05), 0);
      dummy.scale.setScalar(Math.max(person.shown * PERSON, 1e-4));
      dummy.updateMatrix();
      for (const mesh of [this.bodies, this.skins, this.hairs]) mesh.setMatrixAt(i, dummy.matrix);
    });
    for (const mesh of [this.bodies, this.skins, this.hairs]) mesh.instanceMatrix.needsUpdate = true;
  }

  moveRing(day) {
    const t = this.ringStart === null ? 1 : (day - this.ringStart) / 0.8;
    this.ring.visible = t >= 0 && t < 1;
    if (!this.ring.visible) return;
    this.ring.scale.setScalar(0.6 + ease(t) * 2.2);
    this.ring.material.opacity = 0.9 * (1 - t);
  }

  resize() {
    const width = this.holder.clientWidth, height = this.holder.clientHeight;
    if (!width || !height) return;
    this.size = [width, height];
    // A narrow screen looks from the short end, so that the office stays large
    const narrow = width < height * 1.5;
    if (this.narrow !== narrow) {
      this.narrow = narrow;
      this.camera.position.setFromSphericalCoords(45, narrow ? 0.86 : 1.035, narrow ? 1.22 : 0.273).add(this.middle);
    }
    this.renderer.setPixelRatio(this.quality);
    this.renderer.setSize(width, height, false);
    // Zoom so that the whole floor fits
    this.camera.lookAt(this.middle);
    this.camera.updateMatrixWorld();
    const corner = new THREE.Vector3(), inverse = this.camera.matrixWorldInverse;
    let [left, right, low, high] = [0, 0, 0, 0];
    for (const [x, y, z] of FLOOR_CORNERS) {
      corner.set(x, y, z).applyMatrix4(inverse);
      left = Math.min(left, corner.x); right = Math.max(right, corner.x);
      low = Math.min(low, corner.y); high = Math.max(high, corner.y);
    }
    const unit = Math.max((right - left) / width, (high - low) / height) * 1.02;
    const cx = (left + right) / 2, cy = (low + high) / 2;
    Object.assign(this.camera, {
      left: cx - (width / 2) * unit, right: cx + (width / 2) * unit,
      top: cy + (height / 2) * unit, bottom: cy - (height / 2) * unit,
    });
    this.camera.updateProjectionMatrix();
    this.labelsMoved = this.needsDraw = true;
  }

  placeLabels() {
    const [width, height] = this.size, point = (this.point ??= new THREE.Vector3());
    for (const { element, wide, narrow } of this.labels.values()) {
      const [spotX, spotY, spotZ, side] = this.narrow ? narrow : wide;
      point.set(spotX, spotY, spotZ).project(this.camera);
      const x = ((point.x + 1) / 2) * width, y = ((1 - point.y) / 2) * height;
      element.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) translate(${SIDES[side]})`;
    }
    this.labelsMoved = false;
  }

  /** Lower the resolution if frames keep taking too long. */
  watchSpeed(milliseconds) {
    if (milliseconds > 250) return; // the tab was away, not slow
    this.times.push(milliseconds);
    if (this.times.length < 60) return;
    const typical = this.times.sort((a, b) => a - b)[30];
    this.times = [];
    this.typical = typical;
    if (typical > 24 && this.quality > 0.8) {
      this.quality = Math.max(0.8, this.quality - 0.3);
      this.resize();
    }
  }

  draw(day, seconds, { still = false } = {}) {
    this.movePapers(day);
    this.movePeople(day, seconds, still);
    this.moveRing(day);
    this.needsDraw = false;
    if (this.labelsMoved) this.placeLabels();
    this.renderer.render(this.scene, this.camera);
    this.frames++;
  }

  /** Numbers for checking the speed. */
  report() {
    const { calls, triangles } = this.renderer.info.render;
    return { frames: this.frames, typicalMs: this.typical, calls, triangles, quality: this.quality };
  }
}

export { DIRECTOR, DONE, EMPLOYEE, MANAGER, MISTAKE };
