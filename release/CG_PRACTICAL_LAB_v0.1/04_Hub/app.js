"use strict";
/*
 * CG PRACTICAL LAB 統合アプリ
 * - カリキュラムデータは data/curriculum.js（window.CPL_CURRICULUM）から読む。
 *   file:// で開いても動くよう、fetch は使わない。
 * - 進捗は各ホストの progress.json を読み込み、ブラウザの localStorage に
 *   統合して保存する。外部送信は一切しない。
 *
 * progress.json の形式はホストごとに2種類ある:
 *   (A) Blender / Unity: { lessons: { <lessonId>: { modules:
 *        { <moduleId>: { status, attempts, cleared_at, manual } } } } }
 *   (B) After Effects / 本アプリの書き出し: { modules:
 *        { <moduleId>: { status, attempts, cleared_at, manual } } }
 * どちらの形式でも、Module ID の接頭辞（BL-/UN-/AE-）から領域を判定する。
 */

var DATA = window.CPL_CURRICULUM;
var STORAGE_KEY = "cpl_hub_progress_v1";
var STATUS_RANK = { NOT_STARTED: 0, IN_PROGRESS: 1, CLEARED: 2 };
var STATUS_LABEL = { NOT_STARTED: "未着手", IN_PROGRESS: "進行中", CLEARED: "Clear" };
var DOMAIN_OF_PREFIX = { BL: "blender", UN: "unity", AE: "aftereffects" };

/* ---------- カリキュラムの索引 ---------- */
var MODULE_INDEX = {}; // moduleId -> { domain, kind, lessonId }
var DOMAIN_LIST = [];
DATA.domains.forEach(function (domain) {
  DOMAIN_LIST.push(domain);
  domain.lessons.forEach(function (lesson) {
    lesson.modules.forEach(function (mod) {
      MODULE_INDEX[mod.id] = { domain: domain.key, kind: mod.kind, lessonId: lesson.id };
    });
  });
});

function domainOfModule(moduleId) {
  var prefix = moduleId.split("-")[0];
  return DOMAIN_OF_PREFIX[prefix] || null;
}

/* ---------- 進捗ステート ---------- */
function emptyState() {
  return { modules: {}, sources: {} };
}

function loadState() {
  try {
    var raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      var parsed = JSON.parse(raw);
      if (parsed && parsed.modules) return parsed;
    }
  } catch (e) { /* 壊れていたら初期状態で続行 */ }
  return emptyState();
}

function saveState() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch (e) { /* 保存できない環境では画面表示のみで続行 */ }
}

var state = loadState();

function moduleStatus(moduleId) {
  var entry = state.modules[moduleId];
  return entry && entry.status ? entry.status : "NOT_STARTED";
}

/* ---------- progress.json の取り込み ---------- */
function extractEntries(parsed) {
  // 形式A・Bの両方から { moduleId: entry } のフラットな表を作る
  var out = {};
  if (!parsed || typeof parsed !== "object") return out;
  if (parsed.lessons && typeof parsed.lessons === "object") {
    Object.keys(parsed.lessons).forEach(function (lessonId) {
      var modules = (parsed.lessons[lessonId] || {}).modules || {};
      Object.keys(modules).forEach(function (moduleId) {
        out[moduleId] = modules[moduleId];
      });
    });
  } else if (parsed.modules && typeof parsed.modules === "object") {
    Object.keys(parsed.modules).forEach(function (moduleId) {
      out[moduleId] = parsed.modules[moduleId];
    });
  }
  return out;
}

function mergeEntry(existing, incoming) {
  if (!existing) return incoming;
  var rankA = STATUS_RANK[existing.status] || 0;
  var rankB = STATUS_RANK[incoming.status] || 0;
  if (rankB !== rankA) return rankB > rankA ? incoming : existing;
  var attA = existing.attempts || 0;
  var attB = incoming.attempts || 0;
  if (attB !== attA) return attB > attA ? incoming : existing;
  var timeA = existing.cleared_at || "";
  var timeB = incoming.cleared_at || "";
  return timeB > timeA ? incoming : existing;
}

