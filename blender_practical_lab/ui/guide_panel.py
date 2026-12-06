"""現在の Module のガイドパネル（「いまやること」カード中心）。

デモプレイ第2回フィードバック（2026-12-06）を受けて再設計した表示順:

  スタート画面（初回のみ）→ Module ID・タイトル・状態 →
  【いまやること】カード（現在の手順1件・場所・操作先を表示・
  できたかどうかの見分け方・大きな「確認する」・確認結果・
  「次の手順へ」「次のModule」）→ 【達成条件】コンパクトな
  チェックリスト → 【全手順】一覧 → 「詳しく」折りたたみ
  （目標・解説・ヒント・注意事項）→ バナー ON/OFF

進め方のループ（手順をやる → 確認する → 合格したら次へ）が
スクロールなしで見えることを優先する。expected_action による
自動検知（core/detection.py + core/watcher.py）で手順に✓が付いたら
次の手順が強調される。検知できない手順は「次の手順へ」で進められる。
最終判定は従来通り「確認する」のバリデータで取る。
3D Viewport 左上のバナー（ui/banner.py）にも現在の手順と場所を
常時表示する。ここではその ON/OFF も切り替える。
"""

import textwrap

import bpy
from bpy.types import Panel

from ..core import detection as detection_mod
from ..core import focus as focus_mod
from ..core import locale_check as locale_mod
from ..core import progress as progress_mod
from ..core import session as session_mod
from ..core import version as version_mod

_WRAP_WIDTH = 34

