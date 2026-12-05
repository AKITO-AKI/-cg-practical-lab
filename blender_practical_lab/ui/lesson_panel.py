"""Lesson 一覧と Module 一覧のパネル。

- Lesson の切り替えは自由（いつでも選べる）。
- Module は定義順の逐次解放。前の Module が Clear になるまで次は選べない。
- 各 Module には状態アイコン（Clear / 進行中 / 未着手 / ロック）を表示する。
"""

import bpy
from bpy.types import Panel

from ..core import loader, progress as progress_mod, session as session_mod

_STATUS_ICON = {
    progress_mod.CLEARED: "CHECKMARK",
    progress_mod.IN_PROGRESS: "RIGHTARROW",
    progress_mod.NOT_STARTED: "BLANK1",
}


class PL_PT_LessonPanel(Panel):
    bl_idname = "PL_PT_lesson_panel"
    bl_label = "Lesson / Module"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "PRACTICAL LAB"
    bl_parent_id = "PL_PT_header"
    bl_order = 1

    def draw(self, context):
        layout = self.layout
        session = session_mod.get_session(context)
        progress_data = progress_mod.load_progress()
        lesson_data = session_mod.current_lesson_data(context)
        current_lesson_id = (
            lesson_data.get("lesson_id") if lesson_data else session.lesson_id
        )
        current_module = session_mod.current_module(context)
        current_module_id = current_module.get("id") if current_module else ""

        # --- Lesson 一覧 ---
        layout.label(text="Lesson", icon="BOOKMARKS")
        for entry in loader.catalog_lessons():
            lid = entry.get("id", "")
            row = layout.row(align=True)
            row.enabled = lid != current_lesson_id
            op = row.operator(
                "practical_lab.select_lesson",
                text=f"{lid}  {entry.get('title', '')}",
                icon="DOT",
            )
            op.lesson_id = lid

        if not lesson_data:
            layout.label(text="Lessonデータが読み込めませんでした。", icon="ERROR")
            return

        # --- Module 一覧 ---
        layout.separator()
        cleared, total = loader.lesson_progress_counts(
            lesson_data, progress_data
        )
        layout.label(
            text=f"Module（{cleared} / {total} Clear）", icon="PRESET"
        )
        for module in loader.get_modules(lesson_data):
            module_id = module.get("id", "")
            status = progress_mod.get_module_status(
                progress_data, lesson_data.get("lesson_id"), module_id
            )
            unlocked = loader.is_module_unlocked(
                lesson_data, module_id, progress_data
            )
            row = layout.row(align=True)
            if not unlocked:
                row.label(
                    text=f"{module_id}  {module.get('title', '')}",
                    icon="LOCKED",
                )
                continue
            is_current = module_id == current_module_id
            op = row.operator(
                "practical_lab.select_module",
                text=f"{module_id}  {module.get('title', '')}",
                icon=_STATUS_ICON.get(status, "BLANK1"),
                depress=is_current,
            )
            op.module_id = module_id

        # --- 練習環境（M3: Practice Collection とファイル保護） ---
        layout.separator()
        layout.label(text="練習環境", icon="TOOL_SETTINGS")
        row = layout.row(align=True)
        op = row.operator(
            "practical_lab.start_practice",
            text="練習エリアを作成",
            icon="ADD",
        )
        op.lesson_id = lesson_data.get("lesson_id", "")
        op = row.operator(
            "practical_lab.reset_practice",
            text="リセット",
            icon="LOOP_BACK",
        )
        op.lesson_id = lesson_data.get("lesson_id", "")
        row = layout.row(align=True)
        op = row.operator(
            "practical_lab.save_practice",
            text="練習用に保存（別名）",
            icon="FILE_TICK",
        )
        op.lesson_id = lesson_data.get("lesson_id", "")


classes = (PL_PT_LessonPanel,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
