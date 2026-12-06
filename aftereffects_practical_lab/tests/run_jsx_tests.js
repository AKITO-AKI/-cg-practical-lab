// CG PRACTICAL LAB — After Effects パネル JSX の検証ハーネス
//
// この環境には After Effects 本体が無いため、ExtendScript の
// オブジェクトモデル（app.project / CompItem / Layer 等）をスタブで
// 再現し、パネルの中核ロジック（JSON ポリフィル、Validator、
// データ読み込み、進捗セマンティクス）を Node.js 上で検証する。
// パネル描画そのもの（ScriptUI）は検証対象外。
//
// 使い方: node tests/run_jsx_tests.js

"use strict";

const fs = require("fs");
const os = require("os");
const path = require("path");
const vm = require("vm");

const PANEL_DIR = path.join(__dirname, "..", "panel");
const JSX_PATH = path.join(PANEL_DIR, "CG_Practical_Lab.jsx");
const LESSONS_DIR = path.join(PANEL_DIR, "Lessons");

// ------------------------------------------------------------------
// JSX の読み込み（#target 等のディレクティブ行を除去してから評価）
// ------------------------------------------------------------------
let src = fs.readFileSync(JSX_PATH, "utf8");
if (src.charCodeAt(0) === 0xfeff) { src = src.slice(1); }
const stripped = src.split("\n").filter((l) => !/^#/.test(l)).join("\n");
new vm.Script(stripped); // 構文エラーがあればここで例外
console.log("構文チェック OK（# ディレクティブ除去後）");

// ------------------------------------------------------------------
// ExtendScript スタブ
// ------------------------------------------------------------------
class FileStub {
  constructor(p) { this.fsName = p; this.encoding = null; }
  get exists() { return fs.existsSync(this.fsName); }
  get parent() { return new FolderStub(path.dirname(this.fsName)); }
  open(mode) {
    // 「スクリプトによるファイルへの書き込み」許可オフの再現用
    if (mode === "w" && FileStub.failWrites) { return false; }
    return mode === "w" || this.exists;
  }
  read() { return fs.readFileSync(this.fsName, "utf8"); }
  write(t) {
    if (FileStub.failWrites) { return false; }
    fs.writeFileSync(this.fsName, t, "utf8");
    return true;
  }
  close() {}
  remove() {
    if (this.exists) { fs.unlinkSync(this.fsName); }
    return true;
  }
}
FileStub.failWrites = false;
class FolderStub {
  constructor(p) { this.fsName = p; }
  get exists() {
    return fs.existsSync(this.fsName) &&
      fs.statSync(this.fsName).isDirectory();
  }
  create() { fs.mkdirSync(this.fsName, { recursive: true }); return true; }
}
const tmpDocs = fs.mkdtempSync(path.join(os.tmpdir(), "cgpl-docs-"));
FolderStub.userDocuments = new FolderStub(tmpDocs);
FolderStub.selectDialog = () => null;

function Item() {}
function CompItem() {}
function FootageItem() {}
function FolderItem() {}
function Layer() {}
function AVLayer() {}
function ShapeLayer() {}
function TextLayer() {}
function CameraLayer() {}
function LightLayer() {}
Object.setPrototypeOf(AVLayer.prototype, Layer.prototype);
for (const K of [ShapeLayer, TextLayer, CameraLayer, LightLayer]) {
  Object.setPrototypeOf(K.prototype, AVLayer.prototype);
}

function Prop(opts) {
  opts = opts || {};
  this.propertyType = opts.type || "PROPERTY";
  this.numKeys = opts.numKeys || 0;
  this.matchName = opts.matchName || "";
  this.name = opts.name || "";
  this._children = opts.children || [];
  this._byName = opts.byName || {};
  this.numProperties = this._children.length;
  this._value = opts.value;
}
Prop.prototype.property = function (key) {
  if (typeof key === "string") { return this._byName[key] || null; }
  return this._children[key - 1] || null;
};
Prop.prototype.valueAtTime = function () { return this._value; };

function makeLayer(Klass, opts) {
  opts = opts || {};
  const layer = new Klass();
  layer.name = opts.name || "Layer";
  layer.threeDLayer = !!opts.threeD;
  layer.source = opts.source || null;
  layer._props = opts.props || {};
  layer.property = function (key) {
    if (typeof key === "string") { return this._props[key] || null; }
    return null;
  };
  return layer;
}

function makeComp(name, layers) {
  const comp = new CompItem();
  comp.name = name;
  comp.time = 0;
  comp.width = 1920; comp.height = 1080;
  comp.duration = 10; comp.frameRate = 30;
  comp._layers = layers || [];
  comp.numLayers = comp._layers.length;
  comp.layer = function (i) { return this._layers[i - 1]; };
  comp.openInViewer = function () {};
  return comp;
}

const footage = new FootageItem(); footage.name = "clip.mp4";
const project = {
  file: null,
  rootFolder: new FolderItem(),
  activeItem: null,
  _items: [],
  get numItems() { return this._items.length; },
  item(i) { return this._items[i - 1]; },
};
project.rootFolder.name = "Root";
const app = { project };

// ------------------------------------------------------------------
// サンドボックスで JSX を実行（UI は起動しない）
// ------------------------------------------------------------------
const sandbox = {
  console,
  $: { fileName: JSX_PATH, global: null },
  File: FileStub,
  Folder: FolderStub,
  app,
  CompItem, FootageItem, FolderItem,
  AVLayer, ShapeLayer, TextLayer, CameraLayer, LightLayer,
  PropertyType: { PROPERTY: "PROPERTY", INDEXED_GROUP: "INDEXED_GROUP",
    NAMED_GROUP: "NAMED_GROUP", GROUP: "GROUP" },
};
sandbox.$.global = sandbox;
sandbox.$.global.CGPL_NO_UI = true;
sandbox.globalThis = sandbox;
vm.createContext(sandbox);
vm.runInContext(stripped, sandbox, { filename: "CG_Practical_Lab.jsx" });

const CGPL = sandbox.CGPL;
if (!CGPL) {
  console.error("CGPL API が公開されませんでした");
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

// 1. JSON ポリフィル: 実データ全 Lesson をパースできる
CGPL._setLessonsFolder(new FolderStub(LESSONS_DIR));
const catalog = CGPL.loadCatalog();
check("catalog 読み込み（29 Lessons）",
  catalog && catalog.lessons.length === 29);
let numbered = 0, summaries = 0, total = 0;
for (const entry of catalog.lessons) {
  const lesson = CGPL.loadLesson(entry.id);
  for (const m of lesson.modules) {
    total++;
    if (/^AE-\d\d-\d\d$/.test(m.id)) { numbered++; }
    if (m.id === entry.id + "-SUMMARY") { summaries++; }
  }
}
check("全 Lesson JSON をポリフィルでパース（253 Module）", total === 253);
check("番号付き 224 / Summary 29", numbered === 224 && summaries === 29);
const roundtrip = CGPL.JSON.parse(CGPL.JSON.stringify({ a: [1, "あ", true, null] }, 2));
check("JSON stringify → parse ラウンドトリップ",
  roundtrip.a[0] === 1 && roundtrip.a[1] === "あ" &&
  roundtrip.a[2] === true && roundtrip.a[3] === null);

// 2. compareValues
check("compareValues 数値許容誤差", CGPL.compareValues(1.00005, "==", 1.0));
check("compareValues 文字列", CGPL.compareValues("Layout", "==", "Layout"));
check("compareValues >=", CGPL.compareValues(3, ">=", 2) &&
  !CGPL.compareValues(1, ">=", 2));

// 3. STATE project_saved
const condSaved = { type: "STATE", check: "project_saved",
  operator: "==", value: true, description: "保存" };
project.file = null;
check("project_saved 未保存は FAIL",
  CGPL.evaluateCondition(condSaved).status === "FAIL");
project.file = { name: "test.aep" };
check("project_saved 保存済みは PASS",
  CGPL.evaluateCondition(condSaved).status === "PASS");

// 4. STATE project_items_count / comps_count
const comp1 = makeComp("Main", []);
project._items = [footage, comp1];
project.activeItem = comp1;
check("project_items_count >= 1 PASS",
  CGPL.evaluateCondition({ type: "STATE", check: "project_items_count",
    operator: ">=", value: 1, description: "素材存在" }).status === "PASS");
check("comps_count == 1 PASS",
  CGPL.evaluateCondition({ type: "STATE", check: "comps_count",
    operator: "==", value: 1, description: "Comp数" }).status === "PASS");

// 5. layer_kind_exists（Camera / Shape）
const camLayer = makeLayer(CameraLayer, { name: "Camera 1" });
const shapeLayer = makeLayer(ShapeLayer, { name: "Shape 1", props: {
  "ADBE Root Vectors Group": new Prop({ type: "GROUP", children: [
    new Prop({ type: "GROUP", matchName: "ADBE Vector Group" })] }),
} });
comp1._layers = [camLayer, shapeLayer];
comp1.numLayers = 2;
check("layer_kind_exists camera PASS",
  CGPL.evaluateCondition({ type: "STATE", check: "layer_kind_exists",
    layer_kind: "camera", operator: ">=", value: 1,
    description: "Camera存在" }).status === "PASS");
check("layer_kind_exists light FAIL",
  CGPL.evaluateCondition({ type: "STATE", check: "layer_kind_exists",
    layer_kind: "light", operator: ">=", value: 1,
    description: "Light存在" }).status === "FAIL");
check("shape_group_exists PASS",
  CGPL.evaluateCondition({ type: "STRUCTURE", check: "shape_group_exists",
    operator: ">=", value: 1, description: "Group" }).status === "PASS");

// 6. keyframe_exists
const posProp = new Prop({ numKeys: 2 });
const transform = new Prop({ type: "GROUP", byName: {}, children: [posProp] });
const animLayer = makeLayer(AVLayer, { name: "Anim", props: {} });
animLayer.numProperties = 1; // 実機の Layer は PropertyGroup（numProperties を持つ）
animLayer.property = function (key) {
  if (typeof key === "number") {
    return [transform][key - 1] || null;
  }
  return null;
};
// Layer 自体を PropertyGroup として走査させるため property(index) を使う。
// scanMaxKeys は prop.property(i) を辿るので、layer 側は index のみ対応。
comp1._layers = [animLayer];
comp1.numLayers = 1;
check("keyframe_exists（2キー）PASS",
  CGPL.evaluateCondition({ type: "STRUCTURE", check: "keyframe_exists",
    min_keys: 2, operator: ">=", value: 2,
    description: "Keyframe" }).status === "PASS");
comp1._layers = [camLayer];
comp1.numLayers = 1;
check("keyframe_exists（キーなし）FAIL",
  CGPL.evaluateCondition({ type: "STRUCTURE", check: "keyframe_exists",
    min_keys: 2, operator: ">=", value: 2,
    description: "Keyframe" }).status === "FAIL");

// 7. effect_exists
const fxLayer = makeLayer(AVLayer, { name: "FX", props: {
  "ADBE Effect Parade": new Prop({ type: "GROUP", children: [
    new Prop({ type: "PROPERTY", matchName: "ADBE Gaussian Blur 2",
      name: "ブラー" })] }),
} });
comp1._layers = [fxLayer];
comp1.numLayers = 1;
check("effect_exists PASS",
  CGPL.evaluateCondition({ type: "STATE", check: "effect_exists",
    operator: ">=", value: 1, description: "Effect" }).status === "PASS");
check("effect_exists matchName 不一致は FAIL",
  CGPL.evaluateCondition({ type: "STATE", check: "effect_exists",
    effect_match_name: "ADBE Glow", operator: ">=", value: 1,
    description: "Glow" }).status === "FAIL");

// 8. layer_property_exists（threeDLayer）
const layer3d = makeLayer(AVLayer, { name: "3D", threeD: true });
comp1._layers = [layer3d];
comp1.numLayers = 1;
check("layer_property_exists threeDLayer PASS",
  CGPL.evaluateCondition({ type: "PROPERTY",
    check: "layer_property_exists", property: "threeDLayer",
    operator: "==", value: true, description: "3D化" }).status === "PASS");

// 9. MANUAL / VISUAL の縮退
const rManual = CGPL.evaluateCondition(
  { type: "MANUAL", description: "本人確認", checklist: ["項目1"] });
check("MANUAL は MANUAL_PENDING",
  rManual.status === "MANUAL_PENDING" && rManual.degraded_from === null);
const rVisual = CGPL.evaluateCondition(
  { type: "VISUAL", description: "見た目確認" });
check("VISUAL は MANUAL_PENDING へ縮退（degraded_from=VISUAL）",
  rVisual.status === "MANUAL_PENDING" &&
  rVisual.degraded_from === "VISUAL" &&
  rVisual.checklist.length === 1);

// 10. 実データでの evaluateModule
project.file = { name: "practice.aep" };
project._items = [footage, comp1];
project.activeItem = comp1;
const ae00 = CGPL.loadLesson("AE-00");
const mSave = ae00.modules.find((m) => m.id === "AE-00-06");
check("AE-00-06（保存）は自動判定 PASS",
  CGPL.summarizeResults(CGPL.evaluateModule(mSave)) === "PASS");
const ae02 = CGPL.loadLesson("AE-02");
const mImport = ae02.modules.find((m) => m.id === "AE-02-01");
check("AE-02-01 は自動通過＋本人確認待ち",
  CGPL.summarizeResults(CGPL.evaluateModule(mImport)) ===
    "MANUAL_PENDING");

// 11. summarizeResults
check("summarizeResults FAIL 優先",
  CGPL.summarizeResults([{ status: "PASS" }, { status: "FAIL" },
    { status: "MANUAL_PENDING" }]) === "FAIL");
check("summarizeResults 全 PASS",
  CGPL.summarizeResults([{ status: "PASS" }]) === "PASS");

// 12. ロック判定（prerequisites）— 進捗はネスト形式で与える
CGPL._setProgress({ schema_version: 1, course_id: "cg_practical_lab",
  ae_version: null, updated_at: null, lessons: {} });
const m2 = ae00.modules.find((m) => m.id === "AE-00-02");
check("未Clear の前提がある Module はロック",
  CGPL.isUnlocked(m2) === false);
CGPL._setProgress({ schema_version: 1, course_id: "cg_practical_lab",
  ae_version: null, updated_at: null, lessons: {
    "AE-00": { status: "IN_PROGRESS", modules: {
      "AE-00-01": { status: "CLEARED", attempts: 1,
        cleared_at: "2026-12-05T00:00:00.000",
        last_attempt_at: "2026-12-05T00:00:00.000", manual: true } } } } });
check("前提 Clear 後は解放",
  CGPL.isUnlocked(m2) === true);
check("moduleStatus はネスト形式を読む",
  CGPL.moduleStatus("AE-00", "AE-00-01") === "CLEARED" &&
  CGPL.moduleStatus("AE-00", "AE-00-02") === "NOT_STARTED");

// 13. 進捗フォーマット移行（旧フラット形式 → ネスト形式）
// 旧形式の progress.json を Documents/CG_Practical_Lab/ に置き、
// loadProgress がネスト形式へ移行して保存し直すことを確認する。
const dataDir = path.join(tmpDocs, "CG_Practical_Lab");
fs.mkdirSync(dataDir, { recursive: true });
const progressPath = path.join(dataDir, "progress.json");
const flatProgress = {
  version: 1, updated_at: "2026-12-01T10:00:00.000",
  modules: {
    "AE-00-01": { status: "CLEARED", attempts: 2,
      cleared_at: "2026-12-01T09:00:00.000", manual: true },
    "AE-00-02": { status: "IN_PROGRESS", attempts: 1,
      cleared_at: null, manual: false },
    "AE-01-03": { status: "CLEARED", attempts: 3,
      cleared_at: "2026-12-01T09:30:00.000", manual: false },
  },
};
fs.writeFileSync(progressPath, JSON.stringify(flatProgress), "utf8");
CGPL._setProgress({ schema_version: 1, course_id: "cg_practical_lab",
  ae_version: null, updated_at: null, lessons: {} });
CGPL.loadProgress();
const migrated = CGPL._getProgress();
check("移行: トップレベルは lessons 形式（modules は無い）",
  !!migrated.lessons && migrated.modules === undefined &&
  migrated.schema_version === 1 &&
  migrated.course_id === "cg_practical_lab");
check("移行: Module の状態・試行回数・手動完了が保持される",
  migrated.lessons["AE-00"].modules["AE-00-01"].status === "CLEARED" &&
  migrated.lessons["AE-00"].modules["AE-00-01"].attempts === 2 &&
  migrated.lessons["AE-00"].modules["AE-00-01"].manual === true &&
  migrated.lessons["AE-00"].modules["AE-00-01"].cleared_at ===
    "2026-12-01T09:00:00.000" &&
  migrated.lessons["AE-00"].modules["AE-00-02"].status === "IN_PROGRESS" &&
  migrated.lessons["AE-01"].modules["AE-01-03"].status === "CLEARED");
check("移行: Lesson 状態が再計算される（AE-00 は IN_PROGRESS）",
  migrated.lessons["AE-00"].status === "IN_PROGRESS" &&
  migrated.lessons["AE-01"].status === "IN_PROGRESS");
check("移行: lessonIdOfModule が Lesson ID を導出",
  CGPL.lessonIdOfModule("AE-00-01") === "AE-00" &&
  CGPL.lessonIdOfModule("AE-28-SUMMARY") === "AE-28");
const onDisk = JSON.parse(fs.readFileSync(progressPath, "utf8"));
check("移行: ファイルがネスト形式で保存し直される",
  !!onDisk.lessons && onDisk.modules === undefined &&
  onDisk.lessons["AE-00"].modules["AE-00-01"].status === "CLEARED");
check("移行後も前提ロック判定が移行データで動く",
  CGPL.isUnlocked(m2) === true);
// ネスト形式ファイルの再読み込みで壊れないこと
CGPL._setProgress({ schema_version: 1, course_id: "cg_practical_lab",
  ae_version: null, updated_at: null, lessons: {} });
CGPL.loadProgress();
check("移行: ネスト形式はそのまま読み戻せる",
  CGPL.moduleStatus("AE-01", "AE-01-03") === "CLEARED" &&
  CGPL.moduleStatus("AE-00", "AE-00-02") === "IN_PROGRESS");

// 14. 達成条件マーカー（conditionMarker）
check("マーカー: 結果なしは［未確認］",
  CGPL.conditionMarker(null, "IN_PROGRESS") === "［未確認］");
check("マーカー: PASS は［合格］",
  CGPL.conditionMarker({ status: "PASS" }, "IN_PROGRESS") === "［合格］");
check("マーカー: FAIL は［未達成］",
  CGPL.conditionMarker({ status: "FAIL" }, "IN_PROGRESS") === "［未達成］");
check("マーカー: MANUAL_PENDING は［要確認］",
  CGPL.conditionMarker({ status: "MANUAL_PENDING" }, "IN_PROGRESS") ===
    "［要確認］");
check("マーカー: NOT_IMPLEMENTED は［要確認］",
  CGPL.conditionMarker({ status: "NOT_IMPLEMENTED" }, "IN_PROGRESS") ===
    "［要確認］");
check("マーカー: 手動完了で CLEARED なら本人確認分も［合格］",
  CGPL.conditionMarker({ status: "MANUAL_PENDING" }, "CLEARED") ===
    "［合格］");

// 15. buildConditionsText（マーカー付き条件一覧）
const condModule = { id: "AE-99-01", lesson_id: "AE-99",
  clear_conditions: [
    { type: "STATE", description: "保存されている" },
    { type: "VISUAL", description: "見た目が意図どおり",
      checklist: ["色を確認", "位置を確認"] },
    { type: "MANUAL", description: "説明できる",
      checklist: ["自分の言葉で言える"] },
  ] };
const textNoResult = CGPL.buildConditionsText(condModule, null,
  "IN_PROGRESS");
check("条件一覧: 未確認時は全件［未確認］＋案内文",
  textNoResult.indexOf("［未確認］ [STATE]") >= 0 &&
  textNoResult.indexOf("［未確認］ [VISUAL（本人確認）]") >= 0 &&
  textNoResult.indexOf("確認する") >= 0 &&
  textNoResult.indexOf("- 色を確認") >= 0);
const textWithResult = CGPL.buildConditionsText(condModule,
  [{ status: "PASS" }, { status: "MANUAL_PENDING" },
   { status: "FAIL" }], "IN_PROGRESS");
check("条件一覧: 結果がマーカーに反映される",
  textWithResult.indexOf("［合格］ [STATE]") >= 0 &&
  textWithResult.indexOf("［要確認］ [VISUAL（本人確認）]") >= 0 &&
  textWithResult.indexOf("［未達成］ [MANUAL]") >= 0);

// 16. buildStepsText（全手順一覧）
const stepModule = { steps: [
  { instruction: "手順A" }, { instruction: "手順B" },
  { instruction: "手順C" } ] };
const stepsText = CGPL.buildStepsText(stepModule, 1);
check("手順一覧: ✓ / ▶ / ・ と番号が付く",
  stepsText.indexOf("✓ 1. 手順A") >= 0 &&
  stepsText.indexOf("▶ 2. 手順B") >= 0 &&
  stepsText.indexOf("・ 3. 手順C") >= 0);
check("手順一覧: 手順なしはプレースホルダ",
  CGPL.buildStepsText({ steps: [] }, 0).indexOf("記載がありません") >= 0);

// 17. 操作先ハイライト（focus 解決と適用）
const focusLayerA = makeLayer(AVLayer, { name: "Title" });
const focusLayerB = makeLayer(AVLayer, { name: "BG" });
focusLayerB.selected = true;
const focusComp = makeComp("PL_AE-03", [focusLayerA, focusLayerB]);
let viewerOpened = false;
focusComp.openInViewer = function () { viewerOpened = true; };
project._items = [focusComp];
project.activeItem = focusComp;
check("focus: コンポ名で検索できる",
  CGPL.findCompItemByName("PL_AE-03") === focusComp &&
  CGPL.findCompItemByName("PL_AE-99") === null);
check("focus: レイヤー名で検索できる",
  CGPL.findLayerInComp(focusComp, "Title") === focusLayerA &&
  CGPL.findLayerInComp(focusComp, "Missing") === null);
const resComp = CGPL.applyFocus({ kind: "comp", name: "PL_AE-03" });
check("focus: comp を開く",
  resComp.ok === true && viewerOpened === true);
viewerOpened = false;
const resLayer = CGPL.applyFocus(
  { kind: "layer", comp: "PL_AE-03", name: "Title" });
check("focus: layer を開いて選択（他は選択解除）",
  resLayer.ok === true && viewerOpened === true &&
  focusLayerA.selected === true && focusLayerB.selected === false);
check("focus: 存在しないコンポは ok=false で理由を返す",
  CGPL.resolveFocusTarget({ kind: "comp", name: "PL_AE-99" }).ok ===
    false &&
  CGPL.resolveFocusTarget({ kind: "comp", name: "PL_AE-99" }).message
    .indexOf("見つかりません") >= 0);
check("focus: 存在しないレイヤーは ok=false",
  CGPL.resolveFocusTarget(
    { kind: "layer", comp: "PL_AE-03", name: "Missing" }).ok === false);
check("focus: 未対応 kind / focus なしは ok=false（例外を投げない）",
  CGPL.resolveFocusTarget({ kind: "unknown" }).ok === false &&
  CGPL.resolveFocusTarget(null).ok === false &&
  CGPL.applyFocus(undefined).ok === false);

// 18. 拡充データの品質監査（全 Lesson / 全 Module）
// explanation が全件ある / 手順は 3〜6 件 / 全手順に location /
// MANUAL・VISUAL 条件には checklist / 定型文が残っていないこと
const BOILERPLATE = ["該当ボタン", "対象→目的→入力/設定→結果",
  "迷ったら対象Layer", "まず初期値・既定設定で動作を確認し",
  "値を一度に複数変えず、1項目ずつ動かして結果を比較する"];
let auditProblems = [];
for (const entry of catalog.lessons) {
  const lesson = CGPL.loadLesson(entry.id);
  for (const m of lesson.modules) {
    if (!m.explanation || m.explanation.length === 0) {
      auditProblems.push(m.id + ": explanation が空");
    }
    const steps = m.steps || [];
    if (steps.length < 3 || steps.length > 6) {
      auditProblems.push(m.id + ": steps が " + steps.length + " 件");
    }
    for (const s of steps) {
      if (!s.location) {
        auditProblems.push(m.id + ": location 欠落");
        break;
      }
      for (const bp of BOILERPLATE) {
        if ((s.instruction || "").indexOf(bp) >= 0 ||
            (s.hint || "").indexOf(bp) >= 0) {
          auditProblems.push(m.id + ": 定型文「" + bp + "」が残存");
        }
      }
    }
    for (const bp of BOILERPLATE) {
      if ((m.notes || "").indexOf(bp) >= 0) {
        auditProblems.push(m.id + ": notes に定型文が残存");
      }
    }
    for (const c of m.clear_conditions || []) {
      if ((c.type === "MANUAL" || c.type === "VISUAL") &&
          (!c.checklist || c.checklist.length === 0)) {
        auditProblems.push(m.id + ": " + c.type +
          " 条件に checklist が無い");
      }
    }
  }
}
if (auditProblems.length > 0) {
  console.log("  監査の問題（先頭10件）:");
  for (const p of auditProblems.slice(0, 10)) {
    console.log("    - " + p);
  }
}
check("拡充データ品質監査（全253 Module）", auditProblems.length === 0);

// 19. ガイド再設計（いまやることカード / 自動検知 / スタート画面）
// 19a. hasAnyProgress（初回スタート画面の判定）
CGPL._setProgress({ schema_version: 1, course_id: "cg_practical_lab",
  ae_version: null, updated_at: null, lessons: {} });
check("スタート画面: 進捗なしは hasAnyProgress=false",
  CGPL.hasAnyProgress() === false);
CGPL._setProgress({ schema_version: 1, course_id: "cg_practical_lab",
  ae_version: null, updated_at: null, lessons: {
    "AE-00": { status: "IN_PROGRESS", modules: {
      "AE-00-01": { status: "IN_PROGRESS", attempts: 0,
        cleared_at: null, last_attempt_at: null, manual: false } } } } });
check("スタート画面: 進行中があれば hasAnyProgress=true",
  CGPL.hasAnyProgress() === true);
CGPL._setProgress({ schema_version: 1, course_id: "cg_practical_lab",
  ae_version: null, updated_at: null, lessons: {
    "AE-00": { status: "NOT_STARTED", modules: {
      "AE-00-01": { status: "NOT_STARTED", attempts: 1,
        cleared_at: null, last_attempt_at: null, manual: false } } } } });
check("スタート画面: 試行のみでも hasAnyProgress=true",
  CGPL.hasAnyProgress() === true);

// 19b. detectStep（手順の自動検知）
project._items = [focusComp];
project.activeItem = focusComp;
check("自動検知: layer があれば検知（作成系）",
  CGPL.detectStep({ expected_action: "CREATE_TITLE_LAYER",
    focus: { kind: "layer", comp: "PL_AE-03", name: "Title" } },
    "AE-03").detected === true);
check("自動検知: layer が無ければ未検知",
  CGPL.detectStep({ expected_action: "CREATE_TITLE_LAYER",
    focus: { kind: "layer", comp: "PL_AE-03", name: "Missing" } },
    "AE-03").detected === false);
focusLayerA.selected = true;
check("自動検知: SELECT 系は選択中なら検知",
  CGPL.detectStep({ expected_action: "SELECT_TITLE_LAYER",
    focus: { kind: "layer", comp: "PL_AE-03", name: "Title" } },
    "AE-03").detected === true);
focusLayerA.selected = false;
check("自動検知: SELECT 系は未選択なら未検知",
  CGPL.detectStep({ expected_action: "SELECT_TITLE_LAYER",
    focus: { kind: "layer", comp: "PL_AE-03", name: "Title" } },
    "AE-03").detected === false);
check("自動検知: comp が開かれていれば検知",
  CGPL.detectStep({ expected_action: "OPEN_PRACTICE_COMP",
    focus: { kind: "comp", name: "PL_AE-03" } },
    "AE-03").detected === true);
project.activeItem = null;
check("自動検知: comp が開かれていなければ未検知",
  CGPL.detectStep({ expected_action: "OPEN_PRACTICE_COMP",
    focus: { kind: "comp", name: "PL_AE-03" } },
    "AE-03").detected === false);
check("自動検知: OPEN_PRACTICE_COMP はアクティブな練習コンポで検知",
  CGPL.detectStep({ expected_action: "OPEN_PRACTICE_COMP" },
    "AE-03").detected === false &&
  (project.activeItem = focusComp,
   CGPL.detectStep({ expected_action: "OPEN_PRACTICE_COMP" },
     "AE-03").detected === true));
project.file = { name: "practice.aep" };
check("自動検知: SAVE_PROJECT は保存済みで検知",
  CGPL.detectStep({ expected_action: "SAVE_PROJECT" },
    "AE-00").detected === true);
project.file = null;
check("自動検知: SAVE_PROJECT は未保存で未検知",
  CGPL.detectStep({ expected_action: "SAVE_PROJECT" },
    "AE-00").detected === false);
project.file = { name: "practice.aep" };
check("自動検知: 理解系の手順は検知不能",
  CGPL.detectStep({ expected_action: "UNDERSTAND_AE_ROLE" },
    "AE-00").detectable === false &&
  CGPL.detectStep(null, "AE-00").detectable === false);
check("自動検知: 見分け方テキストが返る",
  CGPL.detectStep({ expected_action: "SAVE_PROJECT" },
    "AE-00").howToTell.indexOf("保存") >= 0);

// 19c. shouldAutoAdvance / nextIncompleteIndex
const detTrue = { detectable: true, detected: true, howToTell: "x" };
check("自動進行: 未達成→達成の遷移でのみ進む",
  CGPL.shouldAutoAdvance(detTrue, false, false) === true &&
  CGPL.shouldAutoAdvance(detTrue, true, false) === false &&
  CGPL.shouldAutoAdvance(detTrue, false, true) === false &&
  CGPL.shouldAutoAdvance(
    { detectable: true, detected: false }, false, false) === false);
const fourSteps = { steps: [{}, {}, {}, {}] };
check("自動進行: 次の未完了手順を探す",
  CGPL.nextIncompleteIndex(fourSteps, { 0: true, 2: true }, 0) === 1 &&
  CGPL.nextIncompleteIndex(fourSteps, { 0: true, 2: true }, 1) === 3 &&
  CGPL.nextIncompleteIndex(fourSteps,
    { 0: true, 1: true, 2: true, 3: true }, 0) === -1);

// 19d. カード表示テキスト
const stepsWithMap = CGPL.buildStepsText(stepModule, 1,
  { 0: true, 2: true });
check("手順一覧: completedMap で ✓ / ▶ が付く",
  stepsWithMap.indexOf("✓ 1. 手順A") >= 0 &&
  stepsWithMap.indexOf("▶ 2. 手順B") >= 0 &&
  stepsWithMap.indexOf("✓ 3. 手順C") >= 0);
check("自動チェック文: 検知不能 / すでに達成 / できている / まだ",
  CGPL.buildAutoCheckText({ detectable: false }, false, false)
    .indexOf("見分けられません") >= 0 &&
  CGPL.buildAutoCheckText(detTrue, true, false)
    .indexOf("すでにできている") >= 0 &&
  CGPL.buildAutoCheckText(detTrue, false, true)
    .indexOf("できています") >= 0 &&
  CGPL.buildAutoCheckText({ detectable: true, detected: false },
    false, false).indexOf("自動チェックを更新") >= 0);
check("見分け方: 検知結果を優先し、無ければ確認する案内",
  CGPL.buildHowToTell({}, detTrue) === "x" &&
  CGPL.buildHowToTell({}, { detectable: false, howToTell: "" })
    .indexOf("確認する") >= 0);
check("カード見出し: 手順番号が入る",
  CGPL.buildNowCardHeader(stepModule, 1)
    .indexOf("手順 2 / 3") >= 0);
check("確認結果文: 次の一手が案内される",
  CGPL.buildResultsText([{ status: "PASS", message: "ok" }], "PASS")
    .indexOf("次のModuleへ") >= 0 &&
  CGPL.buildResultsText(
    [{ status: "MANUAL_PENDING", message: "m" }], "MANUAL_PENDING")
    .indexOf("手動で完了にする") >= 0 &&
  CGPL.buildResultsText([{ status: "FAIL", message: "f" }], "FAIL")
    .indexOf("もう一度") >= 0 &&
  CGPL.buildResultsText(null, null)
    .indexOf("まだ確認していません") >= 0);
const startText = CGPL.buildStartScreenText(
  { id: "AE-00-01", title: "After Effectsとは" });
check("スタート画面文: 3ステップと開始Moduleが含まれる",
  startText.indexOf("3ステップ") >= 0 &&
  startText.indexOf("AE-00-01") >= 0 &&
  startText.indexOf("確認する") >= 0 &&
  startText.indexOf("いまやること") >= 0);

// 19e. applyAutoDetection（実データの layer-focus 手順で統合確認）
let autoTarget = null;
for (const entry of catalog.lessons) {
  const lesson = CGPL.loadLesson(entry.id);
  for (const m of lesson.modules) {
    const steps = m.steps || [];
    for (let si = 0; si < steps.length; si++) {
      if (steps[si].focus && steps[si].focus.kind === "layer") {
        autoTarget = { lessonId: entry.id, module: m,
          stepIndex: si, step: steps[si] };
        break;
      }
    }
    if (autoTarget) { break; }
  }
  if (autoTarget) { break; }
}
const autoLayer = makeLayer(AVLayer,
  { name: autoTarget.step.focus.name });
autoLayer.selected = true;
const autoComp = makeComp(autoTarget.step.focus.comp, [autoLayer]);
project._items = [autoComp];
project.activeItem = autoComp;
const autoProgress = { schema_version: 1,
  course_id: "cg_practical_lab", ae_version: null, updated_at: null,
  lessons: {} };
autoProgress.lessons[autoTarget.lessonId] = {
  status: "IN_PROGRESS", modules: {} };
autoProgress.lessons[autoTarget.lessonId].modules[autoTarget.module.id] = {
  status: "IN_PROGRESS", attempts: 0, cleared_at: null,
  last_attempt_at: null, manual: false };
CGPL._setProgress(autoProgress);
CGPL._setSession({ lessonId: autoTarget.lessonId,
  moduleId: autoTarget.module.id, stepIndex: autoTarget.stepIndex,
  completedSteps: {}, stepBaselineDetected: false, stepNotice: "",
  lastResults: null, lastSummary: null });
CGPL.applyAutoDetection();
check("自動進行: 検知で手順に✓が付き次へ進む",
  CGPL._getSession().completedSteps[autoTarget.stepIndex] === true &&
  CGPL._getSession().stepNotice.length > 0);
CGPL._setSession({ stepIndex: autoTarget.stepIndex,
  completedSteps: {}, stepBaselineDetected: true, stepNotice: "" });
CGPL.applyAutoDetection();
check("自動進行: 最初から達成済みの手順は自動では進まない",
  CGPL._getSession().completedSteps[autoTarget.stepIndex] ===
    undefined);

// 19f. Module の開始（選択だけでは始まらず、ボタンで始まる）
CGPL._setProgress({ schema_version: 1, course_id: "cg_practical_lab",
  ae_version: null, updated_at: null, lessons: {} });
CGPL._setSession({ lessonId: "AE-00", moduleId: "AE-00-01",
  stepIndex: 0, completedSteps: {}, stepBaselineDetected: false,
  stepNotice: "", lastResults: null, lastSummary: null });
const ae0001 = ae00.modules.find((m) => m.id === "AE-00-01");
check("開始: 選択直後は未開始",
  CGPL.isStarted(ae0001) === false);
CGPL.startCurrentModule();
check("開始: startCurrentModule で進行中になる",
  CGPL.moduleStatus("AE-00", "AE-00-01") === "IN_PROGRESS" &&
  CGPL.isStarted(ae0001) === true &&
  CGPL.hasAnyProgress() === true);


// 20. バージョン表示と起動方式の判定（v0.1.2）
check("バージョン: PANEL_VERSION が v0.1.2",
  CGPL.PANEL_VERSION === "v0.1.2");
check("起動方式: Panel ホストは panel（ScriptUI Panels 配置）",
  CGPL.decideLaunchMode(true, true, true, false) === "panel");
check("起動方式: 非Panel＋Windowありは palette（直接実行）",
  CGPL.decideLaunchMode(false, true, true, false) === "palette");
check("起動方式: noUi / Window無し / app無しは none",
  CGPL.decideLaunchMode(true, true, true, true) === "none" &&
  CGPL.decideLaunchMode(false, false, true, false) === "none" &&
  CGPL.decideLaunchMode(false, true, false, false) === "none");

// 21. 書き込み許可の検査（設定検査の判定部）
const probeOk = { folderOk: true, openOk: true, writeOk: true,
  readBackOk: true, prefValue: 1, errorText: "" };
check("書き込み検査: 全て通れば ok",
  CGPL.evaluateWriteProbe(probeOk).ok === true);
check("書き込み検査: 設定オフ（pref=0）で開けない場合は pref_off",
  CGPL.evaluateWriteProbe({ folderOk: true, openOk: false,
    writeOk: false, readBackOk: false, prefValue: 0,
    errorText: "" }).reason === "pref_off");
check("書き込み検査: 設定オンでも書けない場合は write_failed",
  CGPL.evaluateWriteProbe({ folderOk: true, openOk: true,
    writeOk: false, readBackOk: false, prefValue: 1,
    errorText: "" }).reason === "write_failed");
check("書き込み検査: フォルダ作成失敗 / 読み戻し失敗 / 例外",
  CGPL.evaluateWriteProbe({ folderOk: false, openOk: false,
    writeOk: false, readBackOk: false, prefValue: null,
    errorText: "" }).reason === "folder_create_failed" &&
  CGPL.evaluateWriteProbe({ folderOk: true, openOk: true,
    writeOk: true, readBackOk: false, prefValue: 1,
    errorText: "" }).reason === "verify_failed" &&
  CGPL.evaluateWriteProbe({ folderOk: false, openOk: false,
    writeOk: false, readBackOk: false, prefValue: null,
    errorText: "boom" }).reason === "exception");
const permText = CGPL.buildWritePermissionText(
  { ok: false, reason: "pref_off", prefOff: true, detail: "x" });
check("警告文: 設定手順（日英併記）と保存できない旨が入る",
  permText.indexOf("進捗を保存できない状態です") >= 0 &&
  permText.indexOf("スクリプトとエクスプレッション") >= 0 &&
  permText.indexOf("Scripting & Expressions") >= 0 &&
  permText.indexOf(
    "スクリプトによるファイルへの書き込みとネットワークへのアクセスを許可") >= 0 &&
  permText.indexOf("学習は続けられます") >= 0);
check("警告文: 検査OKなら空文字",
  CGPL.buildWritePermissionText({ ok: true }) === "");
// 実ファイルでの試行書き込み（成功時はプローブファイルが残らない）
const probePath = path.join(dataDir, "write_probe.tmp");
const liveProbe = CGPL.probeWriteAccess();
check("書き込み検査（実ファイル）: 成功し、プローブが残らない",
  liveProbe.ok === true && !fs.existsSync(probePath) &&
  CGPL._getStorageHealth().probe.ok === true);
// 書き込み不可の再現（許可オフ相当）
FileStub.failWrites = true;
const blockedProbe = CGPL.probeWriteAccess();
check("書き込み検査（実ファイル）: 書けない環境では失敗する",
  blockedProbe.ok === false &&
  CGPL.buildStorageWarningText(CGPL._getStorageHealth())
    .indexOf("進捗を保存できない状態です") >= 0);
FileStub.failWrites = false;
// 環境設定の値による切り分け（pref=0 なら pref_off）
app.preferences = { getPrefAsLong: function () { return 0; } };
check("書き込み検査: 環境設定の値 0 を読み取れる",
  CGPL.scriptingWritePrefValue() === 0);
FileStub.failWrites = true;
check("書き込み検査: 設定オフ＋書けない場合は pref_off と判定",
  CGPL.probeWriteAccess().reason === "pref_off");
FileStub.failWrites = false;
delete app.preferences;
check("書き込み検査: 設定APIが無ければ null（試行書き込みで判定）",
  CGPL.scriptingWritePrefValue() === null);
CGPL.probeWriteAccess();

// 22. 保存失敗の可視化と警告文の優先順位
const saveFailText = CGPL.buildSaveFailureText(
  { ok: false, reason: "open_failed", detail: "denied" },
  { ok: false, reason: "pref_off", prefOff: true });
check("保存失敗文: 「保存できませんでした」＋理由＋対処が入る",
  saveFailText.indexOf("進捗を保存できませんでした") >= 0 &&
  saveFailText.indexOf("スクリプトとエクスプレッション") >= 0 &&
  saveFailText.indexOf("もう一度検査する") >= 0 &&
  saveFailText.indexOf("denied") >= 0);
check("警告文の優先順位: 保存失敗 > 検査失敗 > 復旧通知 > なし",
  CGPL.buildStorageWarningText({
    probe: { ok: false, reason: "pref_off", prefOff: true },
    lastSave: { ok: false, reason: "open_failed", detail: "" },
    recoveredFromBackup: true, loadCorruptNoBackup: false })
    .indexOf("進捗を保存できませんでした") >= 0 &&
  CGPL.buildStorageWarningText({
    probe: { ok: false, reason: "pref_off", prefOff: true },
    lastSave: null, recoveredFromBackup: true,
    loadCorruptNoBackup: false })
    .indexOf("進捗を保存できない状態です") >= 0 &&
  CGPL.buildStorageWarningText({
    probe: { ok: true }, lastSave: { ok: true },
    recoveredFromBackup: true, loadCorruptNoBackup: false })
    .indexOf("バックアップから自動で復旧しました") >= 0 &&
  CGPL.buildStorageWarningText({
    probe: { ok: true }, lastSave: null,
    recoveredFromBackup: false, loadCorruptNoBackup: true })
    .indexOf("復旧できませんでした") >= 0 &&
  CGPL.buildStorageWarningText({
    probe: { ok: true }, lastSave: { ok: true },
    recoveredFromBackup: false, loadCorruptNoBackup: false }) === "");
check("警告文: 保存成功が証明になれば古い検査失敗は出さない",
  CGPL.buildStorageWarningText({
    probe: { ok: false, reason: "pref_off", prefOff: true, seq: 1 },
    lastSave: { ok: true, seq: 2 },
    recoveredFromBackup: false, loadCorruptNoBackup: false }) === "");
check("警告文: 検査失敗のほうが新しければ古い保存成功で隠さない",
  CGPL.buildStorageWarningText({
    probe: { ok: false, reason: "pref_off", prefOff: true, seq: 3 },
    lastSave: { ok: true, seq: 2 },
    recoveredFromBackup: false, loadCorruptNoBackup: false })
    .indexOf("進捗を保存できない状態です") >= 0);

// 23. 進捗JSON: schema_version / バックアップ / 破損復旧
check("進捗解析: ネスト形式 / 旧フラット形式 / 破損 / 空",
  CGPL.parseProgressText(
    '{"schema_version":1,"lessons":{}}').kind === "nested" &&
  CGPL.parseProgressText('{"modules":{}}').kind === "flat" &&
  CGPL.parseProgressText("{壊れている").ok === false &&
  CGPL.parseProgressText(null).kind === "missing" &&
  CGPL.parseProgressText('{"foo":1}').ok === false);
const normalizedNoSchema = CGPL.normalizeProgressData(
  { course_id: "cg_practical_lab", lessons: { "AE-00": {
    status: "IN_PROGRESS", modules: {} } } });
check("進捗整形: schema_version 無しの旧ネスト形式へ補完される",
  normalizedNoSchema.schema_version === 1 &&
  normalizedNoSchema.lessons["AE-00"].status === "IN_PROGRESS");
check("進捗整形: 既存の schema_version は保持される",
  CGPL.normalizeProgressData({ schema_version: 1, lessons: {} })
    .schema_version === 1);
check("バックアップ回転: 本体が正常なときだけ回す",
  CGPL.shouldRotateBackup({ ok: true }) === true &&
  CGPL.shouldRotateBackup({ ok: false }) === false &&
  CGPL.shouldRotateBackup(null) === false);
check("復旧元選択: 本体優先、本体破損時はバックアップ",
  CGPL.chooseProgressSource({ ok: true, data: { a: 1 }, kind: "nested" },
    { ok: true, data: { b: 2 }, kind: "nested" }).source === "main" &&
  CGPL.chooseProgressSource({ ok: false },
    { ok: true, data: { b: 2 }, kind: "nested" }).source === "backup" &&
  CGPL.chooseProgressSource({ ok: false }, { ok: false })
    .source === "empty");
// 統合: 保存→.bak回転→本体破損→自動復旧
const bakPath = progressPath + ".bak";
fs.rmSync(progressPath, { force: true });
fs.rmSync(bakPath, { force: true });
CGPL._setStorageHealth({ probe: { ok: true }, lastSave: null,
  recoveredFromBackup: false, loadCorruptNoBackup: false });
function progressWith(attempts) {
  return { schema_version: 1, course_id: "cg_practical_lab",
    ae_version: null, updated_at: null, lessons: { "AE-00": {
      status: "IN_PROGRESS", modules: { "AE-00-01": {
        status: "CLEARED", attempts: attempts,
        cleared_at: "2026-12-06T00:00:00.000",
        last_attempt_at: "2026-12-06T00:00:00.000",
        manual: false } } } } };
}
CGPL._setProgress(progressWith(1));
const saveA = CGPL.saveProgress();
check("保存: 成功し schema_version がファイルに入る",
  saveA.ok === true &&
  JSON.parse(fs.readFileSync(progressPath, "utf8")).schema_version === 1);
CGPL._setProgress(progressWith(2));
const saveB = CGPL.saveProgress();
check("保存: 直近世代が .bak へ回る",
  saveB.ok === true && saveB.rotatedBackup === true &&
  JSON.parse(fs.readFileSync(bakPath, "utf8"))
    .lessons["AE-00"].modules["AE-00-01"].attempts === 1 &&
  JSON.parse(fs.readFileSync(progressPath, "utf8"))
    .lessons["AE-00"].modules["AE-00-01"].attempts === 2);
fs.writeFileSync(progressPath, "{壊れたJSON", "utf8");
CGPL._setProgress({ schema_version: 1, course_id: "cg_practical_lab",
  ae_version: null, updated_at: null, lessons: {} });
CGPL.loadProgress();
check("復旧: 本体破損時は .bak から自動復旧する",
  CGPL.moduleStatus("AE-00", "AE-00-01") === "CLEARED" &&
  CGPL._getProgress().lessons["AE-00"].modules["AE-00-01"]
    .attempts === 1 &&
  CGPL._getStorageHealth().recoveredFromBackup === true);
check("復旧: 本体ファイルが正常なJSONへ書き戻される",
  CGPL.parseProgressText(fs.readFileSync(progressPath, "utf8")).ok === true &&
  CGPL.buildStorageWarningText(CGPL._getStorageHealth())
    .indexOf("バックアップから自動で復旧しました") >= 0);
fs.rmSync(progressPath, { force: true });
CGPL._setProgress({ schema_version: 1, course_id: "cg_practical_lab",
  ae_version: null, updated_at: null, lessons: {} });
CGPL.loadProgress();
check("復旧: 本体が無い場合も .bak から復旧する",
  CGPL.moduleStatus("AE-00", "AE-00-01") === "CLEARED" &&
  CGPL._getStorageHealth().recoveredFromBackup === true);
fs.writeFileSync(progressPath, "破損", "utf8");
fs.writeFileSync(bakPath, "破損", "utf8");
CGPL.loadProgress();
check("復旧: 本体・.bak とも破損なら初期状態＋通知フラグ",
  CGPL.moduleStatus("AE-00", "AE-00-01") === "NOT_STARTED" &&
  CGPL._getStorageHealth().loadCorruptNoBackup === true &&
  CGPL.buildStorageWarningText(CGPL._getStorageHealth())
    .indexOf("復旧できませんでした") >= 0);
// 保存失敗の検出（書き込み不可の再現）
CGPL._setStorageHealth({ recoveredFromBackup: false,
  loadCorruptNoBackup: false });
FileStub.failWrites = true;
const failedSave = CGPL.saveProgress();
check("保存失敗: ok=false が返り、警告文に反映される",
  failedSave.ok === false &&
  CGPL._getStorageHealth().lastSave.ok === false &&
  CGPL.buildStorageWarningText(CGPL._getStorageHealth())
    .indexOf("進捗を保存できませんでした") >= 0);
FileStub.failWrites = false;
const recoveredSave = CGPL.saveProgress();
check("保存失敗: 直れば保存でき、警告が消える",
  recoveredSave.ok === true &&
  CGPL.buildStorageWarningText(CGPL._getStorageHealth()) === "");
// schema_version 無しの旧ネスト形式ファイルも読める
fs.writeFileSync(progressPath, JSON.stringify({
  course_id: "cg_practical_lab", lessons: { "AE-01": {
    status: "IN_PROGRESS", modules: { "AE-01-01": {
      status: "CLEARED", attempts: 3, cleared_at: null,
      last_attempt_at: null, manual: true } } } } }), "utf8");
CGPL.loadProgress();
check("互換: schema_version 無しの旧ネスト形式が読める",
  CGPL.moduleStatus("AE-01", "AE-01-01") === "CLEARED" &&
  CGPL._getProgress().schema_version === 1);

// 24. Module単位の「初期状態に戻す」（練習コンポ再構築）
check("再構築対象: PL_Practice内の対象Lessonのコンポだけ",
  CGPL.isPracticeCompTarget(
    { name: "PL_AE-03", isComp: true, inPractice: true }, "AE-03") &&
  !CGPL.isPracticeCompTarget(
    { name: "PL_AE-03", isComp: true, inPractice: false }, "AE-03") &&
  !CGPL.isPracticeCompTarget(
    { name: "PL_AE-04", isComp: true, inPractice: true }, "AE-03") &&
  !CGPL.isPracticeCompTarget(
    { name: "PL_AE-03", isComp: false, inPractice: true }, "AE-03") &&
  CGPL.practiceCompName("AE-03") === "PL_AE-03");
function addRemove(item) {
  item.remove = function () {
    const i = project._items.indexOf(this);
    if (i >= 0) { project._items.splice(i, 1); }
  };
  return item;
}
project.items = {
  addFolder: function (name) {
    const f = new FolderItem();
    f.name = name;
    f.parentFolder = project.rootFolder;
    project._items.push(f);
    return f;
  },
  addComp: function (name) {
    const c = addRemove(makeComp(name, []));
    c.parentFolder = project.rootFolder;
    project._items.push(c);
    return c;
  },
};
let undoGroups = 0;
app.beginUndoGroup = function () { undoGroups++; };
app.endUndoGroup = function () {};
const practiceFolderItem = new FolderItem();
practiceFolderItem.name = "PL_Practice";
practiceFolderItem.parentFolder = project.rootFolder;
const oldPracticeComp = addRemove(makeComp("PL_AE-03", []));
oldPracticeComp.parentFolder = practiceFolderItem;
const outsideComp = addRemove(makeComp("PL_AE-03", []));
outsideComp.parentFolder = project.rootFolder;
const otherLessonComp = addRemove(makeComp("PL_AE-04", []));
otherLessonComp.parentFolder = practiceFolderItem;
project._items = [practiceFolderItem, oldPracticeComp, outsideComp,
  otherLessonComp];
project.activeItem = oldPracticeComp;
CGPL._setProgress({ schema_version: 1, course_id: "cg_practical_lab",
  ae_version: null, updated_at: null, lessons: { "AE-03": {
    status: "IN_PROGRESS", modules: { "AE-03-01": {
      status: "CLEARED", attempts: 5, cleared_at: "2026-12-06T00:00:00.000",
      last_attempt_at: "2026-12-06T00:00:00.000", manual: false } } } } });
CGPL._setSession({ lessonId: "AE-03", moduleId: "AE-03-01",
  stepIndex: 2, completedSteps: { 0: true, 1: true },
  stepBaselineDetected: false, stepNotice: "",
  lastResults: [{ status: "PASS" }], lastSummary: "PASS" });
const rebuildRes = CGPL.rebuildPracticeComp("AE-03");
const inFolderAe03 = project._items.filter(
  (it) => it.name === "PL_AE-03" &&
    it.parentFolder === practiceFolderItem);
check("再構築: 対象コンポだけ削除して作り直す（フォルダ外・他Lessonは無事）",
  rebuildRes.ok === true && rebuildRes.removed === 1 &&
  project._items.indexOf(oldPracticeComp) < 0 &&
  project._items.indexOf(outsideComp) >= 0 &&
  project._items.indexOf(otherLessonComp) >= 0 &&
  inFolderAe03.length === 1 && inFolderAe03[0] !== oldPracticeComp &&
  undoGroups >= 1);
CGPL.resetModulePracticeState();
check("再構築: 手順は最初に戻るが進捗（Clear・試行回数）は消えない",
  CGPL._getSession().stepIndex === 0 &&
  Object.keys(CGPL._getSession().completedSteps).length === 0 &&
  CGPL._getSession().stepNotice.indexOf("進捗の記録はそのまま") >= 0 &&
  CGPL.moduleStatus("AE-03", "AE-03-01") === "CLEARED" &&
  CGPL._getProgress().lessons["AE-03"].modules["AE-03-01"]
    .attempts === 5);
project._items = [];
project.activeItem = null;
const rebuildFresh = CGPL.rebuildPracticeComp("AE-05");
check("再構築: フォルダが無い状態からでも用意できる",
  rebuildFresh.ok === true && rebuildFresh.removed === 0 &&
  project._items.some((it) => it.name === "PL_Practice") &&
  project._items.some((it) => it.name === "PL_AE-05"));

// 25. 起動統合（ScriptUI Panels配置 / 直接実行 / 二重起動ガード）
// ScriptUI の最小スタブで buildUI まで通し、起動方式を検証する。
class CtrlStub {
  constructor(type, text) {
    this.type = type;
    this.text = text || "";
    this.children = [];
    this.visible = true;
    this.enabled = true;
    this.layout = { layout: function () {}, resize: function () {} };
  }
  add(type, bounds, text) {
    const c = new CtrlStub(type, text);
    this.children.push(c);
    return c;
  }
  removeAll() { this.children = []; }
  center() {}
  show() { this.shown = true; }
  close() { this.closed = true; }
}
class PanelStub extends CtrlStub {}
class WindowStub extends CtrlStub {
  constructor(kind, title) {
    super("window", title);
    WindowStub.instances.push(this);
  }
}
WindowStub.instances = [];
function findCtrlText(ctrl, substr) {
  if (!ctrl) { return false; }
  if (typeof ctrl.text === "string" && ctrl.text.indexOf(substr) >= 0) {
    return true;
  }
  for (const child of ctrl.children || []) {
    if (findCtrlText(child, substr)) { return true; }
  }
  return false;
}
function makeLaunchSandbox() {
  const launchProject = {
    file: null,
    rootFolder: new FolderItem(),
    activeItem: null,
    _items: [],
    get numItems() { return this._items.length; },
    item(i) { return this._items[i - 1]; },
  };
  launchProject.rootFolder.name = "Root";
  const sb = {
    console,
    $: { fileName: JSX_PATH, global: null },
    File: FileStub,
    Folder: FolderStub,
    app: { project: launchProject },
    CompItem, FootageItem, FolderItem,
    AVLayer, ShapeLayer, TextLayer, CameraLayer, LightLayer,
    PropertyType: { PROPERTY: "PROPERTY", INDEXED_GROUP: "INDEXED_GROUP",
      NAMED_GROUP: "NAMED_GROUP", GROUP: "GROUP" },
    Panel: PanelStub,
    Window: WindowStub,
    confirm: function () { return true; },
    alert: function () {},
  };
  sb.$.global = sb;
  sb.globalThis = sb;
  vm.createContext(sb);
  return sb;
}
// 25a. ScriptUI Panels 配置（Panel ホスト）→ ドッキングパネルとして開く
WindowStub.instances = [];
const panelSandbox = makeLaunchSandbox();
const hostPanel = new PanelStub("panel", "");
panelSandbox.$.global.CGPL_PANEL_HOST = hostPanel;
vm.runInContext(stripped, panelSandbox, { filename: "CG_Practical_Lab.jsx" });
check("起動統合: Panel配置では Window を作らず Panel に構築する",
  WindowStub.instances.length === 0 &&
  findCtrlText(hostPanel, "CG PRACTICAL LAB — After Effects 編 v0.1.2") &&
  panelSandbox.$.global.CGPL_PANEL_HOST === null);
check("起動統合: 書き込み可能な環境では保存警告が出ない",
  !findCtrlText(hostPanel, "進捗を保存できない状態です"));
// 25b. 直接実行（Run Script File）→ パレットとして開く。二重実行で増えない
WindowStub.instances = [];
const paletteSandbox = makeLaunchSandbox();
vm.runInContext(stripped, paletteSandbox,
  { filename: "CG_Practical_Lab.jsx" });
check("起動統合: 直接実行でパレットが開く",
  WindowStub.instances.length === 1 &&
  WindowStub.instances[0].shown === true &&
  findCtrlText(WindowStub.instances[0], "v0.1.2"));
vm.runInContext(stripped, paletteSandbox,
  { filename: "CG_Practical_Lab.jsx" });
check("起動統合: 直接実行を繰り返してもパレットは増えない",
  WindowStub.instances.length === 2 &&
  WindowStub.instances[0].closed === true &&
  WindowStub.instances[1].shown === true);
// 25c. ランチャーが構文として妥当で、本体参照を含む
let launcherSrc = fs.readFileSync(
  path.join(PANEL_DIR, "CG_Practical_Lab_Launcher.jsx"), "utf8");
if (launcherSrc.charCodeAt(0) === 0xfeff) {
  launcherSrc = launcherSrc.slice(1);
}
new vm.Script(launcherSrc.split("\n")
  .filter((l) => !/^#/.test(l)).join("\n"));
check("ランチャー: 構文OKで本体（CG_Practical_Lab.jsx）を読み込む",
  launcherSrc.indexOf("CG_Practical_Lab.jsx") >= 0 &&
  launcherSrc.indexOf("$.evalFile") >= 0);

// 26. 入口レッスン（AE-00〜05）の日英併記
function lessonStepsText(lessonId) {
  const data = JSON.parse(fs.readFileSync(
    path.join(LESSONS_DIR, lessonId + ".json"), "utf8"));
  const parts = [];
  for (const m of data.modules) {
    parts.push(m.objective || "", m.explanation || "", m.notes || "");
    for (const s of m.steps || []) {
      parts.push(s.instruction || "", s.hint || "", s.location || "");
    }
  }
  return parts.join("\n");
}
check("日英併記 AE-00: ファイル（File）/ ウィンドウ（Window）等",
  lessonStepsText("AE-00").indexOf("ファイル（File）") >= 0 &&
  lessonStepsText("AE-00").indexOf("ウィンドウ（Window）") >= 0 &&
  lessonStepsText("AE-00").indexOf("環境設定（Preferences）") >= 0);
const ae0005 = JSON.parse(fs.readFileSync(
  path.join(LESSONS_DIR, "AE-00.json"), "utf8"))
  .modules.find((m) => m.id === "AE-00-05");
const writeAccessStep = ae0005.steps.find(
  (s) => s.expected_action === "ENABLE_SCRIPT_WRITE_ACCESS");
check("日英併記 AE-00-05: 書き込み許可設定の手順がある",
  !!writeAccessStep &&
  writeAccessStep.instruction.indexOf(
    "スクリプトとエクスプレッション（Scripting & Expressions）") >= 0 &&
  writeAccessStep.instruction.indexOf(
    "スクリプトによるファイルへの書き込みとネットワークへのアクセスを許可" +
    "（Allow Scripts to Write Files and Access Network）") >= 0);
check("日英併記 AE-01: パネル名の併記",
  lessonStepsText("AE-01").indexOf("プロジェクトパネル（Project）") >= 0 &&
  lessonStepsText("AE-01").indexOf("タイムラインパネル（Timeline）") >= 0 &&
  lessonStepsText("AE-01").indexOf(
    "エフェクト＆プリセット（Effects & Presets）") >= 0 &&
  lessonStepsText("AE-01").indexOf(
    "エフェクトコントロール（Effect Controls）") >= 0);
check("日英併記 AE-02: 読み込み（Import）/ フッテージパネル（Footage）",
  lessonStepsText("AE-02").indexOf("読み込み（Import）") >= 0 &&
  lessonStepsText("AE-02").indexOf("フッテージパネル（Footage）") >= 0);
check("日英併記 AE-03: コンポジション設定 / フレームレート / ピクセルアスペクト比",
  lessonStepsText("AE-03").indexOf(
    "コンポジション設定（Composition Settings）") >= 0 &&
  lessonStepsText("AE-03").indexOf("フレームレート（Frame Rate）") >= 0 &&
  lessonStepsText("AE-03").indexOf(
    "ピクセルアスペクト比（Pixel Aspect Ratio）") >= 0);
check("日英併記 AE-04: 平面（Solid）/ レイヤーを分割（Split Layer）",
  lessonStepsText("AE-04").indexOf("平面（Solid）") >= 0 &&
  lessonStepsText("AE-04").indexOf("レイヤーを分割（Split Layer）") >= 0);
check("日英併記 AE-05: Transform系プロパティの併記",
  lessonStepsText("AE-05").indexOf("アンカーポイント（Anchor Point）") >= 0 &&
  lessonStepsText("AE-05").indexOf("位置（Position）") >= 0 &&
  lessonStepsText("AE-05").indexOf("スケール（Scale）") >= 0 &&
  lessonStepsText("AE-05").indexOf("回転（Rotation）") >= 0 &&
  lessonStepsText("AE-05").indexOf("不透明度（Opacity）") >= 0 &&
  lessonStepsText("AE-05").indexOf("親とリンク（Parent & Link）") >= 0);

console.log("");
console.log("結果: " + passed + " passed, " + failed + " failed");
process.exit(failed > 0 ? 1 : 0);
