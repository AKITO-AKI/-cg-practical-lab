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
identity_mod = importlib.import_module("blender_practical_lab.core.identity")
locale_mod = importlib.import_module("blender_practical_lab.core.locale_check")
reset_plan_mod = importlib.import_module("blender_practical_lab.core.reset_plan")
version_mod = importlib.import_module("blender_practical_lab.core.version")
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
    # 遷移条件: 切り替えを経ていない Layout は未達成（pre_pass 解消）
    result = engine.evaluate_module(m04)
    check("BL-00-04 は未切替の Layout では FAIL",
          result["status"] == engine.RESULT_FAIL, str(result["status"]))
    fake = types.SimpleNamespace(
        module_id="BL-00-04", observed_states="", observed_module_id="",
        selection_history="", history_module_id="",
        check_pressed_for="")
    bpy_stub.state()["context"].window_manager.pl_session = fake
    session_mod.record_observed(fake, "BL-00-04", "workspace", "Modeling")
    result = engine.evaluate_module(m04)
    check("BL-00-04 は切替を経た Layout で PASS",
          result["status"] == engine.RESULT_PASS, str(result["status"]))
    bpy_stub.state()["context"].workspace.name = "Modeling"
    result = engine.evaluate_module(m04)
    check("BL-00-04 は Modeling で FAIL", result["status"] == engine.RESULT_FAIL)
    del bpy_stub.state()["context"].window_manager.pl_session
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
    # 空スロット（Material 未割当）は数えない
    cube.material_slots.append(bpy_stub.FakeSlot(None))
    cond = dict(cond, value=2)
    r = engine.evaluate_condition(cond)
    check("STRUCTURE material_slots 空スロットは数えない",
          r["status"] == engine.FAIL, r["message"])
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
    resolved = focus_mod.resolve_focus(
        {"focus": {"kind": "object", "name": "Cube"}})
    check("object focus が解決できる（旧形式の名前から仕様へ）",
          resolved is not None
          and resolved["kind"] == "object"
          and resolved["name"] == "Cube"
          and resolved["spec"]["object_type"] == "MESH"
          and resolved["spec"]["primitive"] == "cube")
    resolved = focus_mod.resolve_focus(
        {"focus": {"kind": "object", "object_type": "MESH",
                   "primitive": "uv_sphere", "name": "Sphere.001",
                   "ordinal": 2}})
    check("object focus が解決できる（新形式の仕様）",
          resolved is not None
          and resolved["spec"]["primitive"] == "uv_sphere"
          and resolved["spec"]["ordinal"] == 2)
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
    check("選択履歴を追加できる（記述子で保持）",
          session_mod.add_selection_history(s, "BL-00-01", ["Cube", "Cube"])
          and [d["name"] for d in
               session_mod.get_selection_history(s, "BL-00-01")] == ["Cube"])
    check("選択履歴の充足判定（連番名も一致）",
          session_mod.add_selection_history(s, "BL-00-01", ["Camera.001"])
          and session_mod.history_satisfies(s, "BL-00-01", ["Cube", "Camera"])
          and not session_mod.history_satisfies(s, "BL-00-01", ["Light"]))
    check("選択履歴の充足判定（日本語名の記述子でも仕様で一致）",
          session_mod.add_selection_history(
              s, "BL-00-01",
              [{"name": "ライト", "type": "LIGHT", "light_type": "POINT"}])
          and session_mod.history_satisfies(
              s, "BL-00-01",
              [{"object_type": "LIGHT", "name": "Light"}]))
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


# ---------------------------------------------------------------------------
# v0.1.2: 名前非依存な識別（core/identity.py）
# ---------------------------------------------------------------------------

