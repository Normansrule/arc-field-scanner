// ARC Field Scanner: interactive scan demo (three.js r186, vendored in ../app/lib/three).
// A browser simulation of the planned flow: capture -> on-device detection -> boxes -> Wikipedia intro.
// The scanner is the exported CAD model (../viewer/arc22.glb). glTF axes: +X toward the nose, +Y up,
// +Z toward the LEFT shell. The 480 x 320 display lies glass-up on the head; it is read from behind,
// so "up" on the screen points at the nose.
import * as THREE from "../app/lib/three/three.module.js";
import { OrbitControls } from "../app/lib/three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "../app/lib/three/addons/loaders/GLTFLoader.js";
import { animate, stagger, EASE, prefersReduced } from "../app/js/motion.js";

const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
// ?capture: a stepped clock so the README GIF can be recorded frame by frame (window.arcStep(ms))
const CAPTURE = new URLSearchParams(location.search).has("capture");
let virtualNow = 0;
const clockNow = () => (CAPTURE ? virtualNow : performance.now());
const $ = (s) => document.querySelector(s);
const canvas = $("#scene");
const status = $("[data-status]");
const live = $("[data-live]");

// ---------- geometry of the device (metres, from the export) ----------
const SCREEN = { x: 0.1294, y: 0.2392, z: 0, len: 0.0790, wid: 0.0545 }; // the part of the 4" panel the touch window shows
const LENS = new THREE.Vector3(0.2265, 0.190, 0);
const TARGET_X = 0.47;

// ---------- renderer, scene, camera ----------
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: false });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.toneMapping = THREE.AgXToneMapping;
renderer.toneMappingExposure = 1.2;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
scene.fog = new THREE.Fog(0x062848, 0.9, 2.6);
const camera = new THREE.PerspectiveCamera(32, 1, 0.005, 10);

scene.add(new THREE.HemisphereLight(0xdfeaf2, 0x0b2340, 0.95));
const key = new THREE.DirectionalLight(0xdcecff, 2.4); key.position.set(0.4, 0.9, 0.8); scene.add(key);
const fill = new THREE.DirectionalLight(0xfff6ec, 0.55); fill.position.set(-0.7, 0.3, 0.4); scene.add(fill);
const rim = new THREE.DirectionalLight(0x40d0ff, 2.0); rim.position.set(-0.6, 0.5, -0.9); scene.add(rim);

const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.minDistance = 0.12;
controls.maxDistance = 1.8;
controls.autoRotateSpeed = 0.6;

const VIEWS = {
  shoulder: { pos: [-0.27, 0.5, 0.36], target: [0.25, 0.15, 0] },
  side: { pos: [0.27, 0.17, 1.12], target: [0.27, 0.13, 0] },
  front: { pos: [0.56, 0.31, 0.66], target: [0.2, 0.14, 0] },
  screen: { pos: [-0.005, 0.445, 0.0005], target: [0.131, 0.238, 0] },
  hero: { pos: [-0.075, 0.36, 0.13], target: [0.24, 0.2, -0.005] }, // ?view=hero: the teaser still
  close: { pos: [0.005, 0.335, 0.088], target: [0.215, 0.205, -0.004] }, // ?view=close: the README GIF
};
let flight = null, currentView = "shoulder";
function goView(name, instant = reduce) {
  const v = VIEWS[name];
  currentView = name;
  const to = { pos: new THREE.Vector3(...v.pos), target: new THREE.Vector3(...v.target) };
  // narrow (portrait) stages need the camera further back to keep scanner and object in frame
  if (camera.aspect < 1 && name !== "screen") to.pos.sub(to.target).multiplyScalar(Math.min(2.1, 1.15 / camera.aspect)).add(to.target);
  for (const b of document.querySelectorAll("[data-view]")) b.setAttribute("aria-pressed", String(b.dataset.view === name));
  if (instant) { camera.position.copy(to.pos); controls.target.copy(to.target); flight = null; return; }
  flight = { from: { pos: camera.position.clone(), target: controls.target.clone() }, to, t0: clockNow(), dur: 1100 };
}
goView("shoulder", true);

// ---------- soft floor shadows, drifting particles ----------
function radialTexture(inner, outer) {
  const c = document.createElement("canvas"); c.width = c.height = 128;
  const g = c.getContext("2d"), grd = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  grd.addColorStop(0, inner); grd.addColorStop(1, outer);
  g.fillStyle = grd; g.fillRect(0, 0, 128, 128);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
const shadowTex = radialTexture("rgba(0,8,20,0.55)", "rgba(0,8,20,0)");
function shadow(x, z, sx, sz) {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false }));
  m.rotation.x = -Math.PI / 2; m.position.set(x, 0.001, z); m.scale.set(sx, sz, 1); scene.add(m);
}
shadow(0.11, 0, 0.34, 0.16);
shadow(TARGET_X, 0, 0.22, 0.22);

