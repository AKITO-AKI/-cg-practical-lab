"""Clear条件（clear_conditions）の判定エンジン。

設計方針（元設計書 3.1 / 3.5 / 4.4）:
- 判定は「結果の状態」に対して行う。キー入力履歴は記録しない。
- 可能な限りデータブロックを直接検査し、UI 依存の判定は補助にする。
- 数値の等値比較には浮動小数点の許容誤差を設ける。

対応する条件タイプ:
- STATE    : シーンやファイルの状態（オブジェクト数、保存状態など）
- PROPERTY : プロパティ値の比較（ワークスペース名、設定値、バージョン等）
- STRUCTURE: 構造の検査（structure.py。Object の存在・Collection 所属・
             Modifier・親子関係・Material Slot 数など）
- CUSTOM   : Lesson 専用 Validator（validators/custom/ のレジストリ経由。
             設計書 3.1「専用 Validator を持つ」方針）
- MANUAL   : 本人確認。エンジンは「手動確認待ち」を返す
- VISUAL   : 視覚確認。アドオン内では合否を確定しない（設計書 3.5）。
             条件に checklist があればそれを提示し、本人確認
             （MANUAL_PENDING、degraded_from="VISUAL"）へ縮退させる

条件の書式（Module JSON の clear_conditions）:
  {"type": "STATE", "target": "scene", "property": "armature_count",
   "operator": ">=", "value": 1, "description": "学習者向けの説明文"}
  {"type": "STRUCTURE", "check": "object_exists", "object_type": "MESH",
   "primitive": "cube", "operator": ">=", "value": 1, "description": "..."}
  {"type": "CUSTOM", "validator": "active_object_is",
   "params": {"object_type": "MESH", "primitive": "cube", "name": "Cube"},
   "description": "..."}
  対象オブジェクトの特定は名前ではなく型・形状・タグで行う
  （core/identity.py。日本語 UI で名前が「立方体」でも通る）
  {"type": "VISUAL", "description": "...",
   "checklist": ["確認項目1", "確認項目2"]}

target の解決:
  scene       -> bpy.context.scene（object_count 等の集計プロパティも可）
  data        -> bpy.data（filepath / is_saved / filepath_exists 等）
  app         -> bpy.app（version_major / version_minor / version_patch）
  preferences -> bpy.context.preferences（"view.show_tooltips" のような
                 ドット区切りパスで辿れる）
  workspace   -> bpy.context.workspace（name 等）
  context     -> bpy.context（ドット区切りパスで辿れる）
  window_manager -> bpy.context.window_manager
"""

import os

import bpy

# 条件1件の判定結果
PASS = "PASS"
FAIL = "FAIL"
MANUAL_PENDING = "MANUAL_PENDING"
NOT_IMPLEMENTED_YET = "NOT_IMPLEMENTED_YET"

# Module 全体の判定結果
RESULT_PASS = "PASS"
RESULT_FAIL = "FAIL"
RESULT_MANUAL_PENDING = "MANUAL_PENDING"
RESULT_NOT_IMPLEMENTED = "NOT_IMPLEMENTED"

_FLOAT_TOLERANCE = 1e-4
_OPERATORS = ("==", "!=", ">=", "<=", ">", "<")


# ---------------------------------------------------------------------------
# 値の解決
# ---------------------------------------------------------------------------

def _getattr_path(obj, path):
    """ドット区切りパスで属性を辿る。辿れなければ (False, None)。"""
    current = obj
    for part in str(path).split("."):
        if current is None or not hasattr(current, part):
            return False, None
        current = getattr(current, part)
    return True, current


def _scene_property(prop):
    scene = bpy.context.scene
    objects = list(bpy.data.objects)
    computed = {
        "object_count": lambda: len(objects),
        "armature_count": lambda: sum(1 for o in objects if o.type == "ARMATURE"),
        "mesh_count": lambda: sum(1 for o in objects if o.type == "MESH"),
        "camera_count": lambda: sum(1 for o in objects if o.type == "CAMERA"),
        "light_count": lambda: sum(1 for o in objects if o.type == "LIGHT"),
    }
    if prop in computed:
        return True, computed[prop]()
    return _getattr_path(scene, prop)