def test_identity_logic():
    check("立方体のフィンガープリントが cube になる",
          identity_mod.primitive_of(
              {"name": "立方体", "type": "MESH", "verts": 8, "faces": 6})
          == "cube")
    check("UV球のフィンガープリントが uv_sphere になる",
          identity_mod.primitive_of(
              {"name": "球", "type": "MESH", "verts": 482, "faces": 512})
          == "uv_sphere")
    check("円柱のフィンガープリントが cylinder になる",
          identity_mod.primitive_of(
              {"name": "円柱", "type": "MESH", "verts": 64, "faces": 34})
          == "cylinder")
    check("未知の形状はプリミティブなし",
          identity_mod.primitive_of(
              {"name": "Ball", "type": "MESH", "verts": 12, "faces": 10})
          is None)
    spec = identity_mod.spec_from_name("Cube.001")
    check("連番名から仕様と序数が作れる",
          spec["object_type"] == "MESH" and spec["primitive"] == "cube"
          and spec["ordinal"] == 2)
    check("日本語名エイリアスが一致する",
          identity_mod.name_alias_match("立方体.001", "Cube")
          and identity_mod.name_alias_match("マテリアル", "Material")
          and not identity_mod.name_alias_match("球", "Cube"))
    cube_spec = identity_mod.spec_from_name("Cube")
    ja_cube = {"name": "立方体", "type": "MESH", "verts": 8, "faces": 6}
    ja_sphere = {"name": "球", "type": "MESH", "verts": 482, "faces": 512}
    check("日本語名の立方体が cube 仕様に一致する",
          identity_mod.spec_matches(cube_spec, ja_cube))
    check("球は cube 仕様に一致しない（候補に立方体がある場合）",
          not identity_mod.spec_matches(
              cube_spec, ja_sphere, candidates=[ja_cube, ja_sphere]))
    edited = {"name": "Ball", "type": "MESH", "verts": 12, "faces": 10}
    check("編集済みでも唯一のメッシュなら cube として扱う",
          identity_mod.spec_matches(cube_spec, edited, candidates=[edited]))
    check("タグ一致は最優先で一致する",
          identity_mod.spec_matches(
              {"tag": "initial_cube", "object_type": "MESH"},
              {"name": "何か", "type": "MESH", "tag": "initial_cube"}))
    found = identity_mod.resolve_object(
        identity_mod.spec_from_name("Cube.001"),
        [ja_cube, {"name": "立方体.001", "type": "MESH",
                   "verts": 8, "faces": 6}],
    )
    check("序数で2つ目の立方体（立方体.001）が選ばれる",
          found is not None and found["name"] == "立方体.001")
    check("ワークスペース名は日英どちらでも一致する",
          identity_mod.workspace_matches("レイアウト", "Layout")
          and identity_mod.workspace_matches("Layout", "Layout")
          and not identity_mod.workspace_matches("モデリング", "Layout"))
    check("表示ラベルが日英併記になる",
          identity_mod.display_label(cube_spec) == "Cube（立方体）")


# ---------------------------------------------------------------------------
# v0.1.2: 日本語UIでも判定が通ること（スタブ上での実証）
# ---------------------------------------------------------------------------

def _rename_to_japanese():
    """初期シーンのオブジェクト名を日本語UI相当へ変える。"""
    for obj, ja in (("Cube", "立方体"), ("Camera", "カメラ"),
                    ("Light", "ライト")):
        found = find_obj(obj)
        found.name = ja
        if getattr(found, "data", None) is not None:
            found.data.name = ja


