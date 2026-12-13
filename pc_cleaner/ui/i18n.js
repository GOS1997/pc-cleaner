// Interface text in English and Traditional Chinese (Hong Kong terms).
// t("key", a, b) fills {0}, {1}; a value can also be a function for plurals.
"use strict";

let LANG = "en";

const STR = {
  en: {
    overview: "Overview", biggest: "Biggest", history: "History", settings: "Settings",
    scanning: "Scanning...", scanAgain: "Scan again", start: "Starting...", done: "Done",
    scanCat: "Scanning {0}...", scanFailed: "Scan failed. Details in %USERPROFILE%\\.pc-cleaner\\logs\\app.log.",
    files: (n) => `${n} files`, items: (n) => `${n} items`, places: (n, c) => `${n} ${c === 1 ? "place" : "places"}`,
    lastScan: "Last scan: {0}", today: "Today {0}", yesterday: "Yesterday {0}",
    oneTap: "One-tap Clean", safeSub: "safe to clean", toReview: "To review", youPick: "you pick", bin: "Recycle Bin",
    driveC: "Drive C:", total: "{0} total", freeNow: "Free now", ofDrive: "{0}% of the drive", afterClean: "After Clean",
    biggestTile: "Biggest", diskNote: "Used {0} · One-tap Clean gives back {1} (green)", freeUp: "Free up space",
    badgePick: "Pick", badgeAuto: "Auto", badgeOff: "Off", clean: "Clean",
    detailCount: "{0} files in {1} places", binWhole: "The Recycle Bin is emptied as a whole.<br>This cannot be undone.",
    nothingFound: "Nothing found here.", changed: " · changed {0}", openExplorer: "Open in Explorer",
    selected: "{0} selected · {1}", emptyBinBtn: "Empty Recycle Bin ({0})", selectToClean: "Select items to clean",
    moveToBin: "Move {0} to Recycle Bin", cleanSize: "Clean {0}", selAll: "Select all", selNone: "Select none",
    emptyBinQ: "Empty the Recycle Bin?",
    emptyBinBody: "<b>{0}</b> in {1} items will be deleted <b>permanently</b>. Things you restore from History later will be gone too.",
    emptyPermanently: "Empty permanently", cancel: "Cancel", ok: "OK", binEmptied: "Recycle Bin emptied", couldNotEmpty: "Could not empty",
    freedB: "Freed <b>{0}</b>.", winRefused: "Windows refused. Try again from Explorer.",
    appsOpen: "Some apps are open",
    appsOpenBody: "These apps are running, so most of their cache is locked and would be skipped:<ul>{0}</ul>Close them and press <b>Check again</b>, or skip them this time. Nothing is closed for you.",
    checkAgain: "Check again", skipApps: "Skip these apps", cleanAnyway: "Clean anyway", cleaning: "Cleaning...",
    wentWrong: "Something went wrong", cleanFailed: "Cleaning failed. Details in %USERPROFILE%\\.pc-cleaner\\logs\\app.log.",
    tooBig: "Too big for the Recycle Bin",
    tooBigBody: "These would not fit in the Recycle Bin, so they can only be deleted <b>permanently</b>:<ul>{0}</ul>",
    deletePermanently: "Delete permanently", keepThem: "Keep them",
    resDeleted: "Deleted <b>{0}</b> files.", resTrashed: "Moved <b>{0}</b> items to the Recycle Bin. You can put them back from <b>History</b>.",
    resSkipped: "Skipped <b>{0}</b> files that were in use.", resSkippedApps: "Skipped apps: {0}.",
    resBlocked: "Refused <b>{0}</b> protected paths.", freed: "Freed {0}", doneBtn: "Done",
    nothingToClean: "Nothing to clean",
    nothingToCleanBody: "One-tap Clean has nothing to do. Open a card to pick items, or switch categories on in Settings.",
    cleanQ: "Clean {0}?", oneTapBody: "These are caches and leftovers that apps rebuild by themselves. Change what is included in Settings.",
    placesTotal: "{0} places · {1}", all: "All", safe: "Safe to clean", review: "Review first", nothingHere: "Nothing here.",
    moveToBinShort: "Move to Recycle Bin", cleanThis: "Clean this", cleanLabel: "Clean {0}", cleanArmed: "Clean?",
    cleanSelected: "Clean {0} selected · {1}", cleanItemsQ: (n) => `Clean ${n} item${n > 1 ? "s" : ""}?`,
    inTotal: "<b>{0}</b> in total.", someToBin: "<br>{0} of them go to the Recycle Bin, so you can restore them from History.",
    histTotal: "{0} freed in {1} cleans", nothingYet: "Nothing cleaned yet.",
    restoreN: (n) => `Restore ${n} item${n > 1 ? "s" : ""} from Recycle Bin`, restored: "Restored",
    skippedInUse: " · {0} skipped (in use)", toBinN: " · {0} to Recycle Bin",
    restoreQ: "Restore?", restoreBody: "Put these back where they were:<ul>{0}</ul>", restore: "Restore",
    restoredN: "Restored <b>{0}</b>.", restoreGone: "{0} no longer in the Recycle Bin (it was emptied).",
    restoreExists: "{0} skipped: a file with that name is already there.", restoreDone: "Restore finished",
    offDefault: "(off by default)", off: "Off", days: (n) => `${n} day${n > 1 ? "s" : ""}`, none: "None",
    oneTapHelp: "Choose what the round Clean button includes. Tap a row to switch single apps on or off.",
    reset: "Reset to recommended", tempFiles: "Temp files", keepNewer: "Keep files newer than", keepNewerSub: "Files a program may still need",
    excluded: "Excluded folders", excludedHelp: "Nothing inside these folders is ever touched.", addFolder: "Add folder",
    protected: "Always protected",
    protectedText: "Windows, Program Files, your Documents, Desktop, Pictures, Videos, Music and OneDrive, game folders (Steam, Epic, Riot, Battle.net, Xbox, Minecraft launchers, emulators), any .git folder, and the excluded folders above. Links and junctions are never followed. Files in use are skipped, never forced.",
    language: "Language", langAuto: "Follow Windows", back: "Back", version: "PC Cleaner {0}",
    introTitle: "Before you start",
    introBody: "PC Cleaner finds temp files, caches, old installers and leftovers, and deletes only what you choose.<ul><li>Caches are deleted directly; apps rebuild them by themselves.</li><li>Installers, leftovers and AI models go to the <b>Recycle Bin</b> and can be put back from <b>History</b>.</li><li>Windows, Program Files, your personal folders and game folders are never touched.</li><li>Look at what is ticked before you press Clean. You use this app at your own risk.</li></ul>",
    understand: "I understand",
  },
  zh: {
    overview: "概覽", biggest: "排行榜", history: "記錄", settings: "設定",
    scanning: "正在掃描…", scanAgain: "重新掃描", start: "準備中…", done: "完成",
    scanCat: "正在掃描{0}…", scanFailed: "掃描失敗，詳情見 %USERPROFILE%\\.pc-cleaner\\logs\\app.log。",
    files: (n) => `${n} 個檔案`, items: (n) => `${n} 個項目`, places: (n) => `${n} 個位置`,
    lastScan: "上次掃描：{0}", today: "今天 {0}", yesterday: "昨天 {0}",
    oneTap: "一鍵清理", safeSub: "可安全清理", toReview: "需要檢查", youPick: "由你選擇", bin: "資源回收筒",
    driveC: "C: 磁碟", total: "共 {0}", freeNow: "目前可用", ofDrive: "佔磁碟 {0}%", afterClean: "清理後",
    biggestTile: "最大類別", diskNote: "已用 {0} · 一鍵清理可釋放 {1}（綠色）", freeUp: "釋放空間",
    badgePick: "自選", badgeAuto: "自動", badgeOff: "關閉", clean: "清理",
    detailCount: "{1} 個位置，共 {0} 個檔案", binWhole: "資源回收筒只能整個清空。<br>清空後無法復原。",
    nothingFound: "這裏沒有找到任何東西。", changed: " · 修改於 {0}", openExplorer: "在檔案總管中開啟",
    selected: "已選 {0} 項 · {1}", emptyBinBtn: "清空資源回收筒（{0}）", selectToClean: "請選擇要清理的項目",
    moveToBin: "將 {0} 移至資源回收筒", cleanSize: "清理 {0}", selAll: "全選", selNone: "全部取消",
    emptyBinQ: "清空資源回收筒？",
    emptyBinBody: "{1} 個項目共 <b>{0}</b> 會被<b>永久刪除</b>。之後亦無法再從「記錄」還原。",
    emptyPermanently: "永久清空", cancel: "取消", ok: "確定", binEmptied: "已清空資源回收筒", couldNotEmpty: "未能清空",
    freedB: "釋放了 <b>{0}</b>。", winRefused: "Windows 拒絕了操作，請在檔案總管再試。",
    appsOpen: "有程式正在執行",
    appsOpenBody: "以下程式正在執行，它們的快取大多被鎖住，清理時會被略過：<ul>{0}</ul>請先關閉它們再按<b>重新檢查</b>，或今次略過。本程式不會替你關閉任何程式。",
    checkAgain: "重新檢查", skipApps: "略過這些程式", cleanAnyway: "照樣清理", cleaning: "清理中…",
    wentWrong: "發生錯誤", cleanFailed: "清理失敗，詳情見 %USERPROFILE%\\.pc-cleaner\\logs\\app.log。",
    tooBig: "太大，放不進資源回收筒",
    tooBigBody: "以下項目放不進資源回收筒，只能<b>永久刪除</b>：<ul>{0}</ul>",
    deletePermanently: "永久刪除", keepThem: "保留",
    resDeleted: "已刪除 <b>{0}</b> 個檔案。", resTrashed: "已將 <b>{0}</b> 個項目移至資源回收筒，可在<b>記錄</b>中還原。",
    resSkipped: "略過了 <b>{0}</b> 個正在使用的檔案。", resSkippedApps: "略過的程式：{0}。",
    resBlocked: "拒絕了 <b>{0}</b> 個受保護的路徑。", freed: "釋放了 {0}", doneBtn: "完成",
    nothingToClean: "沒有可清理的項目",
    nothingToCleanBody: "一鍵清理沒有東西要清。你可以打開卡片自行選擇，或在「設定」中開啟更多類別。",
    cleanQ: "清理 {0}？", oneTapBody: "這些是程式會自行重建的快取和殘留檔案。可在「設定」中更改包括哪些類別。",
    placesTotal: "{0} 個位置 · {1}", all: "全部", safe: "可安全清理", review: "需先檢查", nothingHere: "沒有項目。",
    moveToBinShort: "移至資源回收筒", cleanThis: "清理此項", cleanLabel: "清理 {0}", cleanArmed: "確定？",
    cleanSelected: "清理已選 {0} 項 · {1}", cleanItemsQ: (n) => `清理 ${n} 個項目？`,
    inTotal: "合共 <b>{0}</b>。", someToBin: "<br>其中 {0} 項會移至資源回收筒，可在「記錄」中還原。",
    histTotal: "{1} 次清理共釋放 {0}", nothingYet: "尚未清理過。",
    restoreN: (n) => `從資源回收筒還原 ${n} 個項目`, restored: "已還原",
    skippedInUse: " · 略過 {0} 個（使用中）", toBinN: " · {0} 項移至資源回收筒",
    restoreQ: "還原？", restoreBody: "將以下項目放回原來位置：<ul>{0}</ul>", restore: "還原",
    restoredN: "已還原 <b>{0}</b> 項。", restoreGone: "{0} 項已不在資源回收筒（已被清空）。",
    restoreExists: "{0} 項略過：原位置已有同名檔案。", restoreDone: "還原完成",
    offDefault: "（預設關閉）", off: "關閉", days: (n) => `${n} 天`, none: "沒有",
    oneTapHelp: "選擇圓形「清理」按鈕包括哪些類別。點一下該行可逐個程式開關。",
    reset: "還原為建議設定", tempFiles: "暫存檔案", keepNewer: "保留較新的檔案", keepNewerSub: "程式可能仍需要的檔案",
    excluded: "排除的資料夾", excludedHelp: "這些資料夾內的任何檔案都不會被觸碰。", addFolder: "加入資料夾",
    protected: "永遠受保護",
    protectedText: "Windows、Program Files、你的文件、桌面、圖片、影片、音樂和 OneDrive、遊戲資料夾（Steam、Epic、Riot、Battle.net、Xbox、Minecraft 啟動器、模擬器）、所有 .git 資料夾，以及你在上面加入的資料夾。不會跟隨捷徑連結或 junction；正在使用的檔案會被略過，絕不強行刪除。",
    language: "語言", langAuto: "跟隨 Windows", back: "返回", version: "PC Cleaner {0}",
    introTitle: "開始之前",
    introBody: "PC Cleaner 會找出暫存檔、快取、舊安裝檔和解除安裝殘留，只會刪除你選擇的項目。<ul><li>快取會直接刪除，程式會自行重建。</li><li>安裝檔、殘留資料夾和 AI 模型會移至<b>資源回收筒</b>，可在<b>記錄</b>中還原。</li><li>絕不觸碰 Windows、Program Files、你的個人資料夾和遊戲資料夾。</li><li>按「清理」前請先看清楚已選的項目。使用本程式的風險由你自行承擔。</li></ul>",
    understand: "我明白",
  },
};

