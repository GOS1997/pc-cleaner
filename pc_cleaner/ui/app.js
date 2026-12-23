// PC Cleaner UI. Talks to Python through window.pywebview.api (see pc_cleaner/app.py).
"use strict";

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
let api = null;
let R = null;        // last scan result
let S = null;        // settings
let view = "overview";
let detailCat = null;
let sel = new Set(); // ticked ids on the detail page
let needRescan = false;

const ICONS = {
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3.5 3 14.5 0 18M12 3c-3 3.5-3 14.5 0 18"/>',
  grid: '<rect x="4" y="4" width="7" height="7" rx="2"/><rect x="13" y="4" width="7" height="7" rx="2"/><rect x="4" y="13" width="7" height="7" rx="2"/><rect x="13" y="13" width="7" height="7" rx="2"/>',
  spark: '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 16l.7 1.8 1.8.7-1.8.7L19 21l-.7-1.8-1.8-.7 1.8-.7z"/>',
  code: '<path d="M8 7l-5 5 5 5M16 7l5 5-5 5M14 4l-4 16"/>',
  window: '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M3 9h18M7 6.5h.01M10 6.5h.01"/>',
  cube: '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M4 7.5l8 4.5 8-4.5M12 12v9"/>',
  chip: '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
  box: '<path d="M3 8l2-4h14l2 4v11a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z"/><path d="M3 8h18M10 12h4"/>',
  ghost: '<path d="M5 21V10a7 7 0 0 1 14 0v11l-2.5-2-2.3 2-2.2-2-2.2 2-2.3-2z"/><path d="M9.5 10h.01M14.5 10h.01"/>',
  trash: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
  folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  disk: '<rect x="3" y="5" width="18" height="14" rx="3"/><path d="M7 15h.01M11 15h6"/>',
  up: '<path d="M4 17l6-6 4 4 6-7"/><path d="M15 8h5v5"/>',
  doc: '<path d="M7 3h7l5 5v12a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',
  weight: '<path d="M6 8h12l2 12H4z"/><circle cx="12" cy="5" r="2"/>',
  flame: '<path d="M12 3c1 4 6 5.5 6 11a6 6 0 0 1-12 0c0-3 2-4.5 2-7 2 1 3 3 3 4 0-3 1-6 1-8z"/>',
};
const icon = (name) => `<svg viewBox="0 0 24 24">${ICONS[name] || ""}</svg>`;

function fmt(b) {
  b = b || 0;
  if (b >= 1024 ** 4) return [(b / 1024 ** 4).toFixed(2), "TB"];
  if (b >= 1024 ** 3) return [(b / 1024 ** 3).toFixed(2), "GB"];
  if (b >= 1024 ** 2) return [(b / 1024 ** 2).toFixed(1), "MB"];
  if (b >= 1024) return [(b / 1024).toFixed(0), "KB"];
  return [String(b), "B"];
}
const fmtS = (b) => fmt(b).join(" ");
const num = (n) => (n || 0).toLocaleString("en-US");

function when(ts) {
  const d = new Date(ts * 1000), now = new Date();
  const hm = d.toTimeString().slice(0, 5);
  if (d.toDateString() === now.toDateString()) return t("today", hm);
  const y = new Date(now); y.setDate(now.getDate() - 1);
  if (d.toDateString() === y.toDateString()) return t("yesterday", hm);
  return `${d.getFullYear()}/${d.getMonth() + 1}/${d.getDate()} ${hm}`;
}

// "about 3 months ago" for estimated times (Apps: last opened).
function ago(ts) {
  const days = (Date.now() / 1000 - ts) / 86400;
  if (days < 60) return t("agoDays", days);
  if (days < 730) return t("agoMonths", Math.round(days / 30));
  return t("agoYears", Math.floor(days / 365));
}
const INTRO_VERSION = 3;  // bump when the first-run notice changes: everyone sees it once more

// ---------------------------------------------------------------- selection rules
const cat = (id) => R && R.categories.find((c) => c.id === id);
const core = () => R.categories.filter((c) => !c.extra);           // what the totals and the donut count
// Cards: optional tools once switched on; other categories only when something was found (no tool names people don't have).
const shown = () => R.categories.filter((c) => (c.extra ? !c.off : c.id === "bin" || c.items.length));
// These cover particular tools: name the ones found on this computer instead of a fixed list.
const TOOL_CATS = new Set(["app", "ai_app", "dev", "models", "shader"]);
const shortText = (c) => (TOOL_CATS.has(c.id) && c.items.length
  ? [...new Set(c.items.map((it) => it.app))].slice(0, 4).join(LANG === "zh" ? "、" : ", ") : catShort(c));
const disabledApps = (cid) => new Set((S.disabled_apps || {})[cid] || []);
function inOneTap(c) { return c.pick === "auto" && !!S.categories[c.id]; }
function oneTapItems() {
  if (!R) return [];
  const out = [];
  for (const c of R.categories) {
    if (!inOneTap(c)) continue;
    const off = disabledApps(c.id);
    for (const it of c.items) if (!off.has(it.app)) out.push(it);
  }
  return out;
}
const sum = (items) => items.reduce((a, it) => a + it.size, 0);

// ---------------------------------------------------------------- modal
function modal(title, body, buttons) {
  return new Promise((resolve) => {
    $("mTitle").textContent = title;
    $("mBody").innerHTML = body;
    const box = $("mBtns");
    box.innerHTML = "";
    for (const b of buttons) {
      const el = document.createElement("button");
      el.className = "btn " + (b.cls || "plain");
      el.textContent = b.text;
      el.onclick = () => { $("modal").classList.add("hidden"); resolve(b.value); };
      box.appendChild(el);
    }
    $("modal").classList.remove("hidden");
  });
}

// ---------------------------------------------------------------- scan
function startScanAndWait() {
  return new Promise((resolve) => { scanDone = resolve; startScan(); });
}
let scanDone = null;

async function startScan() {
  await api.start_scan();
  $("scanBtn").classList.add("spin");
  $("progress").classList.remove("hidden");
  if (!R) { $("totalNum").textContent = "--"; }
  const tick = async () => {
    const p = await api.progress();
    $("totalItems").textContent = p.text === "start" || !p.text ? t("start") : p.text === "done" ? t("done")
      : t("scanCat", catNameById(p.text));
    $("progressBar").style.width = Math.round((p.frac || 0) * 100) + "%";
    if (p.scanning) return setTimeout(tick, 300);
    $("scanBtn").classList.remove("spin");
    $("progress").classList.add("hidden");
    if (p.error) { $("totalItems").textContent = t("scanFailed"); return; }
    R = await api.result();
    needRescan = false;
    rankSel.clear();
    renderAll();
    if (scanDone) { const f = scanDone; scanDone = null; f(); }
  };
  setTimeout(tick, 200);
}

// Category name before the first scan result exists (progress text is a category id).
const CAT_EN = { temp: "Temp files", browser: "Browser cache", app: "App caches", ai_app: "AI app caches", dev: "Developer caches",
  winx: "Windows extras", models: "AI models", shader: "Graphics shader cache", installers: "Old installers",
  leftovers: "Uninstall leftovers", macx: "Mac extras", xcode: "Xcode extras", files: "Downloads files",
  big: "Large files", apps: "Apps" };
const catNameById = (id) => catName({ id, name: id === "bin" ? t("bin") : CAT_EN[id] || id });
// Mac without Full Disk Access: the Trash cannot be looked into.
const binCount = (c) => (c.unknown ? t("binUnknown") : t("items", num(c.files)));

