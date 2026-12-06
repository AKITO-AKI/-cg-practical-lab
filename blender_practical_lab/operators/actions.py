"""パネルから呼ばれる Operator 群。

- practical_lab.select_lesson   : Lesson の切り替え（自由に移動できる）
- practical_lab.select_module   : Module の選択（逐次解放を満たす場合のみ）
- practical_lab.start_first_module : スタート画面から先頭 Module を開始
- practical_lab.toggle_details  : ガイド「詳しく」の開閉
- practical_lab.step_next/prev  : Guided の手順送り（次へは完了ラッチ付き）
- practical_lab.toggle_hint     : ヒントの段階表示（隠す→短いヒント→詳細）
- practical_lab.check           : 「確認する」Clear条件を判定する
- practical_lab.manual_complete : 「手動で完了にする」MANUAL の本人確認
- practical_lab.retry           : 「やり直す」Module を進行中へ戻す
- practical_lab.next_module     : 「次のModule」Clear 済みの場合のみ進める
"""

import bpy
from bpy.props import StringProperty
from bpy.types import Operator

from ..core import (
    focus as focus_mod,
    identity,
    loader,
    progress as progress_mod,
    session as session_mod,
)
from ..validators import engine, manual_check


def _tag_redraw(context):
    """VIEW_3D の UI 領域を再描画する。"""
    for window in context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


class PL_OT_SelectLesson(Operator):
    bl_idname = "practical_lab.select_lesson"
    bl_label = "Lessonを選択"
    bl_options = {"REGISTER"}

    lesson_id: StringProperty()

    def execute(self, context):
        if session_mod.select_lesson(context, self.lesson_id):
            _tag_redraw(context)
            return {"FINISHED"}
        self.report({"ERROR"}, f"Lesson が見つかりません: {self.lesson_id}")
        return {"CANCELLED"}


class PL_OT_SelectModule(Operator):
    bl_idname = "practical_lab.select_module"
    bl_label = "Moduleを選択"
    bl_options = {"REGISTER"}

    module_id: StringProperty()

    def execute(self, context):
        lesson_data = session_mod.current_lesson_data(context)
        progress_data = progress_mod.load_progress()
        if not loader.is_module_unlocked(
            lesson_data, self.module_id, progress_data
        ):
            self.report(
                {"WARNING"}, "前のModuleをClearすると解放されます。"
            )
            return {"CANCELLED"}
        if session_mod.select_module(context, lesson_data, self.module_id):
            _tag_redraw(context)
            return {"FINISHED"}
        return {"CANCELLED"}


class PL_OT_StepNext(Operator):
    bl_idname = "practical_lab.step_next"
    bl_label = "次の手順へ"
    bl_options = {"REGISTER"}

    def execute(self, context):
        session = session_mod.get_session(context)
        module = session_mod.current_module(context)
        if module:
            steps = module.get("steps", [])
            last = max(0, len(steps) - 1)
            current = max(0, min(session.step_index, last)) if steps else 0
            # 手動で進んだ手順も完了としてラッチする（✓表示を保つ）
            if steps:
                session_mod.mark_step_done(
                    session, module.get("id", ""), current
                )
            session.step_index = min(session.step_index + 1, last)
            session.hint_level = 0
        _tag_redraw(context)
        return {"FINISHED"}


class PL_OT_StartFirstModule(Operator):
    """スタート画面の「始める」: 先頭 Module を開始する。"""

    bl_idname = "practical_lab.start_first_module"
    bl_label = "始める"
    bl_options = {"REGISTER"}

    def execute(self, context):
        lesson_data, module = session_mod.first_module_ref()
        if not lesson_data or not module:
            self.report({"ERROR"}, "開始できるModuleが見つかりません。")
            return {"CANCELLED"}
        if session_mod.select_module(context, lesson_data, module.get("id")):
            _tag_redraw(context)
            return {"FINISHED"}
        return {"CANCELLED"}


class PL_OT_ToggleDetails(Operator):
    """ガイドの「詳しく」（目標・解説・ヒント・注意事項）の開閉。"""

    bl_idname = "practical_lab.toggle_details"
    bl_label = "詳しく"
    bl_options = {"REGISTER"}

    def execute(self, context):
        session = session_mod.get_session(context)
        session.show_details = not bool(getattr(session, "show_details", False))
        _tag_redraw(context)
        return {"FINISHED"}


