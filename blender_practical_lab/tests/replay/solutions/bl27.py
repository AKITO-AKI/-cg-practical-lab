"""BL-27（アニメーションの調整・応用）の解答。"""

import json
import os

from ..harness import Solution
from .bl25 import _make_biped, _key_pose
from .bl26 import _make_breathing, _hips_z


def _cube(ctx):
    return ctx.obj("Cube")


def _setup_jump(ctx):
    cube = _cube(ctx)
    ctx.a.set_frame_range(1, 40)
    for frame, z in ((1, 0.0), (8, -0.3), (14, 0.0), (20, 1.2),
                     (28, 0.0), (36, 0.0)):
        ctx.a.set_frame(frame)
        ctx.a.set_location(cube, (0.0, 0.0, z))
        ctx.a.keyframe(cube, "location", frame=frame)
    ctx.a.rename_action(ctx.a.action(cube), "Jump")
    ctx.a.set_frame(1)


def _z(ctx, frame):
    ctx.a.set_frame(frame)
    return round(float(_cube(ctx).location[2]), 4)


def _frames(ctx):
    action = ctx.a.action(_cube(ctx))
    return action.keyframe_frames() if action else []


def _markers(ctx):
    return sorted((int(m.frame), m.name)
                  for m in ctx.bpy.context.scene.timeline_markers)


# BL-27-01 マーカー ---------------------------------------------------------------

def _bl27_01_solve(ctx):
    for frame, name in ((1, "構え"), (8, "予備動作"), (14, "跳躍"),
                        (20, "頂点"), (28, "着地"), (36, "戻り")):
        ctx.a.set_timeline_marker(frame, name)
    ctx.note("markers", _markers(ctx))
    ctx.note("frames", _frames(ctx))


def _bl27_01_check(ctx):
    return [
        ("6個のマーカーをキー位置へ置いた",
         ctx.evidence.get("markers")
         == [(1, "構え"), (8, "予備動作"), (14, "跳躍"), (20, "頂点"),
             (28, "着地"), (36, "戻り")], ""),
        ("マーカー位置にキーが存在する",
         ctx.evidence.get("frames") == [1, 8, 14, 20, 28, 36], ""),
    ]


# BL-27-02 誇張 -------------------------------------------------------------------

def _bl27_02_solve(ctx):
    cube = _cube(ctx)
    ctx.a.new_action(cube, "Jump_Ex", duplicate=True)
    ctx.a.set_frame(8)
    ctx.a.set_location(cube, (0.0, 0.0, -0.45))
    ctx.a.keyframe(cube, "location", frame=8)
    ctx.a.set_frame(20)
    ctx.a.set_location(cube, (0.0, 0.0, 1.4))
    ctx.a.keyframe(cube, "location", frame=20)
    ctx.note("ex_z8", _z(ctx, 8))
    ctx.note("ex_z20", _z(ctx, 20))
    ctx.a.set_action(cube, "Jump")
    ctx.note("orig_z8", _z(ctx, 8))
    ctx.note("orig_z20", _z(ctx, 20))


def _bl27_02_check(ctx):
    return [
        ("屈伸を1.5倍に誇張した",
         ctx.evidence.get("ex_z8") == -0.45
         and ctx.evidence.get("orig_z8") == -0.3, ""),
        ("跳躍を+0.2m高くした",
         ctx.evidence.get("ex_z20") == 1.4
         and ctx.evidence.get("orig_z20") == 1.2, ""),
    ]


# BL-27-03 予備動作の差し込み -----------------------------------------------------

def _bl27_03_solve(ctx):
    cube = _cube(ctx)
    ctx.a.move_keyframes(cube, 6, frames={14, 20, 28, 36})
    ctx.a.set_frame(14)
    ctx.a.set_location(cube, (0.0, 0.0, -0.3))
    ctx.a.keyframe(cube, "location", frame=14)
    ctx.a.set_frame_range(1, 46)
    ctx.note("frames", _frames(ctx))
    ctx.note("z14", _z(ctx, 14))
    ctx.note("z20", _z(ctx, 20))
    ctx.note("range", (ctx.bpy.context.scene.frame_start,
                        ctx.bpy.context.scene.frame_end))


def _bl27_03_check(ctx):
    return [
        ("跳躍以降が+6Fずれた",
         ctx.evidence.get("frames") == [1, 8, 14, 20, 26, 34, 42]
         and ctx.evidence.get("range") == (1, 46), ""),
        ("空いた位置へ予備動作を差し込んだ",
         ctx.evidence.get("z14") == -0.3
         and ctx.evidence.get("z20") == 0.0, ""),
    ]


# BL-27-04 急加速・急停止 ---------------------------------------------------------