// ---------------------------------------------------------------- overview
function renderOverview() {
  if (!R) return;
  const total = core().reduce((a, c) => a + c.size, 0);
  const files = core().reduce((a, c) => a + c.files, 0);
  const [n, u] = fmt(total);
  $("totalNum").textContent = n; $("totalUnit").textContent = u;
  $("totalItems").textContent = t("files", num(files));
  $("lastScan").textContent = t("lastScan", when(R.time));

  const one = sum(oneTapItems());
  const bin = cat("bin").size;
  const review = total - one - bin;
  const parts = [
    { name: t("oneTap"), color: "#FF9F0A", size: one, sub: t("safeSub") },
    { name: t("toReview"), color: "#BF5AF2", size: review, sub: t("youPick") },
    { name: t("bin"), color: "#FF6482", size: bin, sub: binCount(cat("bin")) },
  ];
  $("stats").innerHTML = parts.map((p) => `<div class="stat"><div class="lbl"><span class="dot" style="background:${p.color}"></span>${p.name}</div>
    <div class="val">${fmtS(p.size)}</div><div class="sub">${p.sub}</div></div>`).join("");
  drawDonut(parts, total);

  const d = R.disk;
  $("diskChip").textContent = t("total", fmtS(d.total));
  const biggest = [...core()].sort((a, b) => b.size - a.size)[0];
  const tiles = [
    { cls: "t1", ic: "disk", k: t("freeNow"), v: fmt(d.free), s: t("ofDrive", Math.round(d.free / d.total * 100)) },
    { cls: "t2", ic: "up", k: t("afterClean"), v: fmt(d.free + one), s: `+${fmtS(one)}` },
    { cls: "t3", ic: "flame", k: t("biggestTile"), v: fmt(biggest.size), s: catName(biggest) },
  ];
  $("tiles").innerHTML = tiles.map((x) => `<div class="tile ${x.cls}"><div class="ic">${icon(x.ic)}</div>
    <div class="k">${x.k}</div><div class="v">${x.v[0]}<small>${x.v[1]}</small></div><div class="s">${esc(x.s)}</div></div>`).join("");
  $("barUsed").style.width = ((d.used - one) / d.total * 100) + "%";
  $("barGain").style.width = (one / d.total * 100) + "%";
  $("diskNote").textContent = t("diskNote", fmtS(d.used), fmtS(one));

  $("grid").innerHTML = shown().map((c) => {
    const badge = c.view ? `<span class="badge manual">${t("viewOnly")}</span>`
      : c.pick === "manual" ? `<span class="badge manual">${t("badgePick")}</span>`
      : inOneTap(c) ? `<span class="badge">${t("badgeAuto")}</span>` : `<span class="badge manual">${t("badgeOff")}</span>`;
    const count = c.id === "bin" ? binCount(c) : c.id === "apps" ? t("appsN", c.items.length)
      : c.id === "files" || c.id === "big" ? t("files", num(c.items.length)) : t("places", num(c.items.length), c.items.length);
    return `<button class="cat-card" data-cat="${c.id}" aria-label="${esc(catName(c))}">${badge}<div class="cat-icon">${icon(c.icon)}</div>
      <div class="t">${esc(catName(c))}</div><div class="sz">${c.id === "apps" ? count : `${fmtS(c.size)} <span class="faint small">· ${count}</span>`}</div>
      <div class="d">${esc(shortText(c))}</div></button>`;
  }).join("");
  document.querySelectorAll(".cat-card").forEach((el) => (el.onclick = () => openDetail(el.dataset.cat)));
  renderMore();

  $("fab").classList.toggle("ready", one > 0);
  $("fabLabel").textContent = one > 0 ? fmtS(one) : t("clean");
}

// "Free up even more": optional tools still off, plus the OS's own storage cleanup.
function renderMore() {
  const off = R.categories.filter((c) => c.off);
  $("moreList").innerHTML = off.map((c) => `<div class="set-row" data-on="${c.id}"><span class="ci" style="background:${c.color}">${icon(c.icon)}</span>
      <div class="tx"><div>${esc(catName(c))}</div><div>${esc(catShort(c))}</div></div><button class="pill-btn">${t("turnOn")}</button></div>`).join("")
    + `<div class="set-row" id="moreSys"><span class="ci" style="background:#3a3a3c">${icon("disk")}</span>
      <div class="tx"><div>${t("sysClean")}</div><div>${t("sysCleanSub")}</div></div><button class="pill-btn">${t("openSettingsBtn")}</button></div>`;
  document.querySelectorAll("#moreList [data-on]").forEach((row) => (row.onclick = () => setExtra(row.dataset.on, true)));
  $("moreSys").onclick = () => api.open_storage_settings();
}

async function setExtra(id, on) {
  S.extras[id] = on;
  await api.save_settings(S);
  if (view === "settings") renderSettings();
  startScan();
}

function drawDonut(parts, total) {
  const r = 46, C = 2 * Math.PI * r, gap = parts.filter((p) => p.size > 0).length > 1 ? 4 : 0;
  let off = 0, html = `<circle cx="60" cy="60" r="${r}" stroke="rgba(255,255,255,.1)" stroke-width="20" fill="none"/>`;
  if (total > 0) {
    for (const p of parts) {
      if (!p.size) continue;
      const len = Math.max(p.size / total * C - gap, 1.5);
      html += `<circle cx="60" cy="60" r="${r}" fill="none" stroke="${p.color}" stroke-width="20"
        stroke-dasharray="${len} ${C - len}" stroke-dashoffset="${-off}"/>`;
      off += p.size / total * C;
    }
  }
  $("donut").innerHTML = html;
}

// ---------------------------------------------------------------- views
function show(v) {
  view = v;
  for (const id of ["overview", "ranking", "search", "detail", "history", "settings"]) $("view-" + id).classList.toggle("hidden", id !== v);
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.dataset.view === v));
  const detail = v === "detail";
  $("backBtn").classList.toggle("hidden", !detail);
  $("topbar").classList.toggle("detail", detail);
  document.querySelector(".dock").classList.toggle("hidden", detail);
  $("actionbar").classList.toggle("hidden", !detail);
  $("topbarTitle").textContent = detail ? catName(cat(detailCat)) : t(v === "ranking" ? "biggest" : v);
  if (v === "ranking") renderRanking(); else $("rankbar").classList.add("hidden");
  $("main").scrollTop = 0;
  onScroll();
  if (v === "history") renderHistory();
  if (v === "search") openSearch();
  if (v === "settings") renderSettings();
  if (v === "overview" && needRescan) startScan();
}

function onScroll() { $("topbar").classList.toggle("solid", $("main").scrollTop > 60 || view === "detail"); }

// ---------------------------------------------------------------- detail
let kindF = "all", ageF = 0;
const KINDS = ["photo", "pdf", "word", "excel", "ppt", "video", "other"];
function visibleItems(c) {
  if (c.id !== "files") return c.items;
  const now = Date.now() / 1000;
  return c.items.filter((it) => (kindF === "all" || it.app === kindF) && (!ageF || now - it.newest > ageF * 86400));
}