class PL_OT_StepPrev(Operator):
    bl_idname = "practical_lab.step_prev"
    bl_label = "前の手順"
    bl_options = {"REGISTER"}

    def execute(self, context):
        session = session_mod.get_session(context)
        session.step_index = max(0, session.step_index - 1)
        session.hint_level = 0
        _tag_redraw(context)
        return {"FINISHED"}


class PL_OT_ToggleHint(Operator):
    bl_idname = "practical_lab.toggle_hint"
    bl_label = "ヒント"
    bl_options = {"REGISTER"}

    def execute(self, context):
        session = session_mod.get_session(context)
        # 0: 隠す → 1: ヒント → 2: 注意事項も表示 → 0 に戻る
        session.hint_level = (session.hint_level + 1) % 3
        _tag_redraw(context)
        return {"FINISHED"}


class PL_OT_Check(Operator):
    """「確認する」: Clear条件を判定し、結果を進捗とパネルへ反映する。"""

    bl_idname = "practical_lab.check"
    bl_label = "確認する"
    bl_options = {"REGISTER"}

    def execute(self, context):
        session = session_mod.get_session(context)
        lesson_data = session_mod.current_lesson_data(context)
        module = session_mod.current_module(context)
        if not lesson_data or not module:
            self.report({"ERROR"}, "Moduleが選択されていません。")
            return {"CANCELLED"}

        lesson_id = lesson_data.get("lesson_id")
        module_id = module.get("id")
        # 再起動直後など Module 未選択のまま表示されている場合は、
        # 表示中の Module をセッションへ採用してから判定する
        # （選択履歴・確認ボタン判定が Module ID で紐づくため）
        if not session.module_id:
            session.lesson_id = lesson_id or session.lesson_id
            session.module_id = module_id or ""
        # 「確認するを押した」こと自体を条件にできるよう、判定前に記録する
        session.check_pressed_for = module_id or ""
        result = engine.evaluate_module(module)
        # 達成条件リストの行ごとマーカー表示のため、条件別の結果を保持する
        session_mod.set_condition_results(session, module_id, result)
        progress_data = progress_mod.load_progress()
        status = result["status"]

        if status == engine.RESULT_PASS:
            progress_mod.record_attempt(
                progress_data, lesson_id, module_id, cleared=True
            )
            session.last_result_status = "PASS"
            session.manual_pending = False
            session.last_result_text = (
                "Clear！ 条件をすべて満たしました。"
                "「次のModule」へ進めます。"
            )
            self.report({"INFO"}, f"{module_id} をClearしました。")
        elif status == engine.RESULT_FAIL:
            progress_mod.record_attempt(
                progress_data, lesson_id, module_id, cleared=False
            )
            session.last_result_status = "FAIL"
            session.manual_pending = False
            lines = ["まだClear条件を満たしていません。未達成の条件:"]
            for item in engine.failed_items(result):
                lines.append("・" + item["message"])
            lines.append("直してから、もう一度「確認する」を押してください。")
            session.last_result_text = "\n".join(lines)
        elif status == engine.RESULT_MANUAL_PENDING:
            progress_mod.record_attempt(
                progress_data, lesson_id, module_id, cleared=False
            )
            session.last_result_status = "MANUAL_PENDING"
            session.manual_pending = manual_check.can_manual_complete(
                module, result
            )
            lines = ["自動で確認できる条件は満たしました。"]
            for item in result["items"]:
                if item["status"] == engine.MANUAL_PENDING:
                    if item.get("degraded_from") == "VISUAL":
                        lines.append("・" + item["message"])
                    else:
                        lines.append("・本人確認: " + item["message"])
            if session.manual_pending:
                lines.append(
                    "内容を確認できたら「手動で完了にする」を押してください。"
                )
            session.last_result_text = "\n".join(lines)
        else:  # RESULT_NOT_IMPLEMENTED
            progress_mod.record_attempt(
                progress_data, lesson_id, module_id, cleared=False
            )
            session.last_result_status = "NOT_IMPLEMENTED"
            session.manual_pending = manual_check.can_manual_complete(
                module, result
            )
            lines = ["この条件は現在のバージョンでは自動判定できません。"]
            for item in result["items"]:
                if item["status"] == engine.NOT_IMPLEMENTED_YET:
                    lines.append("・" + item["message"])
            if session.manual_pending:
                lines.append(
                    "内容を確認できたら「手動で完了にする」を押してください。"
                )
            session.last_result_text = "\n".join(lines)

        _tag_redraw(context)
        return {"FINISHED"}


