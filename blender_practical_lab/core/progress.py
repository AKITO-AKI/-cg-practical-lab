"""学習進捗のローカル保存。

設計方針（元設計書 4.5 / 共通仕様）:
- 進捗はユーザーの PC 内（Blender の CONFIG ユーザーリソース配下）に
  JSON で保存する。クラウド・AI 接続は必須にしない。
- 状態は NOT_STARTED / IN_PROGRESS / CLEARED の3値。
- 試行回数と Clear 日時を記録する。
"""

import json
import os
from datetime import datetime, timezone

import bpy

NOT_STARTED = "NOT_STARTED"
IN_PROGRESS = "IN_PROGRESS"
CLEARED = "CLEARED"

SCHEMA_VERSION = 1
COURSE_ID = "cg_practical_lab"
_FILE_NAME = "progress.json"
_SUB_DIR = "cg_practical_lab"

_cache = None


def get_progress_path():
    """進捗 JSON の保存先パスを返す（ディレクトリは必要時に作成）。"""
    base = bpy.utils.user_resource("CONFIG")
    directory = os.path.join(base, _SUB_DIR)
    os.makedirs(directory, exist_ok=True)
    return os.path.join(directory, _FILE_NAME)


def _empty_progress():
    return {
        "schema_version": SCHEMA_VERSION,
        "course_id": COURSE_ID,
        "app_version": ".".join(str(v) for v in bpy.app.version),
        "lessons": {},
    }


def load_progress():
    """進捗を読み込む。ファイルが無い・壊れている場合は空で開始する。"""
    global _cache
    if _cache is not None:
        return _cache
    path = get_progress_path()
    data = _empty_progress()
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict) and "lessons" in loaded:
                data = loaded
        except (json.JSONDecodeError, OSError):
            # 壊れた進捗ファイルで学習を止めない。空から再開する。
            data = _empty_progress()
    _cache = data
    return _cache


def save_progress(data=None):
    """現在の進捗キャッシュをファイルへ書き出す。"""
    if data is None:
        data = load_progress()
    path = get_progress_path()
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, path)


def _lesson_entry(data, lesson_id):
    lessons = data.setdefault("lessons", {})
    return lessons.setdefault(lesson_id, {"status": NOT_STARTED, "modules": {}})


def _module_entry(data, lesson_id, module_id):
    lesson = _lesson_entry(data, lesson_id)
    modules = lesson.setdefault("modules", {})
    return modules.setdefault(
        module_id,
        {
            "status": NOT_STARTED,
            "attempts": 0,
            "cleared_at": None,
            "last_attempt_at": None,
            "manual": False,
        },
    )


def get_module_status(data, lesson_id, module_id):
    """Module の状態を返す（未記録なら NOT_STARTED）。"""
    lesson = (data or {}).get("lessons", {}).get(lesson_id, {})
    module = lesson.get("modules", {}).get(module_id, {})
    return module.get("status", NOT_STARTED)


def set_module_status(data, lesson_id, module_id, status, manual=False):
    """Module の状態を更新し、Lesson 側の状態も追随させて保存する。"""
    entry = _module_entry(data, lesson_id, module_id)
    entry["status"] = status
    if status == CLEARED:
        entry["manual"] = bool(manual)
    lesson = _lesson_entry(data, lesson_id)
    modules = lesson.get("modules", {})
    if modules and all(
        m.get("status") == CLEARED for m in modules.values()
    ) and _all_modules_recorded(lesson_id, modules):
        lesson["status"] = CLEARED
    elif any(m.get("status") != NOT_STARTED for m in modules.values()):
        lesson["status"] = IN_PROGRESS
    save_progress(data)


def _all_modules_recorded(lesson_id, modules):
    """カタログ上の全 Module が記録済みかどうか（Lesson 完了判定の補助）。"""
    from . import loader

    lesson_data = loader.load_lesson(lesson_id)
    if not lesson_data:
        return False
    return all(
        m.get("id") in modules for m in loader.get_modules(lesson_data)
    )


def record_attempt(data, lesson_id, module_id, cleared, manual=False):
    """「確認する」1回分の試行を記録する。cleared=True なら Clear を確定。"""
    entry = _module_entry(data, lesson_id, module_id)
    now = datetime.now(timezone.utc).isoformat()
    entry["attempts"] = int(entry.get("attempts", 0)) + 1
    entry["last_attempt_at"] = now
    if cleared:
        entry["status"] = CLEARED
        entry["cleared_at"] = now
        entry["manual"] = bool(manual)
    elif entry.get("status") != CLEARED:
        entry["status"] = IN_PROGRESS
    # Lesson 状態の追随
    lesson = _lesson_entry(data, lesson_id)
    modules = lesson.get("modules", {})
    if modules and _all_modules_recorded(lesson_id, modules) and all(
        m.get("status") == CLEARED for m in modules.values()
    ):
        lesson["status"] = CLEARED
    elif any(m.get("status") != NOT_STARTED for m in modules.values()):
        if lesson.get("status") != CLEARED:
            lesson["status"] = IN_PROGRESS
    save_progress(data)


def reset_all():
    """進捗をすべて初期化する（Preferences のリセット用）。"""
    global _cache
    _cache = _empty_progress()
    save_progress(_cache)
    return _cache