function rowHtml(c, it) {
  if (c.id === "apps") {
    const used = it.newest ? t("lastUsed", t("approx", ago(it.newest))) : t("lastUnknown");
    return `<div class="row view" data-id="${it.id}"><div class="main"><div class="l">${esc(it.label)}${it.store ? `<span class="tag">${t("storeApp")}</span>` : ""}</div>
      <div class="p">${esc(used)}${it.app ? " · " + esc(it.app) : ""}</div></div>
      <span class="s">${it.size ? fmtS(it.size) : `<span class="faint small">${t("sizeUnknown")}</span>`}</span>
      ${it.path ? `<button class="open" title="${t("openExplorer")}" data-path="${esc(it.path)}">${icon("folder")}</button>` : ""}</div>`;
  }
  const check = c.view ? "" : `<span class="check"></span>`;
  const sub = c.id === "files" ? t("changedOn", when(it.newest)) : it.path + (it.newest ? t("changed", when(it.newest)) : "");
  return `<div class="row ${c.view ? "view" : ""}" data-id="${it.id}">${check}
      <div class="main"><div class="l">${esc(c.extra ? it.label : L(it.label))}</div><div class="p">${esc(sub)}</div></div>
      <span class="s">${fmtS(it.size)}</span><button class="open" title="${t("openExplorer")}" data-path="${esc(it.path)}">${icon("folder")}</button></div>`;
}

function renderChips() {
  const c = cat(detailCat);
  const isFiles = c.id === "files";
  $("dKinds").classList.toggle("hidden", !isFiles);
  $("dAges").classList.toggle("hidden", !isFiles);
  if (!isFiles) return;
  const have = new Set(c.items.map((it) => it.app));
  $("dKinds").innerHTML = ["all", ...KINDS.filter((k) => have.has(k))].map((k) =>
    `<button class="chipbtn ${kindF === k ? "active" : ""}" data-k="${k}">${t(k === "all" ? "kAll" : "k" + k)}</button>`).join("");
  $("dAges").innerHTML = [0, 30, 180, 365].map((d) =>
    `<button class="chipbtn ${ageF === d ? "active" : ""}" data-a="${d}">${t(d ? "age" + d : "ageAll")}</button>`).join("");
  document.querySelectorAll("#dKinds [data-k]").forEach((b) => (b.onclick = () => { kindF = b.dataset.k; renderList(); }));
  document.querySelectorAll("#dAges [data-a]").forEach((b) => (b.onclick = () => { ageF = +b.dataset.a; renderList(); }));
}

function renderList() {
  const c = cat(detailCat);
  renderChips();
  const items = visibleItems(c);
  if (c.id === "bin") {
    $("dList").innerHTML = `<div class="empty">${t("binWhole")}</div>`;
  } else if (!items.length) {
    $("dList").innerHTML = `<div class="empty">${t("nothingFound")}</div>`;
  } else {
    $("dList").innerHTML = items.map((it) => rowHtml(c, it)).join("");
    if (!c.view) document.querySelectorAll("#dList .row").forEach((row) => {
      row.onclick = (e) => {
        if (e.target.closest(".open")) return;
        const i = row.dataset.id;
        sel.has(i) ? sel.delete(i) : sel.add(i);
        updateDetail();
      };
    });
    document.querySelectorAll("#dList .open").forEach((b) => (b.onclick = () => api.open_folder(b.dataset.path)));
  }
  updateDetail();
}

function openDetail(id) {
  detailCat = id;
  const c = cat(id);
  const off = disabledApps(id);
  kindF = "all"; ageF = 0;
  sel = new Set(inOneTap(c) ? c.items.filter((it) => !off.has(it.app)).map((it) => it.id) : []);
  detailHead(c);
  show("detail");
  renderList();
}

// After a rescan: show the new list, keep the filters and the ticks that still exist.
function refreshDetail() {
  const c = cat(detailCat);
  const ids = new Set(c.items.map((it) => it.id));
  sel = new Set([...sel].filter((id) => ids.has(id)));
  detailHead(c);
  renderList();
}

function detailHead(c) {
  const id = c.id;
  $("dIcon").innerHTML = icon(c.icon);
  $("dIcon").style.color = c.color;
  const [n, u] = id === "apps" ? [num(c.items.length), ""] : fmt(c.size);  // no total: many app sizes are unknown
  $("dNum").textContent = n; $("dUnit").textContent = u;
  $("dCount").textContent = id === "bin" ? binCount(c) : id === "apps" ? catShort(c)
    : c.view || id === "files" ? t("files", num(c.items.length)) : t("detailCount", num(c.files), num(c.items.length));
  $("dHelp").textContent = catHelp(c).replace("{min}", fmtS((S.big_min_mb || 500) * 1024 * 1024));
  document.querySelector("#view-detail .list-tools").classList.toggle("hidden", id === "bin" || c.view || !c.items.length);
}

function updateDetail() {
  const c = cat(detailCat);
  document.querySelectorAll("#dList .row").forEach((row) => row.classList.toggle("on", sel.has(row.dataset.id)));
  const picked = visibleItems(c).filter((it) => sel.has(it.id));
  const size = sum(picked);
  $("dSel").textContent = picked.length ? t("selected", picked.length, fmtS(size)) : "";
  const b = $("actionBtn");
  b.className = "btn " + (c.id === "bin" ? "danger" : "primary");
  $("actionbar").classList.toggle("hidden", c.id === "big");
  if (c.id === "apps") {
    b.textContent = t("appsBtn");
    b.disabled = false;
  } else if (c.id === "big") {
    b.disabled = true;
  } else if (c.id === "bin") {
    b.textContent = c.unknown ? t("emptyBinBtnUnknown") : t("emptyBinBtn", fmtS(c.size));
    b.disabled = !c.size && !c.unknown;
  } else {
    b.textContent = !picked.length ? t("selectToClean")
      : c.delete === "trash" ? t("moveToBin", fmtS(size)) : t("cleanSize", fmtS(size));
    b.disabled = !picked.length;
  }
}

async function detailAction() {
  const c = cat(detailCat);
  if (c.id === "apps") return api.open_apps_settings();
  if (c.view) return;
  if (c.id === "bin") return emptyBinFlow();
  const picked = visibleItems(c).filter((it) => sel.has(it.id));
  if (c.pick !== "auto" || c.delete === "trash") { if (!(await confirmItems(picked))) return; }
  await runClean(picked.map((it) => it.id));
}

// Names what is about to go before anything is deleted.
function confirmItems(picked) {
  const MAX = 8;
  const toBin = picked.filter((it) => it.delete === "trash").length;
  const rows = picked.slice(0, MAX).map((it) => `<li>${esc(L(it.label))} <span class="faint">${fmtS(it.size)}</span></li>`).join("")
    + (picked.length > MAX ? `<li>${t("andMore", num(picked.length - MAX))}</li>` : "");
  const all = toBin === picked.length;
  return modal(t(all ? "binItemsQ" : "cleanItemsQ", picked.length),
    `<ul class="names">${rows}</ul>${t("inTotal", fmtS(sum(picked)))}${all ? "<br>" + t("allToBin") : toBin ? t("someToBin", toBin) : ""}`,
    [{ text: all ? t("moveToBin", fmtS(sum(picked))) : t("clean"), value: true, cls: "primary" }, { text: t("cancel"), value: false }]);
}

async function emptyBinFlow() {
  const c = cat("bin");
  const ok = await modal(t("emptyBinQ"), c.unknown ? t("emptyBinBodyUnknown") : t("emptyBinBody", fmtS(c.size), num(c.files)),
    [{ text: t("emptyPermanently"), value: true, cls: "danger" }, { text: t("cancel"), value: false }]);
  if (!ok) return;
  const r = await api.empty_bin();
  await modal(r.ok ? t("binEmptied") : t("couldNotEmpty"), r.ok ? (r.freed ? t("freedB", fmtS(r.freed)) : "") : t("winRefused"), [{ text: t("ok"), value: 1, cls: "primary" }]);
  show("overview"); startScan();
}

