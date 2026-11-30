// Model registry frontend: plain ES module, no build step.
//   /                     all models (newest version of each); ?commit=<sha> filters
//   /m/<model>            newest version of a model
//   /m/<model>/<version>  one version (commit sha, sha prefix, tag or "latest")
const VIEWER_JS = "/static/vendor/three-cad-viewer.esm.min.js";
const app = document.getElementById("app");
const bar = { left: document.getElementById("crumbs"), center: document.getElementById("bar-center"),
              right: document.getElementById("bar-actions") };
const setBar = (left = [], center = [], right = []) => {
  bar.left.replaceChildren(...clean([left]));
  bar.center.replaceChildren(...clean([center]));
  bar.right.replaceChildren(...clean([right]));
};

// Icons: Lucide (https://lucide.dev, ISC licence), inlined so there is nothing to load.
const ICONS = {
  commit: '<circle cx="12" cy="12" r="3"/><line x1="3" x2="9" y1="12" y2="12"/><line x1="15" x2="21" y1="12" y2="12"/>',
  branch: '<line x1="6" x2="6" y1="3" y2="15"/><circle cx="18" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M18 9a9 9 0 0 1-9 9"/>',
  tag: '<path d="M12.586 2.586A2 2 0 0 0 11.172 2H4a2 2 0 0 0-2 2v7.172a2 2 0 0 0 .586 1.414l8.704 8.704a2.426 2.426 0 0 0 3.42 0l6.58-6.580a2.426 2.426 0 0 0 0-3.420z"/><circle cx="7.5" cy="7.5" r=".5" fill="currentColor"/>',
  pr: '<circle cx="18" cy="18" r="3"/><circle cx="6" cy="6" r="3"/><path d="M13 6h3a2 2 0 0 1 2 2v7"/><line x1="6" x2="6" y1="9" y2="21"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" x2="12" y1="15" y2="3"/>',
  code: '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>',
  clock: '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
  box: '<path d="M21 8a2 2 0 0 0-1-1.730l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.730l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.300 7 8.700 5 8.700-5"/><path d="M12 22V12"/>',
  play: '<polygon points="6 3 20 12 6 21 6 3"/>',
  check: '<path d="M20 6 9 17l-5-5"/>',
  chevron: '<path d="m6 9 6 6 6-6"/>',
  braces: '<path d="M8 3H7a2 2 0 0 0-2 2v5a2 2 0 0 1-2 2 2 2 0 0 1 2 2v5c0 1.100.900 2 2 2h1"/><path d="M16 21h1a2 2 0 0 0 2-2v-5c0-1.100.900-2 2-2a2 2 0 0 1-2-2V5a2 2 0 0 0-2-2h-1"/>',
  list: '<path d="M3 12h.01"/><path d="M3 18h.01"/><path d="M3 6h.01"/><path d="M8 12h13"/><path d="M8 18h13"/><path d="M8 6h13"/>',
};
const icon = (name) => {
  const el = h("span", { class: "icon", "aria-hidden": "true" });
  el.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${ICONS[name]}</svg>`;
  return el;
};
document.body.classList.add("registry");

const clean = (kids) => kids.flat(Infinity).filter((k) => k != null && k !== false && k !== "");
const show = (...kids) => app.replaceChildren(...clean(kids));
const h = (tag, attrs = {}, ...kids) => {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...clean(kids));
  return el;
};
const api = async (path) => {
  const r = await fetch(path);
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || `HTTP ${r.status}`);
  return r.json();
};
const short = (sha) => sha.slice(0, 10);
const day = (iso) => (iso ? new Date(iso).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" }) : "");
const size = (n) => (n > 1e6 ? `${(n / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1e3))} kB`);
const fileUrl = (v, path, download) =>
  `/files/${v.model}/${v.commit}/${path.split("/").map(encodeURIComponent).join("/")}${download ? "?download=1" : ""}`;
const refChips = (v, isLatest) => [
  isLatest && h("span", { class: "chip ok" }, icon("check"), "latest"),
  v.tag && h("span", { class: "chip" }, icon("tag"), v.tag),
  v.pr ? h("span", { class: "chip" }, icon("pr"), `PR #${v.pr}`)
       : v.ref && h("span", { class: "chip" }, icon("branch"), v.ref),
];
const plural = (n, word, many = word + "s") => `${n} ${n === 1 ? word : many}`;