class PL_OT_ManualComplete(Operator):
    """「手動で完了にする」: MANUAL（本人確認）で Module を Clear 記録する。"""

    bl_idname = "practical_lab.manual_complete"
    bl_label = "手動で完了にする"
    bl_options = {"REGISTER"}

    @classmethod
    def poll(cls, context):
        session = session_mod.get_session(context)
        return bool(getattr(session, "manual_pending", False))

    def execute(self, context):
        session = session_mod.get_session(context)
        lesson_data = session_mod.current_lesson_data(context)
        module = session_mod.current_module(context)
        if not lesson_data or not module:
            return {"CANCELLED"}
        progress_data = progress_mod.load_progress()
        manual_check.complete_manually(
            progress_data, lesson_data.get("lesson_id"), module
        )
        session.manual_pending = False
        session.last_result_status = "PASS"
        session.last_result_text = (
            "本人確認でClearを記録しました。「次のModule」へ進めます。"
        )
        self.report({"INFO"}, f"{module.get('id')} を手動確認でClearしました。")
        _tag_redraw(context)
        return {"FINISHED"}


class PL_OT_Retry(Operator):
    """「やり直す」: 現在の Module を進行中へ戻し、手順を最初から表示する。"""

    bl_idname = "practical_lab.retry"
    bl_label = "やり直す"
    bl_options = {"REGISTER"}

    def execute(self, context):
        session = session_mod.get_session(context)
        lesson_data = session_mod.current_lesson_data(context)
        module = session_mod.current_module(context)
        if not lesson_data or not module:
            return {"CANCELLED"}
        progress_data = progress_mod.load_progress()
        progress_mod.set_module_status(
            progress_data,
            lesson_data.get("lesson_id"),
            module.get("id"),
            progress_mod.IN_PROGRESS,
        )
        session.step_index = 0
        session.hint_level = 0
        session_mod.reset_result(session)
        session_mod.reset_module_state(session)
        _tag_redraw(context)
        return {"FINISHED"}


class PL_OT_NextModule(Operator):
    """「次のModule」: 現在の Module が Clear 済みのときだけ次へ進む。"""

    bl_idname = "practical_lab.next_module"
    bl_label = "次のModule"
    bl_options = {"REGISTER"}

    @classmethod
    def poll(cls, context):
        lesson_data = session_mod.current_lesson_data(context)
        module = session_mod.current_module(context)
        if not lesson_data or not module:
            return False
        progress_data = progress_mod.load_progress()
        status = progress_mod.get_module_status(
            progress_data, lesson_data.get("lesson_id"), module.get("id")
        )
        if status != progress_mod.CLEARED:
            return False
        idx = loader.module_index(lesson_data, module.get("id"))
        return idx < len(loader.get_modules(lesson_data)) - 1

    def execute(self, context):
        lesson_data = session_mod.current_lesson_data(context)
        module = session_mod.current_module(context)
        if not lesson_data or not module:
            return {"CANCELLED"}
        modules = loader.get_modules(lesson_data)
        idx = loader.module_index(lesson_data, module.get("id"))
        if idx < 0 or idx >= len(modules) - 1:
            self.report({"INFO"}, "これが最後のModuleです。")
            return {"CANCELLED"}
        next_module = modules[idx + 1]
        session_mod.select_module(context, lesson_data, next_module.get("id"))
        _tag_redraw(context)
        return {"FINISHED"}


