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
  open(mode) { return mode === "w" || this.exists; }
  read() { return fs.readFileSync(this.fsName, "utf8"); }
  write(t) { fs.writeFileSync(this.fsName, t, "utf8"); }
  close() {}
}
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

console.log("");
console.log("結果: " + passed + " passed, " + failed + " failed");
process.exit(failed > 0 ? 1 : 0);