// ---- index -------------------------------------------------------------------
async function showIndex() {
  const commit = new URLSearchParams(location.search).get("commit");
  const { models } = await api("/api/models" + (commit ? `?commit=${encodeURIComponent(commit)}` : ""));
  setBar();
  document.title = "3D model registry";
  show(
    commit && h("div", { class: "notice" }, "Models published at commit ", h("code", {}, short(commit)), " · ",
      h("a", { href: "/" }, "show all models")),
    models.length
      ? h("div", { class: "grid" }, models.map((m) => {
          const v = m.latest;
          return h("a", { class: "card", href: `/m/${m.name}${commit ? "/" + v.commit : ""}` },
            h("div", { class: "thumb" }, v.thumbnail
              ? h("img", { src: fileUrl(v, v.thumbnail), alt: "", loading: "lazy" })
              : h("span", { class: "muted" }, "no render")),
            h("div", { class: "body" },
              h("div", { class: "name" }, m.name),
              h("div", { class: "sub" }, h("span", { class: "mono" }, short(v.commit)), " · ", day(v.uploaded_at)),
              h("div", { class: "sub" }, `${v.parts.length} part${v.parts.length === 1 ? "" : "s"}`,
                v.sketches.length ? ` · ${v.sketches.length} sketch${v.sketches.length === 1 ? "" : "es"}` : "",
                ` · ${m.versions} version${m.versions === 1 ? "" : "s"}`)));
        }))
      : h("p", { class: "muted" }, "Nothing published yet. CI uploads models here with ",
          h("code", {}, "python -m tools.publish"), "."));
}

// ---- model page ----------------------------------------------------------------
let setDrawer = () => {};