const N = 420;
const dust = new THREE.BufferGeometry();
const dpos = new Float32Array(N * 3);
for (let i = 0; i < N; i++) { dpos[i * 3] = -0.6 + Math.random() * 1.8; dpos[i * 3 + 1] = Math.random() * 0.9; dpos[i * 3 + 2] = -0.8 + Math.random() * 1.6; }
dust.setAttribute("position", new THREE.BufferAttribute(dpos, 3));
const dustPts = new THREE.Points(dust, new THREE.PointsMaterial({ color: 0x9fe6ff, size: 0.0022, transparent: true, opacity: 0.55, depthWrite: false, blending: THREE.AdditiveBlending }));
scene.add(dustPts);

// ---------- the pedestal and three COCO objects (simple procedural stand-ins) ----------
const pedestal = new THREE.Mesh(new THREE.CylinderGeometry(0.075, 0.09, 0.115, 64), new THREE.MeshStandardMaterial({ color: 0x2b2f33, roughness: 0.65, metalness: 0.1 }));
pedestal.position.set(TARGET_X, 0.0575, 0); scene.add(pedestal);
const ring = new THREE.Mesh(new THREE.TorusGeometry(0.0752, 0.0012, 8, 96), new THREE.MeshBasicMaterial({ color: 0x3fd0ff }));
ring.rotation.x = Math.PI / 2; ring.position.set(TARGET_X, 0.1152, 0); scene.add(ring);
const TOP = 0.115;

function lathe(points, color, opts = {}) {
  const g = new THREE.LatheGeometry(points.map(([r, y]) => new THREE.Vector2(r, y)), 72);
  return new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color, roughness: 0.35, metalness: 0.0, side: THREE.DoubleSide, ...opts }));
}
function makeCup() {
  const g = new THREE.Group();
  const body = lathe([[0, 0], [0.028, 0], [0.031, 0.004], [0.036, 0.075], [0.0345, 0.075], [0.03, 0.006], [0, 0.006]], 0xe9e2d6, { roughness: 0.25 });
  const coffee = new THREE.Mesh(new THREE.CircleGeometry(0.0335, 48), new THREE.MeshStandardMaterial({ color: 0x3b2416, roughness: 0.2 }));
  coffee.rotation.x = -Math.PI / 2; coffee.position.y = 0.062;
  const handle = new THREE.Mesh(new THREE.TorusGeometry(0.019, 0.0045, 16, 48, Math.PI * 1.25), body.material);
  handle.position.set(0, 0.04, -0.036); handle.rotation.set(0, Math.PI / 2, -Math.PI * 0.62);
  g.add(body, coffee, handle); return g;
}
function makeBottle() {
  const g = new THREE.Group();
  const glass = lathe([[0, 0], [0.026, 0], [0.028, 0.004], [0.028, 0.1], [0.024, 0.118], [0.011, 0.135], [0.0105, 0.152], [0, 0.152]], 0x3fae7a,
    { transparent: true, opacity: 0.78, roughness: 0.08 });
  const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.0115, 0.0115, 0.012, 32), new THREE.MeshStandardMaterial({ color: 0xf2f4f5, roughness: 0.4 }));
  cap.position.y = 0.157;
  const label = new THREE.Mesh(new THREE.CylinderGeometry(0.0284, 0.0284, 0.04, 64, 1, true), new THREE.MeshStandardMaterial({ color: 0xf0e6c8, roughness: 0.6 }));
  label.position.y = 0.055;
  g.add(glass, cap, label); return g;
}
function makePlant() {
  const g = new THREE.Group();
  const pot = lathe([[0, 0], [0.03, 0], [0.042, 0.065], [0.046, 0.068], [0.046, 0.074], [0.04, 0.074], [0.04, 0.066], [0, 0.066]], 0xb8643e, { roughness: 0.8 });
  const soil = new THREE.Mesh(new THREE.CircleGeometry(0.04, 40), new THREE.MeshStandardMaterial({ color: 0x2c1d14, roughness: 1 }));
  soil.rotation.x = -Math.PI / 2; soil.position.y = 0.068;
  const leafMat = new THREE.MeshStandardMaterial({ color: 0x2f8f4e, roughness: 0.55, side: THREE.DoubleSide });
  const leafGeo = new THREE.SphereGeometry(1, 24, 12); leafGeo.scale(0.012, 0.05, 0.004); leafGeo.translate(0, 0.05, 0);
  for (let i = 0; i < 11; i++) {
    const l = new THREE.Mesh(leafGeo, leafMat);
    const a = i * 2.4, tilt = 0.25 + (i % 4) * 0.16;
    l.position.y = 0.066; l.rotation.set(Math.sin(a) * tilt, a, Math.cos(a) * tilt); l.scale.setScalar(0.8 + (i % 3) * 0.18);
    g.add(l);
  }
  g.add(pot, soil); return g;
}
const OBJECTS = {
  cup: { make: makeCup, conf: 0.87, text: "A cup is a small open container for drinking, usually with a handle. Cups are made of ceramic, glass, metal, paper or plastic." },
  bottle: { make: makeBottle, conf: 0.81, text: "A bottle is a container with a narrow neck for storing and pouring liquids. It is made of glass, plastic or metal and closed with a cap or cork." },
  "potted plant": { make: makePlant, conf: 0.78, text: "A potted plant grows in a container instead of the ground. People keep them indoors or outside for decoration, food or study." },
};
let targetName = "cup";
let target = null;
function setTarget(name) {
  if (target) scene.remove(target);
  targetName = name;
  target = OBJECTS[name].make();
  target.position.set(TARGET_X, TOP, 0);
  target.rotation.y = name === "cup" ? -0.5 : 0.3;
  target.traverse((o) => { if (o.isMesh) o.layers.enable(1); });
  scene.add(target);
  boxHelper.visible = false;
  resetScan();
}

