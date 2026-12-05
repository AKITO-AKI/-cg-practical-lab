"""セッション状態（現在選択中の Lesson / Module、手順位置、判定結果）。

Blender の WindowManager に PropertyGroup として保持する。
進捗そのものは progress.py がファイルに保存し、こちらは一時的な表示状態のみ。
"""

import json

import bpy
from bpy.props import BoolProperty, IntProperty, StringProperty
from bpy.types import PropertyGroup

from . import loader, progress as progress_mod


class PL_SessionState(PropertyGroup):
    lesson_id: StringProperty(name="Lesson ID", default="")
    module_id: StringProperty(name="Module ID", default="")
    step_index: IntProperty(name="現在の手順", default=0, min=0)
    hint_level: IntProperty(name="ヒント表示段階", default=0, min=0, max=2)
    # NONE / PASS / FAIL / MANUAL_PENDING / NOT_IMPLEMENTED
    last_result_status: StringProperty(name="直近の判定結果", default="NONE")
    last_result_text: StringProperty(name="直近の判定メッセージ", default="")
    manual_pending: BoolProperty(name="手動確認待ち", default=False)
    # 3Dビューポート隅のバナー（現在の手順・場所の常時表示）の ON/OFF
    banner_enabled: BoolProperty(
        name="ビューポートバナーを表示", default=True
    )
    # 直近の「確認する」で判定した Module ID と、条件別の結果
    # （engine の status 文字列のリストを JSON 化したもの）。
    # 達成条件リストの行ごとマーカー表示に使う。
    last_result_module_id: StringProperty(
        name="直近の判定対象Module", default=""
    )
    last_condition_results: StringProperty(
        name="直近の条件別判定結果(JSON)", default=""
    )


def get_session(context):
    return context.window_manager.pl_session


def current_lesson_data(context):
    session = get_session(context)
    if session.lesson_id:
        data = loader.load_lesson(session.lesson_id)
        if data:
            return data
    # 未選択ならカタログの先頭 Lesson を返す（表示用フォールバック）
    entries = loader.catalog_lessons()
    if entries:
        return loader.load_lesson(entries[0].get("id"))
    return None


def current_module(context):
    session = get_session(context)
    lesson_data = current_lesson_data(context)
    if not lesson_data:
        return None
    if session.module_id:
        module = loader.get_module(lesson_data, session.module_id)
        if module:
            return module
    progress_data = progress_mod.load_progress()
    return loader.first_incomplete_module(lesson_data, progress_data)


def select_lesson(context, lesson_id):
    """Lesson を切り替え、その Lesson の最初の未Clear Module を選択する。"""
    session = get_session(context)
    lesson_data = loader.load_lesson(lesson_id)
    if not lesson_data:
        return False
    session.lesson_id = lesson_id
    progress_data = progress_mod.load_progress()
    module = loader.first_incomplete_module(lesson_data, progress_data)
    if module is None:
        modules = loader.get_modules(lesson_data)
        module = modules[0] if modules else None
    if module:
        _apply_module_selection(context, lesson_data, module)
    return True


def select_module(context, lesson_data, module_id):
    """Module を選択し、進行中として記録する（Guided の開始点）。"""
    module = loader.get_module(lesson_data, module_id)
    if not module:
        return False
    _apply_module_selection(context, lesson_data, module)
    return True


def _apply_module_selection(context, lesson_data, module):
    session = get_session(context)
    session.lesson_id = lesson_data.get("lesson_id", session.lesson_id)
    session.module_id = module.get("id", "")
    session.step_index = 0
    session.hint_level = 0
    session.last_result_status = "NONE"
    session.last_result_text = ""
    session.manual_pending = False
    clear_condition_results(session)
    # 開始した Module は「進行中」として記録する
    progress_data = progress_mod.load_progress()
    status = progress_mod.get_module_status(
        progress_data, session.lesson_id, session.module_id
    )
    if status == progress_mod.NOT_STARTED:
        progress_mod.set_module_status(
            progress_data,
            session.lesson_id,
            session.module_id,
            progress_mod.IN_PROGRESS,
        )


def reset_result(session):
    session.last_result_status = "NONE"
    session.last_result_text = ""
    session.manual_pending = False
    clear_condition_results(session)


# ---------------------------------------------------------------------------
# 条件別の判定結果（達成条件リストのマーカー表示用）
# ---------------------------------------------------------------------------

# マーカー種別: PASS=合格 / FAIL=未達成 / MANUAL=要確認 / UNCHECKED=未確認
CONDITION_PASS = "PASS"
CONDITION_FAIL = "FAIL"
CONDITION_MANUAL = "MANUAL"
CONDITION_UNCHECKED = "UNCHECKED"


def set_condition_results(session, module_id, result):
    """「確認する」の結果（条件別 status のリスト）をセッションへ保存する。"""
    statuses = [
        str(item.get("status", "")) for item in result.get("items", [])
    ]
    session.last_result_module_id = module_id or ""
    session.last_condition_results = json.dumps(statuses)


def get_condition_results(session):
    """保存済みの条件別 status リストを返す。なければ空リスト。"""
    raw = getattr(session, "last_condition_results", "") or ""
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except (ValueError, TypeError):
        return []
    if not isinstance(parsed, list):
        return []
    return [str(s) for s in parsed]


def clear_condition_results(session):
    session.last_result_module_id = ""
    session.last_condition_results = ""


def condition_display_state(session, module, module_status, index, condition):
    """達成条件1件のマーカー種別を返す。

    優先順位:
    1. Module が Clear 済みなら全条件が合格（PASS）。
    2. 直近の「確認する」の結果がこの Module のものであれば、
       条件別の結果（PASS / FAIL / MANUAL_PENDING / NOT_IMPLEMENTED_YET）を
       マーカー種別へ変換する。
    3. 未チェックの場合は条件タイプで決める。MANUAL / VISUAL は
       常に本人確認が必要なので要確認（MANUAL）、自動判定タイプは
       未確認（UNCHECKED）。
    """
    if module_status == progress_mod.CLEARED:
        return CONDITION_PASS
    stored = get_condition_results(session)
    if (
        getattr(session, "last_result_module_id", "") == module.get("id")
        and 0 <= index < len(stored)
    ):
        status = stored[index]
        if status == "PASS":
            return CONDITION_PASS
        if status == "FAIL":
            return CONDITION_FAIL
        # MANUAL_PENDING / NOT_IMPLEMENTED_YET は本人確認で判断する
        return CONDITION_MANUAL
    ctype = str(condition.get("type", "")).upper()
    if ctype in ("MANUAL", "VISUAL"):
        return CONDITION_MANUAL
    return CONDITION_UNCHECKED


classes = (PL_SessionState,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.WindowManager.pl_session = bpy.props.PointerProperty(
        type=PL_SessionState
    )


def unregister():
    del bpy.types.WindowManager.pl_session
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
