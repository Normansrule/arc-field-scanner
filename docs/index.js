// Landing page: the interactive glTF viewer, the hold-to-scan panel and the page's motion (anime.js 5.1.0, vendored).
// Content is complete without JavaScript. With reduced motion requested, nothing moves: every state is shown at once.
import { mountViewer } from "./viewer/arc22-viewer.js";
import {
  animate, createTimeline, stagger, utils, EASE, prefersReduced,
  onVisible, revealGroup, countUp, dropInChars, scrambleIn,
} from "./app/js/motion.js";

mountViewer(document.getElementById("viewer"), { glb: "viewer/arc22.glb" });

const reduce = prefersReduced();
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];

// the turntable video: no autoplay when motion is reduced; show controls instead
for (const v of $$("video[data-motion]")) {
  if (reduce) { v.removeAttribute("autoplay"); v.pause(); v.controls = true; }
}

// ---------- hero: one authored arrival ----------
if (!reduce) {
  document.documentElement.classList.add("motion");
  const hero = $(".dive");
  utils.set($$(".dive .lede, .dive .actions .btn"), { opacity: 0 });
  utils.set($(".dive .reticle"), { opacity: 0 });
  const tl = createTimeline({ defaults: { ease: EASE } });
  tl.add($(".dive > img"), { scale: [1.08, 1], opacity: [0, 1], duration: 2200 }, 0)
    .add($(".dive .reticle"), { scale: [0.6, 1], opacity: [0, 0.55], rotate: [-40, 0], duration: 1800 }, 200)
    .add($(".sweep i", hero), { left: ["-4%", "104%"], opacity: [1, 0], duration: 2400, ease: "inOutQuart" }, 350)
    .add($$(".dive .lede, .dive .actions .btn"), { opacity: [0, 1], translateY: [24, 0], duration: 1000, delay: stagger(120) }, 900);
  dropInChars($("#t"), { delay: 300 });
  scrambleIn($("[data-scramble]"), null, { delay: 200 });
  // the reticle keeps a slow drift: one turn per 60 s, far below anything that could flash
  animate($(".dive .reticle"), { rotate: "+=360", duration: 60000, ease: "linear", loop: true, delay: 2000 });
}

// ---------- reveals and numbers ----------
for (const fig of $$(".claim figure, .teaser .shot")) revealGroup(fig.parentElement, ":scope > figure, :scope > .shot", { y: 40 });
for (const t of $$(".claim .text, .teaser .text, .hold .text")) revealGroup(t, ":scope > *", { step: 90 });
for (const ul of $$(".facts")) revealGroup(ul, "li", { y: 14, step: 60 });
revealGroup($(".stages"), "li", { y: 30, step: 110 });
revealGroup($(".sheetsec .wrap"), ":scope > *", { y: 34, step: 110 });
revealGroup($(".claim .duo"), "img", { y: 40, step: 160 });
revealGroup($(".stats .wrap"), "li", { y: 30, step: 120 });
for (const b of $$(".stats [data-to]")) countUp(b);
if (!reduce) {
  const sp = $(".spools");
  if (sp) {
    const parts = $$(":scope > div", sp);
    utils.set(parts, { scaleX: 0, transformOrigin: "0% 50%" });
    onVisible(sp, () => animate(parts, { scaleX: [0, 1], duration: 1200, delay: stagger(220), ease: EASE }));
  }
}

// ---------- hold to scan ----------
const scope = $("[data-scope]");
if (scope) holdPanel(scope);