function importProgressData(parsed, fileName) {
  var entries = extractEntries(parsed);
  var ids = Object.keys(entries);
  if (ids.length === 0) {
    throw new Error("進捗データが見つかりませんでした（対応形式の progress.json ではない可能性があります）");
  }
  var touchedDomains = {};
  var accepted = 0;
  ids.forEach(function (moduleId) {
    if (!MODULE_INDEX[moduleId]) return; // カリキュラムに無い ID は取り込まない
    var raw = entries[moduleId] || {};
    var entry = {
      status: STATUS_RANK.hasOwnProperty(raw.status) ? raw.status : "NOT_STARTED",
      attempts: typeof raw.attempts === "number" ? raw.attempts : 0,
      cleared_at: raw.cleared_at || null,
      manual: !!raw.manual
    };
    state.modules[moduleId] = mergeEntry(state.modules[moduleId], entry);
    touchedDomains[MODULE_INDEX[moduleId].domain] = true;
    accepted += 1;
  });
  if (accepted === 0) {
    throw new Error("カリキュラムに一致する Module がありませんでした");
  }
  Object.keys(touchedDomains).forEach(function (domainKey) {
    state.sources[domainKey] = {
      file: fileName,
      at: new Date().toISOString(),
      count: Object.keys(state.modules).filter(function (id) {
        return MODULE_INDEX[id].domain === domainKey;
      }).length
    };
  });
  saveState();
  return { accepted: accepted, domains: Object.keys(touchedDomains) };
}

function readProgressFile(file) {
  return new Promise(function (resolve, reject) {
    var reader = new FileReader();
    reader.onload = function () {
      try {
        resolve(importProgressData(JSON.parse(reader.result), file.name));
      } catch (e) {
        reject(new Error(file.name + ": " + e.message));
      }
    };
    reader.onerror = function () { reject(new Error(file.name + ": 読み込みに失敗しました")); };
    reader.readAsText(file);
  });
}

/* ---------- 集計 ---------- */
function domainStats(domain) {
  // 進捗率の分母は番号付き + Summary（補足演習 EX は含めない）
  var total = 0, cleared = 0, inProgress = 0, exTotal = 0, exCleared = 0;
  domain.lessons.forEach(function (lesson) {
    lesson.modules.forEach(function (mod) {
      var st = moduleStatus(mod.id);
      if (mod.kind === "ex") {
        exTotal += 1;
        if (st === "CLEARED") exCleared += 1;
        return;
      }
      total += 1;
      if (st === "CLEARED") cleared += 1;
      else if (st === "IN_PROGRESS") inProgress += 1;
    });
  });
  return { total: total, cleared: cleared, inProgress: inProgress, exTotal: exTotal, exCleared: exCleared };
}

function percent(cleared, total) {
  return total === 0 ? 0 : Math.round((cleared / total) * 100);
}

/* ---------- 描画: ダッシュボード ---------- */
function el(tag, className, text) {
  var node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = text;
  return node;
}

function renderDashboard() {
  var container = document.getElementById("domain-cards");
  container.innerHTML = "";
  var totalAll = 0, clearedAll = 0;
  DOMAIN_LIST.forEach(function (domain) {
    var s = domainStats(domain);
    totalAll += s.total;
    clearedAll += s.cleared;
    var card = el("article", "domain-card domain-" + domain.key);
    card.appendChild(el("h3", null, domain.name + " 編"));
    var pct = el("div", "percent", percent(s.cleared, s.total) + "%");
    card.appendChild(pct);
    var bar = el("div", "bar");
    var fill = el("div", "bar-fill");
    fill.style.width = percent(s.cleared, s.total) + "%";
    bar.appendChild(fill);
    card.appendChild(bar);
    var counts = "Clear " + s.cleared + " / " + s.total + " Module（全" +
      domain.lesson_count + " Lessons）";
    if (s.inProgress > 0) counts += "／進行中 " + s.inProgress;
    if (s.exTotal > 0) counts += "／補足演習 Clear " + s.exCleared + " / " + s.exTotal;
    card.appendChild(el("p", "counts", counts));
    container.appendChild(card);
  });
  document.getElementById("total-progress-fill").style.width = percent(clearedAll, totalAll) + "%";
  var hasData = Object.keys(state.modules).length > 0;
  document.getElementById("total-progress-text").textContent = hasData
    ? "Clear " + clearedAll + " / " + totalAll + "（" + percent(clearedAll, totalAll) + "%）"
    : "進捗データ未読み込み（下の「進捗の読み込み」から取り込めます）";
}