def test_japanese_ui_passes():
    bpy_stub.reset()
    _rename_to_japanese()
    cube = find_obj("立方体")
    cube.select_set(True)

    # BL-01-02 全体が日本語名でも PASS する
    bl01 = loader.load_lesson("BL-01")
    m02 = loader.get_module(bl01, "BL-01-02")
    result = engine.evaluate_module(m02)
    check("BL-01-02 は日本語名（立方体）でも PASS",
          result["status"] == engine.RESULT_PASS, str(result["status"]))
    m04 = loader.get_module(bl01, "BL-01-04")
    fake = types.SimpleNamespace(
        module_id="BL-01-04", observed_states="", observed_module_id="",
        selection_history="", history_module_id="",
        check_pressed_for="")
    bpy_stub.state()["context"].window_manager.pl_session = fake
    session_mod.record_observed(
        fake, "BL-01-04", "active_object",
        {"name": "カメラ", "type": "CAMERA"})
    result = engine.evaluate_module(m04)
    check("BL-01-04 は日本語名（立方体）でも PASS",
          result["status"] == engine.RESULT_PASS, str(result["status"]))

    # 旧来の名前一致では落ちることの対照（名前依存の危険の実証）
    cond = {
        "type": "STRUCTURE", "check": "object_exists",
        "object_type": "MESH", "name_pattern": "^Cube",
        "operator": ">=", "value": 1,
    }
    r = engine.evaluate_condition(cond)
    check("旧来の名前一致（^Cube）は日本語名で FAIL する（対照）",
          r["status"] == engine.FAIL)
    cond = {
        "type": "STRUCTURE", "check": "object_exists",
        "object_type": "MESH", "primitive": "cube",
        "operator": ">=", "value": 1,
    }
    r = engine.evaluate_condition(cond)
    check("型・形状の判定は日本語名で PASS する",
          r["status"] == engine.PASS, r["message"])

    # ワークスペースの日本語名でも BL-00-04 が PASS する
    bpy_stub.state()["context"].workspace.name = "レイアウト"
    bl00 = loader.load_lesson("BL-00")
    m04w = loader.get_module(bl00, "BL-00-04")
    fake.module_id = "BL-00-04"
    session_mod.record_observed(fake, "BL-00-04", "workspace", "モデリング")
    result = engine.evaluate_module(m04w)
    check("BL-00-04 はワークスペース名レイアウトでも PASS",
          result["status"] == engine.RESULT_PASS, str(result["status"]))
    bpy_stub.state()["context"].workspace.name = "モデリング"
    result = engine.evaluate_module(m04w)
    check("BL-00-04 はモデリングでは FAIL",
          result["status"] == engine.RESULT_FAIL)

    # BL-00-01: 日本語名の選択履歴で通る
    bpy_stub.reset()
    _rename_to_japanese()
    bl00 = loader.load_lesson("BL-00")
    m01 = loader.get_module(bl00, "BL-00-01")
    fake = _fake_session_full()
    fake.module_id = "BL-00-01"
    bpy_stub.state()["context"].window_manager.pl_session = fake
    descriptors = identity_mod.descriptors_from_objects(
        list(bpy_stub.state()["data"].objects),
        list(bpy_stub.state()["data"].collections),
    )
    session_mod.add_selection_history(fake, "BL-00-01", descriptors)
    fake.check_pressed_for = "BL-00-01"
    result = engine.evaluate_module(m01)
    check("BL-00-01 は日本語名の選択履歴で MANUAL_PENDING まで進む",
          result["status"] == engine.RESULT_MANUAL_PENDING,
          str(result["status"]))
    del bpy_stub.state()["context"].window_manager.pl_session

    # 練習コレクションはマーカーで特定できる（名前が変わっても）
    bpy_stub.reset()
    data = bpy_stub.state()["data"]
    col = bpy_stub.FakeCollection("練習エリア")
    col["pl_practice_lesson"] = "BL-32"
    col.objects.link(find_obj("Cube"))
    data.collections.append(col)
    cond = {
        "type": "STRUCTURE", "check": "object_in_collection",
        "collection_lesson": "BL-32", "object_type": "MESH",
        "operator": ">=", "value": 1,
    }
    r = engine.evaluate_condition(cond)
    check("練習コレクションはマーカーで特定できる",
          r["status"] == engine.PASS, r["message"])

    # マテリアルの既定名は日本語表記でも一致する
    cube = find_obj("Cube")
    mat = bpy_stub.FakeMaterial("マテリアル")
    cube.material_slots.append(bpy_stub.FakeSlot(mat))
    cond = {
        "type": "STRUCTURE", "check": "material_assigned",
        "material_name": "Material", "operator": ">=", "value": 1,
    }
    r = engine.evaluate_condition(cond)
    check("Material の日本語名（マテリアル）でも一致する",
          r["status"] == engine.PASS, r["message"])
    bpy_stub.reset()


# ---------------------------------------------------------------------------
# v0.1.2: UI言語・翻訳設定の検出（core/locale_check.py）
# ---------------------------------------------------------------------------