async function showModel(model, ver) {
  const [list, v] = await Promise.all([api(`/api/models/${model}`), api(`/api/models/${model}/versions/${ver || "latest"}`)]);
  const isLatest = v.commit === list.latest;
  document.title = `${model} @ ${short(v.commit)} — 3D model registry`;

  // Top bar: model / [version menu] on the left, where the version comes from in the
  // middle, downloads on the right.
  const gh = v.repo && `https://github.com/${v.repo}`;
  const menu = h("div", { class: "menu", hidden: true, role: "listbox" },
    list.versions.map((o) => h("a", { class: "menu-row", role: "option", href: `/m/${model}/${o.commit}`,
        "aria-selected": o.commit === v.commit, title: o.message },
      h("span", { class: "mono" }, icon("commit"), short(o.commit)),
      h("span", { class: "chips" }, refChips(o, o.commit === list.latest)),
      h("span", { class: "muted" }, day(o.uploaded_at)),
      h("span", { class: "msg" }, o.message))));
  const picker = h("button", { class: "picker", "aria-haspopup": "listbox", "aria-expanded": "false",
      title: `${plural(list.versions.length, "version")} — switch`,
      onclick: (e) => { e.stopPropagation(); toggleMenu(); } },
    icon("commit"), h("span", { class: "mono" }, short(v.commit)), icon("chevron"));
  const toggleMenu = (open = menu.hidden) => {
    menu.hidden = !open;
    picker.setAttribute("aria-expanded", open);
  };
  document.onclick = (e) => { if (!menu.contains(e.target)) toggleMenu(false); };
  document.onkeydown = (e) => { if (e.key === "Escape") { toggleMenu(false); setDrawer(false); } };
  const link = (href, ic, label, title) => h("a", { class: "barlink", href, title }, icon(ic), label);
  setBar(
    [h("span", { class: "sep" }, "/"), h("a", { class: "model", href: `/m/${model}` }, icon("box"), model),
     h("span", { class: "sep" }, "/"), h("span", { class: "pickwrap" }, picker, menu)],
    [refChips(v, isLatest),
     h("span", { class: "barlink muted", title: `published ${new Date(v.uploaded_at).toLocaleString()}` },
       icon("clock"), day(v.uploaded_at)),
     gh && link(`${gh}/commit/${v.commit}`, "commit", "commit", v.message),
     gh && v.pr && link(`${gh}/pull/${v.pr}`, "pr", "pull request"),
     gh && link(`${gh}/tree/${v.commit}/models/${model}`, "code", "source"),
     v.run_url && link(v.run_url, "play", "CI run")],
    h("a", { class: "btn primary", href: `/files/${model}/${v.commit}.zip`, title: "Everything in one zip" },
      icon("download"), "Download all"));

  const parts = Object.entries(v.parts);
  const sketches = Object.entries(v.sketches);
  const has = new Set(v.files.map((f) => f.path));
  const sizes = Object.fromEntries(v.files.map((f) => [f.path, f.size]));
  const renders = v.files.filter((f) => f.path.startsWith("renders/") && f.path.endsWith(".png"));
  const abs = (path) => location.origin + fileUrl(v, path);
  const dl = (path, label) => has.has(path) &&
    h("a", { class: "btn", href: fileUrl(v, path, true), title: size(sizes[path]) }, label);

  const viewerBox = h("div", { class: "viewer" });
  const tabs = h("div", { class: "tabs", role: "tablist", "aria-label": "3D scene" });
  const showScene = (name) => {
    for (const b of tabs.children) b.setAttribute("aria-selected", b.dataset.scene === name);
    history.replaceState(null, "", `#${name}`);
    setDrawer(false);
    renderScene(viewerBox, fileUrl(v, `viewer/${name}.json`));
  };
  tabs.append(...v.scenes.map((s) => h("button", { role: "tab", "data-scene": s, onclick: () => showScene(s) }, s)));

  // The page itself never scrolls: the viewer fills the window, and everything else
  // lives in a drawer that slides up over it from a bar at the bottom edge and scrolls
  // inside.
  const count = [parts.length && plural(parts.length, "part"), sketches.length && plural(sketches.length, "sketch", "sketches"),
                 renders.length && plural(renders.length, "render")].filter(Boolean).join(" · ");
  const more = h("div", { class: "drawer-body" });
  const moreBar = h("button", { class: "morebar", onclick: () => setDrawer(!drawer.classList.contains("open")) },
    icon("list"), h("strong", {}, "Parts, downloads & renders"), h("span", { class: "muted" }, count), icon("chevron"));
  const drawer = h("section", { class: "drawer", "aria-label": "Parts, downloads and renders" }, moreBar, more);
  const scrim = h("div", { class: "scrim", onclick: () => setDrawer(false) });
  setDrawer = (open) => {
    drawer.classList.toggle("open", open);
    scrim.classList.toggle("open", open);
    moreBar.setAttribute("aria-expanded", String(open));
    more.inert = !open;
    if (open) more.scrollTop = 0;
  };
  document.body.classList.add("fixed");

  show(
    v.scenes.length ? h("div", { class: "viewer-frame" }, tabs, viewerBox) : h("p", { class: "muted" }, "This version has no 3D viewer data."),
    scrim, drawer);
  setDrawer(!v.scenes.length);
  more.append(...clean([
    parts.length && [
      h("h2", {}, "Printable parts"),
      h("div", { class: "tablewrap" }, h("table", {},
        h("tr", {}, ["Part", "Size X × Y × Z (mm)", "Volume", "Download", "Open in"].map((t) => h("th", {}, t))),
        parts.map(([name, p]) => h("tr", {},
          h("td", {}, v.scenes.includes(name) ? h("a", { href: `#${name}`, onclick: (e) => { e.preventDefault(); showScene(name); } }, name) : name),
          h("td", { class: "num" }, p.bbox_mm.join(" × ")),
          h("td", { class: "num" }, `${p.volume_cm3} cm³`),
          h("td", { class: "actions" }, dl(p.stl, "STL"), dl(p.step, "STEP")),
          h("td", {}, has.has(p.stl) && h("a", { class: "btn", href: `orcaslicer://open?file=${encodeURIComponent(abs(p.stl))}` }, "OrcaSlicer"))))))],

    sketches.length && [
      h("h2", {}, "2D sketches"),
      h("div", { class: "tablewrap" }, h("table", {},
        h("tr", {}, ["Sketch", "Size X × Y (mm)", "Area", "Download"].map((t) => h("th", {}, t))),
        sketches.map(([key, s]) => {
          const png = s.svg.replace(/\.svg$/, ".png");
          return h("tr", {},
            h("td", {}, has.has(png) ? h("a", { href: fileUrl(v, png) }, key) : key),
            h("td", { class: "num" }, s.bbox_mm.join(" × ")),
            h("td", { class: "num" }, `${s.area_cm2} cm²`),
            h("td", { class: "actions" }, dl(s.dxf, "DXF"), dl(s.svg, "SVG"), dl(png, "PNG")));
        })))],

    renders.length && [
      h("h2", {}, "Renders"),
      h("div", { class: "gallery" }, renders.map((f) => h("a", { href: fileUrl(v, f.path) },
        h("img", { src: fileUrl(v, f.path), alt: f.path, loading: "lazy" }),
        h("span", {}, f.path.slice(8, -4).replace(model, "").replace(/^_/, "") || "contact sheet"))))],

    h("details", {}, h("summary", {}, "Stable links for scripts and other tools"),
      h("pre", {}, [
        `# this exact version (immutable)`,
        `${location.origin}/files/${model}/${v.commit}.zip`,
        ...parts.map(([, p]) => abs(p.stl)),
        ``,
        `# always the newest build of the default branch`,
        `${location.origin}/files/${model}/latest.zip`,
        ...parts.map(([, p]) => `${location.origin}/files/${model}/latest/${p.stl}`),
        ``,
        `# metadata (JSON)`,
        `${location.origin}/api/models/${model}/versions/${v.commit}`,
      ].join("\n")))]));

  if (v.scenes.length) {
    const wanted = decodeURIComponent(location.hash.slice(1));
    showScene(v.scenes.includes(wanted) ? wanted : v.scenes[0]);
  }
}