# 達成条件のマーカー: (アイコン, 表示ラベル)
_CONDITION_MARKERS = {
    session_mod.CONDITION_PASS: ("CHECKMARK", "合格"),
    session_mod.CONDITION_FAIL: ("ERROR", "未達成"),
    session_mod.CONDITION_MANUAL: ("HIDE_OFF", "要確認"),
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


# ---------------------------------------------------------------------------
# UI言語の案内（日本語UI＋翻訳ONでも進められることの明示）
# ---------------------------------------------------------------------------

def current_locale_assessment():
    """現在の Blender 設定から UI 言語の案内要否を返す。"""
    try:
        view = bpy.context.preferences.view
        locale = ""
        translations = getattr(bpy.app, "translations", None)
        if translations is not None:
            locale = str(getattr(translations, "locale", "") or "")
        prefs = locale_mod.view_preferences_dict(view, locale)
        return locale_mod.assess_locale(prefs)
    except Exception:
        return {"notice_level": locale_mod.NOTICE_NONE, "lines": []}


def _draw_locale_notice(layout, session):
    """ガイド上部に UI 言語の案内を出す（閉じたらセッション内は出さない）。"""
    if bool(getattr(session, "locale_notice_dismissed", False)):
        return
    assessment = current_locale_assessment()
    if assessment.get("notice_level") == locale_mod.NOTICE_NONE:
        return
    box = layout.box()
    icon = "INFO" if assessment["notice_level"] == locale_mod.NOTICE_INFO else "ERROR"
    box.label(text=f"【{assessment.get('title', 'UI言語について')}】", icon=icon)
    for line in assessment.get("lines", []):
        draw_wrapped(box, line)
    row = box.row(align=True)
    row.operator(
        "practical_lab.dismiss_locale_notice", text="分かりました", icon="CHECKMARK"
    )
    layout.separator()


# ---------------------------------------------------------------------------
# スタート画面（初回のみ）
# ---------------------------------------------------------------------------

def _draw_start_screen(layout):
    """進捗が無い初回に出すスタート画面。Module はボタンで開始する。"""
    layout.label(text="CG PRACTICAL LAB へようこそ", icon="PRESET")
    layout.label(
        text=f"{version_mod.VERSION_TEXT}（Blender {version_mod.BLENDER_MIN_TEXT} 対応）",
        icon="INFO",
    )
    draw_wrapped(
        layout,
        "Blenderを実際に操作しながら学ぶ、初心者向けの教材です。"
        "1つのModuleは数分で終わります。",
    )
    layout.separator()
    layout.label(text="【進め方】", icon="SEQUENCE")
    draw_wrapped(layout, "①「いまやること」の手順をやる")
    draw_wrapped(layout, "②大きな「確認する」を押す")
    draw_wrapped(layout, "③合格したら「次の手順へ」／「次のModule」へ進む")
    layout.separator()
    _lesson_data, first_module = session_mod.first_module_ref()
    first_id = first_module.get("id", "BL-00-01") if first_module else "BL-00-01"
    row = layout.row(align=True)
    row.scale_y = 1.6
    row.operator(
        "practical_lab.start_first_module",
        text=f"{first_id}を始める",
        icon="PLAY",
    )
    layout.separator()
    draw_wrapped(
        layout,
        "進捗はこのPCに自動で保存されます。"
        "途中でBlenderを閉じても、続きから再開できます。",
    )


# ---------------------------------------------------------------------------
# 「いまやること」カード
# ---------------------------------------------------------------------------

def _draw_now_card(layout, session, module, status):
    """パネル最上部に固定する「いまやること」カード。

    現在の手順1件・見分け方・「確認する」・結果・次へのボタンを
    1つの箱にまとめ、スクロール先に消えないようにする。
    戻り値: 現在の手順（Step dict）。手順が無ければ None。
    """
    box = layout.box()
    box.label(text="【いまやること】", icon="PLAY")
    steps = module.get("steps", []) or []
    cleared = status == progress_mod.CLEARED

    if cleared:
        draw_wrapped(box, "このModuleはClear済みです。お疲れさまでした！")
        row = box.row(align=True)
        row.scale_y = 1.6
        row.operator(
            "practical_lab.next_module", text="次のModule", icon="PLAY"
        )
        row = box.row(align=True)
        row.operator("practical_lab.retry", text="やり直す", icon="LOOP_BACK")
        row = box.row(align=True)
        op = row.operator(
            "practical_lab.reset_module_scene",
            text="初期状態に戻す",
            icon="FILE_REFRESH",
        )
        op.module_id = module.get("id", "")
        return steps[-1] if steps else None

    if not steps:
        box.label(text="手順データがありません。")
        row = box.row(align=True)
        row.scale_y = 1.6
        row.operator("practical_lab.check", text="確認する", icon="FILE_TICK")
        return None

    idx = max(0, min(session.step_index, len(steps) - 1))
    step = steps[idx]
    done = session_mod.get_done_steps(session, module.get("id", ""))
    box.label(text=f"手順 {idx + 1} / {len(steps)}", icon="SEQUENCE")
    draw_wrapped(box, f"▶ {step.get('instruction', '')}")

    location = focus_mod.step_location(step)
    if location:
        draw_wrapped(box, f"【場所：{location}】")

    if focus_mod.resolve_focus(step) is not None:
        row = box.row(align=True)
        row.operator(
            "practical_lab.focus_target",
            text="操作先を表示",
            icon="SELECT_SET",
        )

    box.separator()
    box.label(text="できたかどうかの見分け方", icon="QUESTION")
    draw_wrapped(box, detection_mod.step_expected_result(step))
    if idx in done:
        box.label(text="✓ この手順はできています", icon="CHECKMARK")
    elif detection_mod.is_detectable(step):
        box.label(text="この手順は自動で検知されます", icon="REC")
    else:
        box.label(text="できたら「次の手順へ」を押してください", icon="INFO")

    box.separator()
    row = box.row(align=True)
    row.scale_y = 1.6
    row.operator("practical_lab.check", text="確認する", icon="FILE_TICK")

    if session.last_result_status != "NONE" and session.last_result_text:
        icon = "CHECKMARK" if session.last_result_status == "PASS" else "ERROR"
        box.label(text="【確認結果】", icon=icon)
        draw_wrapped(box, session.last_result_text)
    if session.manual_pending:
        row = box.row(align=True)
        row.scale_y = 1.3
        row.operator(
            "practical_lab.manual_complete",
            text="手動で完了にする",
            icon="CHECKBOX_HLT",
        )

    row = box.row(align=True)
    row.scale_y = 1.2
    row.operator("practical_lab.step_prev", text="前の手順", icon="TRIA_LEFT")
    row.operator("practical_lab.step_next", text="次の手順へ", icon="TRIA_RIGHT")
    row = box.row(align=True)
    row.scale_y = 1.2
    row.operator("practical_lab.next_module", text="次のModule", icon="PLAY")
    row = box.row(align=True)
    row.operator("practical_lab.retry", text="やり直す", icon="LOOP_BACK")
    row = box.row(align=True)
    op = row.operator(
        "practical_lab.reset_module_scene",
        text="初期状態に戻す",
        icon="FILE_REFRESH",
    )
    op.module_id = module.get("id", "")
    draw_wrapped(
        box,
        "「初期状態に戻す」は練習エリアだけを最初に戻します"
        "（進捗は消えません）。",
    )
    return step


# ---------------------------------------------------------------------------
# 達成条件（コンパクトなチェックリスト）
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# 全手順一覧（コンパクト）
# ---------------------------------------------------------------------------

def _draw_steps_list(layout, session, module, status):
    """全手順をコンパクトに一覧表示する（現在▶・完了✓）。"""
    steps = module.get("steps", []) or []
    layout.separator()
    layout.label(text=f"【全手順】 全{len(steps)}件", icon="SEQUENCE")
    if not steps:
        layout.label(text="手順データがありません。")
        return
    idx = max(0, min(session.step_index, len(steps) - 1))
    cleared = status == progress_mod.CLEARED
    done = session_mod.get_done_steps(session, module.get("id", ""))
    for i, step in enumerate(steps):
        if cleared or i in done or i < idx:
            mark = "✓"
        elif i == idx:
            mark = "▶"
        else:
            mark = "・"
        draw_wrapped(layout, f"{mark} 手順{i + 1}: {step.get('instruction', '')}")


# ---------------------------------------------------------------------------
# 「詳しく」折りたたみ（目標・解説・ヒント・注意事項）
# ---------------------------------------------------------------------------

def _draw_details(layout, session, module, current_step):
    show = bool(getattr(session, "show_details", False))
    layout.separator()
    row = layout.row(align=True)
    row.operator(
        "practical_lab.toggle_details",
        text="詳しく（目標・解説・ヒント・注意事項）",
        icon="TRIA_DOWN" if show else "TRIA_RIGHT",
    )
    if not show:
        return
    layout.label(text="【目標】", icon="OUTLINER_OB_FLAG")
    draw_wrapped(layout, module.get("objective", ""))
    explanation = module.get("explanation")
    if explanation:
        layout.separator()
        layout.label(text="【解説】", icon="TEXT")
        draw_wrapped(layout, explanation)
    if current_step is not None:
        hint = current_step.get("hint")
        if hint:
            layout.separator()
            layout.label(text="【ヒント】", icon="QUESTION")
            draw_wrapped(layout, hint)
    notes = module.get("notes")
    if notes:
        layout.separator()
        layout.label(text="【注意事項】", icon="INFO")
        draw_wrapped(layout, notes)


# ---------------------------------------------------------------------------
# パネル本体
# ---------------------------------------------------------------------------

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

        # --- UI言語の案内（ガイド上部。初回も含む） ---
        _draw_locale_notice(layout, session)

        # --- 初回はスタート画面（自動で開始しない） ---
        if session_mod.is_first_run(progress_data):
            _draw_start_screen(layout)
            return

        lesson_data = session_mod.current_lesson_data(context)
        module = session_mod.current_module(context)
        if not lesson_data or not module:
            layout.label(text="Moduleが選択されていません。", icon="INFO")
            layout.label(text="上のパネルからModuleを選んでください。")
            return

        lesson_id = lesson_data.get("lesson_id")
        module_id = module.get("id", "")
        status = progress_mod.get_module_status(progress_data, lesson_id, module_id)

        # --- タイトルと状態（コンパクト） ---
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

        # --- いまやること（最上部に固定） ---
        current_step = _draw_now_card(layout, session, module, status)

        # --- 達成条件（常時見える位置） ---
        _draw_conditions(layout, session, module, status)

        # --- 全手順一覧 ---
        _draw_steps_list(layout, session, module, status)

        # --- 詳しく（目標・解説・ヒント・注意事項） ---
        _draw_details(layout, session, module, current_step)

        # --- バナー ON/OFF ---
        layout.separator()
        row = layout.row(align=True)
        banner_on = bool(getattr(session, "banner_enabled", True))
        row.operator(
            "practical_lab.toggle_banner",
            text="ビューポートバナー: 表示中" if banner_on else "ビューポートバナー: 非表示",
        )


classes = (PL_PT_GuidePanel,)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