def test_locale_detection():
    ja_on = locale_mod.assess_locale({
        "language": "ja_JP", "use_translate_interface": True,
        "use_translate_new_dataname": True,
    })
    check("日本語UI＋新規データ翻訳ONは警告案内になる",
          ja_on["notice_level"] == locale_mod.NOTICE_WARN
          and ja_on["is_japanese_ui"])
    check("案内文に「種類で見る」旨が含まれる",
          any("種類" in line for line in ja_on["lines"]))
    check("案内文に日英併記の例が含まれる",
          any("Add（追加）" in line for line in ja_on["lines"]))
    ja_off = locale_mod.assess_locale({
        "language": "ja_JP", "use_translate_interface": True,
        "use_translate_new_dataname": False,
    })
    check("日本語UI＋翻訳OFFは情報案内になる",
          ja_off["notice_level"] == locale_mod.NOTICE_INFO)
    en = locale_mod.assess_locale({
        "language": "en_US", "use_translate_interface": True,
        "use_translate_new_dataname": True,
    })
    check("英語UIでは案内を出さない",
          en["notice_level"] == locale_mod.NOTICE_NONE)
    default_ja = locale_mod.assess_locale({
        "language": "DEFAULT", "locale": "ja_JP",
        "use_translate_interface": True,
        "use_translate_new_dataname": True,
    })
    check("DEFAULT はロケールから日本語と判定される",
          default_ja["notice_level"] == locale_mod.NOTICE_WARN
          and default_ja["language"] == "ja_JP")
    de = locale_mod.assess_locale({
        "language": "de_DE", "use_translate_interface": True,
        "use_translate_new_dataname": True,
    })
    check("英語・日本語以外のUIでも情報案内になる",
          de["notice_level"] == locale_mod.NOTICE_INFO)
    prefs = locale_mod.view_preferences_dict(
        bpy_stub.state()["context"].preferences.view, "ja_JP")
    check("スタブ設定から案内判定まで通る",
          locale_mod.assess_locale(prefs)["notice_level"]
          == locale_mod.NOTICE_WARN)


# ---------------------------------------------------------------------------
# v0.1.2: 自動検知の日本語名対応
# ---------------------------------------------------------------------------

def test_detection_japanese():
    d = detection_mod.detect_step
    ja_objects = {
        "立方体": {"type": "MESH", "location": [0, 0, 0],
                   "rotation": [0, 0, 0], "scale": [1, 1, 1],
                   "modifiers": [], "hidden": False,
                   "verts": 8, "faces": 6},
        "カメラ": {"type": "CAMERA", "location": [7, -7, 5],
                   "rotation": [0, 0, 0], "scale": [1, 1, 1],
                   "modifiers": [], "hidden": False},
        "ライト": {"type": "LIGHT", "location": [4, 1, 6],
                   "rotation": [0, 0, 0], "scale": [1, 1, 1],
                   "modifiers": [], "hidden": False,
                   "light_type": "POINT"},
    }
    base = _snap(objects=ja_objects, workspace="レイアウト")
    check("SELECT_CUBE は立方体の選択で True",
          d(_step("SELECT_CUBE"), base,
            _snap(objects=ja_objects, selected=["立方体"],
                  active="立方体")) is True)
    check("SELECT_CAMERA はカメラの選択で True",
          d(_step("SELECT_CAMERA"), base,
            _snap(objects=ja_objects, selected=["カメラ"],
                  active="カメラ")) is True)
    check("SELECT_LIGHT はライトの選択で True",
          d(_step("SELECT_LIGHT"), base,
            _snap(objects=ja_objects, selected=["ライト"],
                  active="ライト")) is True)
    check("SELECT_CUBE はカメラ選択では False",
          d(_step("SELECT_CUBE"), base,
            _snap(objects=ja_objects, selected=["カメラ"],
                  active="カメラ")) is False)
    check("ワークスペース レイアウト は Layout として True",
          d(_step("SWITCH_BACK_TO_LAYOUT"),
            _snap(objects=ja_objects, workspace="モデリング"),
            base) is True)
    check("NEW_FILE は日本語名の初期3点セットで True",
          d(_step("NEW_FILE"),
            _snap(filepath="old.blend", is_saved=True), base) is True)
    moved = _snap(objects={k: dict(v) for k, v in ja_objects.items()})
    moved["objects"]["立方体"]["location"] = [1, 0, 0]
    check("RESET_LOCATION は立方体（focus仕様）で True",
          d(_step("RESET_LOCATION",
                  focus={"kind": "object", "object_type": "MESH",
                         "primitive": "cube", "name": "Cube"}),
            moved,
            _snap(objects=ja_objects, active="立方体",
                  selected=["立方体"])) is True)
    check("見分け方に日英併記ラベルが含まれる",
          "Cube（立方体）" in detection_mod.detection_hint(
              _step("SELECT_CUBE")))


