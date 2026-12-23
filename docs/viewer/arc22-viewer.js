// ARC Field Scanner interactive glTF viewer (three.js r186, vendored in ../app/lib/three).
// Loads arc22.glb (exported by cad/export_arc22.py): nodes LEFT_<colour>, RIGHT_<colour>, MOD_<module>.
// glTF axes: +X toward the nose, +Y up, +Z = toward the LEFT shell (assembly -Y).
import * as THREE from "../app/lib/three/three.module.js";
import { OrbitControls } from "../app/lib/three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "../app/lib/three/addons/loaders/GLTFLoader.js";
import { animate, prefersReduced } from "../app/js/motion.js";

export function mountViewer(root, { glb = "viewer/arc22.glb", autoRotate = true } = {}) {
  const canvas = root.querySelector("canvas");
  const status = root.querySelector("[data-status]");
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.toneMapping = THREE.AgXToneMapping;
  renderer.toneMappingExposure = 1.15;
  renderer.outputColorSpace = THREE.SRGBColorSpace;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(30, 1, 0.01, 10);
  camera.position.set(0.32, 0.2, 0.62);

  // three-point light: cool key, soft fill, cyan rim
  scene.add(new THREE.HemisphereLight(0xdfeaf2, 0x0b2340, 0.9));
  const key = new THREE.DirectionalLight(0xdcecff, 2.4);
  key.position.set(0.6, 0.8, 0.9);
  scene.add(key);
  const fill = new THREE.DirectionalLight(0xfff8f0, 0.6);
  fill.position.set(-0.6, 0.3, 0.5);
  scene.add(fill);
  const rim = new THREE.DirectionalLight(0x40d0ff, 2.2);
  rim.position.set(-0.7, 0.5, -0.8);
  scene.add(rim);

  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.autoRotate = autoRotate && !reduce;
  controls.autoRotateSpeed = 0.9;
  controls.minDistance = 0.18;
  controls.maxDistance = 1.6;

  const groups = { LEFT: [], RIGHT: [], MOD: [], CYAN: [] };
  let pivot = new THREE.Vector3();
  let explode = 0;

  const loader = new GLTFLoader();
  loader.load(glb, (gltf) => {
    const model = gltf.scene;
    model.traverse((o) => {
      if (!o.isMesh) return;
      o.material.side = THREE.DoubleSide;
      const n = o.name || o.parent?.name || "";
      if (n.startsWith("LEFT_")) groups.LEFT.push(o);
      else if (n.startsWith("RIGHT_")) groups.RIGHT.push(o);
      else if (n.startsWith("MOD_")) { groups.MOD.push(o); o.visible = false; }
      if (n.endsWith("_CYAN")) { groups.CYAN.push(o); o.material.emissiveIntensity = 1.6; }
      o.userData.home = o.position.clone();
    });
    const box = new THREE.Box3().setFromObject(model);
    box.getCenter(pivot);
    model.position.sub(pivot);
    pivot.set(0, 0, 0);
    scene.add(model);
    controls.target.copy(pivot);
    if (status) status.hidden = true;
    root.classList.add("is-ready");
    resize();
    renderer.render(scene, camera); // first frame even before the viewer scrolls into view
    // the first time the viewer is on screen, open the shells to show the parts, then close them (anime.js)
    if (!prefersReduced() && "IntersectionObserver" in window) {
      const once = new IntersectionObserver(([e]) => {
        if (!e.isIntersecting) return;
        once.disconnect();
        const slider = root.querySelector("[data-explode]");
        const o = { t: 0 };
        const step = () => { setExplode(o.t); if (slider) slider.value = o.t; };
        animate(o, { t: [0, 0.75, 0.75, 0], duration: 4200, delay: 400, ease: "inOutQuart", onUpdate: step });
      }, { threshold: 0.5 });
      once.observe(canvas);
    }
  }, undefined, () => {
    if (status) status.textContent = "The 3D model could not load. The renders on this page show the same model.";
  });

  function setExplode(t) {
    explode = t;
    const d = 0.085 * t; // metres
    for (const o of groups.LEFT) o.position.z = o.userData.home.z + d;
    for (const o of groups.RIGHT) o.position.z = o.userData.home.z - d * 1.15;
    for (const o of groups.MOD) o.visible = t > 0.02 && root.dataset.parts !== "off";
  }

  root.querySelector("[data-explode]")?.addEventListener("input", (e) => setExplode(e.target.valueAsNumber));
  root.querySelector("[data-parts]")?.addEventListener("change", (e) => {
    root.dataset.parts = e.target.checked ? "on" : "off";
    setExplode(explode);
  });
  root.querySelector("[data-glow]")?.addEventListener("change", (e) => {
    for (const o of groups.CYAN) o.material.emissiveIntensity = e.target.checked ? 1.6 : 0;
  });
  root.querySelector("[data-spin]")?.addEventListener("change", (e) => { controls.autoRotate = e.target.checked; });
  root.querySelector("[data-reset]")?.addEventListener("click", () => {
    camera.position.set(0.32, 0.2, 0.62);
    controls.target.copy(pivot);
    const s = root.querySelector("[data-explode]");
    if (s) { s.value = 0; setExplode(0); }
  });

  function resize() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (canvas.width !== Math.round(w * renderer.getPixelRatio()) || canvas.height !== Math.round(h * renderer.getPixelRatio())) {
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    }
  }
  let visible = true;
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; }).observe(canvas);
  renderer.setAnimationLoop(() => {
    if (!visible) return;
    resize();
    controls.update();
    renderer.render(scene, camera);
  });
}