// ---------- the camera's view cone (what the OV2640 sees) ----------
const lensCam = new THREE.PerspectiveCamera(46, 4 / 3, 0.01, 3);
lensCam.position.copy(LENS); lensCam.lookAt(LENS.clone().add(new THREE.Vector3(1, -0.06, 0)));
lensCam.layers.enable(1);
const cone = new THREE.Group();
{
  const L = TARGET_X - LENS.x + 0.06, hh = L * Math.tan(THREE.MathUtils.degToRad(23)), hw = hh * 4 / 3;
  const g = new THREE.ConeGeometry(1, 1, 4, 1, true);
  g.rotateY(Math.PI / 4); g.rotateZ(Math.PI / 2); g.translate(0.5, 0, 0);
  g.scale(L, hh / Math.SQRT1_2, hw / Math.SQRT1_2);
  const fillMat = new THREE.MeshBasicMaterial({ color: 0x3fd0ff, transparent: true, opacity: 0.045, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending, fog: false });
  const edgeMat = new THREE.LineBasicMaterial({ color: 0x3fd0ff, transparent: true, opacity: 0.35, depthWrite: false, fog: false });
  cone.add(new THREE.Mesh(g, fillMat), new THREE.LineSegments(new THREE.EdgesGeometry(g), edgeMat));
  cone.position.copy(LENS);
  cone.quaternion.copy(lensCam.quaternion).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.PI / 2));
  cone.userData = { fillMat, edgeMat };
}
scene.add(cone);
const sweep = new THREE.Mesh(new THREE.PlaneGeometry(0.2, 0.0016), new THREE.MeshBasicMaterial({ color: 0x9fe6ff, transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, fog: false }));
sweep.rotation.y = Math.PI / 2; sweep.position.set(TARGET_X, 0.2, 0); scene.add(sweep);
const boxHelper = new THREE.Box3Helper(new THREE.Box3(), 0x3fd0ff); boxHelper.visible = false; scene.add(boxHelper);

// ---------- the screen: live camera feed + UI drawn on a canvas ----------
const rt = new THREE.WebGLRenderTarget(320, 240, { samples: 4 });
const screen = new THREE.Group();
screen.position.set(SCREEN.x, SCREEN.y, SCREEN.z);
screen.quaternion.setFromAxisAngle(new THREE.Vector3(0, 1, 0), -Math.PI / 2).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), -Math.PI / 2));
const SW = SCREEN.wid, SH = SCREEN.len; // local x = across (world +Z), local y = toward the nose (world +X)
const FEED = { top: 40, h: 240 }; // UI pixels (320 x 480 portrait)
const feed = new THREE.Mesh(new THREE.PlaneGeometry(SW, SW * 0.75), new THREE.MeshBasicMaterial({ map: rt.texture }));
feed.position.set(0, (0.5 - (FEED.top + FEED.h / 2) / 480) * SH, 0.0002);
const ui = document.createElement("canvas"); ui.width = 640; ui.height = 960;
const uiTex = new THREE.CanvasTexture(ui); uiTex.colorSpace = THREE.SRGBColorSpace; uiTex.anisotropy = 8;
const uiPlane = new THREE.Mesh(new THREE.PlaneGeometry(SW, SH), new THREE.MeshBasicMaterial({ map: uiTex, transparent: true, toneMapped: false }));
uiPlane.position.z = 0.0004;
screen.add(feed, uiPlane);
scene.add(screen);

