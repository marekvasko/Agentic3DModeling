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
  copy: '<rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.100 0-2-.900-2-2V4c0-1.100.900-2 2-2h10c1.100 0 2 .900 2 2"/>',
  up: '<path d="m17 11-5-5-5 5"/><path d="m17 18-5-5-5 5"/>',
  image: '<rect width="18" height="18" x="3" y="3" rx="2" ry="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/>',
  pen: '<path d="M12 20h9"/><path d="M16.376 3.622a1 1 0 0 1 3.002 3.002L7.368 18.635a2 2 0 0 1-.855.506l-2.872.838a.5.5 0 0 1-.620-.620l.838-2.872a2 2 0 0 1 .506-.854z"/>',
  link: '<path d="M10 13a5 5 0 0 0 7.540.540l3-3a5 5 0 0 0-7.070-7.070l-1.720 1.710"/><path d="M14 11a5 5 0 0 0-7.540-.540l-3 3a5 5 0 0 0 7.070 7.070l1.710-1.710"/>',
  braces: '<path d="M8 3H7a2 2 0 0 0-2 2v5a2 2 0 0 1-2 2 2 2 0 0 1 2 2v5c0 1.100.900 2 2 2h1"/><path d="M16 21h1a2 2 0 0 0 2-2v-5c0-1.100.900-2 2-2a2 2 0 0 1-2-2V5a2 2 0 0 0-2-2h-1"/>',
  tree: '<path d="M21 12h-8"/><path d="M21 6H8"/><path d="M21 18h-8"/><path d="M3 6v4c0 1.1.9 2 2 2h3"/><path d="M3 10v6c0 1.1.9 2 2 2h3"/>',
  close: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
  prev: '<path d="m15 18-6-6 6-6"/>',
  next: '<path d="m9 18 6-6-6-6"/>',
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
  if (!r.ok) {
    const detail = (await r.json().catch(() => ({}))).detail;   // string, or a list for 422
    throw Object.assign(new Error(typeof detail === "string" ? detail : `HTTP ${r.status}`), { status: r.status });
  }
  return r.json();
};
const short = (sha) => sha.slice(0, 10);
const day = (iso) => (iso ? new Date(iso).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" }) : "");
const size = (n) => (n > 1e6 ? `${(n / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1e3))} kB`);
const fileUrl = (v, path, download) =>
  `/files/${v.model}/${v.commit}/${path.split("/").map(encodeURIComponent).join("/")}${download ? "?download=1" : ""}`;
const refChips = (v, isLatest) => [
  isLatest && h("span", { class: "chip ok" }, icon("check"), "latest"),
  v.tag && h("span", { class: "chip tag" }, icon("tag"), v.tag),
  v.pr ? h("span", { class: "chip pr" }, icon("pr"), `PR #${v.pr}`)
       : v.ref && h("span", { class: "chip branch" }, icon("branch"), v.ref),
];
const plural = (n, word, many = word + "s") => `${n} ${n === 1 ? word : many}`;
// A version is built from its git snapshot the first time it is opened or downloaded.
const BUILD_LABEL = { pending: "not built yet", building: "building…", failed: "build failed" };
const BUILD_POLL_MS = 2000;

// ---- index -------------------------------------------------------------------
async function showIndex(token) {
  const commit = new URLSearchParams(location.search).get("commit");
  const { models } = await api("/api/models" + (commit ? `?commit=${encodeURIComponent(commit)}` : ""));
  if (stale(token)) return;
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
              : h("span", { class: "muted" }, v.status === "ready" ? "no render" : BUILD_LABEL[v.status])),
            h("div", { class: "body" },
              h("div", { class: "name" }, m.name),
              h("div", { class: "sub" }, h("span", { class: "mono" }, short(v.commit)), " · ", day(v.committed_at || v.synced_at)),
              h("div", { class: "sub" }, v.status === "ready"
                  ? [plural(v.parts.length, "part"), v.sketches.length ? ` · ${plural(v.sketches.length, "sketch", "sketches")}` : ""]
                  : BUILD_LABEL[v.status],
                ` · ${plural(m.versions, "version")}`)));
        }))
      : h("p", { class: "muted" }, "Nothing here yet. CI registers commits with ",
          h("code", {}, "python -m tools.sync"), "; the registry builds them from source when they are opened."));
}

// ---- model page ----------------------------------------------------------------
// Slicers whose URL handler accepts a download link from any host.
const SLICER_LINKS = [["OrcaSlicer", "orcaslicer"], ["Bambu Studio", "bambustudio"], ["Cura", "cura"]];
const copyButton = (label, text, title) => {
  const b = h("button", { class: "btn", title: `${title}\n\n${text}`, onclick: async () => {
    await navigator.clipboard.writeText(text);
    b.lastChild.textContent = "Copied";
    setTimeout(() => { b.lastChild.textContent = label; }, 1500);
  } }, icon("copy"), h("span", {}, label));
  return b;
};
let setDrawer = () => {};