function renderImportStatus() {
  DOMAIN_LIST.forEach(function (domain) {
    var node = document.getElementById("import-status-" + domain.key);
    if (!node) return;
    var src = state.sources[domain.key];
    if (src) {
      var date = new Date(src.at);
      node.textContent = "読み込み済み: " + src.file + "（" +
        date.toLocaleDateString("ja-JP") + " " + date.toLocaleTimeString("ja-JP") + "）";
    } else {
      node.textContent = "未読み込み";
    }
  });
}

/* ---------- 描画: カリキュラム ---------- */
var filterDomain = "all";
var filterStatus = "all";
var filterText = "";

function moduleMatches(mod) {
  if (filterStatus !== "all" && moduleStatus(mod.id) !== filterStatus) return false;
  if (filterText) {
    var hay = (mod.id + " " + mod.title + " " + mod.objective).toLowerCase();
    if (hay.indexOf(filterText) === -1) return false;
  }
  return true;
}

function lessonMatches(lesson) {
  if (filterText) {
    var hay = (lesson.id + " " + lesson.title + " " + lesson.objective).toLowerCase();
    if (hay.indexOf(filterText) !== -1) return true;
  }
  return lesson.modules.some(moduleMatches);
}

function renderCurriculum() {
  var container = document.getElementById("lesson-list");
  container.innerHTML = "";
  var shownLessons = 0, shownModules = 0;
  DOMAIN_LIST.forEach(function (domain) {
    if (filterDomain !== "all" && filterDomain !== domain.key) return;
    var lessons = domain.lessons.filter(lessonMatches);
    if (lessons.length === 0) return;
    container.appendChild(el("h3", "domain-heading domain-" + domain.key,
      domain.name + " 編（" + domain.lesson_count + " Lessons）"));
    lessons.forEach(function (lesson) {
      shownLessons += 1;
      var details = el("details", "lesson");
      var summary = el("summary");
      summary.appendChild(document.createTextNode(lesson.id + " " + lesson.title + " "));
      var mods = lesson.modules.filter(function (m) { return m.kind !== "ex"; });
      var clearedCount = mods.filter(function (m) { return moduleStatus(m.id) === "CLEARED"; }).length;
      summary.appendChild(el("span", "lesson-progress",
        "（Clear " + clearedCount + " / " + mods.length + "）"));
      details.appendChild(summary);
      if (lesson.objective) {
        details.appendChild(el("p", "lesson-objective", lesson.objective));
      }
      var table = el("table", "modules");
      var thead = el("tr");
      ["状態", "Module", "内容", "判定", "手順"].forEach(function (h) {
        thead.appendChild(el("th", null, h));
      });
      table.appendChild(thead);
      lesson.modules.forEach(function (mod) {
        if (!moduleMatches(mod)) return;
        shownModules += 1;
        var st = moduleStatus(mod.id);
        var tr = el("tr");
        var badgeTd = el("td");
        var badgeClass = st === "CLEARED" ? "badge badge-cleared"
          : st === "IN_PROGRESS" ? "badge badge-in-progress" : "badge badge-not-started";
        badgeTd.appendChild(el("span", badgeClass, STATUS_LABEL[st]));
        if (mod.kind === "ex") badgeTd.appendChild(el("span", "badge badge-ex", "補足演習"));
        if (mod.kind === "summary") badgeTd.appendChild(el("span", "badge badge-ex", "Summary"));
        tr.appendChild(badgeTd);
        var titleTd = el("td");
        titleTd.appendChild(el("div", null, mod.title));
        titleTd.appendChild(el("div", "module-id", mod.id));
        tr.appendChild(titleTd);
        tr.appendChild(el("td", "module-objective", mod.objective || ""));
        tr.appendChild(el("td", "judgment", (mod.judgment || []).join(" / ")));
        tr.appendChild(el("td", null, mod.steps > 0 ? mod.steps + " 手順" : "—"));
        table.appendChild(tr);
      });
      details.appendChild(table);
      container.appendChild(details);
    });
  });
  document.getElementById("result-count").textContent =
    shownLessons + " Lessons / " + shownModules + " Module を表示中";
}