const C = { navy: "#04101e", grid: "#0a2238", cyan: "#3fd0ff", ink: "#ebf8ff", dim: "#8fb9d4", warn: "#ffd27a" };
const ctx = ui.getContext("2d");
function wrap(text, x, y, maxW, lh) {
  let line = "", yy = y;
  for (const w of text.split(" ")) {
    const t = line ? line + " " + w : w;
    if (ctx.measureText(t).width > maxW && line) { ctx.fillText(line, x, yy); line = w; yy += lh; } else line = t;
  }
  ctx.fillText(line, x, yy);
}
function drawUI(now) {
  const s = scan, p = s.phase;
  ctx.setTransform(2, 0, 0, 2, 0, 0);
  ctx.clearRect(0, 0, 320, 480);
  ctx.fillStyle = C.navy; ctx.fillRect(0, 0, 320, 480);
  ctx.strokeStyle = C.grid; ctx.lineWidth = 0.5;
  for (let x = 16; x < 320; x += 16) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 480); ctx.stroke(); }
  for (let y = 16; y < 480; y += 16) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(320, y); ctx.stroke(); }
  // header
  ctx.fillStyle = "#071c34"; ctx.fillRect(0, 0, 320, 34);
  ctx.font = '700 13px "Chakra Petch", sans-serif'; ctx.fillStyle = C.dim; ctx.textBaseline = "middle"; ctx.textAlign = "left";
  ctx.fillText("FIELD SURVEY", 10, 18);
  ctx.textAlign = "right"; ctx.font = '600 10px "Chakra Petch", sans-serif';
  ctx.fillStyle = p === "detect" || p === "capture" ? C.dim : C.ink;
  ctx.fillText(p === "read" ? "WI-FI ON" : "WI-FI OFF", 272, 18);
  ctx.strokeStyle = C.ink; ctx.lineWidth = 1.2; ctx.strokeRect(280, 12, 26, 12); ctx.fillStyle = C.ink; ctx.fillRect(306, 15.5, 2.5, 5);
  ctx.fillStyle = C.cyan; ctx.fillRect(282.5, 14.5, 17, 7);
  // camera window: transparent so the live feed underneath shows
  ctx.clearRect(0, FEED.top, 320, FEED.h);
  if (p === "capture") { ctx.fillStyle = `rgba(255,255,255,${0.75 * (1 - s.k)})`; ctx.fillRect(0, FEED.top, 320, FEED.h); }
  if (p === "detect") {
    ctx.fillStyle = "rgba(4,16,30,.45)"; ctx.fillRect(0, FEED.top, 320, FEED.h);
    const y = FEED.top + ((s.k * 2.2) % 1) * FEED.h;
    const g = ctx.createLinearGradient(0, y - 26, 0, y); g.addColorStop(0, "rgba(63,208,255,0)"); g.addColorStop(1, "rgba(63,208,255,.35)");
    ctx.fillStyle = g; ctx.fillRect(0, y - 26, 320, 26); ctx.fillStyle = C.cyan; ctx.fillRect(0, y - 1, 320, 2);
  }
  // corner marks of the frame
  ctx.strokeStyle = "rgba(235,248,255,.7)"; ctx.lineWidth = 2;
  for (const [x, y, dx, dy] of [[6, FEED.top + 6, 1, 1], [314, FEED.top + 6, -1, 1], [6, FEED.top + FEED.h - 6, 1, -1], [314, FEED.top + FEED.h - 6, -1, -1]]) {
    ctx.beginPath(); ctx.moveTo(x + dx * 16, y); ctx.lineTo(x, y); ctx.lineTo(x, y + dy * 16); ctx.stroke();
  }
  if ((p === "boxes" || p === "read") && s.box) {
    const b = s.box, a = p === "boxes" ? Math.min(1, s.k * 3) : 1;
    ctx.globalAlpha = a; ctx.strokeStyle = C.cyan; ctx.lineWidth = 2.5; ctx.strokeRect(b.x, b.y, b.w, b.h);
    const tag = `${targetName} ${OBJECTS[targetName].conf.toFixed(2)}`;
    ctx.font = '700 12px "Chakra Petch", sans-serif'; ctx.textAlign = "left";
    const tw = ctx.measureText(tag).width + 12, ty = b.y > FEED.top + 20 ? b.y - 18 : b.y + 2;
    ctx.fillStyle = C.cyan; ctx.fillRect(b.x - 1.25, ty, tw, 17); ctx.fillStyle = C.navy; ctx.fillText(tag, b.x + 5, ty + 9);
    ctx.globalAlpha = 1;
  }
  // readout
  ctx.textAlign = "left"; ctx.textBaseline = "alphabetic";
  const Y = FEED.top + FEED.h + 12;
  if (p === "read") {
    ctx.fillStyle = "#071c34"; ctx.fillRect(8, Y - 2, 304, 146);
    ctx.font = '600 9px "Chakra Petch", sans-serif'; ctx.fillStyle = C.dim; ctx.fillText("WIKIPEDIA INTRO  ·  DEMO TEXT", 16, Y + 14);
    ctx.font = '700 20px "Chakra Petch", sans-serif'; ctx.fillStyle = C.ink; ctx.fillText(targetName[0].toUpperCase() + targetName.slice(1), 16, Y + 38);
    ctx.font = '400 11.5px "Atkinson Hyperlegible", sans-serif'; ctx.fillStyle = "#cfe6f5";
    wrap(OBJECTS[targetName].text, 16, Y + 58, 288, 15);
  } else {
    ctx.font = '600 10px "Chakra Petch", sans-serif'; ctx.fillStyle = C.dim;
    ctx.fillText(p === "boxes" ? "FOUND  1 OBJECT" : "STATUS", 14, Y + 12);
    ctx.font = '700 30px "Chakra Petch", sans-serif'; ctx.fillStyle = C.ink;
    const big = { idle: "READY", capture: "CAPTURE", detect: "DETECTING", boxes: targetName.toUpperCase() }[p];
    ctx.fillText(big, 14, Y + 46);
    ctx.font = '400 11px "Atkinson Hyperlegible", sans-serif'; ctx.fillStyle = "#cfe6f5";
    const sub = {
      idle: "Aim, then HOLD the side button to scan.",
      capture: "One still, 320 x 240 JPEG.",
      detect: "On the ESP32-S3. Wi-Fi off. Hold still.",
      boxes: `COCO class · confidence ${OBJECTS[targetName].conf.toFixed(2)} (demo)`,
    }[p];
    ctx.fillText(sub, 14, Y + 66);
    const prog = p === "capture" ? s.k * 0.08 : p === "detect" ? 0.08 + s.k * 0.92 : p === "boxes" ? 1 : 0;
    ctx.strokeStyle = C.cyan; ctx.lineWidth = 1.5; ctx.strokeRect(14, Y + 82, 292, 12);
    ctx.fillStyle = C.cyan; ctx.fillRect(16.5, Y + 84.5, 287 * prog, 7);
    ctx.font = '600 10px "Chakra Petch", sans-serif'; ctx.fillStyle = C.dim;
    ctx.fillText(p === "boxes" ? "TAP THE BOX TO READ ABOUT IT" : "LOCAL DETECTION  ·  80 COCO TYPES", 14, Y + 116);
  }
  // buttons
  const labels = ["MUTE", "DIM", "LEARN"], bw = 92;
  for (let i = 0; i < 3; i++) {
    const x = 10 + i * (bw + 9), y = 438;
    ctx.beginPath(); ctx.roundRect(x, y, bw, 32, 8);
    ctx.fillStyle = i === 0 && (p === "capture" || p === "detect") ? "#0f5a86" : "rgba(10,52,84,.6)"; ctx.fill();
    ctx.strokeStyle = C.cyan; ctx.lineWidth = 1.5; ctx.stroke();
    ctx.font = '700 13px "Chakra Petch", sans-serif'; ctx.fillStyle = C.ink; ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillText(labels[i], x + bw / 2, y + 16.5);
  }
  ctx.textAlign = "left"; ctx.textBaseline = "alphabetic";
  uiTex.needsUpdate = true;
  void now;
}