// Category text in Chinese (English comes from Python's rules_windows.py).
const CAT_ZH = {
  temp: ["暫存檔案", "安裝程式和軟件留下的檔案",
    "程式放在 Windows 暫存資料夾後忘記刪除的檔案。只會刪除比「保留日數」更舊的檔案。刪除後：不會失去你在用的東西；正在執行的程式可能鎖住部分檔案，這些會被略過。"],
  browser: ["瀏覽器快取", "網頁的暫存副本",
    "Chrome、Edge、Brave、Vivaldi、Opera 和 Firefox 為了加快開啟網頁而保存的圖片和程式碼。絕不觸碰 Cookie、登入資料、瀏覽記錄和書籤。刪除後：網站第一次開啟會稍慢，之後快取會再建立。"],
  app: ["程式快取", "Discord、Zoom、Slack、VS Code 等",
    "桌面程式的快取資料夾（只限名稱正好是 Cache、Code Cache、GPUCache 等的資料夾）。對話、設定和登入資料都會保留。刪除後：程式第一次開啟可能稍慢，會自行重建快取。"],
  ai_app: ["AI 程式快取", "Claude、ChatGPT、Cursor、Copilot",
    "AI 桌面程式內同類的快取資料夾。絕不觸碰對話、設定、登入資料和 ~/.claude。刪除後：程式第一次開啟可能稍慢。"],
  dev: ["開發工具快取", "pip、npm、uv、NuGet、Gradle 等",
    "pip、uv、npm、Yarn、NuGet、Gradle、Cargo、Go 和 conda 之前下載過的套件。你的專案和已安裝的套件照常運作。刪除後：下次安裝同一套件時會重新下載。"],
  winx: ["Windows 雜項", "縮圖、當機傾印、錯誤報告",
    "圖片縮圖、當機傾印檔、Windows 錯誤報告和舊 Internet Explorer 快取。刪除後：開啟資料夾時 Windows 會重建縮圖；舊的當機報告會消失。"],
  models: ["AI 模型", "Hugging Face、Ollama、LM Studio",
    "你或你的程式下載的 AI 模型。這些不是垃圾：使用它的專案要重新下載（通常有好幾 GB）。預設關閉，只選你不再使用的模型。"],
  shader: ["顯示卡著色器快取", "NVIDIA／AMD／DirectX 著色器",
    "顯示卡驅動程式為遊戲和程式準備的著色器。刪除後：驅動程式重建期間遊戲可能會卡一陣，而且快取會再長回來。預設關閉。"],
  installers: ["舊安裝檔", "下載資料夾中的安裝程式",
    "下載資料夾中的安裝檔和壓縮檔（.exe .msi .msix .zip .7z .iso），由大至小排列。選擇不再需要的，它們會移至資源回收筒。"],
  leftovers: ["解除安裝殘留", "已移除程式的資料夾",
    "AppData 和 ProgramData 中找不到對應已安裝程式的資料夾。這是推測：免安裝程式和沒有安裝程式的工具也可能出現在這裏。不會替你預先選取；選取的資料夾會移至資源回收筒。"],
  bin: ["資源回收筒", "之前刪除的檔案", "資源回收筒中的所有東西。清空是永久的，所以永遠不包括在一鍵清理之內。"],
};

