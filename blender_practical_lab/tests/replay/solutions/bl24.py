"""BL-24（Dope Sheet・Graph Editor）の解答。"""

import math

from ..harness import Solution


def _cube(ctx):
    return ctx.obj("Cube")


def _setup_move(ctx):
    cube = _cube(ctx)
    ctx.a.set_frame(1)
    ctx.a.set_location(cube, (0.0, 0.0, 0.0))
    ctx.a.keyframe(cube, "location", frame=1)
    ctx.a.set_frame(50)
    ctx.a.set_location(cube, (2.0, 0.0, 0.0))
    ctx.a.keyframe(cube, "location", frame=50)
    action = ctx.a.action(cube)
    ctx.a.rename_action(action, "Cube_Move")
    ctx.a.set_frame(1)


def _frames(ctx):
    action = ctx.a.action(_cube(ctx))
    return action.keyframe_frames() if action else []


def _value(ctx, frame):
    ctx.a.set_frame(frame)
    return round(float(_cube(ctx).location[0]), 4)


def _channels(ctx):
    action = ctx.a.action(_cube(ctx))
    if action is None:
        return []
    return sorted({(fc.data_path, fc.array_index) for fc in action.fcurves})


# BL-24-01 Dope Sheet -------------------------------------------------------------

def _bl24_01_solve(ctx):
    cube = _cube(ctx)
    ctx.note("channels", _channels(ctx))
    ctx.note("frames_before", _frames(ctx))
    ctx.a.move_keyframes(cube, 5, frames={50})
    ctx.note("frames_moved", _frames(ctx))
    ctx.a.undo()
    ctx.note("frames_cancelled", _frames(ctx))


def _bl24_01_check(ctx):
    return [
        ("チャンネルとキーが見えた",
         ("location", 0) in (ctx.evidence.get("channels") or [])
         and ctx.evidence.get("frames_before") == [1, 50], ""),
        ("キーを移動してキャンセル（Undo）できた",
         ctx.evidence.get("frames_moved") == [1, 55]
         and ctx.evidence.get("frames_cancelled") == [1, 50], ""),
    ]


# BL-24-02 Action Editor ----------------------------------------------------------

def _setup_bl24_02(ctx):
    cube = _cube(ctx)
    ctx.a.set_frame(1)
    ctx.a.keyframe(cube, "location", frame=1)
    ctx.a.set_frame(50)
    ctx.a.set_location(cube, (2.0, 0.0, 0.0))
    ctx.a.keyframe(cube, "location", frame=50)
    ctx.a.set_frame(1)


def _bl24_02_solve(ctx):
    cube = _cube(ctx)
    action = ctx.a.action(cube)
    ctx.a.rename_action(action, "Cube_Move")
    ctx.a.set_action_fake_user(action, True)
    copied = ctx.a.new_action(cube, "Cube_Move_Copy", duplicate=True)
    ctx.note("copy_frames", copied.keyframe_frames())
    ctx.a.set_action(cube, "Cube_Move")
    ctx.note("active_action", ctx.a.action(cube).name)
    ctx.note("fake_user", action.use_fake_user)
    ctx.note("action_names",
             sorted(a.name for a in ctx.bpy.data.actions))


def _bl24_02_check(ctx):
    return [
        ("アクションをCube_Moveへ改名してフェイクユーザーを付けた",
         ctx.evidence.get("fake_user") is True
         and "Cube_Move" in (ctx.evidence.get("action_names") or []), ""),
        ("複製を作って元へ戻せた",
         ctx.evidence.get("copy_frames") == [1, 50]
         and ctx.evidence.get("active_action") == "Cube_Move"
         and "Cube_Move_Copy" in (ctx.evidence.get("action_names") or []),
         ""),
    ]


# BL-24-03 キーの移動・複製 -------------------------------------------------------

def _bl24_03_solve(ctx):
    cube = _cube(ctx)
    ctx.a.move_keyframes(cube, 10)
    ctx.note("frames_shifted", _frames(ctx))
    ctx.a.undo()
    cube = _cube(ctx)
    ctx.note("frames_undone", _frames(ctx))
    ctx.a.scale_keyframes(cube, 2.0, pivot=1.0, frames={50})
    ctx.note("frames_scaled", _frames(ctx))
    ctx.a.undo()
    cube = _cube(ctx)
    ctx.a.duplicate_keyframes(cube, {1}, 20)
    ctx.note("frames_duplicated", _frames(ctx))
    ctx.a.delete_keyframes(cube, {21})
    ctx.note("frames_final", _frames(ctx))


