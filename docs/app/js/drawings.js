// ARC Field Scanner Studio — Drawings view: the circuit schematic, renders and drawn sheets (docs/app/drawings/,
// copied there by tools/copy_app_drawings.py so the desktop app works offline on Windows, Linux and macOS).
import { animate, stagger, EASE, prefersReduced } from "./motion.js";

export async function initDrawings() {
  const grid = document.getElementById("d-grid");
  const box = document.getElementById("d-box"), boxImg = document.getElementById("d-img"), boxT = document.getElementById("d-box-t");
  const items = await (await fetch("drawings/index.json")).json();
  for (const it of items) {
    const b = document.createElement("button");
    b.type = "button"; b.className = "card";
    const img = document.createElement("img");
    img.src = "drawings/" + it.file; img.alt = it.title + ". " + it.note; img.loading = "lazy";
    const t = document.createElement("strong"); t.textContent = it.title;
    const n = document.createElement("span"); n.textContent = it.note;
    b.append(img, t, n);
    b.addEventListener("click", () => {
      boxImg.src = img.src; boxImg.alt = img.alt; boxT.textContent = it.title;
      box.showModal();
      if (!prefersReduced()) animate(boxImg, { opacity: [0, 1], scale: [0.96, 1], duration: 450, ease: EASE });
    });
    grid.append(b);
  }
  document.getElementById("d-close").addEventListener("click", () => box.close());
  box.addEventListener("click", (e) => { if (e.target === box) box.close(); });
  if (!prefersReduced()) animate(grid.children, { opacity: [0, 1], translateY: [16, 0], duration: 700, delay: stagger(80), ease: EASE });
}
