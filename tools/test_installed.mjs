// Drives the INSTALLED app (tools\test_install.ps1 first) on fake files, through WebView2's debugging port:
//     node tools/test_installed.mjs
// Checks what only the packaged program can get wrong: files left out of the build (PDF reader, https), the window,
// the index and Ask AI (fake AI on this computer). The home folder is a throw-away ~/pc-cleaner-test-installed.
import { spawn, execSync } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";

const real = os.homedir(), home = path.join(real, "pc-cleaner-test-installed"), docs = path.join(home, "Documents");
const exe = process.argv[2] || path.join(process.env.LOCALAPPDATA, "Programs", "PC Cleaner", "PC Cleaner.exe");
const PORT = 9377, sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let ok = true;
const check = (name, cond) => { console.log((cond ? "PASS " : "FAIL ") + name); ok = ok && !!cond; };

fs.rmSync(home, { recursive: true, force: true });
for (const d of [docs, path.join(home, "Downloads"), path.join(home, "AppData", "Local", "Temp"), path.join(home, "AppData", "Roaming"), path.join(home, ".pc-cleaner")]) fs.mkdirSync(d, { recursive: true });
fs.writeFileSync(path.join(docs, "note.txt"), "膝關節復康計劃");
const stream = "BT /F1 12 Tf 20 100 Td (Gait analysis of older adults) Tj ET";
const objs = ["<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>",
  "<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 200]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
  `<</Length ${stream.length}>>stream\n${stream}\nendstream`, "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"];
let pdf = "%PDF-1.4\n"; const at = [];
objs.forEach((o, i) => { at.push(pdf.length); pdf += `${i + 1} 0 obj${o}endobj\n`; });
const x = pdf.length;
pdf += "xref\n0 6\n0000000000 65535 f \n" + at.map((a) => String(a).padStart(10, "0") + " 00000 n \n").join("") + `trailer<</Size 6/Root 1 0 R>>\nstartxref\n${x}\n%%EOF`;
fs.writeFileSync(path.join(docs, "paper.pdf"), pdf, "latin1");

const ai = http.createServer((q, r) => {
  let b = ""; q.on("data", (d) => (b += d)); q.on("end", () => {
    const m = b && JSON.parse(b).messages;
    const out = !m ? { data: [{ id: "tiny" }] } : { choices: [{ message: { content: m[0].content.startsWith("You turn")
      ? '{"words":["gait"]}' : '{"files":[{"n":1,"why":"about walking"}]}' } }] };
    r.end(JSON.stringify(out)); });
}).listen(0, "127.0.0.1");
await sleep(100);
const aiUrl = `http://127.0.0.1:${ai.address().port}/v1`;
fs.writeFileSync(path.join(home, ".pc-cleaner", "settings.json"), JSON.stringify({ lang: "en", intro_version: 99,
  search_folders: [docs], ai: { on: true, url: aiUrl, model: "tiny", consent: aiUrl.slice(0, -3) } }));

const local = path.join(home, "AppData", "Local");
const app = spawn(exe, [], { env: { ...process.env, USERPROFILE: home, LOCALAPPDATA: local, APPDATA: path.join(home, "AppData", "Roaming"),
  TEMP: path.join(local, "Temp"), TMP: path.join(local, "Temp"), WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS: `--remote-debugging-port=${PORT}` } });
try {
  let page;
  for (let i = 0; i < 80 && !page; i++) {
    await sleep(400);
    page = await fetch(`http://127.0.0.1:${PORT}/json`).then((r) => r.json()).then((l) => l.find((p) => p.type === "page")).catch(() => null);
  }
  if (!page) throw new Error("no window");
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
  let n = 0; const waiting = {};
  ws.onmessage = (e) => { const d = JSON.parse(e.data); waiting[d.id]?.(d.result); };
  const js = (expression) => new Promise((r) => { waiting[++n] = (v) => r(v?.result?.value); ws.send(JSON.stringify({ id: n, method: "Runtime.evaluate", params: { expression, awaitPromise: true, returnByValue: true } })); });
  const until = async (code, sec = 40) => { for (let i = 0; i < sec * 4; i++) { const v = await js(code).catch(() => null); if (v) return v; await sleep(250); } throw new Error("waited for: " + code); };
  await until("typeof R !== 'undefined' && !!R");
  check("window opens and the scan finishes", true);
  console.log("     version", await js("api.version()"));
  await js("document.querySelector('.tab[data-view=search]').click()");
  await until("F.state && !F.state.running && F.state.files === 2");
  check("reads text and PDF", (await js("F.state.read")) === 2);
  await js("document.getElementById('sInput').value = 'older adults'; runSearch()");
  check("finds words inside a PDF", (await js("F.hits.map(h => h.label).join()")) === "paper.pdf");
  await js("document.getElementById('sInput').value = 'which file is about walking?'; document.getElementById('sAsk').click()");
  await until("document.querySelector('#sList .why')");
  check("Ask AI answers", (await js("document.querySelector('#sList .fcard .l').innerText")) === "paper.pdf");
  // https in the packaged program. Only a service without a saved key: the answer is then "auth".
  const free = await js("(async () => { for (const s of await api.ai_services()) if (s.key && !(await api.ai_info(s.url)).has_key && ['gpt','claude','grok','muse'].includes(s.id)) return s.url; })()");
  if (free) check("https works", (await js(`api.ai_models(${JSON.stringify(free)}).then(r => r.error)`)) === "auth");
  ws.close();
} catch (e) { check("no errors: " + e.message, false); } finally {
  try { execSync(`taskkill /pid ${app.pid} /t /f`, { stdio: "ignore" }); } catch { /* already closed */ }
  ai.close(); ai.closeAllConnections();
  await sleep(1500);
  const log = path.join(home, ".pc-cleaner", "logs", "app.log");
  const text = fs.existsSync(log) ? fs.readFileSync(log, "utf8") : "";
  check("no errors in the log" + (text.includes("Traceback") ? "\n" + text.slice(-1200) : ""), !text.includes("Traceback"));
  fs.rmSync(home, { recursive: true, force: true, maxRetries: 10, retryDelay: 300 });
}
console.log(ok ? "\nALL PASS" : "\nSOME FAILED");
process.exit(ok ? 0 : 1);
