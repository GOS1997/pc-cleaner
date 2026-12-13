// Demo data for the share pictures: a made-up PC, so no real paths or user names appear.
"use strict";
const GB = 1024 ** 3, MB = 1024 ** 2;
const U = "C:\\Users\\User";
const NOW = Date.now() / 1000;

function it(cat, n, label, app, path, size, files, mode = "contents", del = "direct", checked = true) {
  return { id: `${cat}:${n}`, cat, label, app, path, size, files, newest: NOW - 86400 * (n + 3), mode, delete: del, checked };
}
function catg(id, name, color, icon, def, pick, del, enabled, items, extra = {}) {
  const size = items.reduce((a, x) => a + x.size, 0), files = items.reduce((a, x) => a + x.files, 0);
  return Object.assign({ id, name, color, icon, default: def, pick, delete: del, short: "", help: "", enabled, items, size, files,
    apps: [...new Set(items.map((x) => x.app))] }, extra);
}

const DEMO = {
  time: NOW - 120,
  disk: { total: 931 * GB, used: 812 * GB, free: 119 * GB },
  categories: [
    catg("temp", "Temp files", "#FF9F0A", "clock", true, "auto", "direct", true,
      [it("temp", 0, "Windows temp folder", "Temp", `${U}\\AppData\\Local\\Temp`, 2.1 * GB, 6120)]),
    catg("browser", "Browser cache", "#BF5AF2", "globe", true, "auto", "direct", true, [
      it("browser", 0, "Chrome · Default · Cache", "Chrome", `${U}\\AppData\\Local\\Google\\Chrome\\User Data\\Default\\Cache`, 1.24 * GB, 9120),
      it("browser", 1, "Edge · Default · Cache", "Edge", `${U}\\AppData\\Local\\Microsoft\\Edge\\User Data\\Default\\Cache`, 0.92 * GB, 7011),
      it("browser", 2, "Firefox · cache2", "Firefox", `${U}\\AppData\\Local\\Mozilla\\Firefox\\Profiles\\default\\cache2`, 0.71 * GB, 5230),
      it("browser", 3, "Chrome · Default · Code Cache", "Chrome", `${U}\\AppData\\Local\\Google\\Chrome\\User Data\\Default\\Code Cache`, 0.55 * GB, 3100)]),
    catg("app", "App caches", "#FF375F", "grid", true, "auto", "direct", true, [
      it("app", 0, "discord · Cache", "discord", `${U}\\AppData\\Roaming\\discord\\Cache`, 420 * MB, 2210),
      it("app", 1, "Spotify · Data", "Spotify", `${U}\\AppData\\Local\\Spotify\\Data`, 380 * MB, 1904),
      it("app", 2, "Zoom · Cache", "Zoom", `${U}\\AppData\\Roaming\\Zoom\\Cache`, 296 * MB, 870)]),
    catg("ai_app", "AI app caches", "#0A84FF", "spark", true, "auto", "direct", true, [
      it("ai_app", 0, "ChatGPT · Cache", "ChatGPT", `${U}\\AppData\\Roaming\\ChatGPT\\Cache`, 212 * MB, 1300),
      it("ai_app", 1, "Claude · Cache", "Claude", `${U}\\AppData\\Roaming\\Claude\\Cache`, 141 * MB, 980)]),
    catg("dev", "Developer caches", "#64D2FF", "code", true, "auto", "direct", true, [
      it("dev", 0, "pip cache", "pip", `${U}\\AppData\\Local\\pip\\cache`, 3.1 * GB, 4120),
      it("dev", 1, "npm cache", "npm", `${U}\\AppData\\Local\\npm-cache`, 2.1 * GB, 6020)]),
    catg("winx", "Windows extras", "#FFD60A", "window", true, "auto", "direct", true, [
      it("winx", 0, "Thumbnail cache", "Thumbnails", `${U}\\AppData\\Local\\Microsoft\\Windows\\Explorer`, 268 * MB, 14),
      it("winx", 1, "Crash dumps · CrashDumps", "Crash dumps", `${U}\\AppData\\Local\\CrashDumps`, 152 * MB, 9)]),
    catg("models", "AI models", "#5E5CE6", "cube", false, "auto", "trash", false, [
      it("models", 0, "Hugging Face model · openai/whisper-large-v3", "Hugging Face", `${U}\\.cache\\huggingface\\hub\\models--openai--whisper-large-v3`, 3.1 * GB, 9, "path", "trash", false),
      it("models", 1, "Ollama · all models", "Ollama", `${U}\\.ollama\\models`, 1.1 * GB, 12, "path", "trash", false)]),
    catg("shader", "Graphics shader cache", "#30D158", "chip", false, "auto", "direct", false, [
      it("shader", 0, "NVIDIA · DXCache", "NVIDIA", `${U}\\AppData\\Local\\NVIDIA\\DXCache`, 6.8 * GB, 420, "contents", "direct", false)]),
    catg("installers", "Old installers", "#FF453A", "box", false, "manual", "trash", false, [
      it("installers", 0, "VideoEditor_Setup_2025.zip", "Downloads", `${U}\\Downloads\\VideoEditor_Setup_2025.zip`, 3.4 * GB, 1, "path", "trash", false),
      it("installers", 1, "GameLauncherInstaller.exe", "Downloads", `${U}\\Downloads\\GameLauncherInstaller.exe`, 2.6 * GB, 1, "path", "trash", false),
      it("installers", 2, "graphics-driver-win11-64bit.exe", "Downloads", `${U}\\Downloads\\graphics-driver-win11-64bit.exe`, 0.9 * GB, 1, "path", "trash", false),
      it("installers", 3, "OfficeSetup.exe", "Downloads", `${U}\\Downloads\\OfficeSetup.exe`, 0.4 * GB, 1, "path", "trash", false)]),
    catg("leftovers", "Uninstall leftovers", "#AC8E68", "ghost", false, "manual", "trash", false, [
      it("leftovers", 0, "OldPhotoEditor  (Roaming)", "Roaming", `${U}\\AppData\\Roaming\\OldPhotoEditor`, 182 * MB, 640, "path", "trash", false)]),
    catg("bin", "Recycle Bin", "#8E8E93", "trash", false, "manual", "bin", false, [], { size: 3.2 * GB, files: 1240 }),
  ],
};

const MOCK_API = {
  start_scan: async () => true,
  progress: async () => ({ scanning: false, text: "done", frac: 1 }),
  result: async () => DEMO,
  get_settings: async () => ({ categories: { temp: true, browser: true, app: true, ai_app: true, dev: true, winx: true, models: false, shader: false },
    disabled_apps: {}, excluded: [], min_age_days: 1, lang: "zh", seen_intro: true }),
  save_settings: async () => true,
  system_lang: async () => "zh",
  version: async () => "1.0.0",
  check_running: async () => [],
  history: async () => [
    { id: 1, time: NOW - 3600 * 2, cats: ["temp", "browser", "dev"], freed: 10.6 * GB, deleted: 48211, skipped: 37,
      trashed: [], restored: false },
    { id: 2, time: NOW - 86400 - 5000, cats: ["installers", "leftovers"], freed: 6.2 * GB, deleted: 3, skipped: 0,
      trashed: [{ path: "", label: "VideoEditor_Setup_2024.zip", size: 3.3 * GB }, { path: "", label: "OldGameSetup.exe", size: 2.7 * GB },
                { path: "", label: "OldPhotoEditor  (Roaming)", size: 0.2 * GB }], restored: false },
  ],
};
