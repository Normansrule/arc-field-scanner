// ARC Field Scanner: scroll-driven build sequence. The exported CAD model (../viewer/arc22.glb) assembles itself
// as the steps scroll past. three.js r186 and anime.js 5.1.0 are vendored in ../app/lib.
// glTF axes: +X toward the nose, +Y up, +Z toward the LEFT shell; the seam is Z = 0, so modules go into the
// left shell from -Z (the open seam side) and the right shell's speaker and amp ride with the right shell.
// Reduced motion: every step jumps straight to its end state; the text is complete without the model.
import * as THREE from "../app/lib/three/three.module.js";
import { GLTFLoader } from "../app/lib/three/addons/loaders/GLTFLoader.js";
import { animate, stagger, EASE, prefersReduced } from "../app/js/motion.js";

const reduce = prefersReduced();
const canvas = document.getElementById("scene");
const status = document.querySelector("[data-status]");
const hudN = document.querySelector("[data-hud-n]");
const hudBar = document.querySelector("[data-hud-bar]");
const items = [...document.querySelectorAll(".list li[data-step]")];

// which modules are in place after each step, and which ones the step itself adds
const ADDS = {
  parts: [], shells: [], display: ["display"], esp32: ["esp32", "breadboard"], camera: ["camera"],
  power: ["battery", "charger"], buttons: ["button", "scan_button"], audio: ["speaker", "amp"],
  wire: [], close: [], commission: [], scan: [], done: [],
};
const RIGHT_MODS = new Set(["speaker", "amp"]);
// camera poses (position, target) in metres around the model centre
const POSE = {
  wide: [[0.36, 0.18, 0.62], [0, 0, 0]],
  front: [[0.34, 0.16, 0.5], [0, 0, 0]],
  inside: [[0.12, 0.12, -0.62], [0, 0.0, 0.01]],
  insideHead: [[0.2, 0.2, -0.46], [0.02, 0.05, 0.01]],
  insideHandle: [[0.22, 0.02, -0.5], [0.03, -0.03, 0.01]],
  right: [[-0.1, 0.16, -0.62], [0.0, 0.03, -0.1]],
  top: [[0.1, 0.62, 0.18], [0, 0, 0]],
  nose: [[0.6, 0.08, 0.16], [0, 0, 0]],
};
// per step: right shell offset (m, along -Z), right shell opacity, parts spread (m, parts step only), pose
const STATE = {
  parts:      { right: 0.30, rOp: 0.0, lOp: 0.0, spread: 1, pose: "wide" },
  shells:     { right: 0.20, rOp: 1.0, lOp: 1.0, spread: 0, pose: "front" },
  display:    { right: 0.32, rOp: 0.0, lOp: 1.0, spread: 0, pose: "insideHead" },
  esp32:      { right: 0.32, rOp: 0.0, lOp: 1.0, spread: 0, pose: "insideHead" },
  camera:     { right: 0.32, rOp: 0.0, lOp: 1.0, spread: 0, pose: "insideHead" },
  power:      { right: 0.32, rOp: 0.0, lOp: 1.0, spread: 0, pose: "inside" },
  buttons:    { right: 0.32, rOp: 0.0, lOp: 1.0, spread: 0, pose: "inside" },
  audio:      { right: 0.18, rOp: 1.0, lOp: 0.35, spread: 0, pose: "right" },
  wire:       { right: 0.32, rOp: 0.0, lOp: 1.0, spread: 0, pose: "inside" },
  close:      { right: 0.0, rOp: 1.0, lOp: 1.0, spread: 0, pose: "front" },
  commission: { right: 0.0, rOp: 1.0, lOp: 1.0, spread: 0, pose: "top" },
  scan:       { right: 0.0, rOp: 1.0, lOp: 1.0, spread: 0, pose: "nose" },
  done:       { right: 0.0, rOp: 1.0, lOp: 1.0, spread: 0, pose: "front" },
};

// ---------- three.js scene ----------
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.toneMapping = THREE.AgXToneMapping;
renderer.toneMappingExposure = 1.15;
renderer.outputColorSpace = THREE.SRGBColorSpace;
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(30, 1, 0.01, 10);
scene.add(new THREE.HemisphereLight(0xdfeaf2, 0x0b2340, 0.9));
const key = new THREE.DirectionalLight(0xdcecff, 2.4); key.position.set(0.6, 0.8, 0.9); scene.add(key);
const fill = new THREE.DirectionalLight(0xfff8f0, 0.8); fill.position.set(-0.6, 0.3, -0.7); scene.add(fill);
const rim = new THREE.DirectionalLight(0x40d0ff, 2.0); rim.position.set(-0.7, 0.5, -0.8); scene.add(rim);

const L = [], R = [], MOD = {};
const view = { right: 0.3, rOp: 0, lOp: 0, spread: 1, cx: 0.34, cy: 0.16, cz: 0.5, tx: 0, ty: 0, tz: 0, glow: 0 };
const DIST = 1.3; // pull every pose back: the stage column is narrower than the landing viewer
let current = null, ready = false, highlight = [];

function material(o) {
  o.material = o.material.clone();
  o.material.transparent = true;
  o.material.side = THREE.DoubleSide;
  o.userData.home = o.position.clone();
}

new GLTFLoader().load("../viewer/arc22.glb", (gltf) => {
  const model = gltf.scene;
  const box = new THREE.Box3().setFromObject(model);
  const c = box.getCenter(new THREE.Vector3());
  model.position.sub(c);
  model.traverse((o) => {
    if (!o.isMesh) return;
    const n = o.name || o.parent?.name || "";
    material(o);
    if (n.startsWith("LEFT_")) L.push(o);
    else if (n.startsWith("RIGHT_")) R.push(o);
    else if (n.startsWith("MOD_")) {
      const m = n.slice(4);
      MOD[m] = { mesh: o, in: 0, k: Object.keys(MOD).length };
      o.material.emissive = new THREE.Color(0x3fd0ff);
      o.material.emissiveIntensity = 0;
    }
  });
  scene.add(model);
  status.hidden = true;
  ready = true;
  resize();
  go(current ?? "parts", true);
}, undefined, () => { status.textContent = "The 3D model could not load. Every step is written out on the right."; });

