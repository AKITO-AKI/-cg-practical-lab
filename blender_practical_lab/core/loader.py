"""カリキュラムデータ（Lesson JSON）の読み込み。

設計方針（元設計書 3.2 / 4.1）:
- Lesson / Module 定義は JSON ファイルとして UI や判定ロジックから分離する。
- 本文をコードへハードコードしない。ここではファイルを読むだけにとどめる。
"""

import json
import os

# lessons/ ディレクトリ（パッケージルート直下）
_LESSONS_DIR = os.path.normpath(
    os.path.join(os.path.dirname(__file__), os.pardir, "lessons")
)

_catalog_cache = None
_lesson_cache = {}


def lessons_dir():
    return _LESSONS_DIR


def load_catalog():
    """catalog.json を読み、レッスン一覧（メタ情報）を返す。"""
    global _catalog_cache
    if _catalog_cache is None:
        path = os.path.join(_LESSONS_DIR, "catalog.json")
        with open(path, encoding="utf-8") as f:
            _catalog_cache = json.load(f)
    return _catalog_cache


def catalog_lessons():
    """カタログに登録された Lesson のメタ情報リストを返す。"""
    return load_catalog().get("lessons", [])


def load_lesson(lesson_id):
    """lesson_id に対応する Lesson JSON 全体を返す。見つからなければ None。"""
    if lesson_id in _lesson_cache:
        return _lesson_cache[lesson_id]
    filename = None
    for entry in catalog_lessons():
        if entry.get("id") == lesson_id:
            filename = entry.get("file")
            break
    if not filename:
        return None
    path = os.path.join(_LESSONS_DIR, filename)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    _lesson_cache[lesson_id] = data
    return data


def get_modules(lesson_data):
    """Lesson データ内の Module リストを定義順で返す。"""
    if not lesson_data:
        return []
    return lesson_data.get("modules", [])


def get_module(lesson_data, module_id):
    """Module ID から Module 定義を返す。見つからなければ None。"""
    for module in get_modules(lesson_data):
        if module.get("id") == module_id:
            return module
    return None


def module_index(lesson_data, module_id):
    """Lesson 内での Module の定義順インデックス。見つからなければ -1。"""
    for i, module in enumerate(get_modules(lesson_data)):
        if module.get("id") == module_id:
            return i
    return -1


def is_module_unlocked(lesson_data, module_id, progress_data):
    """Module が開始可能かどうかを返す。

    M1 のルール: Lesson 内の定義順で、直前までの Module がすべて
    CLEARED の場合にのみ次へ進める（Guided の逐次解放）。
    prerequisites が定義されている場合はそちらも要求する。
    """
    from . import progress as progress_mod

    modules = get_modules(lesson_data)
    idx = module_index(lesson_data, module_id)
    if idx < 0:
        return False
    lesson_id = lesson_data.get("lesson_id")
    # 定義順の逐次解放
    for prev in modules[:idx]:
        status = progress_mod.get_module_status(
            progress_data, lesson_id, prev.get("id")
        )
        if status != progress_mod.CLEARED:
            return False
    # prerequisites の明示指定があればそれも満たす
    module = modules[idx]
    for prereq_id in module.get("prerequisites", []):
        # 同一 Lesson 内の前提のみここで判定する（M1 は BL-00 のみ収録）
        if module_index(lesson_data, prereq_id) >= 0:
            status = progress_mod.get_module_status(
                progress_data, lesson_id, prereq_id
            )
            if status != progress_mod.CLEARED:
                return False
    return True


def first_incomplete_module(lesson_data, progress_data):
    """未Clear の最初の Module を返す。全て Clear なら None。"""
    from . import progress as progress_mod

    lesson_id = lesson_data.get("lesson_id") if lesson_data else None
    for module in get_modules(lesson_data):
        status = progress_mod.get_module_status(
            progress_data, lesson_id, module.get("id")
        )
        if status != progress_mod.CLEARED:
            return module
    return None


def lesson_progress_counts(lesson_data, progress_data):
    """(clear数, 総数) を返す。"""
    from . import progress as progress_mod

    lesson_id = lesson_data.get("lesson_id") if lesson_data else None
    modules = get_modules(lesson_data)
    cleared = 0
    for module in modules:
        status = progress_mod.get_module_status(
            progress_data, lesson_id, module.get("id")
        )
        if status == progress_mod.CLEARED:
            cleared += 1
    return cleared, len(modules)