# ---------------------------------------------------------------------------
# v0.1.2: Moduleリセットの対象特定と再構築
# ---------------------------------------------------------------------------

def test_reset_plan_and_rebuild():
    practice = "PL_Practice_BL-05"
    descriptors = [
        {"name": "練習立方体", "type": "MESH", "verts": 8, "faces": 6,
         "collections": [practice], "in_practice": True},
        {"name": "共有球", "type": "MESH", "verts": 482, "faces": 512,
         "collections": [practice, "UserCollection"], "in_practice": True},
        {"name": "自分のカメラ", "type": "CAMERA",
         "collections": ["Scene Collection"], "in_practice": False},
    ]
    plan = reset_plan_mod.build_reset_plan(descriptors, practice)
    check("練習内だけのオブジェクトは削除対象",
          plan["remove"] == ["練習立方体"], str(plan))
    check("共有オブジェクトはリンク解除のみ",
          plan["unlink"] == ["共有球"], str(plan))
    check("練習外のオブジェクトは対象外として数える",
          plan["outside_count"] == 1)
    check("削除後に残らない立方体とライトが作り直し対象になる",
          plan["recreate"] == ["cube", "light"], str(plan))
    sphere_only = [
        {"name": "球", "type": "MESH", "verts": 482, "faces": 512,
         "collections": ["Scene Collection"], "in_practice": False},
        {"name": "カメラ", "type": "CAMERA",
         "collections": ["Scene Collection"], "in_practice": False},
        {"name": "ライト", "type": "LIGHT",
         "collections": ["Scene Collection"], "in_practice": False},
    ]
    plan = reset_plan_mod.build_reset_plan(sphere_only, practice)
    check("球しか無ければ立方体を作り直す",
          plan["recreate"] == ["cube"], str(plan))
    edited_cube = [
        {"name": "立方体", "type": "MESH", "verts": 12, "faces": 10,
         "collections": ["Scene Collection"], "in_practice": False},
        {"name": "カメラ", "type": "CAMERA",
         "collections": ["Scene Collection"], "in_practice": False},
        {"name": "ライト", "type": "LIGHT",
         "collections": ["Scene Collection"], "in_practice": False},
    ]
    plan = reset_plan_mod.build_reset_plan(edited_cube, practice)
    check("編集済みの立方体があれば作り直さない",
          plan["recreate"] == [], str(plan))
    lines = reset_plan_mod.plan_summary_lines(plan, practice)
    check("確認ダイアログ文に進捗を消さない旨が含まれる",
          any("進捗" in line and "消えません" in line for line in lines))

    # 再構築（スタブ上）: ライトを消してから戻す
    bpy_stub.reset()
    data = bpy_stub.state()["data"]
    light = find_obj("Light")
    data.objects.remove(light)
    col = scene_factory.ensure_practice_collection("BL-05")
    own = bpy_stub.FakeObject("練習用", "MESH")
    data.objects.append(own)
    col.objects.link(own)
    result = scene_factory.rebuild_module_practice("BL-05")
    check("再構築で不足したライトが作り直される",
          result["recreated"] == ["light"], str(result))
    new_light = find_obj("Light")
    check("作り直されたライトは練習コレクション内・タグ付き",
          new_light is not None
          and new_light in list(col.objects)
          and new_light.get("pl_tag") == "initial_light")
    check("練習内の既存オブジェクトは削除される",
          own not in list(data.objects))
    check("練習外の初期オブジェクトは無事",
          find_obj("Cube") is not None and find_obj("Camera") is not None)
    bpy_stub.reset()


# ---------------------------------------------------------------------------
# v0.1.2: 進捗の移行・バックアップ・復旧
# ---------------------------------------------------------------------------