def _bl24_03_check(ctx):
    return [
        ("全キーを+10移動してUndoできた",
         ctx.evidence.get("frames_shifted") == [11, 60]
         and ctx.evidence.get("frames_undone") == [1, 50], ""),
        ("矩形選択相当で間隔を2倍に広げてUndoできた",
         ctx.evidence.get("frames_scaled") == [1, 99], ""),
        ("複製したキーを削除して元に戻した",
         ctx.evidence.get("frames_duplicated") == [1, 21, 50]
         and ctx.evidence.get("frames_final") == [1, 50], ""),
    ]


# BL-24-04 Graph Editor -----------------------------------------------------------

def _bl24_04_solve(ctx):
    cube = _cube(ctx)
    fc = ctx.a.fcurve(cube, "location", 0)
    ctx.note("curve_exists", fc is not None)
    ctx.note("values", [_value(ctx, f) for f in (1, 25, 50)])
    ctx.note("channels", _channels(ctx))


def _bl24_04_check(ctx):
    values = ctx.evidence.get("values") or []
    return [
        ("位置Xのカーブ1本を表示できた",
         ctx.evidence.get("curve_exists") is True
         and ("location", 0) in (ctx.evidence.get("channels") or []), ""),
        ("カーブが0→2へ上がっている",
         len(values) == 3 and values[0] == 0.0
         and 0.5 < values[1] < 1.5 and values[2] == 2.0, f"{values}"),
    ]


# BL-24-05 補間 -------------------------------------------------------------------

def _bl24_05_solve(ctx):
    cube = _cube(ctx)
    ctx.a.set_interpolation(cube, "location", 0, "CONSTANT")
    ctx.note("value_constant_25", _value(ctx, 25))
    ctx.a.set_interpolation(cube, "location", 0, "LINEAR")
    ctx.note("value_linear_10", _value(ctx, 10))
    ctx.note("value_linear_25", _value(ctx, 25))
    ctx.a.set_interpolation(cube, "location", 0, "BEZIER")
    ctx.note("value_bezier_10", _value(ctx, 10))
    fc = ctx.a.fcurve(cube, "location", 0)
    ctx.note("interpolations",
             sorted({kp.interpolation for kp in fc.keyframe_points}))


def _bl24_05_check(ctx):
    return [
        ("Constantでは中間でも値が保持された",
         ctx.evidence.get("value_constant_25") == 0.0, ""),
        ("Linearでは直線的に増えた",
         abs(ctx.evidence.get("value_linear_25", 0) - 0.9796) < 0.05, ""),
        ("Bezierでは出だしが緩やかになった",
         ctx.evidence.get("value_bezier_10", 9)
         < ctx.evidence.get("value_linear_10", 0)
         and ctx.evidence.get("interpolations") == ["BEZIER"], ""),
    ]


# BL-24-06 Bezierハンドル ---------------------------------------------------------

def _bl24_06_solve(ctx):
    cube = _cube(ctx)
    ctx.note("value_10_before", _value(ctx, 10))
    ctx.note("value_40_before", _value(ctx, 40))
    ctx.a.set_keyframe_handle(cube, "location", 0, 1, "RIGHT", 20, 0.0)
    ctx.note("value_10_flat_start", _value(ctx, 10))
    ctx.a.set_keyframe_handle(cube, "location", 0, 50, "LEFT", -20, 0.0)
    ctx.note("value_40_flat_arrival", _value(ctx, 40))
    fc = ctx.a.fcurve(cube, "location", 0)
    handles = {}
    for kp in fc.keyframe_points:
        handles[int(kp.co[0])] = (
            tuple(round(float(v), 3) for v in kp.handle_left),
            tuple(round(float(v), 3) for v in kp.handle_right))
    ctx.note("handles", handles)


def _bl24_06_check(ctx):
    return [
        ("右ハンドルを寝かせると出だしが緩やかになった",
         ctx.evidence.get("value_10_flat_start", 9)
         < ctx.evidence.get("value_10_before", 0), ""),
        ("左ハンドルを寝かせると到着が緩やかになった",
         ctx.evidence.get("value_40_flat_arrival", 0)
         > ctx.evidence.get("value_40_before", 9), ""),
        ("ハンドル位置が記録された",
         ((ctx.evidence.get("handles") or {}).get(1, (None, None))[1]
          or (None,))[0] == 20.0, ""),
    ]


# BL-24-07 TimingとSpacing --------------------------------------------------------