// ---------------------------------------------------------------- cleaning flow
async function runClean(ids) {
  if (!ids.length) return;
  try {
    await cleanFlow(ids);
  } catch (e) {  // never leave the screen stuck on "Cleaning..."
    await modal(t("wentWrong"), t("cleanFailed"), [{ text: t("ok"), value: 1, cls: "primary" }]);
    if (view === "detail") show("overview");
    startScan();
  }
}

const nameList = (xs) => xs.map((x) => `<li>${esc(L(x.label))} (${fmtS(x.size)})</li>`).join("");

async function cleanFlow(ids) {
  // 1. apps holding the files open?
  let skip = [];
  for (;;) {
    const open = await api.check_running(ids);
    if (!open.length) break;
    const v = await modal(t("appsOpen"), t("appsOpenBody", open.map((a) => `<li><b>${esc(a)}</b></li>`).join("")),
      [{ text: t("checkAgain"), value: "again", cls: "primary" }, { text: t("skipApps"), value: "skip" },
       { text: t("cleanAnyway"), value: "anyway" }, { text: t("cancel"), value: "cancel" }]);
    if (v === "cancel") return;
    if (v === "skip") { skip = open; break; }
    if (v === "anyway") break;
  }
  // 2. clean
  $("actionBtn").disabled = true; $("actionBtn").textContent = t("cleaning");
  $("fabLabel").textContent = "...";
  let res = await api.clean(ids, false, skip);
  if (res.error) { await modal(t("wentWrong"), t("cleanFailed"), [{ text: t("ok"), value: 1, cls: "primary" }]); return startScan(); }
  // 3. did not fit in the Recycle Bin: kept. Only things that can be downloaded again may be deleted for good.
  const again = res.too_big.filter((x) => x.permanent);
  let kept = res.too_big.filter((x) => !x.permanent);
  if (again.length) {
    const yes = await modal(t("tooBig"), t("tooBigBody", nameList(again)),
      [{ text: t("deletePermanently"), value: true, cls: "danger" }, { text: t("keepThem"), value: false }]);
    if (yes) {
      const r2 = await api.clean(again.map((x) => x.id), true, skip);
      if (r2.error) throw new Error(r2.error);
      res.freed += r2.freed; res.in_bin += r2.in_bin; res.deleted += r2.deleted; res.skipped += r2.skipped;
    } else kept = kept.concat(again);
  }
  // 4. result
  const lines = res.deleted || (!res.trashed.length && !kept.length) ? [t("resDeleted", num(res.deleted))] : [];
  if (res.trashed.length) lines.push(t("resTrashed", res.trashed.length));
  if (res.skipped) lines.push(t("resSkipped", num(res.skipped)));
  if (res.skipped_apps.length) lines.push(t("resSkippedApps", res.skipped_apps.map(esc).join(", ")));
  if (res.blocked) lines.push(t("resBlocked", num(res.blocked)));
  if (res.in_bin) lines.push(t("resInBin", fmtS(res.in_bin)));
  const noBin = kept.filter((x) => x.why === "nobin"), full = kept.filter((x) => x.why !== "nobin");
  if (full.length) lines.push(t("keptFull", nameList(full)));
  if (noBin.length) lines.push(t("keptNoBin", nameList(noBin)));
  if (res.lost.length) lines.push(t("resLost", res.lost.map(esc).join(", ")));
  const title = res.freed ? t("freed", fmtS(res.freed)) : res.in_bin ? t("movedTitle") : kept.length ? t("keptTitle") : t("freed", fmtS(0));
  const btns = [{ text: t("doneBtn"), value: "done", cls: "primary" }];
  if (res.trashed.length && res.history_id) btns.push({ text: t("undo"), value: "undo" }, { text: t("emptyBinNow"), value: "empty" });
  const v = await modal(title, lines.join("<br>"), btns);
  if (view === "search") runSearch();
  if (view === "detail") show("overview");
  rankSel.clear();
  if (v === "undo") {
    const r = await api.restore(res.history_id);
    await modal(t("restoreDone"), t("restoredN", r.ok) + (r.gone ? "<br>" + t("restoreGone", r.gone) : ""), [{ text: t("ok"), value: 1, cls: "primary" }]);
  }
  await startScanAndWait();
  if (v === "empty") emptyBinFlow();
}

async function oneTap() {
  if (!R) return;
  const items = oneTapItems();
  if (!items.length) {
    await modal(t("nothingToClean"), t("nothingToCleanBody"), [{ text: t("ok"), value: 1, cls: "primary" }]);
    return;
  }
  const rows = R.categories.filter(inOneTap).map((c) => {
    const s = sum(items.filter((it) => it.cat === c.id));
    return s ? `<li><span class="dot" style="background:${c.color}"></span> ${esc(catName(c))}: <b>${fmtS(s)}</b></li>` : "";
  }).join("");
  const ok = await modal(t("cleanQ", fmtS(sum(items))),
    `<ul style="list-style:none;margin-left:0">${rows}</ul>${t("oneTapBody")}`,
    [{ text: t("clean"), value: true, cls: "primary" }, { text: t("cancel"), value: false }]);
  if (ok) runClean(items.map((it) => it.id));
}

// ---------------------------------------------------------------- ranking
let rankSel = new Set();
let rankFilter = "all";
let armed = null, armTimer = null;
const BROOM = '<svg viewBox="0 0 24 24"><path d="M14 3l-4 8"/><path d="M6 12h10l1 3H5z" class="fill"/><path d="M5 15l-1 6h16l-1-6"/></svg>';

function rankItems() {
  if (!R) return [];
  const out = [];
  for (const c of R.categories) {
    if (c.view || c.off) continue;
    const safe = c.pick === "auto" && c.default;
    if (rankFilter === "safe" && !safe) continue;
    if (rankFilter === "review" && safe) continue;
    for (const it of c.items) out.push(Object.assign({ c }, it));
  }
  return out.sort((a, b) => b.size - a.size);
}

function renderRanking() {
  if (!R) return;
  clearTimeout(armTimer); armed = null;  // the redrawn buttons are not armed
  const items = rankItems();
  const max = items.length ? items[0].size : 1;
  $("rankTotal").textContent = t("placesTotal", num(items.length), fmtS(sum(items)));
  document.querySelectorAll("#rankChips .chipbtn").forEach((b) => b.classList.toggle("active", b.dataset.f === rankFilter));
  $("rankList").innerHTML = items.length ? items.map((it, i) => {
    const trash = it.delete === "trash";
    return `<div class="rrow ${rankSel.has(it.id) ? "on" : ""}" data-id="${it.id}">
      <span class="rank">${i + 1}</span><span class="check"></span>
      <div class="main"><div class="l">${esc(L(it.label))}</div>
        <div class="p"><span class="dot" style="background:${it.c.color}"></span>${esc(catName(it.c))} · ${esc(it.path)}</div>
        <div class="rbar"><i style="width:${Math.max(it.size / max * 100, 1)}%;background:${it.c.color}"></i></div></div>
      <span class="s">${fmtS(it.size)}</span>
      <button class="rclean ${trash ? "trash" : ""}" data-clean="${it.id}" title="${trash ? t("moveToBinShort") : t("cleanThis")}" aria-label="${esc(t("cleanLabel", L(it.label)))}">${BROOM}</button></div>`;
  }).join("") : `<div class="empty">${t("nothingHere")}</div>`;
  document.querySelectorAll("#rankList .rrow").forEach((row) => (row.onclick = (e) => {
    if (e.target.closest(".rclean")) return;
    const id = row.dataset.id;
    rankSel.has(id) ? rankSel.delete(id) : rankSel.add(id);
    row.classList.toggle("on", rankSel.has(id));
    updateRankBar();
  }));
  document.querySelectorAll("#rankList .rclean").forEach((b) => (b.onclick = () => rowClean(b)));
  updateRankBar();
}

