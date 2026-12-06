# validators.custom パッケージ: Lesson 専用 Validator のレジストリ
#
# 設計方針（元設計書 3.1）:
#   「実際の判定器は Lesson ごとに専用 Validator を持ち、単純な JSON
#    プロパティ比較だけで無理に表現しないこと」
#
# Lesson JSON の clear_conditions からは次の形式で呼び出す:
#   {"type": "CUSTOM", "validator": "active_object_is",
#    "params": {"object_type": "MESH", "primitive": "cube",
#               "name": "Cube", "require_selected": true},
#    "description": "学習者向けの説明文"}
# 対象の特定は名前ではなく型・形状・タグで行う（core/identity.py）。
# 旧形式 active_object_named（名前指定）も互換のため残す。
#
# Validator 関数の規約:
#   引数: condition（条件 dict 全体。パラメータは condition["params"]）
#   戻り値: (passed, message, current)
#     passed が True  -> PASS
#     passed が False -> FAIL
#     passed が None  -> NOT_IMPLEMENTED_YET（この環境では判定できない）
#   例外を投げてはいけない（エンジン側でも捕捉するが、原則として
#   判定できない場合は None を返すこと）。

import importlib

# validator 名 -> (モジュール名, 関数名)
_REGISTRY = {
    "active_object_is": ("ui_state", "active_object_is"),
    "active_object_named": ("ui_state", "active_object_named"),
    "area_type_present": ("ui_state", "area_type_present"),
    "selection_history_includes": ("ui_state", "selection_history_includes"),
    "check_button_pressed": ("ui_state", "check_button_pressed"),
    "workspace_is": ("ui_state", "workspace_is"),
    "observed_transition": ("ui_state", "observed_transition"),
    "blender_version_at_least": ("ui_state", "blender_version_at_least"),
}


def available_validators():
    """登録済み Validator 名の一覧を返す。"""
    return sorted(_REGISTRY.keys())


def get_validator(name):
    """validator 名から関数を返す。未登録なら None。"""
    entry = _REGISTRY.get(name)
    if entry is None:
        return None
    module_name, func_name = entry
    module = importlib.import_module(f".{module_name}", __package__)
    return getattr(module, func_name, None)
