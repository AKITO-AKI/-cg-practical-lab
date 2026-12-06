"""STRUCTURE（構造）判定。

設計方針（元設計書 3.5 / 4.4 / Batch 04 共通原則 / v0.1.2 名前非依存化）:
- 判定はデータブロックを直接検査する。UI の見た目では判定しない。
- Object の特定は名前ではなく型・形状・タグ・コレクション所属で
  行う（core/identity.py）。日本語 UI で名前が「立方体」になっても
  判定が通る。
- name_pattern は「学習者が自分で付けた名前」（例: MOD_ で始まる
  部品名）の検査にだけ使う。既定オブジェクトの特定には使わない。
- トポロジーの良し悪しのような美的・意図的な判断は自動採点しない
  （それらは VISUAL → 本人確認へ回す）。

条件の書式（Module JSON の clear_conditions、type は "STRUCTURE"）:

  {"type": "STRUCTURE", "check": "object_exists",
   "object_type": "MESH", "primitive": "cube",
   "operator": ">=", "value": 1,
   "description": "学習者向けの説明文"}

絞り込みキー（各 check で共通に使えるもの）:
  object_type / primitive / light_type / tag : 型・形状・タグで特定
  in_practice : true なら練習コレクション内だけを数える
  name_pattern: 学習者が付けた名前の正規表現（re.search）
  object      : 識別仕様 dict（identity.normalize_spec 形式）

check の種類:
  object_exists       : 条件に合う Object の数を数える
  collection_exists   : Collection の数を数える（名前または
                        練習コレクションのマーカーで特定）
  object_in_collection: 指定 Collection（子 Collection 含む）に属する
                        Object の数を数える
  has_modifier        : 指定 Modifier を持つ Object の数を数える
                        （modifier_type 必須）
  parent_child        : 親が条件に合う子 Object の数を数える
                        （child_type / child_primitive / child_pattern /
                          parent_type / parent_primitive / parent_pattern）
  material_slots      : 対象 Object の割り当て済み Material Slot 数の合計
                        （Material 未割当の空スロットは数えない）
  material_assigned   : 指定 Material を Slot に持つ Object の数
                        （material_name または material_tag）

operator / value は engine.compare で比較する（既定は ">=" / 1）。
"""

import re

import bpy

from ..core import identity

_PRACTICE_PREFIX = "PL_Practice_"
_PRACTICE_MARKER = "pl_practice_lesson"


def _name_matches(obj, pattern):
    if not pattern:
        return True
    try:
        return re.search(pattern, obj.name) is not None
    except re.error:
        return False


def _iter_objects():
    return list(bpy.data.objects)


def _descriptors(objects):
    return identity.descriptors_from_objects(
        objects, list(getattr(bpy.data, "collections", []) or [])
    )


def _spec_from_condition(condition, prefix=""):
    """条件から識別仕様を作る。絞り込みが無ければ None。"""
    raw = condition.get(prefix + "object") if prefix else condition.get("object")
    if isinstance(raw, dict):
        return identity.normalize_spec(raw)
    spec = {}
    for key in ("object_type", "primitive", "light_type", "tag"):
        value = condition.get(prefix + key)
        if value:
            spec[key] = value
    if not spec:
        return None
    return identity.normalize_spec(spec)


def _filter_objects(objects, condition, prefix=""):
    """条件の絞り込み（型・形状・タグ・所属・名前）で Object を絞る。"""
    descriptors = _descriptors(objects)
    spec = _spec_from_condition(condition, prefix)
    name_pattern = condition.get(prefix + "name_pattern")
    if prefix == "child_":
        name_pattern = condition.get("child_pattern")
    in_practice = condition.get(prefix + "in_practice")
    result = []
    for obj, desc in zip(objects, descriptors):
        if spec is not None and not identity.spec_matches(
            spec, desc, candidates=descriptors
        ):
            continue
        if in_practice and not desc.get("in_practice"):
            continue
        if name_pattern and not _name_matches(obj, name_pattern):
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


def _collection_marker(collection):
    getter = getattr(collection, "get", None)
    if callable(getter):
        try:
            return getter(_PRACTICE_MARKER)
        except Exception:
            return None
    return None


def _find_collections(condition):
    """条件に合う Collection を返す。

    特定方法（優先順）:
    1. collection_lesson: 練習コレクションのマーカー（カスタム
       プロパティ pl_practice_lesson）の値で特定する。
    2. collection: 名前の一致。PL_Practice_<Lesson ID> 形式の場合は
       マーカー一致でも特定する（名前が変わっても追える）。
    """
    collections = list(bpy.data.collections)
    lesson = condition.get("collection_lesson")
    if lesson:
        found = [c for c in collections if _collection_marker(c) == lesson]
        if found:
            return found
    name = condition.get("collection", "")
    if not name:
        return []
    found = [c for c in collections if c.name == name]
    if name.startswith(_PRACTICE_PREFIX):
        lesson_from_name = name[len(_PRACTICE_PREFIX):]
        for col in collections:
            if col not in found and _collection_marker(col) == lesson_from_name:
                found.append(col)
    return found


