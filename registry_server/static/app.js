// Model registry frontend: plain ES module, no build step.
//   /                     all models (newest version of each); ?commit=<sha> filters
//   /m/<model>            newest version of a model
//   /m/<model>/<version>  one version (commit sha, sha prefix, tag or "latest")
const VIEWER_JS = "/static/vendor/three-cad-viewer.esm.min.js";
const app = document.getElementById("app");
const crumbs = document.getElementById("crumbs");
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
  isLatest && h("span", { class: "chip ok" }, "latest"),
  v.tag && h("span", { class: "chip" }, v.tag),
  v.pr ? h("span", { class: "chip" }, `PR #${v.pr}`) : v.ref && h("span", { class: "chip" }, v.ref),
];

// ---- index -------------------------------------------------------------------
async function showIndex() {
  const commit = new URLSearchParams(location.search).get("commit");
  const { models } = await api("/api/models" + (commit ? `?commit=${encodeURIComponent(commit)}` : ""));
  crumbs.replaceChildren();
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
async function showModel(model, ver) {
  const [list, v] = await Promise.all([api(`/api/models/${model}`), api(`/api/models/${model}/versions/${ver || "latest"}`)]);
  const isLatest = v.commit === list.latest;
  document.title = `${model} @ ${short(v.commit)} — 3D model registry`;
  crumbs.replaceChildren("/ ", h("a", { href: `/m/${model}` }, model), ` / ${short(v.commit)}`);

  const gh = v.repo && `https://github.com/${v.repo}`;
  const select = h("select", { "aria-label": "Version", onchange: (e) => go(`/m/${model}/${e.target.value}`) },
    list.versions.map((o) => h("option", { value: o.commit, selected: o.commit === v.commit },
      [short(o.commit), o.tag, o.pr ? `PR #${o.pr}` : o.ref, day(o.uploaded_at), o.commit === list.latest && "latest", o.message]
        .filter(Boolean).join(" · ").slice(0, 110))));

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
    renderScene(viewerBox, fileUrl(v, `viewer/${name}.json`));
  };
  tabs.append(...v.scenes.map((s) => h("button", { role: "tab", "data-scene": s, onclick: () => showScene(s) }, s)));

  show(
    h("h1", {}, model),
    h("div", { class: "meta" },
      select, refChips(v, isLatest),
      h("span", { class: "muted" }, `published ${day(v.uploaded_at)}`),
      gh && h("a", { href: `${gh}/commit/${v.commit}` }, "commit"),
      gh && v.pr && h("a", { href: `${gh}/pull/${v.pr}` }, "pull request"),
      gh && h("a", { href: `${gh}/tree/${v.commit}/models/${model}` }, "source"),
      v.run_url && h("a", { href: v.run_url }, "CI run"),
      h("a", { class: "btn primary", href: `/files/${model}/${v.commit}.zip` }, "Download all (.zip)"),
      v.message && h("div", { class: "msg" }, v.message)),

    v.scenes.length ? h("div", { class: "viewer-frame" }, tabs, viewerBox) : h("p", { class: "muted" }, "This version has no 3D viewer data."),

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
      ].join("\n"))));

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
const VIEWER_CHROME = 18;  // px the viewer adds around its canvas (margins + borders)
function viewerSize(box) {
  const frame = box.closest(".viewer-frame");
  const docWidth = document.documentElement.clientWidth;
  frame.style.width = `${docWidth - 2 * FRAME_MARGIN}px`;
  frame.style.marginLeft = "0px";
  frame.style.marginLeft = `${FRAME_MARGIN - frame.getBoundingClientRect().left}px`;
  const cadWidth = Math.max(300, box.clientWidth - VIEWER_CHROME);
  const height = Math.max(380, window.innerHeight - 150);
  return { cadWidth, height, treeWidth: Math.min(260, Math.round(cadWidth * 0.45)) };
}

// If the viewer's own margins/borders differ from VIEWER_CHROME and it still sticks out
// of the frame, shrink the canvas by exactly the overflow.
function trim(box, size) {
  const over = box.scrollWidth - box.clientWidth;
  if (over > 0 && size.cadWidth - over >= 200) {
    viewer.resizeCadView(size.cadWidth - over, size.treeWidth, size.height, true);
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
  window.onresize = null;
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