def _bl24_07_solve(ctx):
    cube = _cube(ctx)
    ctx.note("value_40_before", _value(ctx, 40))
    ctx.a.move_keyframes(cube, -10, frames={50})
    ctx.note("frames_timing", _frames(ctx))
    ctx.note("value_40_timing", _value(ctx, 40))
    ctx.note("value_10_before_spacing", _value(ctx, 10))
    ctx.a.set_keyframe_handle(cube, "location", 0, 1, "RIGHT", 5, 1.5)
    ctx.note("value_10_spacing", _value(ctx, 10))
    ctx.note("frames_final", _frames(ctx))


def _bl24_07_check(ctx):
    return [
        ("Timing: キーをF40へ移すと到達が早くなった",
         ctx.evidence.get("frames_timing") == [1, 40]
         and ctx.evidence.get("value_40_timing") == 2.0
         and ctx.evidence.get("value_40_before", 9) < 2.0, ""),
        ("Spacing: ハンドルで傾きだけ変えられた",
         ctx.evidence.get("value_10_spacing", 0)
         > ctx.evidence.get("value_10_before_spacing", 9)
         and ctx.evidence.get("frames_final") == [1, 40], ""),
    ]


# BL-24-08 カーブ設計 -------------------------------------------------------------

def _bl24_08_solve(ctx):
    cube = _cube(ctx)
    ctx.a.set_keyframe_handle(cube, "location", 0, 1, "RIGHT", 5, 1.8)
    ctx.a.set_keyframe_handle(cube, "location", 0, 50, "LEFT", -25, 0.0)
    values = {f: _value(ctx, f) for f in (1, 10, 45, 50)}
    ctx.note("values", values)
    ctx.note("start_speed", round((values[10] - values[1]) / 9.0, 4))
    ctx.note("end_speed", round((values[50] - values[45]) / 5.0, 4))


def _bl24_08_check(ctx):
    values = ctx.evidence.get("values") or {}
    return [
        ("鋭い出だしになった",
         values.get(10, 0) > 0.7, f"{values}"),
        ("ピタッと止まる到着になった",
         values.get(45, 0) > 1.85
         and ctx.evidence.get("end_speed", 9)
         < ctx.evidence.get("start_speed", 0), ""),
    ]


# BL-24-SUMMARY ------------------------------------------------------------------

def _bl24_summary_solve(ctx):
    cube = _cube(ctx)
    edited = ctx.a.new_action(cube, "Cube_Move_Edit", duplicate=True)
    ctx.a.move_keyframes(cube, 5, frames={50})
    ctx.a.set_keyframe_handle(cube, "location", 0, 1, "RIGHT", 20, 0.0)
    ctx.a.set_keyframe_handle(cube, "location", 0, 55, "LEFT", -20, 0.0)
    ctx.note("edited_frames", edited.keyframe_frames())
    ctx.note("edited_value_30", _value(ctx, 30))
    ctx.a.set_action(cube, "Cube_Move")
    ctx.note("original_frames", _frames(ctx))
    ctx.note("original_value_30", _value(ctx, 30))
    ctx.a.set_action(cube, "Cube_Move_Edit")
    ctx.note("active_action", ctx.a.action(cube).name)


def _bl24_summary_check(ctx):
    return [
        ("Cube_Move_Editへ複製してタイミングを+5した",
         ctx.evidence.get("edited_frames") == [1, 55]
         and ctx.evidence.get("original_frames") == [1, 50], ""),
        ("緩急を付けると元の動きと差が出た",
         ctx.evidence.get("edited_value_30")
         != ctx.evidence.get("original_value_30")
         and ctx.evidence.get("active_action") == "Cube_Move_Edit", ""),
    ]


SOLUTIONS = {
    "BL-24-01": Solution(_bl24_01_solve, setup=_setup_move,
                         check=_bl24_01_check),
    "BL-24-02": Solution(_bl24_02_solve, setup=_setup_bl24_02,
                         check=_bl24_02_check),
    "BL-24-03": Solution(_bl24_03_solve, setup=_setup_move,
                         check=_bl24_03_check),
    "BL-24-04": Solution(_bl24_04_solve, setup=_setup_move,
                         check=_bl24_04_check),
    "BL-24-05": Solution(_bl24_05_solve, setup=_setup_move,
                         check=_bl24_05_check),
    "BL-24-06": Solution(_bl24_06_solve, setup=_setup_move,
                         check=_bl24_06_check),
    "BL-24-07": Solution(_bl24_07_solve, setup=_setup_move,
                         check=_bl24_07_check),
    "BL-24-08": Solution(_bl24_08_solve, setup=_setup_move,
                         check=_bl24_08_check),
    "BL-24-SUMMARY": Solution(_bl24_summary_solve, setup=_setup_move,
                              check=_bl24_summary_check),
}