// One tap arms the button ("Clean?"), a second tap within 3 s cleans: no accidental deletes.
function rowClean(b) {
  const id = b.dataset.clean;
  if (armed === id) {
    clearTimeout(armTimer); armed = null;
    runClean([id]);
    return;
  }
  document.querySelectorAll(".rclean.armed").forEach((x) => { x.classList.remove("armed"); x.innerHTML = BROOM; });
  armed = id;
  b.classList.add("armed");
  b.textContent = t("cleanArmed");
  clearTimeout(armTimer);
  armTimer = setTimeout(() => { armed = null; b.classList.remove("armed"); b.innerHTML = BROOM; }, 3000);
}

function updateRankBar() {
  const all = R ? R.categories.flatMap((c) => c.items) : [];
  const picked = all.filter((it) => rankSel.has(it.id));
  $("rankSelInfo").textContent = picked.length ? t("selected", picked.length, fmtS(sum(picked))) : "";
  $("rankbar").classList.toggle("hidden", !picked.length || view !== "ranking");
  $("rankBtn").textContent = t("cleanSelected", picked.length, fmtS(sum(picked)));
}

async function rankClean() {
  const all = R.categories.flatMap((c) => c.items);
  const picked = all.filter((it) => rankSel.has(it.id));
  if (!picked.length) return;
  if (await confirmItems(picked)) runClean(picked.map((it) => it.id));
}

// ---------------------------------------------------------------- find files
const F = { kind: "all", seq: 0, timer: 0, poll: 0, manage: false, fresh: false, state: null, sug: [], hits: [] };
const SKINDS = ["pdf", "word", "excel", "ppt", "text", "photo", "video", "other"];
const lowPath = (p) => p.replace(/[\\/]+$/, "").toLowerCase();
const hasFolder = (p) => S.search_folders.some((x) => lowPath(x) === lowPath(p));

async function openSearch() {
  F.sug = await api.search_suggested();
  if (!S.search_folders.length) F.manage = true;
  renderFolders();
  if (S.search_folders.length && !F.fresh) { F.fresh = true; await api.search_update(); }  // once each time the app runs
  pollSearch();
  runSearch();
}

async function setFolder(path, on) {
  if (on) {
    const bad = await api.search_folder_problem(path);
    if (bad) return modal(t("folderNo"), `${esc(path)}<br><br>${t("folder_" + bad)}`, [{ text: t("ok"), value: 1, cls: "primary" }]);
    if (!hasFolder(path)) S.search_folders.push(path);
  } else S.search_folders = S.search_folders.filter((x) => lowPath(x) !== lowPath(path));
  F.fresh = true;
  await api.save_settings(S);  // Python updates the index when the folders change
  renderFolders();
  pollSearch();
  runSearch();
}

function renderFolders() {
  const any = S.search_folders.length > 0;
  const own = S.search_folders.filter((p) => !F.sug.some((s) => lowPath(s.path) === lowPath(p)));
  const row = (name, path) => `<div class="set-row" data-folder="${esc(path)}" role="switch" aria-checked="${hasFolder(path)}">
    <span class="ci" style="background:#3a3a3c">${icon("folder")}</span>
    <div class="tx"><div>${esc(name)}</div><div style="overflow-wrap:anywhere">${esc(path)}</div></div><span class="switch ${hasFolder(path) ? "on" : ""}"></span></div>`;
  $("sFolderList").innerHTML = F.sug.map((s) => row(t("sf_" + s.key), s.path)).join("")
    + own.map((p) => row(p.split(/[\\/]/).filter(Boolean).pop() || p, p)).join("");
  document.querySelectorAll("#sFolderList [data-folder]").forEach((r) => (r.onclick = () => setFolder(r.dataset.folder, !hasFolder(r.dataset.folder))));
  $("sIntro").classList.toggle("hidden", any);
  $("sBox").classList.toggle("hidden", !any);
  $("sResults").classList.toggle("hidden", !any);
  $("sIndexBtns").classList.toggle("hidden", !any);
  $("sFolders").classList.toggle("hidden", any && !F.manage);
  $("sManage").textContent = t(F.manage ? "hideFolders" : "foldersN", S.search_folders.length);
  $("sInput").placeholder = t("searchHint");
}

async function pollSearch() {
  clearTimeout(F.poll);
  const was = F.state && F.state.running, named = F.state && F.state.total;
  const s = F.state = await api.search_state();
  $("sStatus").textContent = s.running ? (s.total ? t("indexing", num(s.done), num(s.total)) : t("indexLooking"))
    : s.error ? t("indexFailed") : s.updated ? t("indexed", num(s.files), num(s.read), when(s.updated)) : t("indexStopped");
  $("sProgress").classList.toggle("hidden", !s.running);
  $("sProgress").firstElementChild.style.width = (s.total ? s.done / s.total * 100 : 0) + "%";
  $("sUpdate").textContent = t(s.running ? "indexStop" : "indexUpdate");
  if (was && (!s.running || (!named && s.total))) runSearch();  // finished, or all names are in
  clearTimeout(F.poll);
  if (s.running && view === "search") F.poll = setTimeout(pollSearch, 500);
}

function marked(text, words) {
  const ws = (words || []).filter(Boolean).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  if (!ws.length) return esc(text);
  return text.split(new RegExp(`(${ws.join("|")})`, "gi")).map((p, i) => (i % 2 ? `<mark>${esc(p)}</mark>` : esc(p))).join("");
}

async function runSearch() {
  const seq = ++F.seq;
  if (!S.search_folders.length) { $("sList").innerHTML = ""; return; }
  const q = $("sInput").value;
  if (F.ai && F.ai.q === q) return renderAnswer();  // the AI's answer stays until the text changes
  if (F.ai) { F.ai = null; api.ai_cancel(); }
  const r = await api.search(q, F.kind);
  if (seq !== F.seq) return;  // a newer search is on its way
  if (F.kind !== "all" && !r.kinds.includes(F.kind)) { F.kind = "all"; return runSearch(); }
  F.hits = r.hits; F.q = q; F.words = r.words;
  $("sKinds").innerHTML = r.kinds.length > 1 ? ["all", ...SKINDS.filter((k) => r.kinds.includes(k))].map((k) =>
    `<button class="chipbtn ${F.kind === k ? "active" : ""}" data-k="${k}">${t(k === "all" ? "kAll" : "k" + k)}</button>`).join("") : "";
  document.querySelectorAll("#sKinds [data-k]").forEach((b) => (b.onclick = () => { F.kind = b.dataset.k; runSearch(); }));
  $("sCount").textContent = !r.hits.length ? "" : r.more ? t("foundMore", r.hits.length) : r.words.length ? t("foundN", r.hits.length) : t("newestN", r.hits.length);
  $("sList").innerHTML = cards(r.hits, r.words) || `<div class="empty">${t(F.state && F.state.running ? "searchWait" : S.ai.on ? "searchNoneAi" : "searchNone")}</div>`;
  wireCards(r.hits);
}

