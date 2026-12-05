"""現在の Module のガイドパネル。

初見の学習者が Module を開いた瞬間に「何を・どこで・どうすれば・
何が達成条件か」が分かることを目的にした表示順:

  Module ID・タイトル → 状態 → 目標 → 解説 → 達成条件（条件ごとの
  マーカーつきチェックリスト）→ やること（全手順の一覧、現在の手順を
  強調し、場所タグと「操作先を表示」を併記）→ ヒント（現在の手順の
  もの）→ 注意事項 → 確認結果 → ボタン（確認する / やり直す /
  次のModule）

手順は全件を一覧表示し、「前の手順 / 次の手順」ボタンで強調位置
（▶）を移動する。操作直後に自動で次へは進めない（判定は
「確認する」を押したときだけ）。
3D Viewport 左上のバナー（ui/banner.py）にも現在の手順と場所を
常時表示する。ここではその ON/OFF も切り替える。
"""

import textwrap

import bpy
from bpy.types import Panel

from ..core import focus as focus_mod
from ..core import loader
from ..core import progress as progress_mod
from ..core import session as session_mod

_WRAP_WIDTH = 34

# 達成条件のマーカー: (アイコン, 表示ラベル)
_CONDITION_MARKERS = {
    session_mod.CONDITION_PASS: ("CHECKMARK", "合格"),
    session_mod.CONDITION_FAIL: ("ERROR", "未達成"),
    session_mod.CONDITION_MANUAL: ("HIDE_OFF", "要確認・自分の目で確認"),
    session_mod.CONDITION_UNCHECKED: ("BLANK1", "未確認"),
}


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


def _draw_conditions(layout, session, module, status):
    """達成条件を、条件ごとの状態マーカーつきで全件表示する。"""
    layout.separator()
    layout.label(text="【達成条件】", icon="FILE_TICK")
    conditions = module.get("clear_conditions", [])
    if not conditions:
        layout.label(text="達成条件が設定されていません。")
        return
    for index, condition in enumerate(conditions):
        state = session_mod.condition_display_state(
            session, module, status, index, condition
        )
        icon, marker = _CONDITION_MARKERS.get(
            state, _CONDITION_MARKERS[session_mod.CONDITION_UNCHECKED]
        )
        draw_wrapped(
            layout, f"［{marker}］ {_condition_label(condition)}", icon=icon
        )
        # 本人確認の具体的な確認項目があれば、条件の下に並べる
        for item in condition.get("checklist") or []:
            draw_wrapped(layout, f"　・{item}")


def _draw_steps(layout, session, module, status):
    """やること（手順）を全件一覧表示し、現在の手順を強調する。

    現在の手順の下には【場所：…】タグも表示する。
    戻り値: 現在の手順（Step dict）。手順が無ければ None。
    """
    steps = module.get("steps", [])
    layout.separator()
    layout.label(text=f"【やること（手順）】 全{len(steps)}件", icon="SEQUENCE")
    if not steps:
        layout.label(text="手順データがありません。")
        return None
    idx = max(0, min(session.step_index, len(steps) - 1))
    cleared = status == progress_mod.CLEARED
    for i, step in enumerate(steps):
        if cleared or i < idx:
            mark = "✓"
        elif i == idx:
            mark = "▶"
        else:
            mark = "・"
        draw_wrapped(
            layout, f"{mark} 手順{i + 1}: {step.get('instruction', '')}"
        )
        if i == idx and not cleared:
            location = focus_mod.step_location(step)
            if location:
                draw_wrapped(layout, f"【場所：{location}】")
    row = layout.row(align=True)
    row.operator("practical_lab.step_prev", text="前の手順", icon="TRIA_LEFT")
    row.operator(
        "practical_lab.step_next", text="次の手順", icon="TRIA_RIGHT"
    )
    return steps[idx]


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

        # --- 達成条件（条件ごとのマーカーつき） ---
        _draw_conditions(layout, session, module, status)

        # --- やること（手順・全件表示） ---
        current_step = _draw_steps(layout, session, module, status)

        # --- 操作先ハイライト（対象が決まる手順だけ） ---
        if (
            current_step is not None
            and focus_mod.resolve_focus(current_step) is not None
        ):
            row = layout.row(align=True)
            row.operator(
                "practical_lab.focus_target",
                text="操作先を表示",
                icon="SELECT_SET",
            )

        # --- ヒント（現在の手順のもの） ---
        if current_step is not None:
            hint = current_step.get("hint")
            if hint:
                layout.separator()
                layout.label(text="【ヒント】", icon="QUESTION")
                draw_wrapped(layout, hint)

        # --- 注意事項 ---
        notes = module.get("notes")
        if notes:
            layout.separator()
            layout.label(text="【注意事項】", icon="INFO")
            draw_wrapped(layout, notes)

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

        # --- バナー ON/OFF ---
        layout.separator()
        row = layout.row(align=True)
        banner_on = bool(getattr(session, "banner_enabled", True))
        row.operator(
            "practical_lab.toggle_banner",
            text=(
                "ビューポートバナー: 表示中"
                if banner_on
                else "ビューポートバナー: 非表示"
            ),
        )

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