// ---------- the scan timeline ----------
const T = { capture: 700, detect: reduce ? 0 : 3600 };
const scan = { phase: "idle", t0: 0, k: 0, box: null };
const scanBtn = $("[data-scan]"), readBtn = $("[data-read]");
function steps(on, done = []) {
  for (const li of document.querySelectorAll(".steps li")) {
    const was = li.classList.contains("on");
    li.classList.toggle("on", li.dataset.step === on);
    li.classList.toggle("done", done.includes(li.dataset.step));
    // the step that just started slides in a little (anime.js); nothing moves with reduced motion
    if (!was && li.dataset.step === on && !prefersReduced())
      animate(li, { translateX: [-10, 0], opacity: [0.4, 1], duration: 520, ease: EASE });
  }
}
// the panel arrives once, block by block
if (!prefersReduced())
  animate(document.querySelectorAll(".panel > *"), { opacity: [0, 1], translateY: [18, 0], duration: 800, delay: stagger(70, { start: 150 }), ease: EASE });
function say(t) { live.textContent = t; }
// ---------- sound: the same synth voices as firmware/main/audio.cpp, in Web Audio ----------
let actx = null, soundOn = true, loop = null;
function ac() {
  if (!soundOn) return null;
  if (!actx) { try { actx = new AudioContext(); } catch { return null; } }
  if (actx.state === "suspended") actx.resume();
  return actx;
}
const SFX = {
  start: [[300, 1200, 220, "sine", 0.8], [1200, 1200, 50, "triangle", 0.5]],
  found: [[880, 880, 90, "sine", 0.8], [1175, 1175, 90, "sine", 0.8], [1568, 1568, 240, "sine", 0.85]],
  abort: [[900, 180, 280, "sine", 0.7]],
  tap: [[1800, 1600, 22, "sine", 0.45]],
};
function sfx(name) {
  const a = ac(); if (!a) return;
  let t = a.currentTime + 0.01;
  for (const [f0, f1, ms, type, vol] of SFX[name]) {
    const o = a.createOscillator(), g = a.createGain(), d = ms / 1000;
    o.type = type; o.frequency.setValueAtTime(f0, t); o.frequency.linearRampToValueAtTime(f1, t + d);
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(0.18 * vol, t + 0.004);
    g.gain.setValueAtTime(0.18 * vol, t + Math.max(0.005, d - 0.012)); g.gain.linearRampToValueAtTime(0, t + d);
    o.connect(g).connect(a.destination); o.start(t); o.stop(t + d + 0.02); t += d;
  }
}
function scanLoop(on) {
  const a = ac();
  if (!on || !a) { if (loop) { const l = loop; loop = null; l.g.gain.setTargetAtTime(0, l.a.currentTime, 0.02); setTimeout(() => { clearInterval(l.iv); l.hum.stop(); }, 200); } return; }
  if (loop) return;
  const g = a.createGain(); g.gain.value = 0; g.connect(a.destination);
  const hum = a.createOscillator(); hum.type = "triangle"; hum.frequency.value = 96;
  const hg = a.createGain(); hg.gain.value = 0.05; hum.connect(hg).connect(g); hum.start();
  g.gain.setTargetAtTime(1, a.currentTime, 0.02);
  const ping = () => {
    const o = a.createOscillator(), pg = a.createGain(), t = a.currentTime;
    o.frequency.value = 900 + 700 * Math.min(1, scan.k || 0);
    pg.gain.setValueAtTime(0.0001, t); pg.gain.linearRampToValueAtTime(0.12, t + 0.003); pg.gain.exponentialRampToValueAtTime(0.0001, t + 0.35);
    o.connect(pg).connect(g); o.start(t); o.stop(t + 0.4);
  };
  ping();
  loop = { a, g, hum, iv: setInterval(ping, 700) };
}