function cards(hits, words) {
  return hits.map((h, i) => {
    const ext = h.label.includes(".") ? h.label.split(".").pop().slice(0, 5).toUpperCase() : "?";
    const why = { scan: "st_scan", unread: "st_unread", online: "st_online", wait: "st_wait" }[h.state];
    return `<div class="fcard" data-i="${i}"><button class="head" data-act="${h.can_open ? "open" : "folder"}"><span class="ftype">${esc(ext)}</span>
      <span class="fmain"><div class="l">${marked(h.label, words)}</div><div class="p">${esc(h.folder)}</div>
      <div class="p">${t("changedOn", when(h.newest))} · ${fmtS(h.size)}${why ? " · " + t(why) : ""}</div></span></button>
      ${h.why ? `<div class="why">${esc(h.why)}</div>` : ""}${h.snippet ? `<div class="snip">${marked(h.snippet, words)}</div>` : ""}
      <div class="acts">${h.can_open ? `<button class="go1" data-act="open">${t("openFile")}</button>` : ""}<button data-act="preview">${t("preview")}</button>
      <button data-act="folder">${t("showFolder")}</button>${h.can_bin ? `<button data-act="bin">${t("toBin")}</button>` : ""}</div></div>`;
  }).join("");
}

function wireCards(hits) {
  document.querySelectorAll("#sList .fcard").forEach((el) => el.querySelectorAll("[data-act]").forEach((b) =>
    (b.onclick = () => fileAct(b.dataset.act, hits[+el.dataset.i]))));
}

// ---- ask AI (pc_cleaner/ai.py). The answer is only ever a list of files; what happens to them is up to the person.
async function askAi() {
  const q = $("sInput").value;
  const okBtn = [{ text: t("ok"), value: 1, cls: "primary" }];
  if (!q.trim()) { await modal(t("askAi"), t("aiTypeFirst"), okBtn); $("sInput").focus(); return; }
  const info = await api.ai_info(S.ai.url);
  if (!S.ai.on || !S.ai.model || !info.ok) {
    if (await modal(t("askAi"), t("aiSetupBody"), [{ text: t("aiSetup"), value: true, cls: "primary" }, { text: t("cancel"), value: false }])) {
      show("settings");
      $("aiSec").scrollIntoView();
    }
    return;
  }
  if (S.ai.consent !== info.origin) {
    const yes = await modal(t("aiConsentQ"), t(info.local ? "aiConsentLocal" : "aiConsentOnline", esc(info.origin)),
      [{ text: t("aiAgree"), value: true, cls: "primary" }, { text: t("cancel"), value: false }]);
    if (!yes) return;
    S.ai.consent = info.origin;
    await api.save_settings(S);
  }
  clearTimeout(F.timer);
  ++F.seq;
  const me = F.ai = { q, running: true, local: info.local, step: {} };
  renderAnswer();
  const tick = async () => {
    if (F.ai !== me || !me.running) return;
    me.step = await api.ai_progress();
    if (F.ai !== me || !me.running) return;
    renderAnswer();
    setTimeout(tick, 600);
  };
  setTimeout(tick, 300);
  const r = await api.ai_ask(q);
  if (F.ai !== me) return;  // cancelled, or the text changed
  Object.assign(me, r, { running: false });
  renderAnswer();
}

async function renderAnswer() {
  const a = F.ai;
  $("sKinds").innerHTML = ""; $("sCount").textContent = "";
  if (a.running) {
    const s = a.step;
    const line = s.step === "pick" && s.total ? t("aiReading", s.done, s.total) : t("aiThinking");
    if ($("aiLine")) { $("aiLine").textContent = line; return; }
    $("sList").innerHTML = `<div class="card ai-wait"><div id="aiLine">${line}</div><div class="faint small">${t(a.local ? "aiSlow" : "aiWait")}</div>
      <button class="btn ghost" id="aiStop">${t("cancel")}</button></div>`;
    $("aiStop").onclick = () => { F.ai = null; api.ai_cancel(); runSearch(); };
    return;
  }
  if (a.error) {
    $("sList").innerHTML = `<div class="card ai-wait"><div>${t("aiErr_" + a.error)}</div><button class="btn ghost" id="aiAgain">${t("aiAgain")}</button>
      <button class="btn ghost" id="aiSet">${t("aiSetup")}</button></div>`;
    $("aiAgain").onclick = askAi;
    $("aiSet").onclick = () => { show("settings"); $("aiSec").scrollIntoView(); };
    return;
  }
  const here = new Set(await api.search_here([...a.picks, ...a.others].map((h) => h.id)));
  if (F.ai !== a) return;
  const picks = a.picks.filter((h) => here.has(h.id)), others = a.others.filter((h) => here.has(h.id));
  const hits = a.all || !picks.length ? picks.concat(others) : picks;
  F.q = a.words.join(" "); F.words = a.words;
  const head = picks.length ? t("aiFound", picks.length) : others.length ? t("aiNoneButWords", others.length) : t("aiNothing");
  $("sList").innerHTML = `<div class="ai-head"><span>${head}</span><button class="link" id="aiSent">${t("aiSentBtn")}</button></div>${cards(hits, a.words)}
    ${picks.length && others.length && !a.all ? `<button class="btn ghost" id="aiMore">${t("aiMore", others.length)}</button>` : ""}
    <p class="faint small" style="margin-top:14px">${t("aiMayMiss")}</p>`;
  wireCards(hits);
  if ($("aiMore")) $("aiMore").onclick = () => { a.all = true; renderAnswer(); };
  $("aiSent").onclick = async () => modal(t("aiSentBtn"), `<textarea class="report" style="height:46vh" readonly>${esc(await api.ai_sent())}</textarea>`,
    [{ text: t("close"), value: 0, cls: "primary" }]);
}

let aiList = [], aiServices = [];
async function renderAiSettings() {
  $("aiOn").querySelector(".switch").classList.toggle("on", S.ai.on);
  $("aiOn").setAttribute("aria-checked", S.ai.on);
  $("aiConf").classList.toggle("hidden", !S.ai.on);
  if (!S.ai.on) return;
  const url = S.ai.url;
  const info = await api.ai_info(url);
  if (S.ai.url !== url) return;
  if (!aiServices.length) aiServices = await api.ai_services();
  const now = aiServices.find((s) => s.url === url), nowId = now ? now.id : info.local ? "" : "online";
  $("aiPresets").innerHTML = [...aiServices.map((s) => s.id), "online"].map((k) => `<button class="chipbtn ${k === nowId ? "active" : ""}" data-p="${k}">${t("ai_" + k)}</button>`).join("");
  document.querySelectorAll("#aiPresets [data-p]").forEach((b) => (b.onclick = () => setAiUrl((aiServices.find((s) => s.id === b.dataset.p) || { url: "https://" }).url)));
  $("aiLinks").innerHTML = now ? ["key", "regions"].filter((k) => now[k]).map((k) => `<button class="link" data-page="${k}">${t("aiPage_" + k)}</button>`).join("") : "";
  document.querySelectorAll("#aiLinks [data-page]").forEach((b) => (b.onclick = () => api.ai_page(now.id, b.dataset.page)));
  if (document.activeElement !== $("aiUrl")) $("aiUrl").value = url;
  $("aiWhere").textContent = t(!info.ok ? "aiWhereNone" : info.local ? "aiWhereLocal" : "aiWhereOnline");
  $("aiKeyLabel").textContent = t(info.local ? "aiKeyLocal" : "aiKey");
  $("aiKey").placeholder = info.has_key ? t("aiKeySaved") : "";
  $("aiKeyDel").classList.toggle("hidden", !info.has_key);
  const list = aiList.length ? (S.ai.model && !aiList.includes(S.ai.model) ? [S.ai.model, ...aiList] : aiList) : [];
  $("aiModelSel").classList.toggle("hidden", !list.length);
  $("aiModel").classList.toggle("hidden", !!list.length);
  $("aiModelSel").innerHTML = `<option value="">${t("aiPickModel")}</option>` + list.map((m) => `<option ${m === S.ai.model ? "selected" : ""}>${esc(m)}</option>`).join("");
  if (document.activeElement !== $("aiModel")) $("aiModel").value = S.ai.model;
}