def test_progress_migration():
    import json as _json
    import os as _os
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        _os.environ["CG_PRACTICAL_LAB_PROGRESS_DIR"] = tmp
        progress._cache = None
        try:
            # 旧保存先（CONFIG配下）に v1 形式の進捗を置く
            legacy_dir = _os.path.join(
                bpy_stub.config_dir(), "cg_practical_lab")
            _os.makedirs(legacy_dir, exist_ok=True)
            legacy_path = _os.path.join(legacy_dir, "progress.json")
            legacy = {
                "schema_version": 1, "course_id": "cg_practical_lab",
                "lessons": {"BL-00": {"status": "IN_PROGRESS", "modules": {
                    "BL-00-01": {"status": "CLEARED", "attempts": 2,
                                 "cleared_at": "2026-12-01T00:00:00+00:00",
                                 "manual": True},
                }}},
            }
            with open(legacy_path, "w", encoding="utf-8") as f:
                _json.dump(legacy, f)

            data = progress.load_progress()
            new_path = _os.path.join(tmp, "progress_blender.json")
            check("旧保存先から新保存先へ移行される",
                  _os.path.exists(new_path))
            check("移行後も Clear 状態が保たれる",
                  progress.get_module_status(data, "BL-00", "BL-00-01")
                  == progress.CLEARED)
            check("移行後の schema_version は 2",
                  data.get("schema_version") == 2)
            check("旧ファイルは消されない", _os.path.exists(legacy_path))

            # 世代バックアップ
            progress.record_attempt(data, "BL-00", "BL-00-02",
                                    cleared=False)
            progress.record_attempt(data, "BL-00", "BL-00-02",
                                    cleared=True)
            check("世代バックアップ（.bak1）が作られる",
                  _os.path.exists(new_path + ".bak1"))
            ok, bak = progress._read_json(new_path + ".bak1")
            check("バックアップは1世代前の内容",
                  ok and bak["lessons"]["BL-00"]["modules"]["BL-00-02"]
                  ["attempts"] == 1)

            # 破損時の復旧
            with open(new_path, "w", encoding="utf-8") as f:
                f.write("{broken json")
            progress._cache = None
            recovered = progress.load_progress()
            check("破損時はバックアップから復旧する",
                  progress.get_module_status(
                      recovered, "BL-00", "BL-00-01") == progress.CLEARED)
            check("壊れたファイルは .corrupt へ退避される",
                  _os.path.exists(new_path + ".corrupt"))

            # 統合ルール（進んでいる方を優先）
            a = {"lessons": {"BL-01": {"modules": {
                "BL-01-01": {"status": "IN_PROGRESS", "attempts": 5,
                             "cleared_at": None}}}}}
            b = {"lessons": {"BL-01": {"modules": {
                "BL-01-01": {"status": "CLEARED", "attempts": 1,
                             "cleared_at": "2026-12-02T00:00:00+00:00"}}}}}
            merged = progress.merge_progress(a, b)
            check("統合では CLEARED が優先される",
                  merged["lessons"]["BL-01"]["modules"]["BL-01-01"]
                  ["status"] == "CLEARED")
        finally:
            progress._cache = None
            _os.environ.pop("CG_PRACTICAL_LAB_PROGRESS_DIR", None)
            try:
                _os.remove(legacy_path)
            except OSError:
                pass


# ---------------------------------------------------------------------------
# v0.1.2: バージョン表示と入口レッスンの日英併記
# ---------------------------------------------------------------------------