function renderAll() {
  renderDashboard();
  renderImportStatus();
  renderCurriculum();
}

/* ---------- イベント ---------- */
function setMessage(text, isError) {
  var node = document.getElementById("import-message");
  node.textContent = text;
  node.className = isError ? "is-error" : "";
}

function handleFiles(files) {
  var list = Array.prototype.slice.call(files).filter(function (f) {
    return /\.json$/i.test(f.name);
  });
  if (list.length === 0) {
    setMessage("JSON ファイルが選ばれていません。", true);
    return;
  }
  var results = [];
  var chain = Promise.resolve();
  list.forEach(function (file) {
    chain = chain.then(function () {
      return readProgressFile(file).then(function (r) {
        results.push(file.name + "（" + r.accepted + " Module）");
      }).catch(function (e) {
        results.push("エラー: " + e.message);
      });
    });
  });
  chain.then(function () {
    renderAll();
    var hasError = results.some(function (r) { return r.indexOf("エラー:") === 0; });
    setMessage("読み込み結果: " + results.join("、"), hasError);
  });
}

document.querySelectorAll(".import-box input[type=file]").forEach(function (input) {
  input.addEventListener("change", function () {
    if (input.files.length > 0) handleFiles(input.files);
    input.value = "";
  });
});

var dropZone = document.getElementById("drop-zone");
["dragenter", "dragover"].forEach(function (type) {
  dropZone.addEventListener(type, function (e) {
    e.preventDefault();
    dropZone.classList.add("is-dragover");
  });
});
["dragleave", "drop"].forEach(function (type) {
  dropZone.addEventListener(type, function (e) {
    e.preventDefault();
    dropZone.classList.remove("is-dragover");
  });
});
dropZone.addEventListener("drop", function (e) {
  handleFiles(e.dataTransfer.files);
});

document.getElementById("export-button").addEventListener("click", function () {
  var payload = {
    format: "cpl_hub_progress",
    version: 1,
    course_id: "cg_practical_lab",
    exported_at: new Date().toISOString(),
    sources: state.sources,
    modules: state.modules
  };
  var blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  var url = URL.createObjectURL(blob);
  var a = document.createElement("a");
  a.href = url;
  a.download = "cpl_progress_merged.json";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  setMessage("統合した進捗を書き出しました（cpl_progress_merged.json）。このファイルも読み込み直せます。", false);
});

document.getElementById("reset-button").addEventListener("click", function () {
  if (!window.confirm("このブラウザに保存した統合進捗を消します。各ソフト側の progress.json は消えません。よろしいですか？")) return;
  state = emptyState();
  saveState();
  renderAll();
  setMessage("保存した進捗を消しました。", false);
});

document.getElementById("search-box").addEventListener("input", function (e) {
  filterText = e.target.value.trim().toLowerCase();
  renderCurriculum();
});

document.getElementById("domain-filter").addEventListener("click", function (e) {
  var button = e.target.closest("button[data-domain]");
  if (!button) return;
  filterDomain = button.getAttribute("data-domain");
  this.querySelectorAll(".chip").forEach(function (chip) {
    chip.classList.toggle("is-active", chip === button);
  });
  renderCurriculum();
});

document.getElementById("status-filter").addEventListener("change", function (e) {
  filterStatus = e.target.value;
  renderCurriculum();
});

renderAll();