async function setAiUrl(url) {
  url = url.trim();
  if (url === S.ai.url) return;
  Object.assign(S.ai, { url, model: "", consent: "" });
  aiList = [];
  aiStatus("");
  $("aiKey").value = "";
  $("aiUrl").value = url;
  await api.save_settings(S);
  renderAiSettings();
}
function aiStatus(text, bad) { $("aiStatus").textContent = text; $("aiStatus").classList.toggle("bad", !!bad); }

async function aiConnect() {
  await setAiUrl($("aiUrl").value);
  const key = $("aiKey").value.trim(), url = S.ai.url;
  const info = await api.ai_info(url);
  if (!info.ok) return aiStatus(t("aiErr_address"), true);
  if (key) {
    if (!(await api.ai_key(url, key))) return aiStatus(t("aiKeyFailed"), true);
    $("aiKey").value = "";
  }
  aiStatus(t("aiConnecting"));
  const r = await api.ai_models(url);
  if (S.ai.url !== url) return;
  aiList = r.models || [];
  if (aiList.length === 1 && !S.ai.model) { S.ai.model = aiList[0]; await api.save_settings(S); }
  aiStatus(r.error ? t(info.local && r.error === "offline" ? "aiErr_offlineLocal" : "aiErr_" + r.error) : aiList.length ? t("aiConnected", aiList.length) : t("aiNoModels"), r.error || !aiList.length);
  renderAiSettings();
}

function wireAi() {
  $("sAsk").onclick = askAi;
  $("aiOn").onclick = async () => { S.ai.on = !S.ai.on; if (!S.ai.on) { api.ai_cancel(); F.ai = null; } await api.save_settings(S); renderAiSettings(); };
  $("aiUrl").onchange = () => setAiUrl($("aiUrl").value);
  $("aiConnect").onclick = aiConnect;
  $("aiModelSel").onchange = () => { S.ai.model = $("aiModelSel").value; api.save_settings(S); };
  $("aiModel").onchange = () => { S.ai.model = $("aiModel").value.trim(); api.save_settings(S); };
  $("aiKeyDel").onclick = async () => { await api.ai_key(S.ai.url, ""); renderAiSettings(); };
}

async function fileAct(act, h) {
  const gone = () => modal(t("fileGone"), esc(h.path), [{ text: t("ok"), value: 1, cls: "primary" }]).then(runSearch);
  if (act === "folder") return api.open_folder(h.path);
  if (act === "open") {
    const r = await api.search_open(h.id);
    return r === "gone" ? gone() : undefined;
  }
  if (act === "bin") {
    const it = Object.assign({ delete: "trash" }, h);
    if (await confirmItems([it])) await runClean([h.id]);
    return;
  }
  const p = await api.search_preview(h.id, F.q);
  if (p.type === "gone") return gone();
  const body = p.type === "image" ? `<img class="pimg" src="${p.src}" alt="">`
    : p.type === "text" ? `<div class="ptext">${p.before ? "…" : ""}${marked(p.text, F.words)}${p.after ? "…" : ""}</div>`
    : t({ scan: "pv_scan", unread: "pv_unread", online: "pv_online", wait: "pv_wait" }[p.state] || "pv_none");
  const btns = [{ text: t("showFolder"), value: "folder" }, { text: t("close"), value: 0 }];
  if (h.can_open) btns.unshift({ text: t("openFile"), value: "open", cls: "primary" });
  const v = await modal(h.label, body, btns);
  if (v) fileAct(v, h);
}

function wireSearch() {
  $("sInput").oninput = () => { clearTimeout(F.timer); F.timer = setTimeout(runSearch, 250); };
  $("sInput").onkeydown = (e) => { if (e.key === "Enter" && !e.isComposing) { clearTimeout(F.timer); runSearch(); } };
  $("sManage").onclick = () => { F.manage = !F.manage; renderFolders(); };
  $("sUpdate").onclick = async () => { await (F.state && F.state.running ? api.search_stop() : api.search_update()); setTimeout(pollSearch, 150); };
  $("sAdd").onclick = async () => { const p = await api.pick_folder(); if (p) setFolder(p, true); };
  $("sDelete").onclick = async () => {
    if (!(await modal(t("searchDeleteQ"), t("searchDeleteBody"), [{ text: t("searchDelete"), value: true, cls: "danger" }, { text: t("cancel"), value: false }]))) return;
    const done = await api.search_delete();
    S.search_folders = []; F.manage = true; F.state = null; $("sInput").value = "";
    renderFolders();
    if (!done) modal(t("wentWrong"), t("searchDeleteFailed"), [{ text: t("ok"), value: 1, cls: "primary" }]);
  };
}

// ---------------------------------------------------------------- history
async function renderHistory() {
  const h = await api.history();
  const total = h.reduce((a, e) => a + (e.freed || 0), 0);
  $("histTotal").textContent = h.length ? t("histTotal", fmtS(total), h.length) : t("nothingYet");
  const names = Object.fromEntries((R ? R.categories : []).map((c) => [c.id, c]));
  $("histList").innerHTML = h.map((e) => {
    const tags = (e.cats || []).map((id) => names[id] ? `<span class="tagdot"><span class="dot" style="background:${names[id].color}"></span>${esc(catName(names[id]))}</span>` : "").join("");
    const tr = e.trashed || [];
    const rest = tr.length && !e.restored ? `<button class="btn ghost" data-restore="${e.id}">${t("restoreN", tr.length)}</button>`
      : tr.length ? `<div class="faint small" style="margin-top:8px">${t("restored")}</div>` : "";
    return `<div class="card hist"><div class="top"><span class="freed">${fmtS(e.freed || e.in_bin)}</span><span class="when">${when(e.time)}</span></div>
      <div class="what">${tags}<br>${e.deleted || !tr.length ? t("files", num(e.deleted)) : t("items", num(tr.length))}${e.skipped ? t("skippedInUse", num(e.skipped)) : ""}${e.in_bin ? t("inBinTag", fmtS(e.in_bin)) : tr.length ? t("toBinN", tr.length) : ""}</div>${rest}</div>`;
  }).join("");
  document.querySelectorAll("[data-restore]").forEach((b) => (b.onclick = async () => {
    const e = h.find((x) => String(x.id) === b.dataset.restore);
    const ok = await modal(t("restoreQ"), t("restoreBody", e.trashed.map((x) => `<li>${esc(L(x.label))}</li>`).join("")),
      [{ text: t("restore"), value: true, cls: "primary" }, { text: t("cancel"), value: false }]);
    if (!ok) return;
    const r = await api.restore(e.id);
    const msg = [t("restoredN", r.ok)];
    if (r.gone) msg.push(t("restoreGone", r.gone));
    if (r.exists) msg.push(t("restoreExists", r.exists));
    if (r.denied) msg.push(t("restoreDenied", r.denied));
    const v = await modal(t("restoreDone"), msg.join("<br>"), r.denied
      ? [{ text: t("openTrash"), value: "trash", cls: "primary" }, { text: t("ok"), value: 1 }]
      : [{ text: t("ok"), value: 1, cls: "primary" }]);
    if (v === "trash") api.open_trash();
    needRescan = true;
    renderHistory();
  }));
}

// ---------------------------------------------------------------- settings
const expanded = new Set();
async function saveSettings(rescan) {
  await api.save_settings(S);
  if (rescan) needRescan = true;
  renderOverview();
}