let held = false, latch = false;
function press() {
  if (held) return;
  held = true; scanBtn.setAttribute("aria-pressed", "true");
  if (scan.phase === "capture" || scan.phase === "detect") return;
  startScan();
}
function release() {
  if (!held || latch) return;
  held = false; scanBtn.setAttribute("aria-pressed", "false");
  scanLoop(false);
  if (scan.phase === "capture" || scan.phase === "detect") {
    resetScan(); sfx("abort");
    say("Released before the result, so the scan stopped. Hold SCAN until the chime.");
  }
}

function resetScan() {
  scan.phase = "idle"; scan.box = null; scan.k = 0;
  scanBtn.removeAttribute("aria-busy"); scanBtn.disabled = false; readBtn.disabled = true;
  boxHelper.visible = false; steps(null);
}
function startScan() {
  if (scan.phase === "capture" || scan.phase === "detect") return;
  scan.phase = "capture"; scan.t0 = clockNow(); scan.box = null; boxHelper.visible = false;
  scanBtn.setAttribute("aria-busy", "true"); readBtn.disabled = true;
  steps("capture"); say("Scanning while you hold. Capturing one photo…");
  sfx("start"); scanLoop(true);
}
function projectBox() {
  const b = new THREE.Box3().setFromObject(target);
  let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  for (let i = 0; i < 8; i++) {
    const v = new THREE.Vector3(i & 1 ? b.max.x : b.min.x, i & 2 ? b.max.y : b.min.y, i & 4 ? b.max.z : b.min.z).project(lensCam);
    const u = (v.x * 0.5 + 0.5) * 320, w = FEED.top + (1 - (v.y * 0.5 + 0.5)) * FEED.h;
    x0 = Math.min(x0, u); x1 = Math.max(x1, u); y0 = Math.min(y0, w); y1 = Math.max(y1, w);
  }
  const pad = 6;
  boxHelper.box.copy(b.expandByScalar(0.006)); boxHelper.visible = true;
  return { x: Math.max(4, x0 - pad), y: Math.max(FEED.top + 4, y0 - pad), w: Math.min(312, x1 + pad) - Math.max(4, x0 - pad), h: Math.min(FEED.top + FEED.h - 4, y1 + pad) - Math.max(FEED.top + 4, y0 - pad) };
}
function tick(now) {
  const el = now - scan.t0;
  if (scan.phase === "capture") {
    scan.k = Math.min(1, el / T.capture);
    if (el >= T.capture) { scan.phase = "detect"; scan.t0 = now; steps("detect", ["capture"]); say("Detecting on the device. Wi-Fi is off while the model runs."); }
  } else if (scan.phase === "detect") {
    scan.k = T.detect ? Math.min(1, el / T.detect) : 1;
    if (el >= T.detect) {
      scan.phase = "boxes"; scan.t0 = now; scan.box = projectBox();
      steps("boxes", ["capture", "detect"]); scanBtn.removeAttribute("aria-busy"); readBtn.disabled = false;
      scanLoop(false); sfx("found");
      if (latch) { held = false; scanBtn.setAttribute("aria-pressed", "false"); }
      say(`Found: ${targetName}, confidence ${OBJECTS[targetName].conf.toFixed(2)} (illustrative). Press Read about it.`);
    }
  } else if (scan.phase === "boxes") scan.k = Math.min(1, el / 400);
  // beam and sweep
  const active = scan.phase === "capture" || scan.phase === "detect";
  const { fillMat, edgeMat } = cone.userData;
  const base = beamOn ? 1 : 0;
  const pulse = reduce ? 1 : 1 + 0.35 * Math.sin(now / 160);
  fillMat.opacity = base * (active ? 0.09 * pulse : 0.04);
  edgeMat.opacity = base * (active ? 0.7 : 0.3);
  if (scan.phase === "detect" && !reduce && beamOn) {
    sweep.material.opacity = 0.85; sweep.position.y = TOP + 0.17 - ((scan.k * 2.2) % 1) * 0.17;
  } else sweep.material.opacity = 0;
}
function read() {
  if (scan.phase !== "boxes" && scan.phase !== "read") return;
  scan.phase = "read"; scan.t0 = clockNow();
  steps("read", ["capture", "detect", "boxes"]);
  say(`Reading about ${targetName}. On the device this panel shows the Wikipedia intro; the text here is written for this demo.`);
}

