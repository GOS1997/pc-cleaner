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

// ---------------------------------------------------------------- selection rules
const cat = (id) => R && R.categories.find((c) => c.id === id);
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
  };
  setTimeout(tick, 200);
}

// Category name before the first scan result exists (progress text is a category id).
const CAT_EN = { temp: "Temp files", browser: "Browser cache", app: "App caches", ai_app: "AI app caches", dev: "Developer caches",
  winx: "Windows extras", models: "AI models", shader: "Graphics shader cache", installers: "Old installers",
  leftovers: "Uninstall leftovers", macx: "Mac extras", xcode: "Xcode extras" };
const catNameById = (id) => catName({ id, name: id === "bin" ? t("bin") : CAT_EN[id] || id });
// Mac without Full Disk Access: the Trash cannot be looked into.
const binCount = (c) => (c.unknown ? t("binUnknown") : t("items", num(c.files)));

// ---------------------------------------------------------------- overview
function renderOverview() {
  if (!R) return;
  const total = R.categories.reduce((a, c) => a + c.size, 0);
  const files = R.categories.reduce((a, c) => a + c.files, 0);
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
  const biggest = [...R.categories].sort((a, b) => b.size - a.size)[0];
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

  $("grid").innerHTML = R.categories.map((c) => {
    const badge = c.pick === "manual" ? `<span class="badge manual">${t("badgePick")}</span>`
      : inOneTap(c) ? `<span class="badge">${t("badgeAuto")}</span>` : `<span class="badge manual">${t("badgeOff")}</span>`;
    const count = c.id === "bin" ? binCount(c) : t("places", num(c.items.length), c.items.length);
    return `<button class="cat-card" data-cat="${c.id}" aria-label="${esc(catName(c))}">${badge}<div class="cat-icon">${icon(c.icon)}</div>
      <div class="t">${esc(catName(c))}</div><div class="sz">${fmtS(c.size)} <span class="faint small">· ${count}</span></div>
      <div class="d">${esc(catShort(c))}</div></button>`;
  }).join("");
  document.querySelectorAll(".cat-card").forEach((el) => (el.onclick = () => openDetail(el.dataset.cat)));

  $("fab").classList.toggle("ready", one > 0);
  $("fabLabel").textContent = one > 0 ? fmtS(one) : t("clean");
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
  for (const id of ["overview", "ranking", "detail", "history", "settings"]) $("view-" + id).classList.toggle("hidden", id !== v);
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
  if (v === "settings") renderSettings();
  if (v === "overview" && needRescan) startScan();
}

function onScroll() { $("topbar").classList.toggle("solid", $("main").scrollTop > 60 || view === "detail"); }

// ---------------------------------------------------------------- detail
function openDetail(id) {
  detailCat = id;
  const c = cat(id);
  const off = disabledApps(id);
  sel = new Set(inOneTap(c) ? c.items.filter((it) => !off.has(it.app)).map((it) => it.id) : []);
  $("dIcon").innerHTML = icon(c.icon);
  $("dIcon").style.color = c.color;
  const [n, u] = fmt(c.size);
  $("dNum").textContent = n; $("dUnit").textContent = u;
  $("dCount").textContent = id === "bin" ? binCount(c) : t("detailCount", num(c.files), num(c.items.length));
  $("dHelp").textContent = catHelp(c);
  document.querySelector(".list-tools").classList.toggle("hidden", id === "bin" || !c.items.length);
  if (id === "bin") {
    $("dList").innerHTML = `<div class="empty">${t("binWhole")}</div>`;
  } else if (!c.items.length) {
    $("dList").innerHTML = `<div class="empty">${t("nothingFound")}</div>`;
  } else {
    $("dList").innerHTML = c.items.map((it) => `<div class="row" data-id="${it.id}"><span class="check"></span>
      <div class="main"><div class="l">${esc(L(it.label))}</div><div class="p">${esc(it.path)}${it.newest ? esc(t("changed", when(it.newest))) : ""}</div></div>
      <span class="s">${fmtS(it.size)}</span><button class="open" title="${t("openExplorer")}" data-path="${esc(it.path)}">${icon("folder")}</button></div>`).join("");
    document.querySelectorAll("#dList .row").forEach((row) => {
      row.onclick = (e) => {
        if (e.target.closest(".open")) return;
        const i = row.dataset.id;
        sel.has(i) ? sel.delete(i) : sel.add(i);
        updateDetail();
      };
    });
    document.querySelectorAll("#dList .open").forEach((b) => (b.onclick = () => api.open_folder(b.dataset.path)));
  }
  show("detail");
  updateDetail();
}

