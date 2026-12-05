// CG PRACTICAL LAB — 統合アプリ（hub_app）のスモークテスト
//
// ブラウザの無い環境で、hub_app/app.js の中核ロジック
// （カリキュラムデータの集計、progress.json 取り込みの両形式対応、
//  マージ規則、領域別集計）を Node.js 上で検証する。
// DOM は最小スタブで再現し、描画そのものは検証対象外。
//
// 使い方: node tests/run_hub_smoke.js

"use strict";

const fs = require("fs");
const path = require("path");
const vm = require("vm");

const HUB_DIR = path.join(__dirname, "..");

// ------------------------------------------------------------------
// ブラウザ環境スタブ
// ------------------------------------------------------------------
function makeElement() {
  return {
    style: {},
    children: [],
    textContent: "",
    innerHTML: "",
    value: "",
    files: [],
    classList: { add() {}, remove() {}, toggle() {} },
    appendChild(c) { this.children.push(c); return c; },
    removeChild(c) { return c; },
    addEventListener() {},
    setAttribute() {},
    getAttribute() { return null; },
    querySelectorAll() { return []; },
    click() {},
  };
}

const storage = {};
const sandbox = {
  console,
  setTimeout,
  localStorage: {
    getItem(k) { return k in storage ? storage[k] : null; },
    setItem(k, v) { storage[k] = String(v); },
    removeItem(k) { delete storage[k]; },
  },
  document: {
    getElementById() { return makeElement(); },
    createElement() { return makeElement(); },
    createTextNode(t) { return { textContent: t }; },
    querySelectorAll() { return []; },
    body: makeElement(),
  },
};
sandbox.window = sandbox;
sandbox.globalThis = sandbox;
vm.createContext(sandbox);

// カリキュラムデータを読み込んでから app.js 本体を実行する
vm.runInContext(
  fs.readFileSync(path.join(HUB_DIR, "data", "curriculum.js"), "utf8"),
  sandbox, { filename: "curriculum.js" });
vm.runInContext(
  fs.readFileSync(path.join(HUB_DIR, "app.js"), "utf8"),
  sandbox, { filename: "app.js" });

const DATA = sandbox.window.CPL_CURRICULUM;
if (!DATA || typeof sandbox.importProgressData !== "function") {
  console.error("app.js の初期化に失敗しました");
  process.exit(1);
}

// ------------------------------------------------------------------
// テスト
// ------------------------------------------------------------------
let passed = 0, failed = 0;
function check(name, cond) {
  if (cond) { passed++; console.log("  PASS " + name); }
  else { failed++; console.log("  FAIL " + name); }
}

// 1. カリキュラムデータの件数
let lessons = 0, numbered = 0, summaries = 0, ex = 0, total = 0;
for (const domain of DATA.domains) {
  for (const lesson of domain.lessons) {
    lessons++;
    for (const mod of lesson.modules) {
      total++;
      if (mod.kind === "numbered") { numbered++; }
      else if (mod.kind === "summary") { summaries++; }
      else if (mod.kind === "ex") { ex++; }
    }
  }
}
check("Lesson 総数 99", lessons === 99);
check("番号付き 789 / Summary 99 / 補足演習 10（合計 898）",
  numbered === 789 && summaries === 99 && ex === 10 && total === 898);

// 2. ネスト形式（Blender / Unity / 現行 AE）の取り込み
const r1 = sandbox.importProgressData({
  schema_version: 1, course_id: "cg_practical_lab",
  lessons: {
    "BL-00": { status: "IN_PROGRESS", modules: {
      "BL-00-01": { status: "CLEARED", attempts: 1,
        cleared_at: "2026-12-05T00:00:00.000Z", manual: false },
      "BL-00-02": { status: "IN_PROGRESS", attempts: 2,
        cleared_at: null, manual: false },
    } },
    "AE-00": { status: "IN_PROGRESS", modules: {
      "AE-00-01": { status: "CLEARED", attempts: 1,
        cleared_at: "2026-12-05T01:00:00.000", manual: true },
    } },
  },
}, "progress.json");
check("ネスト形式を取り込める（3 Module / 2 領域）",
  r1.accepted === 3 && r1.domains.length === 2);
check("取り込み後の状態が反映される",
  sandbox.moduleStatus("BL-00-01") === "CLEARED" &&
  sandbox.moduleStatus("BL-00-02") === "IN_PROGRESS" &&
  sandbox.moduleStatus("AE-00-01") === "CLEARED");

// 3. 旧フラット形式（旧 AE）の後方互換
const r2 = sandbox.importProgressData({
  version: 1, updated_at: "2026-12-01T00:00:00.000",
  modules: {
    "UN-00-01": { status: "CLEARED", attempts: 1,
      cleared_at: "2026-12-01T00:00:00.000", manual: false },
  },
}, "progress_old.json");
check("旧フラット形式も取り込める（後方互換）",
  r2.accepted === 1 && sandbox.moduleStatus("UN-00-01") === "CLEARED");

// 4. マージ規則: 進んでいる状態は格下げされない
sandbox.importProgressData({
  lessons: { "BL-00": { status: "IN_PROGRESS", modules: {
    "BL-00-01": { status: "IN_PROGRESS", attempts: 1,
      cleared_at: null, manual: false },
  } } },
}, "progress.json");
check("CLEARED は IN_PROGRESS で格下げされない",
  sandbox.moduleStatus("BL-00-01") === "CLEARED");

// 5. カリキュラムに無い ID は取り込まれない
let threw = false;
try {
  sandbox.importProgressData({
    lessons: { "XX-99": { modules: {
      "XX-99-01": { status: "CLEARED", attempts: 1,
        cleared_at: null, manual: false },
    } } },
  }, "bogus.json");
} catch (e) { threw = true; }
check("未知の Module ID だけのファイルはエラーになる", threw);

// 6. 領域別集計の分母（番号付き + Summary = 888、EX は別枠 10）
let totalAll = 0, exAll = 0, clearedAll = 0;
for (const domain of DATA.domains) {
  const s = sandbox.domainStats(domain);
  totalAll += s.total;
  exAll += s.exTotal;
  clearedAll += s.cleared;
}
check("進捗率の分母は 888 / EX は 10",
  totalAll === 888 && exAll === 10);
check("集計に取り込み済み Clear が反映される（3 件）", clearedAll === 3);

console.log("");
console.log("結果: " + passed + " passed, " + failed + " failed");
process.exit(failed > 0 ? 1 : 0);