// ---------- the model ----------
const groups = { LEFT: [], RIGHT: [], MOD: [], CYAN: [] };
new GLTFLoader().load("../viewer/arc22.glb", (gltf) => {
  gltf.scene.traverse((o) => {
    if (!o.isMesh) return;
    o.material.side = THREE.DoubleSide;
    const n = o.name || o.parent?.name || "";
    if (n.startsWith("LEFT_")) groups.LEFT.push(o);
    else if (n.startsWith("RIGHT_")) groups.RIGHT.push(o);
    else if (n.startsWith("MOD_")) { groups.MOD.push(o); o.visible = false; }
    if (n.endsWith("_CYAN")) { groups.CYAN.push(o); o.material.emissiveIntensity = 1.8; }
    o.userData.home = o.position.clone();
  });
  scene.add(gltf.scene);
  status.hidden = true;
  document.body.classList.add("is-ready");
}, undefined, () => { status.textContent = "The 3D model could not load. Try the renders on the home page."; });

function setExplode(t) {
  const d = 0.085 * t;
  for (const o of groups.LEFT) o.position.z = o.userData.home.z + d;
  for (const o of groups.RIGHT) o.position.z = o.userData.home.z - d * 1.15;
  for (const o of groups.MOD) o.visible = t > 0.02;
}

