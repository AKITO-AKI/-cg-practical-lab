"""CG PRACTICAL LAB Validator / データ検証テスト（Blender 不要）。

実行方法:
    python3 tests/run_tests.py

bpy スタブ（tests/bpy_stub.py）を使って、判定エンジン
（STATE / PROPERTY / STRUCTURE / CUSTOM / VISUAL / MANUAL）、
Lesson データの読み込みと整合性を確認する。
実機 Blender でのパネル描画・Operator 登録は対象外。
"""

import importlib
import os
import sys
import types

_HERE = os.path.dirname(os.path.abspath(__file__))
_PACKAGE_DIR = os.path.dirname(_HERE)
_PARENT_DIR = os.path.dirname(_PACKAGE_DIR)

sys.path.insert(0, _HERE)
import bpy_stub  # noqa: E402

bpy_stub.install()

# パッケージの __init__.py（UI 登録を含む）は実行せず、
# サブパッケージの __init__.py だけを実行して読み込むための足場
_pkg = types.ModuleType("blender_practical_lab")
_pkg.__path__ = [_PACKAGE_DIR]
sys.modules["blender_practical_lab"] = _pkg


def _load_subpackage(name, rel_dir):
    init_file = os.path.join(_PACKAGE_DIR, rel_dir, "__init__.py")
    spec = importlib.util.spec_from_file_location(
        name, init_file, submodule_search_locations=[os.path.join(_PACKAGE_DIR, rel_dir)]
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_load_subpackage("blender_practical_lab.core", "core")
_load_subpackage("blender_practical_lab.validators", "validators")
_load_subpackage(
    "blender_practical_lab.validators.custom",
    os.path.join("validators", "custom"),
)
_load_subpackage("blender_practical_lab.operators", "operators")

loader = importlib.import_module("blender_practical_lab.core.loader")
progress = importlib.import_module("blender_practical_lab.core.progress")
session_mod = importlib.import_module("blender_practical_lab.core.session")
focus_mod = importlib.import_module("blender_practical_lab.core.focus")
detection_mod = importlib.import_module("blender_practical_lab.core.detection")
engine = importlib.import_module("blender_practical_lab.validators.engine")
manual_check = importlib.import_module(
    "blender_practical_lab.validators.manual_check"
)

RESULTS = []


def check(name, condition, detail=""):
    RESULTS.append((name, bool(condition), detail))
    mark = "PASS" if condition else "FAIL"
    print(f"[{mark}] {name}" + (f" -- {detail}" if detail and not condition else ""))


def find_obj(name):
    for obj in bpy_stub.state()["data"].objects:
        if obj.name == name:
            return obj
    return None


# ---------------------------------------------------------------------------
# M1 回帰: BL-00 の既存判定
# ---------------------------------------------------------------------------

def test_m1_regression():
    bpy_stub.reset()
    bl00 = loader.load_lesson("BL-00")
    check("BL-00 が読み込める", bl00 is not None)
    m01 = loader.get_module(bl00, "BL-00-01")
    result = engine.evaluate_module(m01)
    check(
        "BL-00-01 は未選択・未押下では FAIL（存在だけでは通らない）",
        result["status"] == engine.RESULT_FAIL,
        str(result["status"]),
    )
    m04 = loader.get_module(bl00, "BL-00-04")
    result = engine.evaluate_module(m04)
    check("BL-00-04 は Layout で PASS", result["status"] == engine.RESULT_PASS)
    bpy_stub.state()["context"].workspace.name = "Modeling"
    result = engine.evaluate_module(m04)
    check("BL-00-04 は Modeling で FAIL", result["status"] == engine.RESULT_FAIL)
    bpy_stub.reset()


# ---------------------------------------------------------------------------
# M2: STRUCTURE
# ---------------------------------------------------------------------------

def test_structure():
    bpy_stub.reset()
    data = bpy_stub.state()["data"]
    cube = find_obj("Cube")

    cond = {
        "type": "STRUCTURE", "check": "object_exists",
        "object_type": "MESH", "name_pattern": "^Cube",
        "operator": ">=", "value": 1,
    }
    r = engine.evaluate_condition(cond)
    check("STRUCTURE object_exists PASS", r["status"] == engine.PASS, r["message"])
    cond2 = dict(cond, name_pattern="^Sphere")
    r = engine.evaluate_condition(cond2)
    check("STRUCTURE object_exists FAIL", r["status"] == engine.FAIL)

    # Collection 所属
    practice = bpy_stub.FakeCollection("PL_Practice_BL-04")
    practice.objects = [cube]
    data.collections.append(practice)
    cond = {
        "type": "STRUCTURE", "check": "object_in_collection",
        "collection": "PL_Practice_BL-04", "object_type": "MESH",
        "operator": ">=", "value": 1,
    }
    r = engine.evaluate_condition(cond)
    check("STRUCTURE object_in_collection PASS", r["status"] == engine.PASS, r["message"])
    cond = dict(cond, collection="NoSuchCollection")
    r = engine.evaluate_condition(cond)
    check("STRUCTURE object_in_collection FAIL（Collectionなし）",
          r["status"] == engine.FAIL)

    cond = {
        "type": "STRUCTURE", "check": "collection_exists",
        "collection": "PL_Practice_BL-04", "operator": ">=", "value": 1,
    }
    r = engine.evaluate_condition(cond)
    check("STRUCTURE collection_exists PASS", r["status"] == engine.PASS)

    # Modifier
    cube.modifiers.append(bpy_stub.FakeModifier("MIRROR"))
    cond = {
        "type": "STRUCTURE", "check": "has_modifier",
        "modifier_type": "MIRROR", "name_pattern": "^Cube",
        "operator": ">=", "value": 1,
    }
    r = engine.evaluate_condition(cond)
    check("STRUCTURE has_modifier PASS", r["status"] == engine.PASS, r["message"])
    cond = dict(cond, modifier_type="BEVEL")
    r = engine.evaluate_condition(cond)
    check("STRUCTURE has_modifier FAIL", r["status"] == engine.FAIL)

    # 親子関係
    child = bpy_stub.FakeObject("Sword", "MESH", parent=cube)
    data.objects.append(child)
    cond = {
        "type": "STRUCTURE", "check": "parent_child",
        "child_pattern": "^Sword", "parent_pattern": "^Cube",
        "operator": ">=", "value": 1,
    }
    r = engine.evaluate_condition(cond)
    check("STRUCTURE parent_child PASS", r["status"] == engine.PASS, r["message"])

    # Material Slot
    mat = bpy_stub.FakeMaterial("Mat_Red")
    cube.material_slots.append(bpy_stub.FakeSlot(mat))
    cond = {
        "type": "STRUCTURE", "check": "material_slots",
        "name_pattern": "^Cube", "operator": ">=", "value": 1,
    }
    r = engine.evaluate_condition(cond)
    check("STRUCTURE material_slots PASS", r["status"] == engine.PASS, r["message"])
    cond = {
        "type": "STRUCTURE", "check": "material_assigned",
        "material_name": "Mat_Red", "operator": ">=", "value": 1,
    }
    r = engine.evaluate_condition(cond)
    check("STRUCTURE material_assigned PASS", r["status"] == engine.PASS, r["message"])
    cond = dict(cond, material_name="Mat_Blue")
    r = engine.evaluate_condition(cond)
    check("STRUCTURE material_assigned FAIL", r["status"] == engine.FAIL)

    cond = {"type": "STRUCTURE", "check": "no_such_check"}
    r = engine.evaluate_condition(cond)
    check("STRUCTURE 未知チェックは NOT_IMPLEMENTED_YET",
          r["status"] == engine.NOT_IMPLEMENTED_YET)
    bpy_stub.reset()


# ---------------------------------------------------------------------------
# M2: CUSTOM / VISUAL / MANUAL checklist
# ---------------------------------------------------------------------------

def test_custom_and_visual():
    bpy_stub.reset()
    ctx = bpy_stub.state()["context"]
    cube = find_obj("Cube")
    cube.select_set(True)

    cond = {
        "type": "CUSTOM", "validator": "active_object_named",
        "params": {"name": "Cube", "require_selected": True},
    }
    r = engine.evaluate_condition(cond)
    check("CUSTOM active_object_named PASS", r["status"] == engine.PASS, r["message"])
    cube.select_set(False)
    r = engine.evaluate_condition(cond)
    check("CUSTOM active_object_named FAIL（未選択）", r["status"] == engine.FAIL)
    cube.select_set(True)
    ctx.view_layer.objects.active = find_obj("Camera")
    r = engine.evaluate_condition(cond)
    check("CUSTOM active_object_named FAIL（別オブジェクト）",
          r["status"] == engine.FAIL)
    ctx.view_layer.objects.active = None
    ctx.active_object = None
    r = engine.evaluate_condition(cond)
    check("CUSTOM active_object_named FAIL（アクティブなし）",
          r["status"] == engine.FAIL)
    bpy_stub.reset()

    cond = {
        "type": "CUSTOM", "validator": "area_type_present",
        "params": {"area_type": "VIEW_3D"},
    }
    r = engine.evaluate_condition(cond)
    check("CUSTOM area_type_present PASS", r["status"] == engine.PASS, r["message"])
    cond = {
        "type": "CUSTOM", "validator": "area_type_present",
        "params": {"area_type": "NODE_EDITOR"},
    }
    r = engine.evaluate_condition(cond)
    check("CUSTOM area_type_present FAIL", r["status"] == engine.FAIL)

    cond = {"type": "CUSTOM", "validator": "does_not_exist"}
    r = engine.evaluate_condition(cond)
    check("CUSTOM 未登録は NOT_IMPLEMENTED_YET",
          r["status"] == engine.NOT_IMPLEMENTED_YET)

    # VISUAL の縮退
    visual_module = {
        "id": "T-01", "allow_manual_completion": False,
        "clear_conditions": [{
            "type": "VISUAL", "description": "両方のバーが見えている",
            "checklist": ["Toolbarが見える", "Sidebarが見える"],
        }],
    }
    result = engine.evaluate_module(visual_module)
    check("VISUAL は MANUAL_PENDING へ縮退",
          result["status"] == engine.RESULT_MANUAL_PENDING)
    item = result["items"][0]
    check("VISUAL 結果に degraded_from が付く",
          item.get("degraded_from") == "VISUAL")
    check("VISUAL メッセージに checklist が含まれる",
          "Toolbarが見える" in item["message"])
    check("VISUAL 縮退時は allow_manual_completion=false でも手動完了可",
          manual_check.can_manual_complete(visual_module, result))

    manual_module = {
        "id": "T-02", "allow_manual_completion": True,
        "clear_conditions": [{
            "type": "MANUAL", "description": "確認した",
            "checklist": ["項目Aを確認した"],
        }],
    }
    result = engine.evaluate_module(manual_module)
    check("MANUAL の checklist がメッセージに含まれる",
          "項目Aを確認した" in result["items"][0]["message"])
    bpy_stub.reset()


# ---------------------------------------------------------------------------
# M2: BL-01 データ
# ---------------------------------------------------------------------------

def test_bl01_data():
    bpy_stub.reset()
    bl01 = loader.load_lesson("BL-01")
    check("BL-01 が読み込める", bl01 is not None)
    modules = loader.get_modules(bl01)
    check("BL-01 は 8 Module + Summary", len(modules) == 9, str(len(modules)))

    cube = find_obj("Cube")
    cube.select_set(True)
    m02 = loader.get_module(bl01, "BL-01-02")
    result = engine.evaluate_module(m02)
    check("BL-01-02 は Cube 選択時に PASS",
          result["status"] == engine.RESULT_PASS, str(result["status"]))
    cube.select_set(False)
    result = engine.evaluate_module(m02)
    check("BL-01-02 は Cube 未選択時に FAIL",
          result["status"] == engine.RESULT_FAIL)
    cube.select_set(True)

    # 全 Module が例外なく評価できること
    ok = True
    for module in modules:
        try:
            engine.evaluate_module(module)
        except Exception as exc:  # noqa: BLE001
            ok = False
            print("  評価エラー:", module.get("id"), exc)
    check("BL-01 全 Module を例外なく評価できる", ok)
    bpy_stub.reset()


# ---------------------------------------------------------------------------
# M3: Scene Factory / ファイル保護
# ---------------------------------------------------------------------------

scene_factory = importlib.import_module(
    "blender_practical_lab.operators.scene_factory"
)


def test_scene_factory():
    import os as _os
    import tempfile

    bpy_stub.reset()
    data = bpy_stub.state()["data"]
    scene = bpy_stub.state()["scene"]

    col = scene_factory.ensure_practice_collection("BL-04")
    check("Practice Collection が作成される",
          col is not None and col.name == "PL_Practice_BL-04")
    check("Practice Collection が Scene にリンクされる",
          col in list(scene.collection.children))
    check("マーカー（Lesson ID）が記録される",
          col.get("pl_practice_lesson") == "BL-04")
    again = scene_factory.ensure_practice_collection("BL-04")
    check("ensure は冪等（同じ Collection を返す）", again is col)
    names = [o.name for o in data.objects]
    check("既存オブジェクトは変更されない",
          names == ["Cube", "Camera", "Light"], str(names))

    # 練習用オブジェクト（Practice 内のみ）と共有オブジェクトを用意
    own = bpy_stub.FakeObject("PracticeCube", "MESH")
    shared = bpy_stub.FakeObject("SharedCube", "MESH")
    data.objects.extend([own, shared])
    col.objects.link(own)
    col.objects.link(shared)
    other = bpy_stub.FakeCollection("UserCollection")
    other.objects.link(shared)
    data.collections.append(other)
    child_col = bpy_stub.FakeCollection("PL_Practice_BL-04_Sub")
    child_obj = bpy_stub.FakeObject("ChildCube", "MESH")
    child_col.objects.link(child_obj)
    data.objects.append(child_obj)
    col.children.link(child_col)

    result = scene_factory.reset_practice_collection("BL-04")
    check("リセットが実行される", result["found"])
    check("Practice 専用オブジェクトが削除される",
          own not in list(data.objects) and result["removed_objects"] >= 1)
    check("子 Collection 内のオブジェクトも削除される",
          child_obj not in list(data.objects))
    check("子 Collection が削除される",
          child_col not in list(data.collections)
          and result["removed_collections"] == 1)
    check("共有オブジェクトは削除されずリンク解除のみ",
          shared in list(data.objects)
          and shared in list(other.objects)
          and shared not in list(col.objects)
          and result["unlinked_objects"] == 1)
    check("Practice Collection 自体は残る",
          col in list(data.collections))
    check("既存の初期オブジェクトは無事",
          all(n in [o.name for o in data.objects]
              for n in ("Cube", "Camera", "Light")))

    result = scene_factory.reset_practice_collection("BL-99")
    check("未作成 Lesson のリセットは found=False", not result["found"])

    # 保存先の提案（連番で上書き回避）
    with tempfile.TemporaryDirectory() as tmp:
        data.filepath = _os.path.join(tmp, "current.blend")
        p1 = scene_factory.suggest_save_filepath("BL-04")
        check("保存先は現在のファイルと同じフォルダ",
              _os.path.dirname(p1) == tmp, p1)
        check("既定名は BL-04_practice.blend",
              _os.path.basename(p1) == "BL-04_practice.blend")
        open(p1, "w").close()
        p2 = scene_factory.suggest_save_filepath("BL-04")
        check("同名がある場合は _v02 が提案される",
              _os.path.basename(p2) == "BL-04_practice_v02.blend", p2)
        data.filepath = ""
    bpy_stub.reset()


# ---------------------------------------------------------------------------
# M4: 全 Lesson データの整合性
# ---------------------------------------------------------------------------

def test_full_catalog():
    import re as _re

    bpy_stub.reset()
    entries = loader.catalog_lessons()
    check("カタログに 33 Lessons 登録されている",
          len(entries) == 33, str(len(entries)))
    numbered = 0
    summaries = 0
    all_ids = []
    eval_ok = True
    for entry in entries:
        data = loader.load_lesson(entry["id"])
        if data is None:
            eval_ok = False
            print("  読込失敗:", entry["id"])
            continue
        for module in loader.get_modules(data):
            mid = module.get("id", "")
            all_ids.append(mid)
            if _re.fullmatch(r"BL-\d\d-\d\d", mid):
                numbered += 1
            elif mid.endswith("-SUMMARY"):
                summaries += 1
            try:
                engine.evaluate_module(module)
            except Exception as exc:  # noqa: BLE001
                eval_ok = False
                print("  評価エラー:", mid, exc)
    check("番号付き Module は 285 件", numbered == 285, str(numbered))
    check("Summary は 33 件", summaries == 33, str(summaries))
    check("Module ID に重複がない", len(all_ids) == len(set(all_ids)))
    check("全 Module を例外なく評価できる", eval_ok)
    bpy_stub.reset()


# ---------------------------------------------------------------------------
# ガイド再設計: 条件別結果のセッション保持とマーカー判定
# ---------------------------------------------------------------------------

def _fake_session():
    import types as _types

    return _types.SimpleNamespace(
        last_result_module_id="",
        last_condition_results="",
    )


def test_condition_markers():
    module = {
        "id": "T-10",
        "clear_conditions": [
            {"type": "STATE", "description": "自動条件"},
            {"type": "MANUAL", "description": "本人確認条件"},
            {"type": "VISUAL", "description": "視覚確認条件"},
        ],
    }
    s = _fake_session()
    # 未チェック: 自動条件は未確認、MANUAL/VISUAL は要確認
    check("未チェックの自動条件は UNCHECKED",
          session_mod.condition_display_state(
              s, module, progress.IN_PROGRESS, 0, module["clear_conditions"][0]
          ) == session_mod.CONDITION_UNCHECKED)
    check("未チェックの MANUAL 条件は MANUAL（要確認）",
          session_mod.condition_display_state(
              s, module, progress.IN_PROGRESS, 1, module["clear_conditions"][1]
          ) == session_mod.CONDITION_MANUAL)
    check("未チェックの VISUAL 条件は MANUAL（要確認）",
          session_mod.condition_display_state(
              s, module, progress.IN_PROGRESS, 2, module["clear_conditions"][2]
          ) == session_mod.CONDITION_MANUAL)

    # チェック結果の保存と読み出し
    result = {"items": [{"status": "PASS"}, {"status": "MANUAL_PENDING"},
                        {"status": "FAIL"}]}
    session_mod.set_condition_results(s, "T-10", result)
    check("条件別結果が保存・復元できる",
          session_mod.get_condition_results(s)
          == ["PASS", "MANUAL_PENDING", "FAIL"])
    check("保存済み PASS は PASS マーカー",
          session_mod.condition_display_state(
              s, module, progress.IN_PROGRESS, 0, module["clear_conditions"][0]
          ) == session_mod.CONDITION_PASS)
    check("保存済み MANUAL_PENDING は MANUAL マーカー",
          session_mod.condition_display_state(
              s, module, progress.IN_PROGRESS, 1, module["clear_conditions"][1]
          ) == session_mod.CONDITION_MANUAL)
    check("保存済み FAIL は FAIL マーカー",
          session_mod.condition_display_state(
              s, module, progress.IN_PROGRESS, 2, module["clear_conditions"][2]
          ) == session_mod.CONDITION_FAIL)

    # 別 Module の結果は流用しない（タイプ由来の表示へ戻る）
    check("別Moduleの結果は流用しない",
          session_mod.condition_display_state(
              s, {"id": "T-99", "clear_conditions": module["clear_conditions"]},
              progress.IN_PROGRESS, 0, module["clear_conditions"][0],
          ) == session_mod.CONDITION_UNCHECKED)

    # Clear 済み Module は全条件が合格表示
    check("Clear済みは保存結果より優先して全て PASS",
          session_mod.condition_display_state(
              s, module, progress.CLEARED, 2, module["clear_conditions"][2]
          ) == session_mod.CONDITION_PASS)

    # 壊れた JSON は空として扱う
    s.last_condition_results = "{broken"
    check("壊れた保存値は空リストとして扱う",
          session_mod.get_condition_results(s) == [])
    session_mod.clear_condition_results(s)
    check("クリア後は結果が空になる",
          session_mod.get_condition_results(s) == []
          and s.last_result_module_id == "")


# ---------------------------------------------------------------------------
# Batch 01 拡充データ（BL-02〜09）の品質ガード
# ---------------------------------------------------------------------------

_BOILERPLATE = (
    "対象→目的→入力/設定→結果の順で分解し",
    "対象と参照先の双方を選択/表示して",
    "名称を知っているだけで完了とせず、実データの適用結果と副作用を確認する。",
    "循環参照や誤親子化を避け、変更前の構造を記録しておく。",
)


def test_batch01_enrichment():
    import json as _json

    for n in range(2, 10):
        lid = f"BL-{n:02d}"
        data = loader.load_lesson(lid)
        raw = _json.dumps(data, ensure_ascii=False)
        check(f"{lid} に定型文（ボイラープレート）が残っていない",
              not any(b in raw for b in _BOILERPLATE))
        problems = []
        for module in loader.get_modules(data):
            mid = module.get("id")
            if not (module.get("explanation") or "").strip():
                problems.append(f"{mid}: explanation が空")
            if not module.get("estimated_minutes"):
                problems.append(f"{mid}: estimated_minutes がない")
            steps = module.get("steps", [])
            if len(steps) < 3:
                problems.append(f"{mid}: steps が {len(steps)} 件")
            for step in steps:
                if not (step.get("instruction") or "").strip():
                    problems.append(f"{mid}: instruction が空の手順")
                if not (step.get("hint") or "").strip():
                    problems.append(f"{mid}: hint が空の手順")
                if not (step.get("expected_action") or "").strip():
                    problems.append(f"{mid}: expected_action が空の手順")
                if not focus_mod.step_location(step):
                    problems.append(f"{mid}: location が空の手順")
                if "focus" in step and focus_mod.resolve_focus(step) is None:
                    problems.append(f"{mid}: focus 定義が解決できない")
            for cond in module.get("clear_conditions", []):
                if not (cond.get("description") or "").strip():
                    problems.append(f"{mid}: 条件の description が空")
        check(f"{lid} の全 Module が拡充済み（解説・手順・ヒント・目安時間）",
              not problems, "; ".join(problems[:5]))


# ---------------------------------------------------------------------------
# 操作補助マーカー: 場所タグとハイライト対象の解決
# ---------------------------------------------------------------------------

def test_focus_logic():
    check("location が取得できる",
          focus_mod.step_location({"location": " 3Dビューポート "})
          == "3Dビューポート")
    check("location 未定義は空文字列",
          focus_mod.step_location({}) == "")
    check("object focus が解決できる",
          focus_mod.resolve_focus(
              {"focus": {"kind": "object", "name": "Cube"}})
          == {"kind": "object", "name": "Cube"})
    check("object focus は名前が無ければ None",
          focus_mod.resolve_focus({"focus": {"kind": "object"}}) is None)
    check("properties focus が解決できる（小文字も正規化）",
          focus_mod.resolve_focus(
              {"focus": {"kind": "properties", "context": "modifier"}})
          == {"kind": "properties", "context": "MODIFIER"})
    check("未知の properties context は None",
          focus_mod.resolve_focus(
              {"focus": {"kind": "properties", "context": "NOPE"}}) is None)
    check("focus 未定義は None",
          focus_mod.resolve_focus({"instruction": "x"}) is None)
    check("未知の kind は None",
          focus_mod.resolve_focus({"focus": {"kind": "area"}}) is None)
    check("壊れた focus（文字列）は None",
          focus_mod.resolve_focus({"focus": "Cube"}) is None)

    module = {
        "id": "T-20",
        "steps": [
            {"instruction": "一歩目", "location": "3Dビューポート"},
            {"instruction": "二歩目"},
        ],
    }
    lines = focus_mod.banner_lines(module, 0)
    check("バナー行が組み立てられる",
          lines is not None
          and lines["header"] == "いまやること T-20 手順 1 / 2"
          and lines["location"] == "3Dビューポート")
    lines = focus_mod.banner_lines(module, 99)
    check("バナーの手順位置は範囲内に丸められる",
          lines is not None and lines["step_index"] == 1)
    check("手順の無い Module はバナーなし",
          focus_mod.banner_lines({"id": "T-21", "steps": []}, 0) is None)
    check("現在の手順が取得できる",
          focus_mod.current_step(module, 1)["instruction"] == "二歩目")


# ---------------------------------------------------------------------------
# 自動検知: expected_action の判定（core/detection.py）
# ---------------------------------------------------------------------------

def _snap(**overrides):
    import copy as _copy

    base = {
        "selected": [],
        "active": None,
        "objects": {
            "Cube": {"type": "MESH", "location": [0, 0, 0],
                     "rotation": [0, 0, 0], "scale": [1, 1, 1],
                     "modifiers": [], "hidden": False},
            "Camera": {"type": "CAMERA", "location": [7, -7, 5],
                       "rotation": [0, 0, 0], "scale": [1, 1, 1],
                       "modifiers": [], "hidden": False},
            "Light": {"type": "LIGHT", "location": [4, 1, 6],
                      "rotation": [0, 0, 0], "scale": [1, 1, 1],
                      "modifiers": [], "hidden": False},
        },
        "collections": ["Scene Collection"],
        "mode": "OBJECT",
        "workspace": "Layout",
        "frame": 1,
        "filepath": "",
        "is_saved": False,
        "cursor": [0, 0, 0],
        "view_rotation": [1, 0, 0, 0],
        "view_distance": 10.0,
        "view_location": [0, 0, 0],
        "view_perspective": "PERSP",
        "area_types": ["VIEW_3D", "OUTLINER", "PROPERTIES"],
        "properties_contexts": ["OBJECT"],
        "is_playing": False,
        "keyframe_total": 0,
        "materials_count": 0,
        "selection_history": [],
        "check_pressed": False,
        "mesh_stats": {"verts": 8, "edges": 12, "faces": 6,
                       "sel_verts": 0, "sel_edges": 0, "sel_faces": 0,
                       "checksum": 0.0},
        "overlay": {"show_floor": True, "show_axis_x": True,
                    "show_axis_y": True, "show_axis_z": False,
                    "show_stats": False, "show_cursor": True},
        "show_toolbar": True,
        "show_sidebar": True,
    }
    base = _copy.deepcopy(base)
    base.update(overrides)
    return base


def _step(action, **extra):
    step = {"expected_action": action, "instruction": "x"}
    step.update(extra)
    return step


def test_detection_logic():
    d = detection_mod.detect_step
    base = _snap()

    # 選択系
    check("SELECT_CUBE は選択中で True",
          d(_step("SELECT_CUBE"), base,
            _snap(selected=["Cube"], active="Cube")) is True)
    check("SELECT_CUBE は未選択で False",
          d(_step("SELECT_CUBE"), base,
            _snap(selected=["Camera"], active="Camera")) is False)
    check("SELECT_CUBE は手順開始後の選択履歴で True",
          d(_step("SELECT_CUBE"), base,
            _snap(selection_history=["Cube"])) is True)
    check("SELECT_CUBE は開始前からの履歴だけでは False",
          d(_step("SELECT_CUBE"), _snap(selection_history=["Cube"]),
            _snap(selection_history=["Cube"])) is False)
    check("SELECT_CAMERA は名前解析で True",
          d(_step("SELECT_CAMERA"), base,
            _snap(selected=["Camera"], active="Camera")) is True)
    check("focus 対象の連番名（Sphere.001）も一致する",
          d(_step("SELECT_SPHERE", focus={"kind": "object", "name": "Sphere"}),
            base, _snap(selected=["Sphere.001"], active="Sphere.001")) is True)
    check("DESELECT_ALL は選択なしで True",
          d(_step("DESELECT_ALL"), _snap(selected=["Cube"]), base) is True)
    check("SELECT_ALL は全選択で True",
          d(_step("SELECT_ALL"), base,
            _snap(selected=["Cube", "Camera", "Light"])) is True)
    check("SHIFT_SELECT_SECOND は2つ選択で True",
          d(_step("SHIFT_SELECT_SECOND"), base,
            _snap(selected=["Cube", "Camera"])) is True)
    check("SHIFT_SELECT_SECOND は1つ選択で False",
          d(_step("SHIFT_SELECT_SECOND"), base,
            _snap(selected=["Cube"])) is False)
    check("SELECT_FIRST は選択変化で True",
          d(_step("SELECT_FIRST"), base, _snap(selected=["Cube"])) is True)
    check("SELECT_FIRST は変化なしで False",
          d(_step("SELECT_FIRST"), _snap(selected=["Cube"], active="Cube"),
            _snap(selected=["Cube"], active="Cube")) is False)

    # モード・ワークスペース
    check("SWITCH_TO_MODELING は Modeling で True",
          d(_step("SWITCH_TO_MODELING"), base,
            _snap(workspace="Modeling")) is True)
    check("SWITCH_TO_MODELING は Layout で False",
          d(_step("SWITCH_TO_MODELING"), base, base) is False)
    check("SWITCH_BACK_TO_LAYOUT は Layout で True",
          d(_step("SWITCH_BACK_TO_LAYOUT"), _snap(workspace="Modeling"),
            base) is True)
    check("ENTER_EDIT_MODE は EDIT_MESH で True",
          d(_step("ENTER_EDIT_MODE"), base,
            _snap(mode="EDIT_MESH")) is True)
    check("TAB_TO_OBJECT は OBJECT で True",
          d(_step("TAB_TO_OBJECT"), _snap(mode="EDIT_MESH"), base) is True)

    # 追加・削除・モディファイア
    with_cube2 = _snap()
    with_cube2["objects"]["Cube.001"] = dict(
        with_cube2["objects"]["Cube"], location=[2, 0, 0])
    check("ADD_CUBE は新規メッシュで True",
          d(_step("ADD_CUBE"), base, with_cube2) is True)
    check("ADD_CAMERA はメッシュ追加では False",
          d(_step("ADD_CAMERA"), base, with_cube2) is False)
    check("ADD_CUBE は変化なしで False",
          d(_step("ADD_CUBE"), base, base) is False)
    with_mirror = _snap()
    with_mirror["objects"]["Cube"]["modifiers"] = ["MIRROR"]
    check("ADD_MIRROR はモディファイア追加で True",
          d(_step("ADD_MIRROR"), base, with_mirror) is True)
    without_light = _snap()
    del without_light["objects"]["Light"]
    check("DELETE_DUP はオブジェクト減少で True",
          d(_step("DELETE_DUP"), base, without_light) is True)
    check("DUPLICATE_PLAIN はオブジェクト増加で True",
          d(_step("DUPLICATE_PLAIN"), base, with_cube2) is True)

    # 保存・確認ボタン
    check("SAVE_AS_V02 は保存先変更で True",
          d(_step("SAVE_AS_V02"), _snap(filepath="a.blend", is_saved=True),
            _snap(filepath="a_v02.blend", is_saved=True)) is True)
    check("SAVE_AS_V02 は未保存で False",
          d(_step("SAVE_AS_V02"), base, _snap(filepath="a.blend")) is False)
    check("SAVE_OVERWRITE は検知不能（None）",
          d(_step("SAVE_OVERWRITE"), base, base) is None)
    check("PRESS_CHECK_BUTTON は押下済みで True",
          d(_step("PRESS_CHECK_BUTTON"), base,
            _snap(check_pressed=True)) is True)
    check("PRESS_CHECK_BUTTON は未押下で False",
          d(_step("PRESS_CHECK_BUTTON"), base, base) is False)

    # 観察・確認系は手動（None）
    for action in ("OBSERVE_SPLASH", "CHECK_VERSION", "READ_GUIDE_CARD",
                   "READ_CHECK_RESULT", "VERIFY_BOTH_FILES", "LIST_OBJECTS_DATA"):
        check(f"{action} は検知不能（None）",
              d(_step(action), base, base) is None)

    # Transform・視点・カーソル
    moved = _snap()
    moved["objects"]["Cube"]["location"] = [1, 0, 0]
    check("GRAB_FREE は位置変化で True",
          d(_step("GRAB_FREE"), base, moved) is True)
    rotated = _snap()
    rotated["objects"]["Cube"]["rotation"] = [0, 0, 1]
    check("ROTATE_FREE は回転変化で True",
          d(_step("ROTATE_FREE"), base, rotated) is True)
    scaled = _snap()
    scaled["objects"]["Cube"]["scale"] = [2, 2, 2]
    check("SCALE_UP はスケール変化で True",
          d(_step("SCALE_UP"), base, scaled) is True)
    check("RESET_LOCATION は原点復帰で True",
          d(_step("RESET_LOCATION"), moved,
            _snap(active="Cube", selected=["Cube"])) is True)
    check("ORBIT_RIGHT は視点回転で True",
          d(_step("ORBIT_RIGHT"), base,
            _snap(view_rotation=[0.9, 0.1, 0, 0])) is True)
    check("ZOOM_IN は距離変化で True",
          d(_step("ZOOM_IN"), base, _snap(view_distance=5.0)) is True)
    check("PAN_DRAG は視点位置変化で True",
          d(_step("PAN_DRAG"), base, _snap(view_location=[1, 0, 0])) is True)
    check("TO_ORTHOGRAPHIC は ORTHO で True",
          d(_step("TO_ORTHOGRAPHIC"), base,
            _snap(view_perspective="ORTHO")) is True)
    check("MOVE_CURSOR_WITH_TOOL はカーソル移動で True",
          d(_step("MOVE_CURSOR_WITH_TOOL"), base,
            _snap(cursor=[1, 2, 0])) is True)
    check("CURSOR_TO_CENTER は原点で True",
          d(_step("CURSOR_TO_CENTER"), _snap(cursor=[1, 2, 0]), base) is True)
    check("MOVE_CURRENT_FRAME はフレーム変化で True",
          d(_step("MOVE_CURRENT_FRAME"), base, _snap(frame=10)) is True)

    # 表示・リネーム・エディター・キーフレーム・再生
    hidden = _snap()
    hidden["objects"]["Cube"]["hidden"] = True
    check("HIDE_H は非表示化で True",
          d(_step("HIDE_H"), base, hidden) is True)
    check("UNHIDE_ALL は全表示で True",
          d(_step("UNHIDE_ALL"), hidden, base) is True)
    renamed = _snap()
    renamed["objects"]["Ball"] = renamed["objects"].pop("Cube")
    check("RENAME_TO_BALL は新名で True",
          d(_step("RENAME_TO_BALL"), base, renamed) is True)
    check("OPEN_OBJECT_PROPERTIES はタブ一致で True",
          d(_step("OPEN_OBJECT_PROPERTIES"), base, base) is True)
    check("OPEN_DOPESHEET はエリア存在で True",
          d(_step("OPEN_DOPESHEET"), base,
            _snap(area_types=["VIEW_3D", "DOPESHEET_EDITOR"])) is True)
    check("KEY_LOCATION はキーフレーム増加で True",
          d(_step("KEY_LOCATION"), base, _snap(keyframe_total=3)) is True)
    check("PLAY_ANIMATION は再生中で True",
          d(_step("PLAY_ANIMATION"), base, _snap(is_playing=True)) is True)

    # 分類・見分け方テキスト
    check("SELECT_CUBE は検知可能",
          detection_mod.is_detectable(_step("SELECT_CUBE")))
    check("OBSERVE_SPLASH は検知不能",
          not detection_mod.is_detectable(_step("OBSERVE_SPLASH")))
    check("見分け方に対象名が含まれる",
          "Cube" in detection_mod.detection_hint(_step("SELECT_CUBE")))
    check("検知不能手順の見分け方は空",
          detection_mod.detection_hint(_step("OBSERVE_SPLASH")) == "")
    check("expected_result が見分け方に優先される",
          detection_mod.step_expected_result(
              _step("SELECT_CUBE", expected_result="明示された結果"))
          == "明示された結果")
    check("検知不能手順はヒントを見分け方に使う",
          detection_mod.step_expected_result(
              _step("OBSERVE_SPLASH", hint="ロゴが見える"))
          == "ロゴが見える")

    # Summary 手順の接頭辞外し
    check("SUMMARY_SAVE は保存として検知できる",
          d(_step("SUMMARY_SAVE"), base,
            _snap(filepath="s.blend", is_saved=True)) is True)
    check("SUMMARY_ADD は追加として検知できる",
          d(_step("SUMMARY_ADD"), base, with_cube2) is True)
    check("SUMMARY_REVIEW は検知不能（None）",
          d(_step("SUMMARY_REVIEW"), base, base) is None)
    check("SUMMARY_RESET は変換リセットとして検知できる",
          d(_step("SUMMARY_RESET"), moved,
            _snap(active="Cube", selected=["Cube"])) is True)

    # メッシュ編集（Edit Mode）
    grown = _snap(mesh_stats={"verts": 12, "edges": 20, "faces": 10,
                              "sel_verts": 0, "sel_edges": 0, "sel_faces": 0,
                              "checksum": 1.5})
    check("EXTRUDE は要素数増加で True",
          d(_step("EXTRUDE_FACE"), base, grown) is True)
    check("EXTRUDE は変化なしで False",
          d(_step("EXTRUDE_FACE"), base, base) is False)
    selected_face = _snap(mesh_stats={"verts": 8, "edges": 12, "faces": 6,
                                      "sel_verts": 4, "sel_edges": 4,
                                      "sel_faces": 1, "checksum": 0.0})
    check("SELECT_TOP_FACE は面選択で True",
          d(_step("SELECT_TOP_FACE"), base, selected_face) is True)
    check("SELECT_TOP_FACE は未選択で False",
          d(_step("SELECT_TOP_FACE"), base, base) is False)
    check("SELECT_TIP_BONE は検知不能（None）",
          d(_step("SELECT_TIP_BONE"), base, base) is None)
    check("DELETE_FACE はメッシュ変化で True",
          d(_step("DELETE_FACE"), base, grown) is True)
    check("GRAB は頂点移動（チェックサム変化）でも True",
          d(_step("GRAB_VERTICES"), base,
            _snap(mesh_stats=dict(base["mesh_stats"], checksum=2.0))) is True)
    check("MAKE_FACE はメッシュ変化として検知できる",
          d(_step("MAKE_FACE"), base, grown) is True)

    # 表示切替・エディター切替・汎用変更
    check("TOGGLE_TOOLBAR は表示変化で True",
          d(_step("TOGGLE_TOOLBAR"), base, _snap(show_toolbar=False)) is True)
    check("RESTORE_BOTH_BARS は両表示で True",
          d(_step("RESTORE_BOTH_BARS"),
            _snap(show_toolbar=False, show_sidebar=False), base) is True)
    check("TOGGLE_FLOOR_OFF は床非表示で True",
          d(_step("TOGGLE_FLOOR_OFF"), base,
            _snap(overlay=dict(base["overlay"], show_floor=False))) is True)
    check("SWITCH_EDITOR_TYPE はエリア変化で True",
          d(_step("SWITCH_EDITOR_TYPE"), base,
            _snap(area_types=["VIEW_3D", "OUTLINER", "IMAGE_EDITOR"])) is True)
    check("SWITCH_BACK_TO_VIEWPORT は VIEW_3D 存在で True",
          d(_step("SWITCH_BACK_TO_VIEWPORT"), base, base) is True)
    check("MAKE_A_CHANGE はオブジェクト変化で True",
          d(_step("MAKE_A_CHANGE"), base, moved) is True)
    check("MAKE_A_CHANGE は選択だけでは False",
          d(_step("MAKE_A_CHANGE"), base, _snap(selected=["Cube"])) is False)
    check("APPLY_SCALE はスケール1で True",
          d(_step("APPLY_SCALE"), scaled,
            _snap(active="Cube", selected=["Cube"])) is True)
    check("APPLY_MODIFIER はモディファイア減少で True",
          d(_step("APPLY_MODIFIER"), with_mirror, base) is True)
    check("NEW_FILE は初期シーン復帰で True",
          d(_step("NEW_FILE"), _snap(filepath="old.blend", is_saved=True),
            base) is True)
    check("RESET_POSE は検知不能（None）",
          d(_step("RESET_POSE"), base, base) is None)


# ---------------------------------------------------------------------------
# スタート画面の表示条件と手順ラッチ
# ---------------------------------------------------------------------------

def _fake_session_full():
    import types as _types

    return _types.SimpleNamespace(
        last_result_module_id="",
        last_condition_results="",
        done_steps="",
        done_module_id="",
        selection_history="",
        history_module_id="",
        check_pressed_for="",
        module_id="",
    )


def test_start_screen_and_latches():
    check("進捗なしは初回（スタート画面）",
          session_mod.is_first_run({}))
    check("lessons 空も初回",
          session_mod.is_first_run({"lessons": {}}))
    not_started = {"lessons": {"BL-00": {"modules": {
        "BL-00-01": {"status": progress.NOT_STARTED, "attempts": 0}}}}}
    check("未着手のみは初回",
          session_mod.is_first_run(not_started))
    in_progress = {"lessons": {"BL-00": {"modules": {
        "BL-00-01": {"status": progress.IN_PROGRESS, "attempts": 0}}}}}
    check("進行中があれば初回ではない",
          not session_mod.is_first_run(in_progress))
    attempted = {"lessons": {"BL-00": {"modules": {
        "BL-00-01": {"status": progress.NOT_STARTED, "attempts": 1}}}}}
    check("試行記録があれば初回ではない",
          not session_mod.is_first_run(attempted))
    cleared = {"lessons": {"BL-00": {"modules": {
        "BL-00-01": {"status": progress.CLEARED, "attempts": 2}}}}}
    check("Clear済みがあれば初回ではない",
          not session_mod.is_first_run(cleared))

    s = _fake_session_full()
    check("完了ラッチは最初は空",
          session_mod.get_done_steps(s, "BL-00-01") == set())
    check("手順完了をラッチできる",
          session_mod.mark_step_done(s, "BL-00-01", 1)
          and session_mod.get_done_steps(s, "BL-00-01") == {1})
    check("同じ手順の再ラッチは変化なし",
          not session_mod.mark_step_done(s, "BL-00-01", 1))
    check("別Moduleの完了ラッチは流用しない",
          session_mod.get_done_steps(s, "BL-00-02") == set())
    check("選択履歴を追加できる",
          session_mod.add_selection_history(s, "BL-00-01", ["Cube", "Cube"])
          and session_mod.get_selection_history(s, "BL-00-01") == ["Cube"])
    check("選択履歴の充足判定（連番名も一致）",
          session_mod.add_selection_history(s, "BL-00-01", ["Camera.001"])
          and session_mod.history_satisfies(s, "BL-00-01", ["Cube", "Camera"])
          and not session_mod.history_satisfies(s, "BL-00-01", ["Light"]))
    session_mod.reset_module_state(s)
    check("リセットでラッチと履歴が消える",
          session_mod.get_done_steps(s, "BL-00-01") == set()
          and session_mod.get_selection_history(s, "BL-00-01") == []
          and s.check_pressed_for == "")


# ---------------------------------------------------------------------------
# BL-00-01 作り替え（教材の使い方モジュール）
# ---------------------------------------------------------------------------

def test_bl0001_remake():
    bpy_stub.reset()
    bl00 = loader.load_lesson("BL-00")
    m01 = loader.get_module(bl00, "BL-00-01")
    check("BL-00-01 のタイトルが教材の使い方になっている",
          "教材の使い方" in m01.get("title", ""))
    actions = [s.get("expected_action") for s in m01.get("steps", [])]
    check("BL-00-01 の手順構成（選択→確認ボタン→結果を読む）",
          actions == ["READ_GUIDE_CARD", "SELECT_CUBE", "SELECT_CAMERA",
                      "SELECT_LIGHT", "PRESS_CHECK_BUTTON",
                      "READ_CHECK_RESULT"],
          str(actions))
    problems = []
    for step in m01.get("steps", []):
        if not focus_mod.step_location(step):
            problems.append("location が空")
        if not (step.get("hint") or "").strip():
            problems.append("hint が空")
        if not (step.get("expected_result") or "").strip():
            problems.append("expected_result が空")
    check("BL-00-01 の全手順に場所・ヒント・見分け方がある",
          not problems, "; ".join(problems))

    conditions = m01.get("clear_conditions", [])
    validators = [c.get("validator") for c in conditions]
    check("BL-00-01 の条件は選択履歴×3＋確認ボタン＋本人確認",
          validators == ["selection_history_includes"] * 3
          + ["check_button_pressed", None]
          and conditions[-1].get("type") == "MANUAL",
          str(validators))
    check("BL-00-01 の本人確認にチェックリストがある",
          len(conditions[-1].get("checklist") or []) >= 3)

    # 何もしていない状態では FAIL（存在だけでは通らない）
    result = engine.evaluate_module(m01)
    check("BL-00-01 は未実施で FAIL",
          result["status"] == engine.RESULT_FAIL, str(result["status"]))
    failed_text = " ".join(i["message"] for i in engine.failed_items(result))
    check("FAIL メッセージが選択すべき対象を示す",
          "Cube" in failed_text, failed_text)

    # 選択履歴を記録しても「確認する」未押下では FAIL のまま
    fake = _fake_session_full()
    fake.module_id = "BL-00-01"
    bpy_stub.state()["context"].window_manager.pl_session = fake
    session_mod.add_selection_history(
        fake, "BL-00-01", ["Cube", "Camera", "Light"])
    result = engine.evaluate_module(m01)
    check("選択済みでも確認ボタン未押下は FAIL",
          result["status"] == engine.RESULT_FAIL, str(result["status"]))
    check("選択履歴の条件は合格マーカーを即時表示する",
          session_mod.condition_display_state(
              fake, m01, progress.IN_PROGRESS, 0, conditions[0]
          ) == session_mod.CONDITION_PASS)

    # 「確認する」を押すと MANUAL_PENDING（本人確認だけ残る）
    fake.check_pressed_for = "BL-00-01"
    result = engine.evaluate_module(m01)
    check("選択＋確認ボタン押下で MANUAL_PENDING",
          result["status"] == engine.RESULT_MANUAL_PENDING,
          str(result["status"]))
    check("本人確認で手動完了できる",
          manual_check.can_manual_complete(m01, result))
    check("確認ボタン条件も合格マーカーを即時表示する",
          session_mod.condition_display_state(
              fake, m01, progress.IN_PROGRESS, 3, conditions[3]
          ) == session_mod.CONDITION_PASS)

    # 現在選択中だけでも選択条件を通せる（履歴未記録の保険）
    fake2 = _fake_session_full()
    fake2.module_id = "BL-00-01"
    bpy_stub.state()["context"].window_manager.pl_session = fake2
    find_obj("Cube").select_set(True)
    r = engine.evaluate_condition(conditions[0])
    check("現在選択中なら選択条件が PASS", r["status"] == engine.PASS, r["message"])
    find_obj("Cube").select_set(False)
    r = engine.evaluate_condition(conditions[0])
    check("未選択に戻ると選択条件が FAIL", r["status"] == engine.FAIL)
    del bpy_stub.state()["context"].window_manager.pl_session
    bpy_stub.reset()


def main():
    test_m1_regression()
    test_structure()
    test_custom_and_visual()
    test_bl01_data()
    test_scene_factory()
    test_full_catalog()
    test_condition_markers()
    test_focus_logic()
    test_batch01_enrichment()
    test_detection_logic()
    test_start_screen_and_latches()
    test_bl0001_remake()
    failed = [r for r in RESULTS if not r[1]]
    print()
    print(f"合計 {len(RESULTS)} 件 / PASS {len(RESULTS) - len(failed)} / FAIL {len(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