def _data_property(prop):
    data = bpy.data
    if prop == "filepath_exists":
        fp = data.filepath
        return True, bool(fp) and os.path.exists(fp)
    if prop == "objects_count":
        return True, len(data.objects)
    return _getattr_path(data, prop)


def _app_property(prop):
    version = bpy.app.version  # (major, minor, patch)
    computed = {
        "version_major": lambda: version[0],
        "version_minor": lambda: version[1],
        "version_patch": lambda: version[2],
        "version": lambda: version,
    }
    if prop in computed:
        return True, computed[prop]()
    return _getattr_path(bpy.app, prop)


def resolve_value(target, prop):
    """target / property から現在の値を解決する。(解決可否, 値) を返す。"""
    try:
        if target == "scene":
            return _scene_property(prop)
        if target == "data":
            return _data_property(prop)
        if target == "app":
            return _app_property(prop)
        if target == "preferences":
            return _getattr_path(bpy.context.preferences, prop)
        if target == "workspace":
            return _getattr_path(bpy.context.workspace, prop)
        if target == "context":
            return _getattr_path(bpy.context, prop)
        if target == "window_manager":
            return _getattr_path(bpy.context.window_manager, prop)
    except Exception:
        # 判定で Blender を落とさない（設計書 4.8 の受け入れ基準）
        return False, None
    return False, None


# ---------------------------------------------------------------------------
# 比較
# ---------------------------------------------------------------------------

def compare(actual, operator, expected):
    """actual と expected を operator で比較する。"""
    if operator not in _OPERATORS:
        return False
    # タプル同士（バージョン等）はリスト化して比較
    if isinstance(actual, tuple):
        actual = list(actual)
    if isinstance(expected, tuple):
        expected = list(expected)
    # 数値比較（bool は数値として扱わない）
    if (
        isinstance(actual, (int, float))
        and not isinstance(actual, bool)
        and isinstance(expected, (int, float))
        and not isinstance(expected, bool)
    ):
        a, e = float(actual), float(expected)
        if operator == "==":
            return abs(a - e) <= _FLOAT_TOLERANCE
        if operator == "!=":
            return abs(a - e) > _FLOAT_TOLERANCE
        if operator == ">=":
            return a >= e
        if operator == "<=":
            return a <= e
        if operator == ">":
            return a > e
        if operator == "<":
            return a < e
    if operator == "==":
        return actual == expected
    if operator == "!=":
        return actual != expected
    try:
        if operator == ">=":
            return actual >= expected
        if operator == "<=":
            return actual <= expected
        if operator == ">":
            return actual > expected
        if operator == "<":
            return actual < expected
    except TypeError:
        return False
    return False


# ---------------------------------------------------------------------------
# 判定本体
# ---------------------------------------------------------------------------

def _checklist_text(condition):
    """条件の checklist（本人確認用の具体的確認項目）を文章化する。"""
    checklist = condition.get("checklist") or []
    if not checklist:
        return ""
    lines = ["確認項目:"]
    for item in checklist:
        lines.append(f"・{item}")
    return "\n".join(lines)


def _evaluate_custom(condition, base):
    """CUSTOM 条件: Lesson 専用 Validator（レジストリ経由）を実行する。"""
    from . import custom as custom_pkg

    name = str(condition.get("validator", ""))
    description = condition.get("description", "")
    func = None
    try:
        func = custom_pkg.get_validator(name)
    except Exception:
        func = None
    if func is None:
        base.update(
            status=NOT_IMPLEMENTED_YET,
            message=f"専用 Validator が見つかりません: {name or '(未指定)'}",
        )
        return base
    try:
        passed, message, current = func(condition)
    except Exception as exc:  # 判定で Blender を落とさない
        base.update(
            status=FAIL,
            message=f"専用 Validator の実行中に問題が発生しました（{exc}）。",
        )
        return base
    base["current"] = current
    if passed is None:
        base.update(
            status=NOT_IMPLEMENTED_YET,
            message=message or "この環境では判定できません。",
        )
    elif passed:
        base.update(status=PASS, message=message or description or "条件を満たしています。")
    else:
        base.update(status=FAIL, message=message or f"未達成: {description}")
    return base