// ---- 3D viewer (three-cad-viewer) ---------------------------------------------
let viewer = null, display = null, sceneToken = 0, currentShapes = null, resizeTimer = null;

function disposeViewer() {
  try { viewer?.dispose(); } catch (e) { console.warn(e); }
  viewer = display = currentShapes = null;
}

async function renderScene(box, url) {
  const token = ++sceneToken;
  disposeViewer();
  box.replaceChildren(h("div", { class: "state" }, "Loading 3D view…"));
  try {
    const [tcv, data] = await Promise.all([import(VIEWER_JS), api(url)]);
    if (token !== sceneToken) return;
    currentShapes = () => tcv.decodeInstancedFormat(structuredClone(data));
    draw(box, tcv);
  } catch (e) {
    if (token === sceneToken) box.replaceChildren(h("div", { class: "state" }, `3D view failed: ${e.message}`));
  }
}

// The viewer is sized from the page, not put in a scroll box: the frame breaks out of
// the text column to the full window width, the canvas takes that width and most of
// the window height, and the tree / tools float over the canvas ("glass" mode).
const FRAME_MARGIN = 16;   // px left/right of the frame
const BOTTOM_RESERVE = 64; // px kept free below the frame for the closed drawer's bar
const MIN_HEIGHT = 300;
const VIEWER_CHROME = 18;  // px the viewer adds around its canvas (margins + borders)
function viewerSize(box) {
  const frame = box.closest(".viewer-frame");
  const docWidth = document.documentElement.clientWidth;
  frame.style.width = `${docWidth - 2 * FRAME_MARGIN}px`;
  frame.style.marginLeft = "0px";
  frame.style.marginLeft = `${FRAME_MARGIN - frame.getBoundingClientRect().left}px`;
  const cadWidth = Math.max(300, box.clientWidth - VIEWER_CHROME);
  const height = Math.max(MIN_HEIGHT, window.innerHeight - 220);
  return { cadWidth, height, treeWidth: Math.min(260, Math.round(cadWidth * 0.45)) };
}