def _collection_label(condition):
    lesson = condition.get("collection_lesson")
    if lesson:
        return f"練習エリア（{_PRACTICE_PREFIX}{lesson}）"
    return f"Collection「{condition.get('collection', '')}」"


# ---------------------------------------------------------------------------
# 個別チェック（戻り値: (数値 or None, 補足メッセージ)）
# ---------------------------------------------------------------------------

def _check_object_exists(condition):
    objs = _filter_objects(_iter_objects(), condition)
    return len(objs), f"該当オブジェクト数: {len(objs)}"


def _check_collection_exists(condition):
    cols = _find_collections(condition)
    return len(cols), f"{_collection_label(condition)}の数: {len(cols)}"


def _check_object_in_collection(condition):
    cols = _find_collections(condition)
    label = _collection_label(condition)
    if not cols:
        return 0, f"{label}が見つかりません"
    objs = []
    for col in cols:
        objs.extend(_collection_objects_recursive(col))
    # 同一 Object の重複を除く
    uniq = {id(o): o for o in objs}
    filtered = _filter_objects(list(uniq.values()), condition)
    return len(filtered), f"{label}内の該当オブジェクト数: {len(filtered)}"


def _check_has_modifier(condition):
    modifier_type = condition.get("modifier_type", "")
    objs = _filter_objects(_iter_objects(), condition)
    count = 0
    for obj in objs:
        modifiers = getattr(obj, "modifiers", []) or []
        if any(getattr(m, "type", None) == modifier_type for m in modifiers):
            count += 1
    return count, f"{modifier_type} を持つオブジェクト数: {count}"


def _check_parent_child(condition):
    child_pattern = condition.get("child_pattern")
    parent_pattern = condition.get("parent_pattern")
    child_spec = _spec_from_condition(condition, "child_")
    parent_spec = _spec_from_condition(condition, "parent_")
    descriptors = _descriptors(_iter_objects())
    by_id = {}
    for obj, desc in zip(_iter_objects(), descriptors):
        by_id[id(obj)] = desc
    count = 0
    for obj in _iter_objects():
        parent = getattr(obj, "parent", None)
        if parent is None:
            continue
        if child_pattern and not _name_matches(obj, child_pattern):
            continue
        if parent_pattern and not _name_matches(parent, parent_pattern):
            continue
        if child_spec is not None:
            desc = by_id.get(id(obj), {"name": getattr(obj, "name", "")})
            if not identity.spec_matches(
                child_spec, desc, candidates=descriptors
            ):
                continue
        if parent_spec is not None:
            desc = by_id.get(
                id(parent), {"name": getattr(parent, "name", "")}
            )
            if not identity.spec_matches(
                parent_spec, desc, candidates=descriptors
            ):
                continue
        count += 1
    return count, f"条件に合う親子関係の数: {count}"


def _check_material_slots(condition):
    objs = _filter_objects(_iter_objects(), condition)
    total = 0
    for obj in objs:
        slots = getattr(obj, "material_slots", []) or []
        # 空スロット（Material 未割当）は「割り当てた」ことにならないため
        # 数えない。スロットを増やすだけでは合格しない（BL-32-05）。
        total += sum(
            1 for slot in slots
            if getattr(slot, "material", None) is not None)
    return total, f"割り当て済み Material Slot 数の合計: {total}"


def _material_matches(material, condition):
    """Material が条件（タグ／名前）に合うか。

    名前は学習者が付けた名前の一致を基本とし、既定名（Material 等）は
    日本語表記（マテリアル）も一致扱いにする。
    """
    tag = condition.get("material_tag")
    if tag:
        getter = getattr(material, "get", None)
        if callable(getter):
            try:
                if getter("pl_tag") == tag:
                    return True
            except Exception:
                pass
    material_name = condition.get("material_name", "")
    if not material_name:
        return bool(tag)
    actual = str(getattr(material, "name", "") or "")
    if actual == material_name:
        return True
    return identity.name_alias_match(actual, identity.base_name(material_name))


def _check_material_assigned(condition):
    objs = _filter_objects(_iter_objects(), condition)
    count = 0
    for obj in objs:
        slots = getattr(obj, "material_slots", []) or []
        for slot in slots:
            material = getattr(slot, "material", None)
            if material is not None and _material_matches(material, condition):
                count += 1
                break
    label = condition.get("material_name") or condition.get("material_tag") or ""
    return count, f"Material「{label}」を持つオブジェクト数: {count}"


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
