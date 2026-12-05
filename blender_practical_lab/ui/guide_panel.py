"""現在の Module のガイドパネル（Guided 表示）。

表示順（元設計書 4.6 の必須項目に準拠）:
  Module ID・タイトル → 状態 → 目標 → 解説 → 操作手順 → ヒント
  → Clear条件 → 確認結果 → ボタン（確認する / やり直す / 次のModule）

Guided 形式: 操作手順は1つずつ表示し、学習者が実操作してから次へ進む。
操作直後に自動で次へは進めない（判定は「確認する」を押したときだけ）。
"""

import textwrap

import bpy
from bpy.types import Panel

from ..core import loader, progress as progress_mod, session as session_mod

_WRAP_WIDTH = 34


def draw_wrapped(layout, text, icon=None):
    """長い日本語テキストをパネル幅に合わせて折り返して表示する。"""
    first = True
    for paragraph in str(text).split("\n"):
        lines = textwrap.wrap(paragraph, width=_WRAP_WIDTH) or [""]
        for line in lines:
            if first and icon:
                layout.label(text=line, icon=icon)
            else:
                layout.label(text=line)
            first = False


def _condition_label(condition):
    """Clear条件を学習者向けの短い表記にする。"""
    description = condition.get("description")
    if description:
        return description
    ctype = condition.get("type", "")
    if ctype == "MANUAL":
        return "本人確認"
    return (
        f"{ctype}: {condition.get('target', '')}."
        f"{condition.get('property', '')} "
        f"{condition.get('operator', '')} {condition.get('value', '')}"
    )


class PL_PT_GuidePanel(Panel):
    bl_idname = "PL_PT_guide_panel"
    bl_label = "Moduleガイド"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "PRACTICAL LAB"
    bl_parent_id = "PL_PT_header"
    bl_order = 2

    def draw(self, context):
        layout = self.layout
        session = session_mod.get_session(context)
        progress_data = progress_mod.load_progress()
        lesson_data = session_mod.current_lesson_data(context)
        module = session_mod.current_module(context)

        if not lesson_data or not module:
            layout.label(text="Moduleが選択されていません。", icon="INFO")
            layout.label(text="上のパネルからModuleを選んでください。")
            return

        lesson_id = lesson_data.get("lesson_id")
        module_id = module.get("id", "")
        status = progress_mod.get_module_status(
            progress_data, lesson_id, module_id
        )

        # --- タイトルと状態 ---
        layout.label(text=f"{module_id}", icon="PRESET")
        draw_wrapped(layout, module.get("title", ""))
        status_text = {
            progress_mod.CLEARED: "状態: Clear済み",
            progress_mod.IN_PROGRESS: "状態: 進行中",
            progress_mod.NOT_STARTED: "状態: 未着手",
        }.get(status, "状態: -")
        minutes = module.get("estimated_minutes")
        if minutes:
            status_text += f" / 目安 {minutes}分"
        layout.label(text=status_text, icon="INFO")

        # --- 目標 ---
        layout.separator()
        layout.label(text="【目標】", icon="OUTLINER_OB_FLAG")
        draw_wrapped(layout, module.get("objective", ""))

        # --- 解説 ---
        explanation = module.get("explanation")
        if explanation:
            layout.separator()
            layout.label(text="【解説】", icon="TEXT")
            draw_wrapped(layout, explanation)

        # --- 操作手順（Guided: 1つずつ） ---
        steps = module.get("steps", [])
        layout.separator()
        layout.label(text="【操作手順】", icon="SEQUENCE")
        if steps:
            idx = max(0, min(session.step_index, len(steps) - 1))
            step = steps[idx]
            layout.label(text=f"手順 {idx + 1} / {len(steps)}")
            draw_wrapped(layout, step.get("instruction", ""))
            row = layout.row(align=True)
            prev_op = row.operator(
                "practical_lab.step_prev", text="前の手順", icon="TRIA_LEFT"
            )
            row2 = layout.row(align=True)
            next_op = row2.operator(
                "practical_lab.step_next", text="次の手順", icon="TRIA_RIGHT"
            )
            # ボタンの有効/無効は row 単位ではなく operator 単位では
            # 設定できないため、端では押しても移動しない実装にしている
            _ = (prev_op, next_op, idx)
            hint = step.get("hint")
            if hint:
                row = layout.row(align=True)
                row.operator(
                    "practical_lab.toggle_hint",
                    text="ヒント" if session.hint_level == 0 else "ヒントを隠す",
                    icon="QUESTION",
                )
                if session.hint_level >= 1:
                    draw_wrapped(layout, "ヒント: " + hint)
                if session.hint_level >= 2 and module.get("notes"):
                    draw_wrapped(layout, "注意: " + module["notes"])
        else:
            layout.label(text="手順データがありません。")

        # --- Clear条件 ---
        layout.separator()
        layout.label(text="【Clear条件】", icon="FILE_TICK")
        for condition in module.get("clear_conditions", []):
            draw_wrapped(layout, "・" + _condition_label(condition))

        # --- 確認結果 ---
        if session.last_result_status != "NONE" and session.last_result_text:
            layout.separator()
            icon = (
                "CHECKMARK"
                if session.last_result_status == "PASS"
                else "ERROR"
            )
            layout.label(text="【確認結果】", icon=icon)
            draw_wrapped(layout, session.last_result_text)

        # --- 操作ボタン ---
        layout.separator()
        row = layout.row(align=True)
        row.scale_y = 1.2
        row.operator("practical_lab.check", text="確認する", icon="FILE_TICK")
        row.operator("practical_lab.retry", text="やり直す", icon="LOOP_BACK")
        row = layout.row(align=True)
        row.scale_y = 1.2
        row.operator(
            "practical_lab.next_module", text="次のModule", icon="PLAY"
        )
        if session.manual_pending:
            row = layout.row(align=True)
            row.scale_y = 1.2
            row.operator(
                "practical_lab.manual_complete",
                text="手動で完了にする",
                icon="CHECKBOX_HLT",
            )


classes = (PL_PT_GuidePanel,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