def evaluate_condition(condition):
    """Clear条件1件を判定し、結果 dict を返す。

    返り値: {"status": PASS/FAIL/MANUAL_PENDING/NOT_IMPLEMENTED_YET,
             "condition": 元の条件, "current": 現在値, "message": 説明文}
    VISUAL から縮退した結果には "degraded_from": "VISUAL" が付く。
    """
    ctype = str(condition.get("type", "")).upper()
    description = condition.get("description", "")
    base = {"condition": condition, "current": None}

    if ctype == "MANUAL":
        message = description or "本人確認が必要です。"
        checklist = _checklist_text(condition)
        if checklist:
            message = message + "\n" + checklist
        base.update(status=MANUAL_PENDING, message=message)
        return base

    if ctype == "VISUAL":
        # 視覚的な合否はアドオン内で確定しない（設計書 3.5）。
        # checklist を提示して本人確認へ縮退させる。
        message = (
            "視覚確認（本人確認）: "
            + (description or "画面の結果を目で確認してください。")
        )
        checklist = _checklist_text(condition)
        if checklist:
            message = message + "\n" + checklist
        base.update(
            status=MANUAL_PENDING,
            message=message,
            degraded_from="VISUAL",
        )
        return base

    if ctype == "STRUCTURE":
        from . import structure

        status, current, message = structure.evaluate_structure(condition)
        base.update(status=status, message=message)
        base["current"] = current
        return base

    if ctype == "CUSTOM":
        return _evaluate_custom(condition, base)

    if ctype not in ("STATE", "PROPERTY"):
        base.update(
            status=NOT_IMPLEMENTED_YET,
            message=f"未知の判定タイプです: {ctype}",
        )
        return base

    target = condition.get("target", "")
    prop = condition.get("property", "")
    operator = condition.get("operator", "==")
    expected = condition.get("value")

    ok, actual = resolve_value(target, prop)
    if not ok:
        base.update(
            status=FAIL,
            message=(
                f"現在の状態を取得できませんでした（{target}.{prop}）。"
                "Blender の画面やファイルの状態を確認してください。"
            ),
        )
        return base

    base["current"] = actual
    if compare(actual, operator, expected):
        base.update(
            status=PASS,
            message=description or "条件を満たしています。",
        )
    else:
        base.update(
            status=FAIL,
            message=(
                f"未達成: {description or (target + '.' + prop)}"
                f"（現在: {actual!r} / 必要: {operator} {expected!r}）"
            ),
        )
    return base


def evaluate_module(module):
    """Module の全 Clear条件を判定し、総合成績を返す。

    返り値: {"status": RESULT_*, "items": [evaluate_condition の結果...]}
    総合判定の優先順位: FAIL > MANUAL_PENDING > NOT_IMPLEMENTED > PASS
    """
    conditions = module.get("clear_conditions", [])
    items = [evaluate_condition(c) for c in conditions]
    statuses = [item["status"] for item in items]
    if FAIL in statuses:
        status = RESULT_FAIL
    elif MANUAL_PENDING in statuses:
        status = RESULT_MANUAL_PENDING
    elif NOT_IMPLEMENTED_YET in statuses:
        status = RESULT_NOT_IMPLEMENTED
    else:
        status = RESULT_PASS
    return {"status": status, "items": items}


def degraded_items(result):
    """VISUAL から本人確認へ縮退した項目だけを返す。"""
    return [
        i
        for i in result.get("items", [])
        if i.get("degraded_from") == "VISUAL"
    ]


def failed_items(result):
    """未達成（FAIL）の項目だけを返す。失敗時はこれだけを表示する。"""
    return [i for i in result.get("items", []) if i["status"] == FAIL]


def passed_items(result):
    return [i for i in result.get("items", []) if i["status"] == PASS]