class PL_OT_FocusTarget(Operator):
    """「操作先を表示」: 現在の手順の対象へ学習者の注意を誘導する。

    対象の決定は core/focus.py（データ駆動）。対象が決まらない手順では
    poll が False になり、ボタン自体が表示されない。
    - object: 対象オブジェクトを選択・アクティブ化し、視点を寄せる
    - properties: プロパティエディターの該当タブへ切り替える
      （プロパティエディターが画面に無い場合は切り替えず、その旨を
      伝えるだけにする。バナーとパネルの【場所】表示が代替になる）
    いずれも例外で落とさない。
    """

    bl_idname = "practical_lab.focus_target"
    bl_label = "操作先を表示"
    bl_options = {"REGISTER"}

    @classmethod
    def _focus_spec(cls, context):
        module = session_mod.current_module(context)
        if not module:
            return None
        session = session_mod.get_session(context)
        step = focus_mod.current_step(module, session.step_index)
        return focus_mod.resolve_focus(step)

    @classmethod
    def poll(cls, context):
        try:
            return cls._focus_spec(context) is not None
        except Exception:
            return False

    def execute(self, context):
        spec = self._focus_spec(context)
        if spec is None:
            return {"CANCELLED"}
        if spec["kind"] == "object":
            return self._focus_object(context, spec)
        return self._focus_properties(context, spec["context"])

    def _focus_object(self, context, focus_spec):
        # 名前ではなく型・形状・タグで対象を特定する
        # （日本語 UI で「立方体」という名前でも見つかる）
        spec = focus_spec.get("spec") or identity.normalize_spec(focus_spec)
        objects = list(bpy.data.objects)
        descriptors = identity.descriptors_from_objects(
            objects, list(bpy.data.collections)
        )
        active = getattr(context.view_layer.objects, "active", None)
        selected = [
            str(o.name)
            for o in list(getattr(context, "selected_objects", []) or [])
        ]
        found = identity.resolve_object(
            spec,
            descriptors,
            active_name=str(getattr(active, "name", "") or "") or None,
            selected_names=selected,
        )
        target = None
        if found is not None:
            for obj in objects:
                if str(obj.name) == found.get("name"):
                    target = obj
                    break
        if target is None:
            label = identity.display_label(spec)
            self.report(
                {"WARNING"},
                f"対象オブジェクト「{label}」が見つかりません。"
                "先に手順どおり作成してください。",
            )
            return {"CANCELLED"}
        try:
            bpy.ops.object.select_all(action="DESELECT")
        except Exception:
            pass
        try:
            target.select_set(True)
            context.view_layer.objects.active = target
        except Exception:
            pass
        try:
            bpy.ops.view3d.view_selected(use_all_regions=False)
        except Exception:
            pass
        self.report({"INFO"}, f"「{target.name}」を選択し、視点を寄せました。")
        _tag_redraw(context)
        return {"FINISHED"}

    def _focus_properties(self, context, tab):
        switched = 0
        screen = getattr(context, "screen", None)
        areas = getattr(screen, "areas", []) if screen else []
        for area in areas:
            if getattr(area, "type", "") != "PROPERTIES":
                continue
            for space in getattr(area, "spaces", []):
                if getattr(space, "type", "") == "PROPERTIES":
                    try:
                        space.context = tab
                        switched += 1
                    except Exception:
                        pass
        if switched:
            self.report(
                {"INFO"}, "プロパティエディターのタブを切り替えました。"
            )
        else:
            self.report(
                {"INFO"},
                "プロパティエディターが画面に無いため切り替えませんでした。"
                "【場所】の表示を参考に開いてください。",
            )
        _tag_redraw(context)
        return {"FINISHED"}


class PL_OT_DismissLocaleNotice(Operator):
    """UI言語の案内（日本語UI等）を閉じる（セッション内のみ）。"""

    bl_idname = "practical_lab.dismiss_locale_notice"
    bl_label = "案内を閉じる"
    bl_options = {"REGISTER"}

    def execute(self, context):
        session = session_mod.get_session(context)
        session.locale_notice_dismissed = True
        _tag_redraw(context)
        return {"FINISHED"}


class PL_OT_ToggleBanner(Operator):
    """ビューポートバナー（現在の手順・場所の常時表示）の ON/OFF。"""

    bl_idname = "practical_lab.toggle_banner"
    bl_label = "バナー表示を切り替え"
    bl_options = {"REGISTER"}

    def execute(self, context):
        session = session_mod.get_session(context)
        session.banner_enabled = not bool(
            getattr(session, "banner_enabled", True)
        )
        _tag_redraw(context)
        return {"FINISHED"}


classes = (
    PL_OT_SelectLesson,
    PL_OT_SelectModule,
    PL_OT_StartFirstModule,
    PL_OT_ToggleDetails,
    PL_OT_StepNext,
    PL_OT_StepPrev,
    PL_OT_ToggleHint,
    PL_OT_Check,
    PL_OT_ManualComplete,
    PL_OT_Retry,
    PL_OT_NextModule,
    PL_OT_FocusTarget,
    PL_OT_DismissLocaleNotice,
    PL_OT_ToggleBanner,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