function holdPanel(root) {
  const btn = $("[data-hold]", root), status = $("[data-hold-status]", root);
  const chip = $("[data-chip]", root), chipText = $("[data-chip-text]", root);
  const ring = $(".progress", root), pings = $$(".pings circle", root), bar = $(".sweep-bar", root);
  const corners = Object.fromEntries($$(".brackets path", root).map((p) => [p.dataset.c, p]));
  const C = 2 * Math.PI * 150;
  const SCAN_MS = 2400;                      // shortened: the real scan takes several seconds
  ring.style.strokeDasharray = `${C}`;
  ring.style.strokeDashoffset = `${C}`;
  utils.set(pings, { opacity: 0, scale: 0.3, transformOrigin: "160px 160px" });

  let held = false, state = "idle", run = null, pingLoop = null, sweep = null, timer = 0;
  const say = (t) => { status.textContent = t; };
  // brackets close onto the cup when it is found (offsets in SVG units)
  const LOCK = { tl: [44, 30], tr: [-44, 30], br: [-44, -24], bl: [44, -24] };

  function setIdleVisual() {
    chip.hidden = true;
    ring.style.strokeDashoffset = `${C}`;
    for (const [k, p] of Object.entries(corners)) { p.style.transform = ""; void k; }
    utils.set(pings, { opacity: 0 }); utils.set(bar, { opacity: 0 });
  }

  function start() {
    if (held) return;
    held = true; btn.setAttribute("aria-pressed", "true");
    if (state === "scanning") return;
    state = "scanning"; setIdleVisual();
    say("Scanning while you hold…");
    if (reduce) {                            // no motion: same rules, shown in steps
      timer = setTimeout(found, SCAN_MS);
      ring.style.strokeDashoffset = `${C / 2}`;
      return;
    }
    run = animate(ring, { strokeDashoffset: [C, 0], duration: SCAN_MS, ease: "linear", onComplete: found });
    pingLoop = animate(pings, { scale: [0.3, 2.4], opacity: [0.7, 0], duration: 1400, delay: stagger(460), ease: "outQuad", loop: true });
    sweep = animate(bar, { x: [0, 236], opacity: [0, 0.9, 0], duration: 900, ease: "inOutSine", loop: true, alternate: true });
    animate(Object.values(corners), { scale: [1, 1.06, 1], transformOrigin: "160px 160px", duration: 700, loop: true, ease: "inOutSine" });
  }

  function stopMotion() {
    clearTimeout(timer);
    for (const a of [run, pingLoop, sweep]) a?.pause();
    if (!reduce) {
      utils.remove(Object.values(corners));
      utils.set(Object.values(corners), { scale: 1 });
    }
  }

  function found() {
    stopMotion(); state = "found";
    ring.style.strokeDashoffset = "0";
    chip.hidden = false;
    say("Found: cup, confidence 0.87 (illustrative). Release to keep the result; hold again to rescan.");
    if (reduce) {
      for (const [k, p] of Object.entries(corners)) p.style.transform = `translate(${LOCK[k][0]}px, ${LOCK[k][1]}px)`;
      return;
    }
    utils.set(pings, { opacity: 0 }); utils.set(bar, { opacity: 0 });
    for (const [k, p] of Object.entries(corners)) animate(p, { x: LOCK[k][0], y: LOCK[k][1], duration: 520, ease: "outBack(1.6)" });
    animate(chip, { opacity: [0, 1], translateY: [10, 0], duration: 500, ease: EASE });
    scrambleIn(chipText, "CUP · 0.87");
    animate(ring, { strokeOpacity: [1, 0.35, 1], duration: 600, ease: "inOutSine" });
  }

  function release() {
    if (!held) return;
    held = false; btn.setAttribute("aria-pressed", "false");
    if (state !== "scanning") return;
    stopMotion(); state = "idle";
    say("Released before the result, so the scan stopped. Hold until the box appears.");
    if (reduce) { setIdleVisual(); return; }
    animate(ring, { strokeDashoffset: C, duration: 450, ease: "outQuad" });
    animate(pings, { opacity: 0, duration: 250 });
    utils.set(bar, { opacity: 0 });
  }

  btn.addEventListener("pointerdown", (e) => { btn.setPointerCapture?.(e.pointerId); e.preventDefault(); start(); });
  for (const ev of ["pointerup", "pointercancel", "lostpointercapture"]) btn.addEventListener(ev, release);
  btn.addEventListener("keydown", (e) => { if ((e.key === " " || e.key === "Enter") && !e.repeat) { e.preventDefault(); start(); } });
  btn.addEventListener("keyup", (e) => { if (e.key === " " || e.key === "Enter") { e.preventDefault(); release(); } });
  btn.addEventListener("blur", release);
  btn.addEventListener("contextmenu", (e) => e.preventDefault());   // long-press on touch would open a menu
}
