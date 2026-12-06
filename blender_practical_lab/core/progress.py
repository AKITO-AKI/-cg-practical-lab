"""学習進捗のローカル保存。

保存先（v0.1.2 で移行）:
  ~/Documents/CG_Practical_Lab/progress_blender.json

旧保存先は Blender の CONFIG ユーザーリソース配下
（<Blender設定フォルダ>/<バージョン>/config/cg_practical_lab/
progress.json）だった。この場所は Blender のバージョンごとに
分かれるため、Blender を更新すると進捗が消えたように見える。
After Effects 側と同じ Documents/CG_Practical_Lab/ 配下へ移し、
初回読み込み時に旧保存先（他バージョン分を含む）から自動移行する。
旧ファイルは消さない（旧デスクトップアプリが読める状態を保つ）。

設計方針:
- 状態は NOT_STARTED / IN_PROGRESS / CLEARED の3値。
- 試行回数と Clear 日時を記録する。
- 書き込みは世代バックアップ（.bak1〜.bak3）を取ってから
  一時ファイル経由で原子的に置き換える。
- 本ファイルが壊れていたらバックアップから復旧し、壊れた
  ファイルは .corrupt として退避する（学習を止めない）。
- schema_version を持ち、旧形式（v1）から自動で引き上げる。
"""

import json
import os
from datetime import datetime, timezone

import bpy

NOT_STARTED = "NOT_STARTED"
IN_PROGRESS = "IN_PROGRESS"
CLEARED = "CLEARED"

SCHEMA_VERSION = 2
COURSE_ID = "cg_practical_lab"
HOST_ID = "blender"

_FILE_NAME = "progress_blender.json"
_DIR_NAME = "CG_Practical_Lab"
_LEGACY_FILE_NAME = "progress.json"
_LEGACY_SUB_DIR = "cg_practical_lab"
_BACKUP_COUNT = 3

_STATUS_RANK = {NOT_STARTED: 0, IN_PROGRESS: 1, CLEARED: 2}

_cache = None


# ---------------------------------------------------------------------------
# パスの解決
# ---------------------------------------------------------------------------

def _documents_dir():
    """ユーザーのドキュメントフォルダ（Windows のリダイレクトにも追随）。"""
    if os.name == "nt":
        try:
            import winreg

            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion"
                r"\Explorer\User Shell Folders",
            )
            value, _ = winreg.QueryValueEx(key, "Personal")
            winreg.CloseKey(key)
            expanded = os.path.expandvars(str(value))
            if expanded and os.path.isdir(expanded):
                return expanded
        except Exception:
            pass
    return os.path.join(os.path.expanduser("~"), "Documents")


def progress_dir():
    """進捗の保存先ディレクトリ（Documents/CG_Practical_Lab）。"""
    override = os.environ.get("CG_PRACTICAL_LAB_PROGRESS_DIR")
    if override:
        return override
    return os.path.join(_documents_dir(), _DIR_NAME)


def get_progress_path():
    """進捗 JSON の保存先パスを返す（ディレクトリは必要時に作成）。"""
    directory = progress_dir()
    os.makedirs(directory, exist_ok=True)
    return os.path.join(directory, _FILE_NAME)


def _legacy_current_path():
    base = bpy.utils.user_resource("CONFIG")
    return os.path.join(base, _LEGACY_SUB_DIR, _LEGACY_FILE_NAME)


def legacy_progress_paths():
    """旧保存先の候補（現バージョン＋他バージョンの CONFIG）を返す。"""
    paths = []
    try:
        current = _legacy_current_path()
    except Exception:
        return paths
    paths.append(current)
    # <...>/Blender/<バージョン>/config -> 他バージョンも探す
    try:
        config_dir = os.path.dirname(os.path.dirname(current))
        blender_dir = os.path.dirname(config_dir)
        if os.path.isdir(blender_dir):
            for entry in sorted(os.listdir(blender_dir)):
                candidate = os.path.join(
                    blender_dir, entry, "config",
                    _LEGACY_SUB_DIR, _LEGACY_FILE_NAME,
                )
                if candidate not in paths:
                    paths.append(candidate)
    except Exception:
        pass
    return [p for p in paths if os.path.exists(p)]


# ---------------------------------------------------------------------------
# 読み書きの基礎（bpy 非依存・テスト可能）
# ---------------------------------------------------------------------------

def _empty_progress():
    try:
        blender_version = ".".join(str(v) for v in bpy.app.version)
    except Exception:
        blender_version = ""
    from . import version as version_mod

    return {
        "schema_version": SCHEMA_VERSION,
        "course_id": COURSE_ID,
        "host": HOST_ID,
        "addon_version": version_mod.VERSION_TEXT,
        "app_version": blender_version,
        "lessons": {},
    }


def _read_json(path):
    """JSON を読む。成功したら (True, dict)、失敗したら (False, None)。"""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return False, None
    if not isinstance(data, dict) or not isinstance(data.get("lessons"), dict):
        return False, None
    return True, data