function t(key, ...args) {
  const v = (STR[LANG] && STR[LANG][key]) ?? STR.en[key] ?? key;
  if (typeof v === "function") return v(...args);
  return v.replace(/\{(\d)\}/g, (_, i) => args[+i] ?? "");
}
const catName = (c) => (LANG === "zh" && CAT_ZH[c.id] ? CAT_ZH[c.id][0] : c.name);
const catShort = (c) => (LANG === "zh" && CAT_ZH[c.id] ? CAT_ZH[c.id][1] : c.short);
const catHelp = (c) => (LANG === "zh" && CAT_ZH[c.id] ? CAT_ZH[c.id][2] : c.help);

// Item labels from Python: translate the few English words in them.
const LABEL_ZH = [
  [/^Windows temp folder$/, "Windows 暫存資料夾"], [/^Thumbnail cache$/, "縮圖快取"],
  [/^Crash dumps/, "當機傾印"], [/^Error reports/, "錯誤報告"], [/^Internet cache/, "Internet 快取"],
  [/^Hugging Face model/, "Hugging Face 模型"], [/^Hugging Face dataset/, "Hugging Face 資料集"],
  [/all models$/, "全部模型"], [/^(\S+) cache$/, "$1 快取"],
];
function L(label) {
  if (LANG !== "zh") return label;
  for (const [re, rep] of LABEL_ZH) label = label.replace(re, rep);
  return label;
}

// Static text in index.html: data-i18n (text), data-i18n-aria (aria-label + title).
function applyStatic() {
  document.documentElement.lang = LANG === "zh" ? "zh-Hant-HK" : "en";
  document.querySelectorAll("[data-i18n]").forEach((el) => (el.textContent = t(el.dataset.i18n)));
  document.querySelectorAll("[data-i18n-aria]").forEach((el) => {
    el.setAttribute("aria-label", t(el.dataset.i18nAria));
    el.title = t(el.dataset.i18nAria);
  });
}