async function showModel(token, model, ver) {
  const [list, v] = await Promise.all([api(`/api/models/${model}`), api(`/api/models/${model}/versions/${ver || "latest"}`)]);
  if (stale(token)) return;
  const ready = v.status === "ready";
  const isLatest = v.commit === list.latest;
  document.title = `${model} @ ${short(v.commit)} — 3D model registry`;

  // Top bar: model / [version menu] on the left, where the version comes from in the
  // middle, downloads on the right.
  const gh = /^https:\/\/github\.com\/[\w.-]+\/[\w.-]+$/.test(v.repo || "") && v.repo.replace(/\.git$/, "");
  const menu = h("div", { class: "menu", hidden: true, role: "listbox" },
    list.versions.map((o) => h("a", { class: "menu-row", role: "option", href: `/m/${model}/${o.commit}`,
        "aria-selected": o.commit === v.commit, title: o.message },
      h("span", { class: "mono" }, icon("commit"), short(o.commit)),
      h("span", { class: "chips" }, refChips(o, o.commit === list.latest)),
      h("span", { class: "muted" }, day(o.committed_at || o.synced_at)),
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
  document.onkeydown = (e) => { if (e.key === "Escape") { toggleMenu(false); setDrawer(false); closeCover(); } };
  const link = (href, ic, label, title) => h("a", { class: "barlink", href, title }, icon(ic), label);
  setBar(
    [h("span", { class: "sep" }, "/"), h("a", { class: "model", href: `/m/${model}` }, icon("box"), model),
     h("span", { class: "sep" }, "/"), h("span", { class: "pickwrap" }, picker, menu)],
    [refChips(v, isLatest),
     v.toolchain_differences?.length > 0 && h("span", { class: "chip tag",
         title: "Built with the registry's toolchain, which differs from what this commit pins:\n" + v.toolchain_differences.join("\n") },
       "toolchain differs"),
     h("span", { class: "barlink muted", title: `committed ${new Date(v.committed_at || v.synced_at).toLocaleString()}` +
         (v.built_at ? `\nbuilt ${new Date(v.built_at).toLocaleString()}` : "") },
       icon("clock"), day(v.committed_at || v.synced_at)),
     gh && link(`${gh}/commit/${v.commit}`, "commit", "commit", v.message),
     gh && v.pr && link(`${gh}/pull/${v.pr}`, "pr", "pull request"),
     gh && link(`${gh}/tree/${v.commit}/models/${model}`, "code", "source"),
     v.run_url && link(v.run_url, "play", "CI run")],
    ready && h("a", { class: "btn primary", href: `/files/${model}/${v.commit}.zip`, title: "Everything in one zip" },
      icon("download"), h("span", { class: "label" }, "Download all")));

  if (!ready) {
    // Opening the version started its build (GET of the version does); look again until
    // it is done, then draw the page for real.
    document.body.classList.remove("fixed");
    if (v.status === "failed") {
      show(h("h1", {}, "Build failed"),
        h("p", { class: "muted" }, "The registry could not build ", h("code", {}, model), " from commit ",
          h("code", {}, short(v.commit)), ". A new CI run for the commit makes it try again."),
        h("pre", { class: "links" }, v.log || ""));
    } else {
      show(h("div", { class: "building" }, h("div", { class: "spinner", "aria-hidden": "true" }),
        h("h1", {}, "Building from source…"),
        h("p", { class: "muted" }, "Nobody has opened ", h("code", {}, model), " at ", h("code", {}, short(v.commit)),
          " before. The registry is exporting it from its git snapshot now; this page shows it as soon as it is done."),
        h("p", { class: "muted" }, "Usually well under a minute.")));
      const poll = async () => {
        if (stale(token)) return;
        const now = await api(`/api/models/${model}/versions/${v.commit}`).catch(() => v);
        if (stale(token)) return;
        if (now.status === "ready" || now.status === "failed") route();
        else setTimeout(poll, BUILD_POLL_MS);
      };
      setTimeout(poll, BUILD_POLL_MS);
    }
    return;
  }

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
  // The build tree (what build() did, step by step) sits beside the canvas; it follows
  // the scene: a part's scene shows the steps that part is made of.
  let scene = null;
  const treeBox = h("aside", { class: "btree", hidden: true, "aria-label": "Build tree" });
  // Step view: a step selected in the tree replaces the scene with what that step kept,
  // removed and added (steps.zip, tools/steps.py), drawn among the results of the earlier
  // steps that are still there, so the picture stays where it is from step to step. The
  // bar over the canvas names the step, walks to its neighbours and leads back to the
  // scene - also when the tree is closed, or covers the canvas on a narrow window. Its
  // arrows come first and the bar is anchored on that side, so they stay under the
  // pointer while the text beside them changes.
  const sb = {
    prev: h("button", { class: "sb-btn", title: "Previous step (←)", "aria-label": "Previous step", onclick: () => tree.stepBy(-1, false) }, icon("prev")),
    next: h("button", { class: "sb-btn", title: "Next step (→)", "aria-label": "Next step", onclick: () => tree.stepBy(1, false) }, icon("next")),
    name: h("span", { class: "sb-name" }), count: h("span", { class: "sb-count" }),
    legend: h("span", { class: "sb-legend" }), status: h("span", { class: "sb-status", role: "status" }),
    scene: h("span", {}),
  };
  const stepBar = h("div", { class: "stepbar", hidden: true, role: "group", "aria-label": "Build step shown",
      onkeydown: (e) => {
        const by = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
        if (!by || e.ctrlKey || e.metaKey || e.altKey) return;
        e.preventDefault();
        tree.stepBy(by, false);
      } },
    sb.prev, sb.next, sb.name, sb.count, sb.legend, sb.status,
    sb.back = h("button", { class: "sb-btn sb-back", title: "Leave the step view", onclick: () => tree.deselect() }, icon("close"), sb.scene));
  let stepIndex = null, stepToken = 0;
  const frames = new WeakMap();      // steps of a scene -> the box that holds all their results
  // A failed load is tried again with the next step; that step is drawn without frame and context.
  const loadIndex = () => (stepIndex ||= api(fileUrl(v, "steps/index.json")).catch(() => { stepIndex = null; return {}; }));
  const showStep = async (n, at) => {
    const token = ++stepToken;
    viewerBox.classList.remove("stale");
    if (!n) {
      stepBar.hidden = true;
      if (scene) renderScene(viewerBox, fileUrl(v, `viewer/${scene}.json`), { keep: true });
      return;
    }
    const fn = n.kind === "function", id = fn ? n.output : n.id;
    stepBar.hidden = false;
    // aria-disabled, not disabled: a disabled button would drop the keyboard focus at the ends
    sb.prev.setAttribute("aria-disabled", String(at.index === 0));
    sb.next.setAttribute("aria-disabled", String(at.index === at.total - 1));
    sb.back.setAttribute("aria-label", `Leave the step view, back to ${scene}`);
    closeCover();                  // on a narrow window the tree lies over the canvas
    sb.name.textContent = fn ? `result of ${n.name}()` : `#${n.id} ${n.name}`;
    sb.count.textContent = at.index >= 0 ? `${at.index + 1} / ${at.total}` : "";
    sb.scene.textContent = scene;
    sb.status.textContent = "loading…";
    const fail = (text) => { sb.status.textContent = text; sb.legend.replaceChildren(); viewerBox.classList.add("stale"); };
    if (!Number.isInteger(id)) return fail("this function returned no shape a step made");
    const index = await loadIndex();
    if (token !== stepToken || !viewerBox.isConnected) return;     // another step, scene or page by now
    const boxes = index.boxes || {}, drawn = new Set(index.steps || []);
    // The frame holds every state of the part itself. Tools can be far larger (a slab
    // that trims the part) and would make the part small, so they do not count.
    if (!frames.has(at.scope)) {
      frames.set(at.scope, unionBox(at.bodies.map((i) => boxes[i])) || unionBox(at.scope.map((i) => boxes[i])));
    }
    const before = at.context.filter((c) => drawn.has(c.id));
    const context = before.slice(-STEP_CONTEXT_MAX).map((c) => ({
      url: fileUrl(v, `steps/${c.id}.json`), name: `#${c.id} ${c.name}`, color: CONTEXT_COLORS[c.id % CONTEXT_COLORS.length] }));
    renderScene(viewerBox, fileUrl(v, `steps/${id}.json`), { keep: true, plain: fn, context, frame: frames.get(at.scope),
      done: (names, error) => {
        if (token !== stepToken) return;
        if (error) return fail(error.status === 404 ? "no 3D view for this step" : `3D view failed: ${error.message}`);
        sb.status.textContent = before.length > context.length ? `${before.length - context.length} earlier shapes not drawn` : "";
        sb.legend.replaceChildren(...clean([
          fn ? [] : STEP_LEGEND.map(([key, label]) =>
            names.some((name) => name.split("_")[0] === key) && h("span", { class: `sb-chip ${key}` }, label)),
          context.length > 0 && h("span", { class: "sb-chip earlier", title: "Results of earlier steps that no step has used yet" }, "built before")]));
      } });
  };
  const tree = has.has("buildtree.json") && buildTree(treeBox, v, gh, () => setTree(false),
    () => { setTree(false, false); treeBtn.hidden = true; }, has.has("steps.zip") && showStep);
  const setTree = (open, remember = true) => {
    treeBox.hidden = !open;
    treeBtn.setAttribute("aria-pressed", String(open));
    if (remember) try { localStorage.setItem("buildtree", open ? "1" : "0"); } catch { /* private mode */ }
    if (open) tree.show(scene);
    window.dispatchEvent(new Event("resize"));     // the canvas gets the room that is left
  };
  const treeBtn = tree && h("button", { class: "treebtn", "aria-pressed": "false", "aria-label": "Build tree",
      title: "What the model's build() did, step by step", onclick: () => setTree(treeBox.hidden) },
    icon("tree"), h("span", { class: "label" }, "Build tree"));
  // On a narrow window the tree lies over the canvas: get it out of the way (without
  // forgetting that it was wanted) when the model is what is asked for.
  const closeCover = () => { if (tree && !treeBox.hidden && treeNarrow.matches) setTree(false, false); };
  const showScene = (name) => {
    scene = name;
    for (const b of tabs.children) b.setAttribute("aria-selected", b.dataset.scene === name);
    history.replaceState(null, "", `#${name}`);
    setDrawer(false);
    if (tree) tree.deselect(true);        // the step view belongs to the scene that is left
    stepToken++;                          // ... and so does a step that is still loading
    stepBar.hidden = true;
    viewerBox.classList.remove("stale");
    if (tree && !treeBox.hidden) tree.show(name);
    renderScene(viewerBox, fileUrl(v, `viewer/${name}.json`));
  };
  tabs.append(...v.scenes.map((s) => h("button", { role: "tab", "data-scene": s, onclick: () => showScene(s) }, s)));

  // The page itself never scrolls: the viewer fills the window, and everything else
  // lives in a drawer that slides up over it from a bar at the bottom edge and scrolls
  // inside.
  // The bar doubles as the drawer's navigation: one tab per section; a tab opens the
  // drawer at its section, and the tab of the section being read is highlighted.
  const sections = [
    parts.length && ["parts", "box", "Parts", parts.length],
    sketches.length && ["sketches", "pen", "Sketches", sketches.length],
    renders.length && ["renders", "image", "Renders", renders.length],
    ["links", "link", "Links", null],
  ].filter(Boolean);
  const more = h("div", { class: "drawer-body" });
  const anchor = (id) => more.querySelector(`[data-sec="${id}"]`);
  const navTabs = sections.map(([id, ic, label, n]) => h("button", { class: "sec", "data-to": id, title: label,
      onclick: (e) => { e.stopPropagation(); setDrawer(true, id); } },
    icon(ic), h("span", { class: "label" }, label), n != null && h("span", { class: "n" }, String(n))));
  const mark = (id) => { for (const t of navTabs) t.setAttribute("aria-current", String(t.dataset.to === id)); };
  const toggleLabel = h("span", { class: "label" });
  const toggle = h("button", { class: "toggle" }, icon("up"), toggleLabel);
  const moreBar = h("div", { class: "morebar", onclick: () => setDrawer(!drawer.classList.contains("open")) },
    h("span", { class: "grip", "aria-hidden": "true" }), h("nav", { "aria-label": "Sections" }, navTabs), toggle);
  const drawer = h("section", { class: "drawer", "aria-label": "Parts, downloads and renders" }, moreBar, more);
  const scrim = h("div", { class: "scrim", onclick: () => setDrawer(false) });
  setDrawer = (open, section) => {
    drawer.classList.toggle("open", open);
    scrim.classList.toggle("open", open);
    toggle.setAttribute("aria-expanded", String(open));
    toggleLabel.textContent = open ? "Close" : "Open";
    more.inert = !open;
    if (!open) return mark(null);
    more.scrollTo({ top: section ? anchor(section).offsetTop - 12 : 0, behavior: section ? "smooth" : "instant" });
    mark(section || sections[0][0]);
  };
  more.onscroll = () => {
    if (!drawer.classList.contains("open")) return;
    const atEnd = more.scrollTop + more.clientHeight >= more.scrollHeight - 4;
    const seen = sections.filter(([id]) => anchor(id).offsetTop <= more.scrollTop + 60);
    mark((atEnd ? sections.at(-1) : seen.at(-1) || sections[0])[0]);
  };
  document.body.classList.add("fixed");

  show(
    v.scenes.length
      ? h("div", { class: "viewer-frame" }, h("div", { class: "tabbar" }, tabs, treeBtn),
          h("div", { class: "viewer-row" }, h("div", { class: "viewer-wrap" }, viewerBox, stepBar), treeBox))
      : h("p", { class: "muted" }, "This version has no 3D viewer data."),
    scrim, drawer);
  setDrawer(!v.scenes.length);
  more.append(...clean([
    parts.length && [
      h("h2", { "data-sec": "parts" }, "Printable parts"),
      h("div", { class: "tablewrap" }, h("table", {},
        h("tr", {}, ["Part", "Size X × Y × Z (mm)", "Volume", "Download", "Open in"].map((t) => h("th", {}, t))),
        parts.map(([name, p]) => h("tr", {},
          h("td", {}, v.scenes.includes(name) ? h("a", { href: `#${name}`, onclick: (e) => { e.preventDefault(); closeCover(); showScene(name); } }, name) : name),
          h("td", { class: "num" }, p.bbox_mm.join(" × ")),
          h("td", { class: "num" }, `${p.volume_cm3} cm³`),
          h("td", { class: "actions" }, dl(p.stl, "STL"), dl(p.step, "STEP")),
          h("td", { class: "actions" }, has.has(p.stl) && [
            // PrusaSlicer's prusaslicer:// handler only downloads from printables.com and
            // thingiverse.com, so for it we hand over a shell command instead of a link.
            copyButton("PrusaSlicer", `curl -fLo '${model}-${name}.stl' '${abs(p.stl)}' && prusa-slicer '${model}-${name}.stl'`,
              "Copies this command (download the part, open it in PrusaSlicer):"),
            SLICER_LINKS.map(([label, scheme]) => h("a", { class: "btn", title: `Open in ${label} (must be installed)`,
              href: `${scheme}://open?file=${encodeURIComponent(abs(p.stl))}` }, label))])))))],

    sketches.length && [
      h("h2", { "data-sec": "sketches" }, "2D sketches"),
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
      h("h2", { "data-sec": "renders" }, "Renders"),
      h("div", { class: "gallery" }, renders.map((f) => h("a", { href: fileUrl(v, f.path) },
        h("img", { src: fileUrl(v, f.path), alt: f.path, loading: "lazy" }),
        h("span", {}, f.path.slice(8, -4).replace(model, "").replace(/^_/, "") || "contact sheet"))))],

    [h("h2", { "data-sec": "links" }, "Stable links for scripts and other tools"),
      h("pre", { class: "links" }, [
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
      ].join("\n"))]]));

  for (const table of more.querySelectorAll("table")) {
    const titles = [...table.querySelectorAll("th")].map((th) => th.textContent);
    for (const tr of table.querySelectorAll("tr")) [...tr.children].forEach((td, i) => td.setAttribute("data-label", titles[i]));
  }
  if (v.scenes.length) {
    let wanted = "";
    try { wanted = decodeURIComponent(location.hash.slice(1)); } catch { /* malformed hash */ }
    // Open unless it was closed before. On a narrow window it would cover the model, so
    // there it only opens when asked for - also when a wide window is made narrow (or a
    // tablet is turned) while the tree is open; back on a wide one it returns.
    const treeWanted = () => { try { return localStorage.getItem("buildtree") !== "0"; } catch { return true; } };
    if (tree) {
      if (treeWanted() && !treeNarrow.matches) setTree(true, false);
      treeNarrow.onchange = () => setTree(!treeNarrow.matches && treeWanted(), false);
    }
    showScene(v.scenes.includes(wanted) ? wanted : v.scenes[0]);
  }
}

// ---- build tree -----------------------------------------------------------------
// buildtree.json (tools/buildtree.py): the calls of the model's build() in evaluation
// order. "function" nodes are functions of the model's source, the other kinds are the
// build123d steps they made. Rows are created when their parent is opened, so a tree of
// thousands of steps costs nothing until it is looked at.
// Narrower windows show the tree over the canvas, on demand (style.css has the same width).
const treeNarrow = matchMedia("(max-width: 999px)");
const TREE_AUTO_OPEN_ROWS = 40;
const TREE_MAX_INDENT = 10;    // levels; deeper rows are not indented further
const STEP_KINDS = ["function", "create", "boolean", "transform", "operation"];
const KIND_GLYPH = { function: "ƒ", create: "■", boolean: "◆", transform: "↗", operation: "●" };
const BOOLEAN_GLYPH = { fuse: "+", cut: "−", intersect: "∩" };
const num = (x) => String(+x.toFixed(x < 10 ? 2 : 1));
const resultText = (r) => r && [
  r.type,
  r.bbox && `${r.bbox.filter((x, i) => i < 2 || x > 0).map(num).join(" × ")} mm`,
  r.volume != null && (r.volume >= 1000 ? `${num(r.volume / 1000)} cm³` : `${num(r.volume)} mm³`),
  r.area != null && `${num(r.area)} mm²`,
].filter(Boolean).join(" · ");

const TREE_FORMAT = 1;         // the buildtree.json this page reads; fields it does not know are ignored
// what a step scene can hold besides the unchanged material: [object name, legend text]
const STEP_LEGEND = [["result", "this step"], ["removed", "removed"], ["added", "added"], ["before", "before"], ["input", "inputs"]];

// onStep(node | null, {index, total, scope, bodies, context}): the step whose 3D view is
// wanted (null: none), its place among the steps of the scene (scope: their ids; bodies:
// those that are states of the part itself), and the earlier steps whose results are
// still there; left out when the version has no step scenes.
const STEP_CONTEXT_MAX = 150;  // earlier shapes drawn with a step; the newest ones if there are more
// not blue, green or red: those say "this step", "added" and "removed"
const CONTEXT_COLORS = ["#d6a57a", "#c79bd1", "#d6c56f", "#7fc7c2", "#b9a38f", "#b7b0e0"];
const CONTEXT_ALPHA = 0.55, CONTEXT_ALPHA_FLAT = 0.2;    // solids; sketches and other faces
function buildTree(box, v, gh, close, unsupported, onStep) {
  let data = null, loading = null, keep = null, shown = null, selected = null, current = null;
  let order = [];                // ids of the steps of the scene shown, in build order
  let bodies = [];               // ... of those, the states of the part(s) themselves (not the tools)
  const lastUse = new Map();     // step id -> the last step of the scene that was given its result
  const byId = new Map(), parentOf = new Map(), rows = new Map();
  const scope = h("span", { class: "bt-scope" });
  const note = h("p", { class: "bt-note", role: "status" });
  const list = h("div", { class: "bt-list", role: "tree", "aria-label": "Build tree" });
  const say = (text = "") => { note.textContent = text; };
  const kidsOf = (n) => (n.children || []).filter((c) => !keep || keep.has(c.id));
  const kindOf = (n) => (STEP_KINDS.includes(n.kind) ? n.kind : "operation");
  const glyph = (n) => (n.kind === "boolean" && Object.hasOwn(BOOLEAN_GLYPH, n.name) ? BOOLEAN_GLYPH[n.name] : KIND_GLYPH[kindOf(n)]);
  // Link to the line on GitHub; only for a plain path inside the repository.
  const source = (n) => {
    const segs = typeof n.file === "string" ? n.file.split("/") : [];
    if (!gh || !Number.isInteger(n.line) || !segs.length || segs.some((seg) => !seg || seg === "." || seg === "..")) return null;
    return `${gh}/blob/${v.commit}/${segs.map(encodeURIComponent).join("/")}#L${n.line}`;
  };

  const setOpen = (id, open) => {
    const r = rows.get(id);
    if (!r || !r.kids.length) return;
    if (open && !r.sub.childElementCount) r.sub.append(...r.kids.map((c) => row(c, r.depth + 1)));
    r.sub.hidden = !open;
    r.head.setAttribute("aria-expanded", String(open));
  };
  // One row is in the tab order (the tree is one tab stop; arrow keys move inside it).
  const setCurrent = (id, focus) => {
    rows.get(current)?.head.setAttribute("tabindex", "-1");
    current = id;
    const head = rows.get(id)?.head;
    head?.setAttribute("tabindex", "0");
    if (focus) head?.focus({ preventScroll: true });
  };
  // Make a node's row exist (open the functions it is in), scroll to it and flash it.
  const reveal = (id, focus = true) => {
    const path = [];
    for (let p = parentOf.get(id); p; p = parentOf.get(p.id)) path.unshift(p.id);
    for (const p of path) setOpen(p, true);
    const r = rows.get(id);
    if (!r) return;
    setCurrent(id, focus);
    r.head.scrollIntoView({ block: "center", behavior: "smooth" });
    r.head.classList.remove("flash");
    void r.head.offsetWidth;            // restart the animation
    r.head.classList.add("flash");
  };
  const select = (id) => {
    const was = selected;
    if (was != null) {
      rows.get(was)?.head.setAttribute("aria-selected", "false");
      rows.get(was)?.detail.replaceChildren();
    }
    selected = was === id ? null : id;
    if (onStep) {
      onStep(selected == null ? null : byId.get(id),
        { index: order.indexOf(id), total: order.length, scope: order, bodies, context: selected == null ? [] : before(id) });
    }
    if (selected == null) return;
    const n = byId.get(id), r = rows.get(id), href = source(n);
    const from = (n.inputs || []).filter((i) => byId.has(i) && (!keep || keep.has(i)));
    r.head.setAttribute("aria-selected", "true");
    r.detail.append(...clean([
      n.src && h("code", { class: "bt-src" }, n.src),
      h("div", {}, [resultText(n.result), n.ms != null && `${n.ms} ms`].filter(Boolean).join(" · ")),
      from.length > 0 && h("div", {}, "made from ", from.map((i) =>
        h("button", { class: "bt-ref", title: "Show this step", onclick: () => reveal(i) }, `#${i} ${byId.get(i).name}`))),
      href && h("a", { href, target: "_blank", rel: "noopener" }, icon("code"),
        ` ${n.file}:${n.line}`, n.kind === "function" ? " (definition)" : ""),
    ]));
  };
  const onKey = (e, n) => {
    if (e.target !== e.currentTarget) return;       // a key on the chevron is the chevron's
    const r = rows.get(n.id), open = r.kids.length > 0 && !r.sub.hidden;
    const visible = () => [...list.querySelectorAll(".bt-row")].filter((el) => el.offsetParent);
    const go = (el) => { if (el) { setCurrent(+el.dataset.id, true); el.scrollIntoView({ block: "nearest" }); } };
    const step = (by) => { const all = visible(); go(all[all.indexOf(r.head) + by]); };
    const keys = {
      Enter: () => select(n.id),
      " ": () => select(n.id),
      ArrowDown: () => step(1),
      ArrowUp: () => step(-1),
      ArrowRight: () => (open ? step(1) : setOpen(n.id, true)),
      ArrowLeft: () => (open ? setOpen(n.id, false) : go(rows.get(parentOf.get(n.id)?.id)?.head)),
      Home: () => go(visible()[0]),
      End: () => go(visible().at(-1)),
    };
    if (!Object.hasOwn(keys, e.key) || e.ctrlKey || e.metaKey || e.altKey) return;
    e.preventDefault();
    keys[e.key]();
  };

  function row(n, depth) {
    const kids = kidsOf(n);
    const toggle = (e) => { e.stopPropagation(); setOpen(n.id, sub.hidden); };
    const head = h("div", { class: `bt-row ${kindOf(n)}`, style: `--d:${Math.min(depth, TREE_MAX_INDENT)}`,
        role: "treeitem", "aria-level": depth + 1, "aria-selected": "false", "aria-expanded": kids.length ? "false" : null,
        tabindex: "-1", "data-id": n.id,
        title: [n.src, resultText(n.result)].filter(Boolean).join("\n"),
        onclick: () => { setCurrent(n.id); select(n.id); },
        onkeydown: (e) => onKey(e, n) },
      kids.length ? h("button", { class: "bt-twist", "aria-label": "Show or hide the steps inside", tabindex: "-1", onclick: toggle }, icon("chevron"))
                  : h("span", { class: "bt-twist" }),
      h("span", { class: `bt-kind ${kindOf(n)}`, title: kindOf(n), "aria-hidden": "true" }, glyph(n)),
      h("span", { class: "bt-id" }, `#${n.id}`),
      h("span", { class: "bt-name" }, String(n.name ?? "")),
      h("span", { class: "bt-args" }, n.args ? `(${n.args})` : n.kind === "function" ? "()" : ""),
      h("span", { class: "bt-dim" }, n.result?.bbox ? n.result.bbox.filter((x, i) => i < 2 || x > 0).map(num).join(" × ") : ""));
    if (n.kind === "function") head.ondblclick = toggle;
    const detail = h("div", { class: "bt-detail", style: `--d:${Math.min(depth, TREE_MAX_INDENT)}` });
    const sub = h("div", { class: "bt-kids", role: "group", hidden: true });
    rows.set(n.id, { head, detail, sub, kids, depth });
    return h("div", { class: "bt-item", role: "none" }, head, detail, sub);
  }

  // The results that are still there when a step (or a function's last step) is made:
  // those of the earlier steps of the scene that no step up to it has used.
  // A result that several steps use (a body measured by one step and cut by a later one)
  // stays until the last of them; what the step itself works on is in its own scene.
  const before = (id) => {
    const n = byId.get(id), at = n.kind === "function" ? n.output : id;
    if (!Number.isInteger(at) || !order.includes(at)) return [];
    const own = new Set(byId.get(at).inputs || []), live = [];
    for (const s of order) {
      if (s >= at) break;
      if (!own.has(s) && !(lastUse.get(s) <= at)) live.push(s);
    }
    return live.map((i) => ({ id: i, name: String(byId.get(i).name ?? "") }));
  };
  // Walk the steps in build order; from a function (or nothing) to the nearest step.
  // focus: move the keyboard focus to the step's row (not when the step bar asked).
  const stepBy = (by, focus = true) => {
    if (!data || !order.length) return;
    let i = selected == null ? (by > 0 ? 0 : order.length - 1) : order.indexOf(selected);
    if (selected != null) {
      i = i >= 0 ? i + by : by > 0 ? order.findIndex((id) => id > selected) : order.findLastIndex((id) => id < selected);
    }
    if (i < 0 || i >= order.length) return;
    reveal(order[i], focus);
    select(order[i]);
  };
  const expandAll = (open) => {
    if (!data || !rows.size) return;                // still loading, or nothing to show
    if (open) for (let todo = [data.root]; todo.length;) { const n = todo.pop(); setOpen(n.id, true); todo.push(...kidsOf(n)); }
    else {
      for (const id of rows.keys()) setOpen(id, id === data.root.id);
      setCurrent(data.root.id);                     // the row that had the focus may be hidden now
    }
  };
  const draw = (name) => {
    const ids = data.parts[name]?.nodes;
    keep = Array.isArray(ids) ? new Set(ids) : null;
    rows.clear();
    selected = current = null;
    let steps = 0;
    for (const [id, n] of byId) if (n.kind !== "function" && (!keep || keep.has(id))) steps++;
    order = [...byId.keys()].filter((id) => byId.get(id).kind !== "function" && (!keep || keep.has(id))).sort((a, b) => a - b);
    lastUse.clear();
    for (const s of order) for (const i of byId.get(s).inputs || []) lastUse.set(i, s);
    // A part's own states: from its last step back along what each step worked on.
    bodies = [];
    for (const part of keep ? [data.parts[name]] : Object.values(data.parts)) {
      for (let n = byId.get(part?.result), seen = new Set(); n && !seen.has(n.id); n = byId.get(n.target)) {
        seen.add(n.id);
        bodies.push(n.id);
      }
    }
    scope.textContent = `${keep ? name : "all parts"} · ${plural(steps, "step")}`;
    list.replaceChildren(row(data.root, 0));
    setCurrent(data.root.id);
    // open level by level while the tree still fits a screen or so
    let level = [data.root], count = 1;
    while (level.length) {
      const next = level.flatMap(kidsOf);
      if (!next.length || count + next.length > TREE_AUTO_OPEN_ROWS) break;
      for (const n of level) setOpen(n.id, true);
      count += next.length;
      level = next;
    }
    if (count === 1) setOpen(data.root.id, true);
    list.scrollTop = 0;
  };
  // One request, however often the scene changes while it is on its way. Resolves to
  // false for a file written by newer tools than this page knows.
  const load = () => (loading ||= api(fileUrl(v, "buildtree.json")).then((loaded) => {
    if (loaded.format !== TREE_FORMAT || !loaded.root || !loaded.parts) return false;
    for (const todo = [[loaded.root, null]]; todo.length;) {
      const [n, parent] = todo.pop();
      byId.set(n.id, n);
      parentOf.set(n.id, parent);
      for (const c of n.children || []) todo.push([c, n]);
    }
    data = loaded;
    return true;
  }).catch((e) => { loading = null; throw e; }));   // a failed load is tried again next time

  box.replaceChildren(
    h("header", { class: "bt-head" }, h("strong", {}, "Build tree"), scope, h("span", { class: "bt-actions" },
      onStep && h("button", { class: "bt-btn", title: "Show the previous step in 3D", "aria-label": "Previous step", onclick: () => stepBy(-1) }, icon("prev")),
      onStep && h("button", { class: "bt-btn", title: "Show the next step in 3D", "aria-label": "Next step", onclick: () => stepBy(1) }, icon("next")),
      h("button", { class: "bt-btn", title: "Open every function", onclick: () => expandAll(true) }, "expand"),
      h("button", { class: "bt-btn", title: "Close all but the first level", onclick: () => expandAll(false) }, "collapse"),
      h("button", { class: "bt-btn", title: "Hide the build tree", "aria-label": "Hide the build tree", onclick: close }, icon("close")))),
    note, list);

  return {
    stepBy,
    // Leave the step view; quiet: without asking for the scene to be drawn again.
    deselect(quiet = false) {
      if (selected == null) return;
      if (!quiet) return select(selected);
      rows.get(selected)?.head.setAttribute("aria-selected", "false");
      rows.get(selected)?.detail.replaceChildren();
      selected = null;
    },
    async show(name) {
      if (shown === name) return;
      shown = name;
      if (!data) {
        say("Loading…");
        try {
          if (!await load()) { shown = null; return unsupported(); }
        } catch (e) {
          shown = null;
          return say(`The build tree could not be loaded: ${e.message}`);
        }
        if (shown !== name) return;                 // the scene changed meanwhile: that call draws
      }
      draw(name);
      say(data.truncated ? "The build was too long to record in full; the tree stops early." : "");
    },
  };
}

// ---- 3D viewer (three-cad-viewer) ---------------------------------------------
let viewer = null, display = null, sceneToken = 0, currentShapes = null, resizeTimer = null;
let currentBox = null;         // bounding box of what the viewer shows
const sceneCache = new Map();  // url -> {data, size}: the step scenes used last, oldest first
let sceneCacheSize = 0;
const sceneLoading = new Map(); // url -> the request that is on its way
const SCENE_CACHE_CHARS = 120e6;
const PLAIN = ["kept", "added", "result"];   // the objects of a step scene that are its result
const PLAIN_COLOR = "#b0b8c8";
const STEP_RESULT_COLOR = "#2f6fe0";

function disposeViewer() {
  try { viewer?.dispose(); } catch (e) { console.warn(e); }
  viewer = display = currentShapes = currentBox = null;
}

// Scene data of a URL; remember: keep it for the next steps (they share most of it).
function getScene(url, remember) {
  const hit = sceneCache.get(url);
  if (hit) {
    sceneCache.delete(url);
    sceneCache.set(url, hit);
    return Promise.resolve(hit.data);
  }
  if (!remember) return api(url);
  if (sceneLoading.has(url)) return sceneLoading.get(url);      // asked for already: one request
  const load = (async () => {
    const r = await fetch(url);
    if (!r.ok) throw Object.assign(new Error(`HTTP ${r.status}`), { status: r.status });
    const text = await r.text(), data = JSON.parse(text);
    sceneCacheSize += text.length - (sceneCache.get(url)?.size || 0);
    sceneCache.delete(url);
    sceneCache.set(url, { data, size: text.length });
    for (const [old, entry] of sceneCache) {
      if (sceneCacheSize <= SCENE_CACHE_CHARS || old === url) break;
      sceneCache.delete(old);
      sceneCacheSize -= entry.size;
    }
    return data;
  })().finally(() => sceneLoading.delete(url));
  sceneLoading.set(url, load);
  return load;
}

// The box around boxes given as [xmin, ymin, zmin, xmax, ymax, zmax]; null for none.
function unionBox(boxes) {
  const all = boxes.filter((b) => Array.isArray(b) && b.length === 6 && b.every(Number.isFinite));
  if (!all.length) return null;
  const m = (f, i) => f(...all.map((b) => b[i]));
  return { xmin: m(Math.min, 0), ymin: m(Math.min, 1), zmin: m(Math.min, 2),
           xmax: m(Math.max, 3), ymax: m(Math.max, 4), zmax: m(Math.max, 5) };
}
const sameBox = (a, b) => !!a && !!b && ["xmin", "ymin", "zmin", "xmax", "ymax", "zmax"].every((k) => a[k] === b[k]);

// Is box b near enough to box a that a camera looking at a still shows b well?
function sameView(a, b) {
  if (!a || !b) return false;
  if (sameBox(a, b)) return true;
  const axes = ["x", "y", "z"];
  const diag = (bb) => Math.hypot(...axes.map((k) => bb[`${k}max`] - bb[`${k}min`]));
  const apart = Math.hypot(...axes.map((k) => (a[`${k}max`] + a[`${k}min`] - b[`${k}max`] - b[`${k}min`]) / 2));
  const da = diag(a), db = diag(b);
  return da > 0 && db > 0 && db / da > 0.4 && db / da < 2.5 && apart < Math.max(da, db) / 2;
}

// keep: a step of the scene being shown - the old picture stays until the new one is
//   there, and the camera stays where it is if the new one is about the same place;
// plain: draw a step scene as its result only, in one colour;
// context: [{url, name, color}] step scenes whose results are drawn along, translucent;
// frame: the box the viewer is to take as the scene's, whatever is drawn (the same one
//   for every step of a part, so the camera never has a reason to move);
// done(names of the step's own objects | null, error): how it went (only with keep).
async function renderScene(box, url, { keep = false, plain = false, context = [], frame = null, done } = {}) {
  const token = ++sceneToken;
  if (!keep || !viewer) {
    disposeViewer();
    box.replaceChildren(h("div", { class: "state" }, "Loading 3D view…"));
  }
  try {
    const [tcv, data, ...around] = await Promise.all([import(VIEWER_JS), getScene(url, keep),
      ...context.map((c) => getScene(c.url, true).catch(() => null))]);     // a step can do without one of them
    if (token !== sceneToken) return;
    const view = keep && viewer ? { camera: viewer.getCameraLocationSettings(), box: currentBox, ...viewerState() } : null;
    const names = [];
    const result = (shapes) => (Array.isArray(shapes.parts) ? shapes.parts.filter((p) => PLAIN.includes(p.name)) : []);
    currentShapes = () => {
      const shapes = tcv.decodeInstancedFormat(structuredClone(data));
      if (plain) {
        shapes.parts = result(shapes);
        for (const p of shapes.parts) Object.assign(p, { color: PLAIN_COLOR, alpha: 1 });
      }
      names.splice(0, names.length, ...(shapes.parts || []).map((p) => String(p.name)));
      // what this step made stands out from what was built before it
      if (!plain) for (const p of shapes.parts || []) if (p.name === "result") p.color = STEP_RESULT_COLOR;
      const earlier = { version: shapes.version, name: "built before", id: `${shapes.id}/built before`, loc: shapes.loc, parts: [] };
      context.forEach((c, i) => {
        if (!around[i]) return;
        const parts = result(tcv.decodeInstancedFormat(structuredClone(around[i])));
        parts.forEach((p, k) => {
          const name = parts.length > 1 ? `${c.name} (${k + 1})` : c.name;
          earlier.parts.push(Object.assign(p, { name, id: `${earlier.id}/${name}`, color: c.color,
            alpha: p.subtype === "solid" ? CONTEXT_ALPHA : CONTEXT_ALPHA_FLAT }));
        });
      });
      if (earlier.parts.length) shapes.parts.push(earlier);
      if (frame) shapes.bb = { ...frame };
      return shapes;
    };
    const bb = frame || data.shapes?.bb || null;
    draw(box, tcv, view && sameView(view.box, bb) ? view : null);
    currentBox = bb;
    done?.(names, null);
  } catch (e) {
    if (token !== sceneToken) return;
    if (done) return done(null, e);
    box.replaceChildren(h("div", { class: "state" }, `3D view failed: ${e.message}`));
  }
}

// The viewer is sized from the page, not put in a scroll box: the frame breaks out of
// the text column to the full window width, the canvas takes that width and most of
// the window height, and the tree / tools float over the canvas ("glass" mode).
const MIN_HEIGHT = 120;
const VIEWER_CHROME = 18;  // px the viewer adds around its canvas (margins + borders)
const VIEWER_TOOLBAR = 60; // px the viewer adds above its canvas (toolbar); corrected by trim()
// The frame's size is fixed by CSS (window width; height minus top bar and drawer bar), so it
// is the same before, while and after a scene loads; the canvas is fitted into it.
function viewerSize(box) {
  const cadWidth = Math.max(300, box.clientWidth - VIEWER_CHROME);
  const height = Math.max(MIN_HEIGHT, box.clientHeight - VIEWER_TOOLBAR);
  return { cadWidth, height, treeWidth: Math.min(260, Math.round(cadWidth * 0.45)) };
}

// Correct the estimates above against what the viewer actually rendered: shrink the
// canvas by any horizontal overflow, and make the viewer exactly as tall as its box.
function trim(box, size) {
  const style = getComputedStyle(box);
  const room = box.clientHeight - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom);
  const over = Math.max(0, box.scrollWidth - box.clientWidth);
  const tooTall = box.firstElementChild.offsetHeight - room;
  const height = Math.max(MIN_HEIGHT, Math.round(size.height - tooTall));
  if (over || height !== size.height) {
    viewer.resizeCadView(Math.max(200, size.cadWidth - over), size.treeWidth, height, true);
  }
}

// What the user set in the viewer and a step must not undo: the tool tab, the clip
// planes, the display toggles, and which objects are hidden.
const VIEWER_STATE = ["axes", "axes0", "grid", "ortho", "transparent", "blackEdges", "clipIntersection",
  "clipPlaneHelpers", "clipObjectColors", "clipNormal0", "clipNormal1", "clipNormal2",
  "clipSlider0", "clipSlider1", "clipSlider2"];
function viewerState() {
  try {
    const settings = {};
    for (const key of VIEWER_STATE) {
      const value = viewer.state.get(key);
      if (value !== undefined) settings[key] = value;
    }
    return { settings, tab: viewer.state.get("activeTab"), shown: viewer.getStates() };
  } catch (e) {
    console.warn(e);
    return {};
  }
}

// view: {camera, settings, tab, shown} of the viewer this one replaces (see renderScene).
function draw(box, tcv, view = null) {
  const camera = view?.camera;
  const make = currentShapes;
  disposeViewer();
  currentShapes = make;
  const mount = h("div");
  box.replaceChildren(mount);
  const dark = matchMedia("(prefers-color-scheme: dark)");
  const options = {
    ...viewerSize(box), theme: dark.matches ? "dark" : "light", glass: true, tools: true,
    pinning: false, up: "Z", axes: false, grid: [false, false, false], ortho: true, collapse: 1,
    ...view?.settings,
  };
  display = new tcv.Display(mount, options);
  viewer = new tcv.Viewer(display, options, () => {});
  viewer.render(make(),
    { ambientIntensity: 1.0, directIntensity: 1.1, metalness: 0.3, roughness: 0.65,
      edgeColor: 0x707070, defaultOpacity: 0.5, normalLen: 0 },
    options);
  if (camera) {
    try {
      viewer.setCameraLocationSettings(camera.position, camera.quaternion, camera.target, camera.zoom);
    } catch (e) { console.warn(e); }
  }
  if (view?.shown) {
    try {          // objects the new picture has too keep being hidden / shown
      const now = viewer.getStates(), again = {};
      for (const [path, state] of Object.entries(view.shown)) {
        if (path in now && String(now[path]) !== String(state)) again[path] = state;
      }
      if (Object.keys(again).length) viewer.setStates(again);
      if (view.tab && view.tab !== "tree") viewer.setActiveTab?.(view.tab);
    } catch (e) { console.warn(e); }
  }
  const fit = () => {
    if (!viewer || !box.isConnected) return;
    const size = viewerSize(box);
    viewer.resizeCadView(size.cadWidth, size.treeWidth, size.height, true);
    trim(box, size);
  };
  trim(box, options);
  // On a phone-sized canvas the floating tree would sit on top of the model.
  if (options.cadWidth < 700 || options.height < 420) viewer.showToolsPanel(false);
  window.onresize = () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(fit, 100); };
  dark.onchange = () => viewer?.setTheme(dark.matches ? "dark" : "light");
}

// ---- router --------------------------------------------------------------------
let routeToken = 0;   // a slow page load must not paint over a newer navigation
const stale = (token) => token !== routeToken;
async function route() {
  const token = ++routeToken;
  sceneToken++;
  disposeViewer();
  window.onresize = document.onclick = document.onkeydown = treeNarrow.onchange = null;
  document.body.classList.remove("fixed");
  setDrawer = () => {};
  const m = location.pathname.match(/^\/m\/([a-z0-9_]+)(?:\/([^/]+))?\/?$/);
  try {
    await (m ? showModel(token, m[1], m[2]) : showIndex(token));
  } catch (e) {
    if (stale(token)) return;
    setBar();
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
const topBar = document.querySelector(".top");
new ResizeObserver(() => document.documentElement.style.setProperty("--top", `${topBar.offsetHeight}px`)).observe(topBar);
window.addEventListener("popstate", route);
route();