// If the viewer's own margins/borders differ from VIEWER_CHROME and it still sticks out
// of the frame, shrink the canvas by exactly the overflow.
// Likewise make the frame end BOTTOM_RESERVE above the window's bottom edge, whatever
// height the viewer's toolbar and the tabs take.
function trim(box, size) {
  const frame = box.closest(".viewer-frame");
  const over = Math.max(0, box.scrollWidth - box.clientWidth);
  const top = frame.getBoundingClientRect().top + window.scrollY;
  const tooTall = top + frame.offsetHeight - (window.innerHeight - BOTTOM_RESERVE);
  const height = Math.max(MIN_HEIGHT, Math.round(size.height - tooTall));
  if (over || height !== size.height) {
    viewer.resizeCadView(Math.max(200, size.cadWidth - over), size.treeWidth, height, true);
  }
}

function draw(box, tcv) {
  const make = currentShapes;
  disposeViewer();
  currentShapes = make;
  const mount = h("div");
  box.replaceChildren(mount);
  const dark = matchMedia("(prefers-color-scheme: dark)");
  const options = {
    ...viewerSize(box), theme: dark.matches ? "dark" : "light", glass: true, tools: true,
    pinning: false, up: "Z", axes: false, grid: [false, false, false], ortho: true, collapse: 1,
  };
  display = new tcv.Display(mount, options);
  viewer = new tcv.Viewer(display, options, () => {});
  viewer.render(make(),
    { ambientIntensity: 1.0, directIntensity: 1.1, metalness: 0.3, roughness: 0.65,
      edgeColor: 0x707070, defaultOpacity: 0.5, normalLen: 0 },
    options);
  const fit = () => {
    if (!viewer || !box.isConnected) return;
    const size = viewerSize(box);
    viewer.resizeCadView(size.cadWidth, size.treeWidth, size.height, true);
    trim(box, size);
  };
  trim(box, options);
  window.onresize = () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(fit, 100); };
  dark.onchange = () => viewer?.setTheme(dark.matches ? "dark" : "light");
}

// ---- router --------------------------------------------------------------------
async function route() {
  sceneToken++;
  disposeViewer();
  window.onresize = document.onclick = document.onkeydown = null;
  document.body.classList.remove("fixed");
  setDrawer = () => {};
  const m = location.pathname.match(/^\/m\/([a-z0-9_]+)(?:\/([^/]+))?\/?$/);
  try {
    await (m ? showModel(m[1], m[2]) : showIndex());
  } catch (e) {
    show(h("h1", {}, "Not found"), h("p", { class: "muted" }, e.message),
      h("p", {}, h("a", { href: "/" }, "All models")));
  }
}
function go(path) {
  history.pushState(null, "", path);
  route();
}
document.addEventListener("click", (e) => {
  const a = e.target.closest?.("a[href^='/']");
  if (!a || e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey) return;
  if (!/^\/(m\/|$|\?)/.test(a.getAttribute("href"))) return;
  e.preventDefault();
  go(a.getAttribute("href"));
});
window.addEventListener("popstate", route);
route();
