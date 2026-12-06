"""アドオン設定（Preferences）。

- 進捗ファイルの保存先パスを表示する
- 進捗リセット用 Operator を提供する
"""

import os

import bpy
from bpy.types import AddonPreferences, Operator

from .core import locale_check as locale_mod
from .core import progress as progress_mod
from .core import version as version_mod


class PL_OT_ResetProgress(Operator):
    """進捗をすべてリセットする（確認ダイアログ付き）。"""

    bl_idname = "practical_lab.reset_progress"
    bl_label = "進捗をリセット"
    bl_options = {"REGISTER"}

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        progress_mod.reset_all()
        # セッション表示も初期化する
        session = getattr(context.window_manager, "pl_session", None)
        if session is not None:
            session.lesson_id = ""
            session.module_id = ""
            session.step_index = 0
            session.hint_level = 0
            session.last_result_status = "NONE"
            session.last_result_text = ""
            session.manual_pending = False
        self.report({"INFO"}, "CG PRACTICAL LAB の進捗をリセットしました。")
        return {"FINISHED"}


class PL_AddonPreferences(AddonPreferences):
    bl_idname = __package__

    def draw(self, context):
        layout = self.layout
        layout.label(
            text=f"CG PRACTICAL LAB {version_mod.VERSION_TEXT}",
            icon="PRESET",
        )
        layout.label(
            text=f"対象 Blender: {version_mod.BLENDER_MIN_TEXT} 以降"
        )
        try:
            view = context.preferences.view
            translations = getattr(bpy.app, "translations", None)
            locale = (
                str(getattr(translations, "locale", "") or "")
                if translations is not None
                else ""
            )
            assessment = locale_mod.assess_locale(
                locale_mod.view_preferences_dict(view, locale)
            )
            layout.label(
                text=f"UI言語: {assessment['language']}"
                f"（新規データ名の翻訳: "
                f"{'ON' if assessment['translate_new_dataname'] else 'OFF'}）"
            )
            layout.label(
                text="判定はオブジェクト名ではなく種類で見るため、"
                "日本語UIでもそのまま進められます。"
            )
        except Exception:
            pass
        try:
            path = progress_mod.get_progress_path()
        except Exception:
            path = "(取得できませんでした)"
        layout.label(text="進捗ファイルの保存先:")
        layout.label(text=path, icon="FILE_TICK")
        layout.label(
            text="進捗はこのPC内にのみ保存されます（ネット接続は不要です）。"
        )
        try:
            if progress_mod.legacy_progress_paths():
                layout.label(
                    text="旧保存先（Blender設定フォルダ）の進捗は、"
                    "初回読み込み時に自動で移行されます。",
                    icon="INFO",
                )
        except Exception:
            pass
        row = layout.row()
        row.operator(
            "practical_lab.reset_progress",
            text="進捗をリセット",
            icon="TRASH",
        )
        row.operator(
            "wm.path_open",
            text="保存先フォルダを開く",
            icon="FOLDER_REDIRECT",
        ).filepath = os.path.dirname(path)


classes = (PL_OT_ResetProgress, PL_AddonPreferences)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
