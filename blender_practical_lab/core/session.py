"""セッション状態（現在選択中の Lesson / Module、手順位置、判定結果）。

Blender の WindowManager に PropertyGroup として保持する。
進捗そのものは progress.py がファイルに保存し、こちらは一時的な表示状態のみ。
"""

import json

import bpy
from bpy.props import BoolProperty, IntProperty, StringProperty
from bpy.types import PropertyGroup

from . import identity, loader, progress as progress_mod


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
    # 手順単位の完了ラッチ（自動検知 or 「次の手順へ」で付く）。
    # done_module_id が現在の Module と一致するときだけ有効。
    done_steps: StringProperty(name="完了した手順(JSON)", default="")
    done_module_id: StringProperty(name="完了手順の対象Module", default="")
    # この Module の実施中に一度でも選択したオブジェクトの記述子
    # （BL-00-01 の「実際に選択した」判定に使う。名前ではなく
    # 型・形状・タグで照合するため記述子で保持する）。
    # history_module_id で対象を区別する。
    selection_history: StringProperty(name="選択履歴(JSON)", default="")
    history_module_id: StringProperty(name="選択履歴の対象Module", default="")
    # この Module の実施中に観測した状態値の履歴（キーごとに値の列）。
    # 「切り替えて戻す」系の条件（observed_transition）が、初期状態で
    # 既に満たされているだけなのか、実際に操作したのかを区別する。
    # observed_module_id で対象を区別する。
    observed_states: StringProperty(name="観測状態履歴(JSON)", default="")
    observed_module_id: StringProperty(name="観測履歴の対象Module", default="")
    # 「確認する」を押した Module ID（押す体験そのものの判定に使う）
    check_pressed_for: StringProperty(name="確認ボタンを押したModule", default="")
    # ガイドパネルの「詳しく」（目標・解説・ヒント・注意事項）の展開状態
    show_details: BoolProperty(name="詳しくを表示", default=False)
    # UI言語の案内（日本語UI等）を閉じたかどうか（セッション内のみ）
    locale_notice_dismissed: BoolProperty(
        name="UI言語の案内を閉じた", default=False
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
    reset_module_state(session)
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
# 初回スタート画面の表示条件
# ---------------------------------------------------------------------------

def is_first_run(progress_data):
    """進捗が一切無い初回かどうか（スタート画面を出す条件）。

    どの Module も「進行中 / Clear」になっておらず、試行記録も無い
    場合に True。Module を1つでも開始すれば False になる。
    """
    lessons = (progress_data or {}).get("lessons", {}) or {}
    for lesson in lessons.values():
        modules = (lesson or {}).get("modules", {}) or {}
        for module in modules.values():
            if (module or {}).get("status") in (
                progress_mod.IN_PROGRESS,
                progress_mod.CLEARED,
            ):
                return False
            try:
                if int((module or {}).get("attempts", 0) or 0) > 0:
                    return False
            except (TypeError, ValueError):
                continue
    return True


def first_module_ref():
    """カタログ先頭 Lesson の先頭 Module を (lesson_data, module) で返す。"""
    entries = loader.catalog_lessons()
    if not entries:
        return None, None
    lesson_data = loader.load_lesson(entries[0].get("id"))
    if not lesson_data:
        return None, None
    modules = loader.get_modules(lesson_data)
    if not modules:
        return lesson_data, None
    return lesson_data, modules[0]


# ---------------------------------------------------------------------------
# 手順完了ラッチと選択履歴（自動検知・BL-00-01 判定用）
# ---------------------------------------------------------------------------

def _load_json_list(raw):
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except (ValueError, TypeError):
        return []
    if not isinstance(parsed, list):
        return []
    return parsed


def reset_module_state(session):
    """Module 単位の一時状態（完了手順・選択履歴・確認ボタン記録）を消す。"""
    try:
        session.done_steps = ""
        session.done_module_id = ""
        session.selection_history = ""
        session.history_module_id = ""
        session.check_pressed_for = ""
        session.observed_states = ""
        session.observed_module_id = ""
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 観測状態履歴（「切り替えて戻す」系条件の遷移検知用）
# ---------------------------------------------------------------------------

_OBSERVED_CAP = 16


def _load_observed(session, module_id):
    if getattr(session, "observed_module_id", "") != module_id:
        return {}
    try:
        parsed = json.loads(getattr(session, "observed_states", "") or "{}")
    except Exception:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def get_observed(session, module_id, key):
    """この Module の実施中に観測した key の値列を返す（古い順）。"""
    values = _load_observed(session, module_id).get(key)
    return list(values) if isinstance(values, list) else []


def record_observed(session, module_id, key, value):
    """観測値を履歴へ追加する（直前と同値なら追加しない）。変化があれば True。"""
    if not module_id or not key or value is None:
        return False
    data = _load_observed(session, module_id)
    values = data.get(key)
    if not isinstance(values, list):
        values = []
    if values and values[-1] == value:
        return False
    values.append(value)
    if len(values) > _OBSERVED_CAP:
        # 先頭（初期状態）と直近を残す
        values = values[:1] + values[-(_OBSERVED_CAP - 1):]
    data[key] = values
    try:
        session.observed_module_id = module_id
        session.observed_states = json.dumps(data)
    except Exception:
        return False
    return True


def get_done_steps(session, module_id):
    """完了ラッチ済みの手順インデックス集合を返す（別 Module の分は空）。"""
    if not module_id:
        return set()
    if getattr(session, "done_module_id", "") != module_id:
        return set()
    result = set()
    for value in _load_json_list(getattr(session, "done_steps", "")):
        try:
            result.add(int(value))
        except (TypeError, ValueError):
            continue
    return result


def mark_step_done(session, module_id, step_index):
    """手順を完了としてラッチする。新しく付いた場合に True。"""
    if not module_id:
        return False
    done = get_done_steps(session, module_id)
    if int(step_index) in done:
        return False
    done.add(int(step_index))
    try:
        session.done_module_id = module_id
        session.done_steps = json.dumps(sorted(done))
    except Exception:
        return False
    return True


def _normalize_history_entry(entry):
    """履歴エントリを記述子へ正規化する（旧形式の名前文字列も可）。"""
    if isinstance(entry, dict):
        return {
            "name": str(entry.get("name") or ""),
            "type": str(entry.get("type") or ""),
            "light_type": entry.get("light_type"),
            "verts": entry.get("verts"),
            "faces": entry.get("faces"),
            "primitive": entry.get("primitive"),
            "tag": entry.get("tag"),
        }
    if entry:
        return {"name": str(entry), "type": ""}
    return None


def _history_key(entry):
    return (
        str(entry.get("name") or ""),
        str(entry.get("type") or ""),
        str(entry.get("tag") or ""),
    )


def get_selection_history(session, module_id=None):
    """この Module の実施中に選択したオブジェクトの記述子リストを返す。

    module_id を指定し、履歴の対象 Module と一致しない場合は空リスト。
    """
    if module_id is not None:
        if getattr(session, "history_module_id", "") != module_id:
            return []
    result = []
    for entry in _load_json_list(getattr(session, "selection_history", "")):
        normalized = _normalize_history_entry(entry)
        if normalized and normalized.get("name"):
            result.append(normalized)
    return result


def add_selection_history(session, module_id, entries):
    """選択履歴へ記述子（または名前）を追加する。変化があった場合に True。"""
    if not module_id or not entries:
        return False
    history = get_selection_history(session, module_id)
    keys = {_history_key(e) for e in history}
    changed = False
    for entry in entries:
        normalized = _normalize_history_entry(entry)
        if not normalized or not normalized.get("name"):
            continue
        if _history_key(normalized) not in keys:
            history.append(normalized)
            keys.add(_history_key(normalized))
            changed = True
    if changed:
        try:
            session.history_module_id = module_id
            session.selection_history = json.dumps(history)
        except Exception:
            return False
    return changed


def history_satisfies(session, module_id, required, candidates=None):
    """選択履歴が required（仕様または既定名）をすべて満たすかどうか。

    照合は identity.spec_matches（型・形状・タグ）で行う。
    candidates には現在の全オブジェクト記述子を渡すと
    「候補が1つだけ」の規則も効く。
    """
    history = get_selection_history(session, module_id)
    pool = list(history) + list(candidates or ())
    for item in required or []:
        if isinstance(item, dict):
            spec = identity.normalize_spec(item)
        elif item:
            spec = identity.spec_from_name(str(item))
        else:
            continue
        if not any(
            identity.spec_matches(spec, entry, candidates=pool)
            for entry in history
        ):
            return False
    return True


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


def _live_session_pass(session, module, condition):
    """セッション状態から即座に合格と分かる条件かどうか。

    「実際に選択した」（selection_history_includes）と「確認するを押した」
    （check_button_pressed）は単調なラッチなので、確認ボタンを押す前でも
    達成した瞬間に合格マーカーを出してよい（BL-00-01 の即時フィードバック）。
    """
    if str(condition.get("type", "")).upper() != "CUSTOM":
        return False
    validator = str(condition.get("validator", ""))
    module_id = module.get("id") if isinstance(module, dict) else ""
    if validator == "selection_history_includes":
        params = condition.get("params", {}) or {}
        specs = identity.specs_from_params(params)
        return bool(specs) and history_satisfies(session, module_id, specs)
    if validator == "check_button_pressed":
        return bool(module_id) and (
            getattr(session, "check_pressed_for", "") == module_id
        )
    if validator == "observed_transition":
        # 観測履歴の末尾＝直近の現在値。遷移が観測された時点で
        # 即時合格マーカーを出してよい（単調なラッチ）。
        params = condition.get("params", {}) or {}
        key = str(params.get("key") or "")
        if not key or not module_id:
            return False
        values = get_observed(session, module_id, key)
        passed, _reason = identity.transition_satisfied(key, values, params)
        return bool(passed)
    return False


def condition_display_state(session, module, module_status, index, condition):
    """達成条件1件のマーカー種別を返す。

    優先順位:
    1. Module が Clear 済みなら全条件が合格（PASS）。
    2. セッションのラッチで即時合格と分かる条件（選択履歴・確認ボタン）は
       保存済み結果より優先して合格（PASS）。
    3. 直近の「確認する」の結果がこの Module のものであれば、
       条件別の結果（PASS / FAIL / MANUAL_PENDING / NOT_IMPLEMENTED_YET）を
       マーカー種別へ変換する。
    4. 未チェックの場合は条件タイプで決める。MANUAL / VISUAL は
       常に本人確認が必要なので要確認（MANUAL）、自動判定タイプは
       未確認（UNCHECKED）。
    """
    if module_status == progress_mod.CLEARED:
        return CONDITION_PASS
    if _live_session_pass(session, module, condition):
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
