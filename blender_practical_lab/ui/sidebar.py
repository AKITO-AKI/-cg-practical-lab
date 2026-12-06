"""Nパネル「PRACTICAL LAB」タブのヘッダーパネル。

コース名、全体の進捗（Clear数 / 総Module数と％）、
現在選択中の Lesson / Module 名を表示する。
子パネル（Lesson一覧・Moduleガイド）の親になる。
"""

import bpy
from bpy.types import Panel

from ..core import loader, progress as progress_mod, session as session_mod
from ..core import version as version_mod


class PL_PT_Header(Panel):
    bl_idname = "PL_PT_header"
    bl_label = "CG PRACTICAL LAB"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "PRACTICAL LAB"
    bl_order = 0

    def draw(self, context):
        layout = self.layout
        session = session_mod.get_session(context)
        progress_data = progress_mod.load_progress()

        # 全体進捗（カタログに載っている全 Lesson の合計）
        total_cleared = 0
        total_modules = 0
        for entry in loader.catalog_lessons():
            lesson_data = loader.load_lesson(entry.get("id"))
            cleared, total = loader.lesson_progress_counts(
                lesson_data, progress_data
            )
            total_cleared += cleared
            total_modules += total

        layout.label(
            text=f"CG PRACTICAL LAB {version_mod.VERSION_TEXT}", icon="PRESET"
        )
        if total_modules:
            percent = round(100.0 * total_cleared / total_modules)
            layout.label(
                text=f"進捗: {total_cleared} / {total_modules} Module Clear ({percent}%)",
                icon="FILE_TICK",
            )
        else:
            layout.label(text="進捗: データがありません")

        if session_mod.is_first_run(progress_data):
            # 初回は自動で開始しない。スタート画面へ誘導する。
            layout.label(
                text="まずは下のModuleガイドから始めましょう",
                icon="PLAY",
            )
            return

        lesson_data = session_mod.current_lesson_data(context)
        module = session_mod.current_module(context)
        if lesson_data:
            layout.label(
                text=f"Lesson: {lesson_data.get('lesson_id', '')} "
                f"{lesson_data.get('title', '')}",
                icon="BOOKMARKS",
            )
        if module and session.module_id:
            layout.label(
                text=f"Module: {module.get('id', '')}",
                icon="DOT",
            )


classes = (PL_PT_Header,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