def _bl27_04_solve(ctx):
    cube = _cube(ctx)
    ctx.a.set_keyframe_handle(cube, "location", 2, 28, "LEFT", -2, 1.2)
    ctx.a.set_keyframe_handle(cube, "location", 2, 28, "RIGHT", 8, 0.0)
    values = {f: _z(ctx, f) for f in (27, 28, 29)}
    ctx.note("values", values)
    ctx.note("approach_drop", round(values[27] - values[28], 4))
    ctx.note("after_rise", round(abs(values[29] - values[28]), 4))


def _bl27_04_check(ctx):
    return [
        ("着地直前は急降下した",
         ctx.evidence.get("approach_drop", 0) > 0.05, ""),
        ("着地後はピタッと止まった",
         ctx.evidence.get("after_rise", 9)
         < ctx.evidence.get("approach_drop", 0), ""),
    ]


# BL-27-05 Idleループの滑らかさ ---------------------------------------------------

def _setup_idle(ctx):
    _make_biped(ctx)
    _make_breathing(ctx)


def _bl27_05_solve(ctx):
    arm = ctx.obj("Armature")
    ctx.a.set_keyframe_handle(arm, 'pose.bones["Hips"].location', 2, 1,
                              "RIGHT", 5, 0.0)
    ctx.a.set_keyframe_handle(arm, 'pose.bones["Hips"].location', 2, 49,
                              "LEFT", -5, 0.0)
    values = {f: _hips_z(ctx, f) for f in (48, 49, 50)}
    ctx.note("values", values)
    ctx.note("slope_diff",
             round(abs((values[49] - values[48])
                       - (values[50] - values[49])), 5))
    visited = ctx.a.play_loop(150)
    ctx.note("loop_starts", visited.count(1))
    fc = ctx.a.fcurve(arm, 'pose.bones["Hips"].location', 2)
    ctx.note("cycles", [m.get("type") for m in fc.modifiers])


def _bl27_05_check(ctx):
    return [
        ("3ループ再生できた",
         ctx.evidence.get("loop_starts", 0) >= 3
         and ctx.evidence.get("cycles") == ["CYCLES"], ""),
        ("継ぎ目の傾きが揃った",
         ctx.evidence.get("slope_diff", 9) < 0.001, ""),
    ]


# BL-27-06 アクション管理 ---------------------------------------------------------

def _bl27_06_solve(ctx):
    cube = _cube(ctx)
    jump = ctx.a.action(cube)
    ctx.a.set_action_fake_user(jump, True)
    temp = ctx.a.new_action(cube, "Jump_Temp", duplicate=True)
    ctx.note("names_before",
             sorted(a.name for a in ctx.bpy.data.actions))
    removed = ctx.a.unlink_action(cube, temp)
    ctx.note("removed", removed)
    ctx.note("names_after",
             sorted(a.name for a in ctx.bpy.data.actions))
    ctx.a.set_action(cube, "Jump")
    ctx.note("active", ctx.a.action(cube).name)
    ctx.note("fake_user", jump.use_fake_user)


def _bl27_06_check(ctx):
    return [
        ("不要な複製をリンク解除して消した",
         ctx.evidence.get("removed") is True
         and ctx.evidence.get("names_after") == ["Jump"], ""),
        ("本体アクションはフェイクユーザーで残った",
         ctx.evidence.get("active") == "Jump"
         and ctx.evidence.get("fake_user") is True, ""),
    ]


# BL-27-07 Clean Keyframes --------------------------------------------------------

def _bl27_07_solve(ctx):
    cube = _cube(ctx)
    ctx.a.new_action(cube, "Jump_Clean", duplicate=True)
    ctx.a.set_frame(4)
    ctx.a.set_location(cube, (0.0, 0.0, -0.1286))
    ctx.a.keyframe(cube, "location", frame=4)
    ctx.a.set_frame(1)
    ctx.a.keyframe(cube, "rotation_euler", frame=1)
    ctx.a.set_frame(36)
    ctx.a.keyframe(cube, "rotation_euler", frame=36)
    sample_frames = (1, 4, 8, 20, 28)
    ctx.note("values_before", [_z(ctx, f) for f in sample_frames])
    removed = ctx.a.clean_keyframes(cube)
    ctx.note("clean_removed", removed)
    static_removed = ctx.a.delete_static_channels(cube)
    ctx.note("static_removed", static_removed)
    ctx.note("values_after", [_z(ctx, f) for f in sample_frames])
    ctx.note("frames", _frames(ctx))