def _normalize(data):
    """読み込んだ進捗を現行スキーマへ引き上げる。"""
    normalized = _empty_progress()
    if isinstance(data, dict):
        lessons = data.get("lessons")
        if isinstance(lessons, dict):
            normalized["lessons"] = lessons
    return normalized


def _entry_rank(entry):
    status = (entry or {}).get("status", NOT_STARTED)
    return _STATUS_RANK.get(status, 0)


def merge_progress(a, b):
    """2つの進捗を統合する（進んでいる方を優先）。

    優先順位: 状態（CLEARED > IN_PROGRESS > NOT_STARTED）→
    試行回数が多い方 → cleared_at が新しい方。
    デスクトップアプリの統合ルールと同じ。
    """
    result = _normalize(a)
    other = _normalize(b)
    for lesson_id, lesson in other.get("lessons", {}).items():
        if not isinstance(lesson, dict):
            continue
        dest_lesson = result["lessons"].setdefault(
            lesson_id, {"status": NOT_STARTED, "modules": {}}
        )
        dest_modules = dest_lesson.setdefault("modules", {})
        for module_id, entry in (lesson.get("modules") or {}).items():
            if not isinstance(entry, dict):
                continue
            existing = dest_modules.get(module_id)
            if existing is None:
                dest_modules[module_id] = dict(entry)
                continue
            rank_new = _entry_rank(entry)
            rank_old = _entry_rank(existing)
            if rank_new != rank_old:
                winner = entry if rank_new > rank_old else existing
            elif int(entry.get("attempts", 0) or 0) != int(
                existing.get("attempts", 0) or 0
            ):
                winner = (
                    entry
                    if int(entry.get("attempts", 0) or 0)
                    > int(existing.get("attempts", 0) or 0)
                    else existing
                )
            else:
                winner = (
                    entry
                    if str(entry.get("cleared_at") or "")
                    > str(existing.get("cleared_at") or "")
                    else existing
                )
            dest_modules[module_id] = dict(winner)
        # Lesson 状態はモジュールから再計算する
        statuses = [
            (m or {}).get("status", NOT_STARTED)
            for m in dest_modules.values()
        ]
        if statuses and all(s == CLEARED for s in statuses):
            dest_lesson["status"] = CLEARED
        elif any(s != NOT_STARTED for s in statuses):
            dest_lesson["status"] = IN_PROGRESS
        else:
            dest_lesson["status"] = NOT_STARTED
    return result


def _backup_paths(path):
    return [f"{path}.bak{i}" for i in range(1, _BACKUP_COUNT + 1)]


def _rotate_backups(path):
    """世代バックアップを1つずつずらす（.bak1 が最新）。"""
    backups = _backup_paths(path)
    for i in range(len(backups) - 1, 0, -1):
        if os.path.exists(backups[i - 1]):
            os.replace(backups[i - 1], backups[i])
    if os.path.exists(path):
        os.replace(path, backups[0])


def _write_progress_file(path, data):
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    _rotate_backups(path)
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, path)


def _recover(path):
    """壊れた本ファイルから復旧する。戻り値: 進捗 dict or None。"""
    # 壊れたファイルを退避してからバックアップを探す
    try:
        os.replace(path, path + ".corrupt")
    except OSError:
        pass
    for backup in _backup_paths(path):
        ok, data = _read_json(backup)
        if ok:
            return _normalize(data)
    return None


def _migrate_from_legacy(path):
    """旧保存先から進捗を移行する。戻り値: 進捗 dict or None。"""
    legacy_paths = legacy_progress_paths()
    if not legacy_paths:
        return None
    merged = None
    for legacy_path in legacy_paths:
        ok, data = _read_json(legacy_path)
        if not ok:
            continue
        merged = data if merged is None else merge_progress(merged, data)
    if merged is None:
        return None
    normalized = _normalize(merged)
    _write_progress_file(path, normalized)
    return normalized


def load_progress():
    """進捗を読み込む（移行・復旧込み）。失敗時は空で開始する。"""
    global _cache
    if _cache is not None:
        return _cache
    path = get_progress_path()
    data = None
    if os.path.exists(path):
        ok, loaded = _read_json(path)
        if ok:
            data = _normalize(loaded)
        else:
            data = _recover(path)
            if data is not None:
                _write_progress_file(path, data)
    if data is None:
        data = _migrate_from_legacy(path)
    if data is None:
        data = _empty_progress()
    _cache = data
    return _cache


def save_progress(data=None):
    """現在の進捗キャッシュをファイルへ書き出す（世代バックアップ付き）。"""
    if data is None:
        data = load_progress()
    _write_progress_file(get_progress_path(), data)


# ---------------------------------------------------------------------------
# 状態の更新
# ---------------------------------------------------------------------------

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
    """進捗をすべて初期化する（Preferences のリセット用）。

    世代バックアップが残るため、誤って押しても復旧できる。
    """
    global _cache
    _cache = _empty_progress()
    save_progress(_cache)
    return _cache
