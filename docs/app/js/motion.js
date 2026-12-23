// Shared motion for the ARC Field Scanner site, demo, viewer and Studio app.
// anime.js 5.1.0 is vendored next door (../lib/anime, see VERSION.md); the pages' CSP allows no CDN.
// Rules every caller follows:
//  - content is complete and visible without JavaScript; motion only decorates it;
//  - when the system asks for reduced motion, nothing moves: callers jump to the end state;
//  - no flashing (nothing repeats faster than three times a second), and motion never hides text from screen readers.
import { animate, createTimeline, stagger, scrambleText, utils } from "../lib/anime/anime.esm.min.js";

export { animate, createTimeline, stagger, scrambleText, utils };

const mq = matchMedia("(prefers-reduced-motion: reduce)");
export const prefersReduced = () => mq.matches;

// Easing shared by every page: a long, soft landing (the site's --ease in CSS).
export const EASE = "outExpo";

/** Run fn(el) once, the first time el scrolls into view. */
export function onVisible(el, fn, { margin = "0px 0px -12% 0px", threshold = 0.15 } = {}) {
  if (!el) return;
  if (!("IntersectionObserver" in window)) { fn(el); return; }
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) if (e.isIntersecting) { io.unobserve(e.target); fn(e.target); }
  }, { rootMargin: margin, threshold });
  io.observe(el);
}

/** Fade-and-rise a group of children with a stagger when their parent arrives. */
export function revealGroup(parent, childSelector, { y = 26, step = 70, duration = 900, delay = 0 } = {}) {
  if (!parent || prefersReduced()) return;
  const kids = parent.querySelectorAll(childSelector);
  if (!kids.length) return;
  utils.set(kids, { opacity: 0, translateY: y });
  onVisible(parent, () => animate(kids, {
    opacity: [0, 1], translateY: [y, 0], duration, delay: stagger(step, { start: delay }), ease: EASE,
  }));
}

/** Count a number up to data-to (keeps data-decimals and any data-suffix). The final text is in the HTML already. */
export function countUp(el, { duration = 1600 } = {}) {
  if (!el || prefersReduced()) return;
  const to = parseFloat(el.dataset.to);
  const dec = parseInt(el.dataset.decimals || "0", 10);
  const suffix = el.dataset.suffix || "";
  if (!Number.isFinite(to)) return;
  const fmt = (v) => v.toLocaleString("en-GB", { minimumFractionDigits: dec, maximumFractionDigits: dec }) + suffix;
  const finalText = el.textContent;
  el.setAttribute("aria-label", finalText);          // screen readers get the real number, never the ticking one
  const o = { v: 0 };
  el.textContent = fmt(0);
  onVisible(el, () => animate(o, {
    v: to, duration, ease: "outQuart",
    onUpdate: () => { el.textContent = fmt(o.v); },
    onComplete: () => { el.textContent = finalText; },
  }));
}

/** Split a heading into characters and drop them in. The heading keeps its accessible text.
 *  Done with DOM nodes and CSS classes (not anime's splitText), because the pages' CSP forbids inline style attributes. */
export function dropInChars(el, { delay = 0, step = 26 } = {}) {
  if (!el || prefersReduced()) return null;
  const sr = document.createElement("span");
  sr.className = "sr-only";
  sr.textContent = el.textContent.replace(/\s+/g, " ").trim();
  const chars = [];
  const walk = (node) => {
    for (const child of [...node.childNodes]) {
      if (child.nodeType === Node.TEXT_NODE) {
        const frag = document.createDocumentFragment();
        for (const word of child.textContent.split(/(\s+)/)) {
          if (!word) continue;
          if (/^\s+$/.test(word)) { frag.append(document.createTextNode(word)); continue; }
          const w = document.createElement("span"); w.className = "split-word";
          for (const ch of word) {
            const clip = document.createElement("span"); clip.className = "split-clip";
            const c = document.createElement("span"); c.className = "split-char"; c.textContent = ch;
            clip.append(c); w.append(clip); chars.push(c);
          }
          frag.append(w);
        }
        child.replaceWith(frag);
      } else if (child.nodeType === Node.ELEMENT_NODE) walk(child);
    }
  };
  const visual = document.createElement("span");
  visual.setAttribute("aria-hidden", "true");
  visual.className = "split-visual";
  visual.append(...el.childNodes);
  walk(visual);
  el.append(sr, visual);
  return animate(chars, {
    translateY: ["110%", "0%"], opacity: [0, 1], duration: 1100, delay: stagger(step, { start: delay }), ease: EASE,
  });
}

/** Scramble short text into place (kicker lines, result chips). Screen readers read the final text only. */
export function scrambleIn(el, text, { delay = 0 } = {}) {
  if (!el) return;
  const final = text ?? el.textContent;
  if (prefersReduced()) { el.textContent = final; return; }
  el.setAttribute("aria-label", final);
  animate(el, { innerHTML: scrambleText({ text: final, chars: "uppercase", cursor: true }), delay, duration: 700 });
}