def _bl27_07_check(ctx):
    before = ctx.evidence.get("values_before") or []
    after = ctx.evidence.get("values_after") or []
    return [
        ("冗長キーがCleanで消えた",
         ctx.evidence.get("clean_removed", 0) >= 1
         and 4 not in (ctx.evidence.get("frames") or []), ""),
        ("静止チャンネルが削除された",
         len(ctx.evidence.get("static_removed") or []) >= 1, ""),
        ("動きは変わらなかった",
         len(before) == len(after)
         and all(abs(a - b) < 0.01 for a, b in zip(before, after)),
         f"before={before} after={after}"),
    ]


# BL-27-08 動画出力 ---------------------------------------------------------------

def _bl27_08_solve(ctx):
    path = ctx.path("preview.mp4")
    ctx.a.set_render_settings(filepath=path, file_format="FFMPEG",
                              fps=24)
    ctx.a.render_animation()
    ctx.note("file_exists", os.path.exists(path))
    manifest = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            manifest = json.load(fh)
    ctx.note("manifest", manifest)
    visited = ctx.a.play_loop(10)
    ctx.note("visited", visited[:3])


def _bl27_08_check(ctx):
    manifest = ctx.evidence.get("manifest") or {}
    return [
        ("FFmpeg形式で動画を書き出した",
         ctx.evidence.get("file_exists") is True
         and manifest.get("frames") == 40
         and manifest.get("fps") == 24, f"{manifest}"),
        ("再生確認ができた",
         ctx.evidence.get("visited") == [1, 2, 3], ""),
    ]


# BL-27-SUMMARY ------------------------------------------------------------------

def _bl27_summary_solve(ctx):
    cube = _cube(ctx)
    ctx.a.new_action(cube, "Jump_Final", duplicate=True)
    ctx.a.set_action_fake_user(ctx.a.action(cube), True)
    for frame, name in ((1, "構え"), (8, "予備動作"), (14, "跳躍"),
                        (20, "頂点"), (28, "着地"), (36, "戻り")):
        ctx.a.set_timeline_marker(frame, name)
    ctx.a.set_frame(8)
    ctx.a.set_location(cube, (0.0, 0.0, -0.45))
    ctx.a.keyframe(cube, "location", frame=8)
    ctx.a.set_frame(20)
    ctx.a.set_location(cube, (0.0, 0.0, 1.4))
    ctx.a.keyframe(cube, "location", frame=20)
    ctx.a.set_keyframe_handle(cube, "location", 2, 28, "LEFT", -2, 1.2)
    ctx.a.set_keyframe_handle(cube, "location", 2, 28, "RIGHT", 8, 0.0)
    ctx.a.clean_keyframes(cube)
    ctx.a.delete_static_channels(cube)
    path = ctx.path("jump_final.mp4")
    ctx.a.set_render_settings(filepath=path, file_format="FFMPEG",
                              fps=24)
    ctx.a.render_animation()
    ctx.note("markers", _markers(ctx))
    ctx.note("z8", _z(ctx, 8))
    ctx.note("z20", _z(ctx, 20))
    ctx.note("video_exists", os.path.exists(path))
    ctx.note("active", ctx.a.action(cube).name)
    ctx.note("fake_user", ctx.a.action(cube).use_fake_user)


def _bl27_summary_check(ctx):
    return [
        ("Jump_Finalとして全工程を仕上げた",
         ctx.evidence.get("active") == "Jump_Final"
         and ctx.evidence.get("fake_user") is True
         and len(ctx.evidence.get("markers") or []) == 6, ""),
        ("誇張と着地カーブが入った",
         ctx.evidence.get("z8") == -0.45
         and ctx.evidence.get("z20") == 1.4, ""),
        ("動画を書き出した",
         ctx.evidence.get("video_exists") is True, ""),
    ]


SOLUTIONS = {
    "BL-27-01": Solution(_bl27_01_solve, setup=_setup_jump,
                         check=_bl27_01_check),
    "BL-27-02": Solution(_bl27_02_solve, setup=_setup_jump,
                         check=_bl27_02_check),
    "BL-27-03": Solution(_bl27_03_solve, setup=_setup_jump,
                         check=_bl27_03_check),
    "BL-27-04": Solution(_bl27_04_solve, setup=_setup_jump,
                         check=_bl27_04_check),
    "BL-27-05": Solution(_bl27_05_solve, setup=_setup_idle,
                         check=_bl27_05_check),
    "BL-27-06": Solution(_bl27_06_solve, setup=_setup_jump,
                         check=_bl27_06_check),
    "BL-27-07": Solution(_bl27_07_solve, setup=_setup_jump,
                         check=_bl27_07_check),
    "BL-27-08": Solution(_bl27_08_solve, setup=_setup_jump,
                         check=_bl27_08_check),
    "BL-27-SUMMARY": Solution(_bl27_summary_solve, setup=_setup_jump,
                              check=_bl27_summary_check),
}