// ---------- controls ----------
let beamOn = true;
// hold to scan: pointer, or Space / Enter held on the button, or S held anywhere
scanBtn.addEventListener("pointerdown", (e) => { e.preventDefault(); scanBtn.setPointerCapture?.(e.pointerId); press(); });
for (const ev of ["pointerup", "pointercancel", "lostpointercapture"]) scanBtn.addEventListener(ev, release);
scanBtn.addEventListener("keydown", (e) => { if (e.key === " " || e.key === "Enter") { e.preventDefault(); if (!e.repeat) press(); } });
scanBtn.addEventListener("keyup", (e) => { if (e.key === " " || e.key === "Enter") { e.preventDefault(); release(); } });
scanBtn.addEventListener("click", (e) => e.preventDefault());
scanBtn.addEventListener("contextmenu", (e) => e.preventDefault());
$("[data-latch]")?.addEventListener("change", (e) => { latch = e.target.checked; if (!latch && held) release(); });
$("[data-sound]")?.addEventListener("change", (e) => { soundOn = e.target.checked; if (!soundOn) scanLoop(false); });
readBtn.addEventListener("click", read);
for (const r of document.querySelectorAll('input[name="target"]')) r.addEventListener("change", (e) => { setTarget(e.target.value); say(`Pointing at a ${e.target.value}. Press and hold SCAN.`); });
for (const b of document.querySelectorAll("[data-view]")) b.addEventListener("click", () => goView(b.dataset.view));
$("[data-explode]").addEventListener("input", (e) => setExplode(e.target.valueAsNumber));
$("[data-beam]").addEventListener("change", (e) => { beamOn = e.target.checked; cone.visible = beamOn; });
$("[data-spin]").addEventListener("change", (e) => { controls.autoRotate = e.target.checked; });
addEventListener("keydown", (e) => { if ((e.key === "s" || e.key === "S") && !e.repeat && !e.target.closest("input, button, select, textarea")) press(); });
addEventListener("keyup", (e) => { if ((e.key === "s" || e.key === "S") && !e.target.closest("input, button, select, textarea")) release(); });
addEventListener("blur", release);
controls.addEventListener("start", () => { flight = null; currentView = null; for (const b of document.querySelectorAll("[data-view]")) b.setAttribute("aria-pressed", "false"); });

setTarget("cup");

// deep links: ?object=bottle&view=screen&scan (used for the README stills and GIF; harmless for visitors)
const params = new URLSearchParams(location.search);
if (OBJECTS[params.get("object")]) { setTarget(params.get("object")); for (const r of document.querySelectorAll('input[name="target"]')) r.checked = r.value === targetName; }
if (VIEWS[params.get("view")]) goView(params.get("view"), true);
if (params.has("scan")) { latch = true; soundOn = false; setTimeout(press, 1200); }
if (params.has("read")) setTimeout(read, 1200 + T.capture + T.detect + 900);

// ---------- loop ----------
function resize() {
  const w = canvas.clientWidth, h = canvas.clientHeight, pr = renderer.getPixelRatio();
  if (canvas.width !== Math.round(w * pr) || canvas.height !== Math.round(h * pr)) {
    const wasNarrow = camera.aspect < 1;
    renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
    if (currentView && (camera.aspect < 1) !== wasNarrow) goView(currentView, true);
  }
}
const ease = (t) => 1 - Math.pow(1 - t, 3);
let visible = true;
new IntersectionObserver(([e]) => { visible = e.isIntersecting; }).observe(canvas);
const fontsReady = document.fonts ? Promise.all([
  document.fonts.load('700 13px "Chakra Petch"'), document.fonts.load('600 10px "Chakra Petch"'), document.fonts.load('400 11px "Atkinson Hyperlegible"'),
]).catch(() => {}) : Promise.resolve();
fontsReady.then(() => {
  if (!CAPTURE) { renderer.setAnimationLoop(frame); return; }
  window.arcStep = (ms) => { virtualNow += ms; frame(virtualNow); return virtualNow; };
});

let last = clockNow();
function frame(now) {
  if (!visible) return;
  const dt = Math.min(0.05, (now - last) / 1000); last = now;
  resize();
  if (flight) {
    const k = Math.min(1, (now - flight.t0) / flight.dur), e = ease(k);
    camera.position.lerpVectors(flight.from.pos, flight.to.pos, e);
    controls.target.lerpVectors(flight.from.target, flight.to.target, e);
    if (k >= 1) flight = null;
  }
  if (!reduce) {
    const a = dust.attributes.position.array;
    for (let i = 1; i < a.length; i += 3) { a[i] += dt * 0.006; if (a[i] > 0.9) a[i] = 0; }
    dust.attributes.position.needsUpdate = true;
    if (target && scan.phase === "idle") target.rotation.y += dt * 0.15;
  }
  tick(now);
  drawUI(now);
  controls.update();
  // the camera feed: what the lens sees, without the cone, sweep and box overlays
  const hidden = [cone.visible, sweep.visible, boxHelper.visible, dustPts.visible];
  cone.visible = sweep.visible = boxHelper.visible = false;
  screen.visible = false;
  renderer.setClearColor(0x0a3358, 1);
  renderer.setRenderTarget(rt); renderer.render(scene, lensCam); renderer.setRenderTarget(null);
  renderer.setClearColor(0x000000, 0);
  [cone.visible, sweep.visible, boxHelper.visible, dustPts.visible] = hidden;
  screen.visible = true;
  renderer.render(scene, camera);
}
