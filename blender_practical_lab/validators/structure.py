"""STRUCTURE（構造）判定。

設計方針（元設計書 3.5 / 4.4 / Batch 04 共通原則）:
- 判定はデータブロックを直接検査する。UI の見た目では判定しない。
- Object の存在・種類・名前、Collection 所属、Modifier の有無、
  親子関係、Material Slot 数など「構造」を数えて条件と比較する。
- トポロジーの良し悪しのような美的・意図的な判断は自動採点しない
  （それらは VISUAL → 本人確認へ回す）。

条件の書式（Module JSON の clear_conditions、type は "STRUCTURE"）:

  {"type": "STRUCTURE", "check": "object_exists",
   "object_type": "MESH", "name_pattern": "^Cube",
   "operator": ">=", "value": 1,
   "description": "学習者向けの説明文"}

check の種類:
  object_exists       : 条件に合う Object の数を数える
                        （object_type / name_pattern で絞り込み可）
  collection_exists   : 名前が一致する Collection の数を数える
  object_in_collection: 指定 Collection（子 Collection 含む）に属する
                        Object の数を数える
                        （collection 必須、object_type / name_pattern 可）
  has_modifier        : 指定 Modifier を持つ Object の数を数える
                        （modifier_type 必須、name_pattern 可）
  parent_child        : 親が条件に合う子 Object の数を数える
                        （child_pattern / parent_pattern / parent_type）
  material_slots      : 対象 Object の Material Slot 数の合計
                        （name_pattern 必須ではないが推奨）
  material_assigned   : 指定 Material を Slot に持つ Object の数
                        （material_name 必須、name_pattern 可）

name_pattern は正規表現（部分一致ではなく re.search）。
operator / value は engine.compare で比較する（既定は ">=" / 1）。
"""

import re

import bpy


def _name_matches(obj, pattern):
    if not pattern:
        return True
    try:
        return re.search(pattern, obj.name) is not None
    except re.error:
        return False


def _iter_objects():
    return list(bpy.data.objects)


def _filter_objects(objects, object_type=None, name_pattern=None):
    result = []
    for obj in objects:
        if object_type and getattr(obj, "type", None) != object_type:
            continue
        if not _name_matches(obj, name_pattern):
            continue
        result.append(obj)
    return result


def _collection_objects_recursive(collection):
    """Collection とその子 Collection に属する Object を集める。"""
    found = []
    seen = set()
    stack = [collection]
    while stack:
        col = stack.pop()
        if id(col) in seen:
            continue
        seen.add(id(col))
        for obj in getattr(col, "objects", []):
            found.append(obj)
        for child in getattr(col, "children", []):
            stack.append(child)
    return found


def _find_collections(name):
    return [c for c in bpy.data.collections if c.name == name]


# ---------------------------------------------------------------------------
# 個別チェック（戻り値: (数値 or None, 補足メッセージ)）
# ---------------------------------------------------------------------------

def _check_object_exists(condition):
    objs = _filter_objects(
        _iter_objects(),
        condition.get("object_type"),
        condition.get("name_pattern"),
    )
    return len(objs), f"該当オブジェクト数: {len(objs)}"


def _check_collection_exists(condition):
    name = condition.get("collection", "")
    cols = _find_collections(name)
    return len(cols), f"Collection「{name}」の数: {len(cols)}"


def _check_object_in_collection(condition):
    name = condition.get("collection", "")
    cols = _find_collections(name)
    if not cols:
        return 0, f"Collection「{name}」が見つかりません"
    objs = []
    for col in cols:
        objs.extend(_collection_objects_recursive(col))
    # 同一 Object の重複を除く
    uniq = {id(o): o for o in objs}
    filtered = _filter_objects(
        list(uniq.values()),
        condition.get("object_type"),
        condition.get("name_pattern"),
    )
    return len(filtered), (
        f"Collection「{name}」内の該当オブジェクト数: {len(filtered)}"
    )


def _check_has_modifier(condition):
    modifier_type = condition.get("modifier_type", "")
    objs = _filter_objects(
        _iter_objects(), None, condition.get("name_pattern")
    )
    count = 0
    for obj in objs:
        modifiers = getattr(obj, "modifiers", []) or []
        if any(getattr(m, "type", None) == modifier_type for m in modifiers):
            count += 1
    return count, f"{modifier_type} を持つオブジェクト数: {count}"


def _check_parent_child(condition):
    child_pattern = condition.get("child_pattern")
    parent_pattern = condition.get("parent_pattern")
    parent_type = condition.get("parent_type")
    count = 0
    for obj in _iter_objects():
        parent = getattr(obj, "parent", None)
        if parent is None:
            continue
        if not _name_matches(obj, child_pattern):
            continue
        if parent_pattern and not _name_matches(parent, parent_pattern):
            continue
        if parent_type and getattr(parent, "type", None) != parent_type:
            continue
        count += 1
    return count, f"条件に合う親子関係の数: {count}"


def _check_material_slots(condition):
    objs = _filter_objects(
        _iter_objects(),
        condition.get("object_type"),
        condition.get("name_pattern"),
    )
    total = 0
    for obj in objs:
        slots = getattr(obj, "material_slots", []) or []
        total += len(slots)
    return total, f"Material Slot 数の合計: {total}"


def _check_material_assigned(condition):
    material_name = condition.get("material_name", "")
    objs = _filter_objects(
        _iter_objects(),
        condition.get("object_type"),
        condition.get("name_pattern"),
    )
    count = 0
    for obj in objs:
        slots = getattr(obj, "material_slots", []) or []
        for slot in slots:
            material = getattr(slot, "material", None)
            if material is not None and getattr(material, "name", "") == material_name:
                count += 1
                break
    return count, f"Material「{material_name}」を持つオブジェクト数: {count}"


_CHECKS = {
    "object_exists": _check_object_exists,
    "collection_exists": _check_collection_exists,
    "object_in_collection": _check_object_in_collection,
    "has_modifier": _check_has_modifier,
    "parent_child": _check_parent_child,
    "material_slots": _check_material_slots,
    "material_assigned": _check_material_assigned,
}


def evaluate_structure(condition):
    """STRUCTURE 条件1件を判定する。

    戻り値: (status, current, message)
      status は engine の PASS / FAIL / NOT_IMPLEMENTED_YET のいずれか。
    """
    # engine との循環 import を避けるため、ステータス文字列はここで定義する
    from . import engine

    check = str(condition.get("check", "")).lower()
    func = _CHECKS.get(check)
    description = condition.get("description", "")
    if func is None:
        return (
            engine.NOT_IMPLEMENTED_YET,
            None,
            f"未対応の STRUCTURE チェックです: {check or '(未指定)'}",
        )
    try:
        current, detail = func(condition)
    except Exception as exc:  # 判定で Blender を落とさない
        return (
            engine.FAIL,
            None,
            f"構造の確認中に問題が発生しました（{exc}）。"
            "シーンの状態を確認してください。",
        )
    if current is None:
        return engine.NOT_IMPLEMENTED_YET, None, detail
    operator = condition.get("operator", ">=")
    expected = condition.get("value", 1)
    if engine.compare(current, operator, expected):
        return (
            engine.PASS,
            current,
            description or f"構造の条件を満たしています（{detail}）。",
        )
    return (
        engine.FAIL,
        current,
        f"未達成: {description or '構造の条件'}"
        f"（{detail} / 必要: {operator} {expected!r}）",
    )