def test_version_and_bilingual():
    init_text = open(
        _os_path_join(_PACKAGE_DIR, "__init__.py"), encoding="utf-8").read()
    check("bl_info version が 0.1.2",
          '"version": (0, 1, 2)' in init_text)
    check("bl_info blender が 5.3.0",
          '"blender": (5, 3, 0)' in init_text)
    check("バージョン文字列が v0.1.2",
          version_mod.VERSION_TEXT == "v0.1.2"
          and version_mod.VERSION_TUPLE == (0, 1, 2))
    sidebar_text = open(
        _os_path_join(_PACKAGE_DIR, "ui", "sidebar.py"),
        encoding="utf-8").read()
    check("ヘッダーパネルにバージョン表示がある",
          "VERSION_TEXT" in sidebar_text)
    guide_text = open(
        _os_path_join(_PACKAGE_DIR, "ui", "guide_panel.py"),
        encoding="utf-8").read()
    check("ガイドに初期状態に戻すボタンがある",
          "reset_module_scene" in guide_text)
    check("ガイドにUI言語の案内がある",
          "_draw_locale_notice" in guide_text)

    # 入口レッスン（BL-00/01）の全手順に場所・ヒント・見分け方がある
    problems = []
    for lid in ("BL-00", "BL-01"):
        data = loader.load_lesson(lid)
        for module in loader.get_modules(data):
            for step in module.get("steps", []):
                if not focus_mod.step_location(step):
                    problems.append(f"{module['id']}: location が空")
                if not (step.get("hint") or "").strip():
                    problems.append(f"{module['id']}: hint が空")
                if not (step.get("expected_result") or "").strip():
                    problems.append(f"{module['id']}: expected_result が空")
    check("BL-00/01 の全手順に場所・ヒント・見分け方がある",
          not problems, "; ".join(problems[:5]))

    def instruction(lid, mid, idx):
        data = loader.load_lesson(lid)
        return loader.get_module(data, mid)["steps"][idx]["instruction"]

    check("BL-00-05 に Edit/Preferences の日英併記がある",
          "Edit（編集）" in instruction("BL-00", "BL-00-05", 0)
          and "Preferences（プリファレンス）" in instruction(
              "BL-00", "BL-00-05", 0))
    check("BL-00-04 に Layout の日英併記がある",
          "Layout（レイアウト）" in instruction("BL-00", "BL-00-04", 0))
    check("BL-00-06 に Save As の日英併記がある",
          "Save As（名前を付けて保存）" in instruction(
              "BL-00", "BL-00-06", 1))
    check("BL-00-02 のバージョン確認が 5.3 系になっている",
          "5.3" in instruction("BL-00", "BL-00-02", 1))
    check("BL-01-01 にエリア名の日英併記がある",
          "Outliner（アウトライナー" in instruction("BL-01", "BL-01-01", 1)
          and "Timeline（タイムライン" in instruction(
              "BL-01", "BL-01-01", 1))
    check("BL-04-02 に Add 経路の日英併記と日本語名の注記がある",
          "Mesh（メッシュ）> Cube（立方体）" in instruction(
              "BL-04", "BL-04-02", 0)
          and "立方体.001" in instruction("BL-04", "BL-04-02", 0))
    check("BL-05-08 に Set Origin の日英併記がある",
          "Set Origin（原点を設定）" in instruction("BL-05", "BL-05-08", 1))
    import json as _json
    for lid in ("BL-00", "BL-01", "BL-02", "BL-03", "BL-04", "BL-05"):
        raw = _json.dumps(loader.load_lesson(lid), ensure_ascii=False)
        check(f"{lid} に旧バージョン表記 4.5 が残っていない",
              "4.5" not in raw)


def _os_path_join(*parts):
    import os as _os

    return _os.path.join(*parts)