function renderSettings() {
  if (!S) return;
  const autos = (R ? R.categories : []).filter((c) => c.pick === "auto" && (c.items.length || !TOOL_CATS.has(c.id)));
  $("setCats").innerHTML = autos.map((c) => {
    const on = !!S.categories[c.id];
    const off = disabledApps(c.id);
    const apps = expanded.has(c.id) && c.apps.length ? `<div class="sub-apps">${c.apps.map((a) =>
      `<div class="set-row" data-app="${esc(a)}" data-cat="${c.id}"><div class="tx"><div>${esc(a)}</div><div>${fmtS(sum(c.items.filter((it) => it.app === a)))}</div></div>
       <span class="switch small ${off.has(a) ? "" : "on"}"></span></div>`).join("")}</div>` : "";
    return `<div class="set-row" data-cat="${c.id}"><span class="ci" style="background:${c.color}">${icon(c.icon)}</span>
      <div class="tx"><div>${esc(catName(c))}${c.default ? "" : ` <span class="faint small">${t("offDefault")}</span>`}</div><div>${fmtS(c.size)} · ${esc(shortText(c))}</div></div>
      <span class="switch ${on ? "on" : ""}" data-toggle="${c.id}"></span></div>${apps}`;
  }).join("");
  document.querySelectorAll("#setCats > .set-row").forEach((row) => (row.onclick = (e) => {
    const id = row.dataset.cat;
    if (e.target.closest("[data-toggle]")) { S.categories[id] = !S.categories[id]; saveSettings(false); }
    else { expanded.has(id) ? expanded.delete(id) : expanded.add(id); }
    renderSettings();
  }));
  document.querySelectorAll(".sub-apps .set-row").forEach((row) => (row.onclick = () => {
    const id = row.dataset.cat, a = row.dataset.app;
    const list = new Set((S.disabled_apps[id] || []));
    list.has(a) ? list.delete(a) : list.add(a);
    S.disabled_apps[id] = [...list];
    saveSettings(false);
    renderSettings();
  }));
  const extras = (R ? R.categories : []).filter((c) => c.extra);
  $("setExtras").innerHTML = extras.map((c) => `<div class="set-row" data-extra="${c.id}"><span class="ci" style="background:${c.color}">${icon(c.icon)}</span>
      <div class="tx"><div>${esc(catName(c))}</div><div>${esc(catShort(c))}</div></div>
      <span class="switch ${S.extras[c.id] ? "on" : ""}"></span></div>`).join("");
  document.querySelectorAll("[data-extra]").forEach((row) => (row.onclick = () => setExtra(row.dataset.extra, !S.extras[row.dataset.extra])));
  renderAiSettings();
  $("ageVal").textContent = S.min_age_days === 0 ? t("off") : t("days", S.min_age_days);
  if (PLAT.os === "mac") {
    $("fdaSec").classList.remove("hidden");
    $("fdaText").innerHTML = PLAT.fda ? t("fdaOn") : `${t("fdaOff")}<br><br>${t("fdaSteps")}`;
    $("fdaBtn").classList.toggle("hidden", PLAT.fda);
  }
  document.querySelectorAll(".seg button").forEach((b) => b.classList.toggle("active", b.dataset.lang === (S.lang || "auto")));
  $("exList").innerHTML = (S.excluded || []).length ? S.excluded.map((p, i) =>
    `<div class="set-row"><span class="ci" style="background:#3a3a3c">${icon("folder")}</span><div class="tx"><div style="word-break:break-all">${esc(p)}</div></div>
     <button class="x" data-rm="${i}">&times;</button></div>`).join("") : `<div class="empty">${t("none")}</div>`;
  document.querySelectorAll("[data-rm]").forEach((b) => (b.onclick = () => {
    S.excluded.splice(+b.dataset.rm, 1); saveSettings(true); renderSettings();
  }));
}

// ---------------------------------------------------------------- start
function renderAll() {
  if (!R) return;
  renderOverview();
  if (view === "ranking") renderRanking();
  if (view === "settings") renderSettings();
  if (view === "detail") refreshDetail();
  if (view === "search") runSearch();  // a cleaned or restored file may have changed the list
}

function wire() {
  $("main").addEventListener("scroll", onScroll);
  $("scanBtn").onclick = () => startScan();
  $("backBtn").onclick = () => show("overview");
  $("fab").onclick = () => oneTap();
  $("actionBtn").onclick = () => detailAction();
  $("selAll").onclick = () => { visibleItems(cat(detailCat)).forEach((it) => sel.add(it.id)); updateDetail(); };
  $("selNone").onclick = () => { sel.clear(); updateDetail(); };
  document.querySelectorAll(".tab").forEach((t) => (t.onclick = () => show(t.dataset.view)));
  document.querySelectorAll("#rankChips .chipbtn").forEach((b) => (b.onclick = () => { rankFilter = b.dataset.f; renderRanking(); }));
  $("rankAll").onclick = () => { rankItems().forEach((it) => rankSel.add(it.id)); renderRanking(); };
  $("rankNone").onclick = () => { rankSel.clear(); renderRanking(); };
  $("rankBtn").onclick = () => rankClean();
  document.querySelectorAll(".seg button").forEach((b) => (b.onclick = async () => {
    S.lang = b.dataset.lang; await api.save_settings(S); setLang(); renderSettings();
  }));
  $("resetBtn").onclick = async () => { S = await api.reset_settings(); expanded.clear(); await saveSettings(true); renderSettings(); };
  $("ageMinus").onclick = () => { S.min_age_days = Math.max(0, S.min_age_days - 1); saveSettings(true); renderSettings(); };
  $("agePlus").onclick = () => { S.min_age_days = Math.min(30, S.min_age_days + 1); saveSettings(true); renderSettings(); };
  $("fdaBtn").onclick = () => api.open_fda_settings();
  $("sysCleanRow").onclick = () => api.open_storage_settings();
  $("reportRow").onclick = async () => {
    const text = await api.report();
    const ok = await api.copy_text(text);
    await modal(ok ? t("reportCopied") : t("reportCopyFailed"), `<textarea class="report" readonly>${esc(text)}</textarea>`,
      [{ text: t("ok"), value: 1, cls: "primary" }]);
  };
  $("fdaCheck").onclick = async () => {
    const was = PLAT.fda;
    PLAT = await api.platform();
    renderSettings();
    if (PLAT.fda !== was) needRescan = true;
  };
  wireSearch();
  wireAi();
  $("exAdd").onclick = async () => {
    const p = await api.pick_folder();
    if (p && !S.excluded.includes(p)) { S.excluded.push(p); saveSettings(true); renderSettings(); }
  };
}

let SYS_LANG = "en";
let PLAT = { os: "win", fda: true };
function setLang() {
  LANG = (S.lang && S.lang !== "auto") ? S.lang : SYS_LANG;
  applyStatic();
  api.version().then((v) => ($("versionText").textContent = t("version", v)));
  renderAll();
  if (view === "detail") openDetail(detailCat); else show(view);
}

window.addEventListener("pywebviewready", async () => {
  api = window.pywebview.api;
  S = await api.get_settings();
  SYS_LANG = await api.system_lang();
  PLAT = await api.platform();
  OS = PLAT.os;
  document.documentElement.classList.toggle("mac", OS === "mac");
  LANG = (S.lang && S.lang !== "auto") ? S.lang : SYS_LANG;
  applyStatic();
  $("versionText").textContent = t("version", await api.version());
  wire();
  if ((S.intro_version || 0) < INTRO_VERSION) {
    await modal(t("introTitle"), t("introBody"), [{ text: t("understand"), value: 1, cls: "primary" }]);
    S.seen_intro = true;
    S.intro_version = INTRO_VERSION;
    await api.save_settings(S);
  }
  startScan();
});
