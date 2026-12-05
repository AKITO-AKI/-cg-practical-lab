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
        "BL-00-01 は MANUAL_PENDING（自動条件は PASS）",
        result["status"] == engine.RESULT_MANUAL_PENDING,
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


def main():
    test_m1_regression()
    test_structure()
    test_custom_and_visual()
    test_bl01_data()
    test_scene_factory()
    test_full_catalog()
    failed = [r for r in RESULTS if not r[1]]
    print()
    print(f"合計 {len(RESULTS)} 件 / PASS {len(RESULTS) - len(failed)} / FAIL {len(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