function updateDetail() {
  const c = cat(detailCat);
  document.querySelectorAll("#dList .row").forEach((row) => row.classList.toggle("on", sel.has(row.dataset.id)));
  const picked = c.items.filter((it) => sel.has(it.id));
  const size = sum(picked);
  $("dSel").textContent = picked.length ? t("selected", picked.length, fmtS(size)) : "";
  const b = $("actionBtn");
  b.className = "btn " + (c.id === "bin" ? "danger" : "primary");
  if (c.id === "bin") {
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
  if (c.id === "bin") {
    const ok = await modal(t("emptyBinQ"), c.unknown ? t("emptyBinBodyUnknown") : t("emptyBinBody", fmtS(c.size), num(c.files)),
      [{ text: t("emptyPermanently"), value: true, cls: "danger" }, { text: t("cancel"), value: false }]);
    if (!ok) return;
    const r = await api.empty_bin();
    await modal(r.ok ? t("binEmptied") : t("couldNotEmpty"), r.ok ? (r.freed ? t("freedB", fmtS(r.freed)) : "") : t("winRefused"), [{ text: t("ok"), value: 1, cls: "primary" }]);
    show("overview"); startScan();
    return;
  }
  await runClean([...sel]);
}

// ---------------------------------------------------------------- cleaning flow
async function runClean(ids) {
  if (!ids.length) return;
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
  // 3. too big for the Recycle Bin?
  if (res.too_big && res.too_big.length) {
    const yes = await modal(t("tooBig"), t("tooBigBody", res.too_big.map((x) => `<li>${esc(L(x.label))} (${fmtS(x.size)})</li>`).join("")),
      [{ text: t("deletePermanently"), value: true, cls: "danger" }, { text: t("keepThem"), value: false }]);
    if (yes) {
      const r2 = await api.clean(res.too_big.map((t) => t.id), true, skip);
      res.freed += r2.freed; res.deleted += r2.deleted; res.skipped += r2.skipped;
    }
  }
  // 4. result
  const lines = [t("resDeleted", num(res.deleted))];
  if (res.trashed.length) lines.push(t("resTrashed", res.trashed.length));
  if (res.skipped) lines.push(t("resSkipped", num(res.skipped)));
  if (res.skipped_apps.length) lines.push(t("resSkippedApps", res.skipped_apps.map(esc).join(", ")));
  if (res.blocked) lines.push(t("resBlocked", num(res.blocked)));
  await modal(t("freed", fmtS(res.freed)), lines.join("<br>"), [{ text: t("doneBtn"), value: 1, cls: "primary" }]);
  if (view === "detail") show("overview");
  rankSel.clear();
  startScan();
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
    const safe = c.pick === "auto" && c.default;
    if (rankFilter === "safe" && !safe) continue;
    if (rankFilter === "review" && safe) continue;
    for (const it of c.items) out.push(Object.assign({ c }, it));
  }
  return out.sort((a, b) => b.size - a.size);
}

function renderRanking() {
  if (!R) return;
  const items = rankItems();
  const max = items.length ? items[0].size : 1;
  $("rankTotal").textContent = t("placesTotal", num(items.length), fmtS(sum(items)));
  document.querySelectorAll(".chipbtn").forEach((b) => b.classList.toggle("active", b.dataset.f === rankFilter));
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
  const toBin = picked.filter((it) => it.delete === "trash").length;
  const ok = await modal(t("cleanItemsQ", picked.length), t("inTotal", fmtS(sum(picked))) + (toBin ? t("someToBin", toBin) : ""),
    [{ text: t("clean"), value: true, cls: "primary" }, { text: t("cancel"), value: false }]);
  if (ok) runClean(picked.map((it) => it.id));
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
    return `<div class="card hist"><div class="top"><span class="freed">${fmtS(e.freed)}</span><span class="when">${when(e.time)}</span></div>
      <div class="what">${tags}<br>${t("files", num(e.deleted))}${e.skipped ? t("skippedInUse", num(e.skipped)) : ""}${tr.length ? t("toBinN", tr.length) : ""}</div>${rest}</div>`;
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
  const autos = (R ? R.categories : []).filter((c) => c.pick === "auto");
  $("setCats").innerHTML = autos.map((c) => {
    const on = !!S.categories[c.id];
    const off = disabledApps(c.id);
    const apps = expanded.has(c.id) && c.apps.length ? `<div class="sub-apps">${c.apps.map((a) =>
      `<div class="set-row" data-app="${esc(a)}" data-cat="${c.id}"><div class="tx"><div>${esc(a)}</div><div>${fmtS(sum(c.items.filter((it) => it.app === a)))}</div></div>
       <span class="switch small ${off.has(a) ? "" : "on"}"></span></div>`).join("")}</div>` : "";
    return `<div class="set-row" data-cat="${c.id}"><span class="ci" style="background:${c.color}">${icon(c.icon)}</span>
      <div class="tx"><div>${esc(catName(c))}${c.default ? "" : ` <span class="faint small">${t("offDefault")}</span>`}</div><div>${fmtS(c.size)} · ${esc(catShort(c))}</div></div>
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
}

function wire() {
  $("main").addEventListener("scroll", onScroll);
  $("scanBtn").onclick = () => startScan();
  $("backBtn").onclick = () => show("overview");
  $("fab").onclick = () => oneTap();
  $("actionBtn").onclick = () => detailAction();
  $("selAll").onclick = () => { cat(detailCat).items.forEach((it) => sel.add(it.id)); updateDetail(); };
  $("selNone").onclick = () => { sel.clear(); updateDetail(); };
  document.querySelectorAll(".tab").forEach((t) => (t.onclick = () => show(t.dataset.view)));
  document.querySelectorAll(".chipbtn").forEach((b) => (b.onclick = () => { rankFilter = b.dataset.f; renderRanking(); }));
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
  $("fdaCheck").onclick = async () => {
    const was = PLAT.fda;
    PLAT = await api.platform();
    renderSettings();
    if (PLAT.fda !== was) needRescan = true;
  };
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
  if (!S.seen_intro) {
    await modal(t("introTitle"), t("introBody"), [{ text: t("understand"), value: 1, cls: "primary" }]);
    S.seen_intro = true;
    await api.save_settings(S);
  }
  startScan();
});