function apply() {
  for (const o of L) { o.material.opacity = view.lOp; o.visible = view.lOp > 0.01; }
  for (const o of R) {
    o.position.z = o.userData.home.z - view.right;
    o.material.opacity = view.rOp; o.visible = view.rOp > 0.01;
  }
  const names = Object.keys(MOD);
  names.forEach((name, i) => {
    const m = MOD[name], o = m.mesh, h = o.userData.home;
    const right = RIGHT_MODS.has(name);
    // a module not yet in place waits out on the seam side; "in" slides it home
    const away = (1 - m.in) * (right ? 0.12 : -0.16);
    // the parts step spreads everything into a loose ring in front of the camera
    // the parts step lays everything out on a centred 4 x 3 grid facing the camera
    const gx = ((i % 4) - 1.5) * 0.085, gy = (1 - Math.floor(i / 4)) * 0.075, sp = view.spread;
    o.position.set(h.x + (gx - h.x) * sp, h.y + (gy - h.y) * sp, (h.z + away - (right ? view.right : 0)) * (1 - sp));
    // right-shell parts are only seen with their shell (or in the parts spread)
    o.material.opacity = Math.min(1, m.in + view.spread) * (right ? Math.max(view.rOp, view.spread) : 1);
    o.visible = o.material.opacity > 0.01;
    o.material.emissiveIntensity = highlight.includes(name) ? view.glow : 0;
  });
  camera.position.set(view.tx + (view.cx - view.tx) * DIST, view.ty + (view.cy - view.ty) * DIST, view.tz + (view.cz - view.tz) * DIST);
  camera.lookAt(view.tx, view.ty, view.tz);
}

function targetIns(step) {
  const order = Object.keys(ADDS);
  const upto = order.slice(0, order.indexOf(step) + 1);
  const placed = new Set(upto.flatMap((s) => ADDS[s]));
  return Object.fromEntries(Object.keys(MOD).map((n) => [n, placed.has(n) ? 1 : 0]));
}

function go(step, instant = false) {
  current = step;
  const i = items.findIndex((li) => li.dataset.step === step);
  hudN.textContent = String(i + 1).padStart(2, "0");
  hudBar.style.transform = `scaleX(${(i + 1) / items.length})`;
  for (const li of items) li.classList.toggle("on", li.dataset.step === step);
  if (!ready) return;
  const s = STATE[step], [p, t] = POSE[s.pose];
  const goal = { right: s.right, rOp: s.rOp, lOp: s.lOp, spread: s.spread, cx: p[0], cy: p[1], cz: p[2], tx: t[0], ty: t[1], tz: t[2] };
  const ins = targetIns(step);
  highlight = ADDS[step];
  if (instant || reduce) {
    Object.assign(view, goal, { glow: 0 });
    for (const [n, v] of Object.entries(ins)) MOD[n].in = v;
    apply(); render();
    return;
  }
  animate(view, { ...goal, duration: 1300, ease: "inOutQuart", onUpdate: apply });
  // modules that arrive in this step slide in one after the other, then glow once
  Object.keys(ins).filter((n) => ins[n] !== MOD[n].in).forEach((n, k) =>
    animate(MOD[n], { in: ins[n], duration: 1100, delay: 350 + k * 220, ease: EASE, onUpdate: apply }));
  if (highlight.length) animate(view, { glow: [0, 0.9, 0], duration: 1600, delay: 900, ease: "inOutSine", onUpdate: apply });
}

// ---------- scroll: the step nearest the middle of the screen drives the model ----------
const io = new IntersectionObserver((entries) => {
  for (const e of entries) if (e.isIntersecting && e.target.dataset.step !== current) go(e.target.dataset.step);
}, { rootMargin: "-45% 0px -45% 0px", threshold: 0 });
for (const li of items) io.observe(li);

// text arrives with a soft rise (skipped with reduced motion)
if (!reduce) {
  animate(document.querySelectorAll(".intro > *"), { opacity: [0, 1], translateY: [20, 0], duration: 900, delay: stagger(90, { start: 150 }), ease: EASE });
  const ro = new IntersectionObserver((entries) => {
    for (const e of entries) if (e.isIntersecting) {
      ro.unobserve(e.target);
      animate(e.target.children, { opacity: [0, 1], translateY: [24, 0], duration: 800, delay: stagger(80), ease: EASE });
    }
  }, { rootMargin: "0px 0px -15% 0px" });
  for (const li of items) ro.observe(li);
}

// ---------- render ----------
function resize() {
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w || !h) return;
  const pr = renderer.getPixelRatio();
  if (canvas.width !== Math.round(w * pr) || canvas.height !== Math.round(h * pr)) {
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
}
function render() { resize(); renderer.render(scene, camera); }
let t0 = performance.now();
renderer.setAnimationLoop((now) => {
  if (!ready) return;
  // a very slow idle drift on the closed scanner keeps the stage alive; none with reduced motion
  if (!reduce && (current === "done" || current === "close")) {
    const a = (now - t0) * 0.00012;
    camera.position.applyAxisAngle(new THREE.Vector3(0, 1, 0), Math.sin(a) * 0.0008);
    camera.lookAt(view.tx, view.ty, view.tz);
  }
  render();
});
window.addEventListener("resize", render);