def test_observed_transition():
    # 純粋関数: 遷移判定
    ts = identity_mod.transition_satisfied
    check("遷移: ワークスペース切替→復帰で合格",
          ts("workspace", ["Layout", "Modeling", "Layout"],
             {"workspace": "Layout"}) == (True, "ok"))
    check("遷移: ワークスペース未切替は no_transition",
          ts("workspace", ["Layout", "Layout"],
             {"workspace": "Layout"}) == (False, "no_transition"))
    check("遷移: 目標でない状態で終わると not_at_target",
          ts("workspace", ["Layout", "Modeling"],
             {"workspace": "Layout"}) == (False, "not_at_target"))
    check("遷移: 日本語ワークスペース名でも合格",
          ts("workspace", ["レイアウト", "モデリング", "レイアウト"],
             {"workspace": "Layout"}) == (True, "ok"))
    check("遷移: Tooltips OFF→ON で合格",
          ts("pref_show_tooltips", [True, False, True], {})
          == (True, "ok"))
    check("遷移: Tooltips ずっとONは no_transition",
          ts("pref_show_tooltips", [True], {})
          == (False, "no_transition"))
    check("遷移: エリア署名が変わって戻れば合格",
          ts("area_signature",
             ["OUTLINER,VIEW_3D", "IMAGE_EDITOR,OUTLINER",
              "OUTLINER,VIEW_3D"],
             {"area_type": "VIEW_3D"}) == (True, "ok"))
    check("遷移: エリア署名が不変なら no_transition",
          ts("area_signature", ["OUTLINER,VIEW_3D"],
             {"area_type": "VIEW_3D"}) == (False, "no_transition"))
    check("遷移: 別名保存で filepath が変われば合格",
          ts("filepath",
             ["/p/BL00_practice.blend", "/p/BL00_practice_v02.blend"],
             {"suffix": "BL00_practice_v02.blend"}) == (True, "ok"))
    check("遷移: filepath が目標名でなければ not_at_target",
          ts("filepath", ["/p/BL00_practice.blend"],
             {"suffix": "BL00_practice_v02.blend"})
          == (False, "not_at_target"))
    cube = {"name": "立方体", "type": "MESH", "verts": 8, "faces": 6}
    cam = {"name": "カメラ", "type": "CAMERA"}
    spec = {"object_type": "MESH", "primitive": "cube", "name": "Cube"}
    check("遷移: アクティブ切替→Cube復帰で合格（日本語名）",
          ts("active_object", [cube, cam, cube], spec) == (True, "ok"))
    check("遷移: アクティブがずっとCubeは no_transition",
          ts("active_object", [cube], spec) == (False, "no_transition"))

    # セッションの観測履歴
    fake = types.SimpleNamespace(
        observed_states="", observed_module_id="")
    check("観測履歴: 初回記録で True",
          session_mod.record_observed(fake, "BL-00-04", "workspace",
                                      "Layout") is True)
    check("観測履歴: 同値の再記録は False",
          session_mod.record_observed(fake, "BL-00-04", "workspace",
                                      "Layout") is False)
    session_mod.record_observed(fake, "BL-00-04", "workspace", "Modeling")
    session_mod.record_observed(fake, "BL-00-04", "workspace", "Layout")
    check("観測履歴: 値列が古い順に取れる",
          session_mod.get_observed(fake, "BL-00-04", "workspace")
          == ["Layout", "Modeling", "Layout"])
    check("観測履歴: 別Moduleでは空",
          session_mod.get_observed(fake, "BL-00-05", "workspace") == [])

    # Validator 経由（スタブ環境）
    bpy_stub.reset()
    session = types.SimpleNamespace(
        module_id="BL-00-04", observed_states="", observed_module_id="",
        selection_history="", history_module_id="",
        check_pressed_for="", done_steps="", done_module_id="",
        last_result_module_id="", last_condition_results="")
    bpy_stub.state()["context"].window_manager.pl_session = session
    cond = {"type": "CUSTOM", "validator": "observed_transition",
            "params": {"key": "workspace", "workspace": "Layout"},
            "description": "切り替えて戻した"}
    from blender_practical_lab.validators.custom import ui_state
    passed, _msg, _cur = ui_state.observed_transition(cond)
    check("Validator: 未切替のLayoutは未達成", passed is False)
    session_mod.record_observed(session, "BL-00-04", "workspace",
                                "Modeling")
    session_mod.record_observed(session, "BL-00-04", "workspace",
                                "Layout")
    passed, _msg, _cur = ui_state.observed_transition(cond)
    check("Validator: 切替を経てLayoutなら合格", passed is True)
    check("ライブマーカー: 遷移観測で即時合格",
          session_mod._live_session_pass(
              session, {"id": "BL-00-04"}, cond) is True)

    # レッスンデータ側: pre_pass 解消対象が遷移条件になっている
    bl00 = loader.load_lesson("BL-00")
    by_id = {m["id"]: m for m in bl00["modules"]}
    for mid in ("BL-00-04", "BL-00-05", "BL-00-07", "BL-00-SUMMARY"):
        validators = [c.get("validator")
                      for c in by_id[mid]["clear_conditions"]]
        check(f"{mid} は observed_transition を使う",
              "observed_transition" in validators)
    validators = [c.get("validator")
                  for c in by_id["BL-00-03"]["clear_conditions"]]
    check("BL-00-03 は選択履歴条件を使う",
          validators.count("selection_history_includes") == 3)
    bl01 = loader.load_lesson("BL-01")
    by_id = {m["id"]: m for m in bl01["modules"]}
    for mid in ("BL-01-04", "BL-01-08", "BL-01-SUMMARY"):
        validators = [c.get("validator")
                      for c in by_id[mid]["clear_conditions"]]
        check(f"{mid} は observed_transition を使う",
              "observed_transition" in validators)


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
    test_identity_logic()
    test_japanese_ui_passes()
    test_locale_detection()
    test_detection_japanese()
    test_reset_plan_and_rebuild()
    test_progress_migration()
    test_version_and_bilingual()
    test_observed_transition()
    failed = [r for r in RESULTS if not r[1]]
    print()
    print(f"合計 {len(RESULTS)} 件 / PASS {len(RESULTS) - len(failed)} / FAIL {len(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
