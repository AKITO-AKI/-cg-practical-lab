"""BL-23（Animation基礎）の解答。"""

from ..harness import Solution


def _cube(ctx):
    return ctx.obj("Cube")


def _loc(ctx, frame):
    ctx.a.set_frame(frame)
    return tuple(round(float(v), 4) for v in _cube(ctx).location)


def _key_frames(ctx):
    action = ctx.a.action(_cube(ctx))
    return action.keyframe_frames() if action else []


def _setup_move(ctx):
    cube = _cube(ctx)
    ctx.a.set_frame(1)
    ctx.a.set_location(cube, (0.0, 0.0, 0.0))
    ctx.a.keyframe(cube, "location", frame=1)
    ctx.a.set_frame(50)
    ctx.a.set_location(cube, (2.0, 0.0, 0.0))
    ctx.a.keyframe(cube, "location", frame=50)
    ctx.a.set_frame(1)


# BL-23-01 タイムライン -----------------------------------------------------------

def _bl23_01_solve(ctx):
    scene = ctx.bpy.context.scene
    ctx.a.set_frame_range(1, 250)
    ctx.note("range", (scene.frame_start, scene.frame_end))
    ctx.a.set_frame(50)
    ctx.note("frame_50", scene.frame_current)
    visited = []
    for frame in (1, 25, 50, 100):
        ctx.a.set_frame(frame)
        visited.append(scene.frame_current)
    ctx.note("scrubbed", visited)
    ctx.note("location", tuple(round(float(v), 3)
                                for v in _cube(ctx).location))


def _bl23_01_check(ctx):
    return [
        ("Endを250にした", ctx.evidence.get("range") == (1, 250), ""),
        ("スクラブでフレームを移動できた",
         ctx.evidence.get("frame_50") == 50
         and ctx.evidence.get("scrubbed") == [1, 25, 50, 100], ""),
        ("キー無しではオブジェクトは動かない",
         ctx.evidence.get("location") == (0.0, 0.0, 0.0), ""),
    ]


# BL-23-02 キーフレーム -----------------------------------------------------------

def _bl23_02_solve(ctx):
    cube = _cube(ctx)
    ctx.a.set_frame(1)
    ctx.a.keyframe(cube, "location", frame=1)
    ctx.a.set_frame(50)
    ctx.a.set_location(cube, (2.0, 0.0, 0.0))
    ctx.a.keyframe(cube, "location", frame=50)
    ctx.note("frames", _key_frames(ctx))
    ctx.note("loc_1", _loc(ctx, 1))
    ctx.note("loc_25", _loc(ctx, 25))
    ctx.note("loc_50", _loc(ctx, 50))


def _bl23_02_check(ctx):
    mid = (ctx.evidence.get("loc_25") or (0, 0, 0))[0]
    return [
        ("F1とF50へ位置キーを打った",
         ctx.evidence.get("frames") == [1, 50], ""),
        ("中間フレームで補間移動した",
         ctx.evidence.get("loc_1") == (0.0, 0.0, 0.0)
         and 0.5 < mid < 1.5
         and ctx.evidence.get("loc_50") == (2.0, 0.0, 0.0),
         f"mid={mid}"),
    ]


# BL-23-03 再生とループ -----------------------------------------------------------

def _bl23_03_solve(ctx):
    ctx.a.set_frame_range(1, 50)
    visited = ctx.a.play_loop(55)
    ctx.note("visited_head", visited[:3])
    ctx.note("visited_wrap", visited[49:53])
    ctx.note("frames", _key_frames(ctx))
    ctx.note("range", (ctx.bpy.context.scene.frame_start,
                        ctx.bpy.context.scene.frame_end))


def _bl23_03_check(ctx):
    return [
        ("範囲を1〜50にした", ctx.evidence.get("range") == (1, 50), ""),
        ("再生が末尾から先頭へループした",
         ctx.evidence.get("visited_wrap") == [50, 1, 2, 3], ""),
        ("キー印のフレームが残っている",
         ctx.evidence.get("frames") == [1, 50], ""),
    ]


# BL-23-04 フレームレート ---------------------------------------------------------

def _bl23_04_solve(ctx):
    ctx.a.set_render_settings(fps=24)
    ctx.note("fps_24", ctx.bpy.context.scene.render.fps)
    ctx.note("seconds_24", round(49 / 24.0, 3))
    ctx.a.set_render_settings(fps=12)
    ctx.note("fps_12", ctx.bpy.context.scene.render.fps)
    ctx.note("seconds_12", round(49 / 12.0, 3))
    ctx.a.set_render_settings(fps=24)
    ctx.note("fps_final", ctx.bpy.context.scene.render.fps)


def _bl23_04_check(ctx):
    return [
        ("24fpsでは50Fが約2秒",
         ctx.evidence.get("fps_24") == 24
         and abs(ctx.evidence.get("seconds_24", 0) - 2.042) < 0.01, ""),
        ("12fpsでは約4秒で2倍の長さ",
         ctx.evidence.get("fps_12") == 12
         and abs(ctx.evidence.get("seconds_12", 0)
                 - ctx.evidence.get("seconds_24", 0) * 2) < 0.01, ""),
        ("最終fpsを24へ戻した", ctx.evidence.get("fps_final") == 24, ""),
    ]


# BL-23-05 フレーム範囲 -----------------------------------------------------------

def _bl23_05_solve(ctx):
    ctx.a.set_frame_range(20, 60)
    visited = ctx.a.play_loop(45)
    ctx.note("range", (ctx.bpy.context.scene.frame_start,
                        ctx.bpy.context.scene.frame_end))
    ctx.note("visited_min", min(visited))
    ctx.note("visited_max", max(visited))
    ctx.note("visited_wrap", visited[40:43])


def _bl23_05_check(ctx):
    return [
        ("範囲を20〜60へ変更した",
         ctx.evidence.get("range") == (20, 60), ""),
        ("再生範囲が20〜60に収まった",
         ctx.evidence.get("visited_min") == 20
         and ctx.evidence.get("visited_max") == 60
         and ctx.evidence.get("visited_wrap") == [60, 20, 21], ""),
    ]


# BL-23-06 キーの追加と削除 -------------------------------------------------------

def _bl23_06_solve(ctx):
    cube = _cube(ctx)
    ctx.a.set_frame(25)
    ctx.a.set_location(cube, (1.0, 0.0, 0.0))
    ctx.a.keyframe(cube, "location", frame=25)
    ctx.note("frames_added", _key_frames(ctx))
    ctx.a.delete_keyframes(cube, {25})
    ctx.note("frames_deleted", _key_frames(ctx))
    ctx.a.undo()
    ctx.note("frames_restored", _key_frames(ctx))


def _bl23_06_check(ctx):
    return [
        ("F25へキーを追加した",
         ctx.evidence.get("frames_added") == [1, 25, 50], ""),
        ("Dope Sheet相当の削除でキーが消えた",
         ctx.evidence.get("frames_deleted") == [1, 50], ""),
        ("Ctrl+Zでキーが復活した",
         ctx.evidence.get("frames_restored") == [1, 25, 50], ""),
    ]


# BL-23-07 再生操作 ---------------------------------------------------------------

def _bl23_07_solve(ctx):
    scene = ctx.bpy.context.scene
    sequence = []
    ctx.a.frame_jump(50)
    sequence.append(scene.frame_current)
    ctx.a.set_frame(49)
    sequence.append(scene.frame_current)
    ctx.a.frame_jump(1)
    sequence.append(scene.frame_current)
    ctx.a.play_animation(5)
    sequence.append(scene.frame_current)
    ctx.a.set_frame(30)
    sequence.append(scene.frame_current)
    ctx.note("sequence", sequence)
    ctx.note("loc_30", tuple(round(float(v), 4)
                              for v in _cube(ctx).location))


def _bl23_07_check(ctx):
    loc30 = (ctx.evidence.get("loc_30") or (0, 0, 0))[0]
    return [
        ("端ジャンプ・コマ送り・再生・スクラブができた",
         ctx.evidence.get("sequence") == [50, 49, 1, 6, 30], ""),
        ("スクラブ位置で補間が効いている",
         0.0 < loc30 < 2.0, f"x={loc30}"),
    ]


# BL-23-SUMMARY ------------------------------------------------------------------

def _bl23_summary_solve(ctx):
    cube = _cube(ctx)
    action = ctx.a.action(cube)
    if action is not None:
        ctx.a.delete_keyframes(cube, set(action.keyframe_frames()))
    ctx.a.set_frame_range(1, 60)
    ctx.a.set_frame(1)
    ctx.a.set_transform(cube, location=(0.0, 0.0, 0.0),
                        rotation_degrees=(0.0, 0.0, 0.0))
    ctx.a.keyframe_object(cube, frame=1)
    ctx.a.set_frame(30)
    ctx.a.set_transform(cube, location=(2.0, 0.0, 1.0),
                        rotation_degrees=(0.0, 0.0, 90.0))
    ctx.a.keyframe_object(cube, frame=30)
    ctx.a.set_frame(60)
    ctx.a.set_transform(cube, location=(0.0, 0.0, 0.0),
                        rotation_degrees=(0.0, 0.0, 0.0))
    ctx.a.keyframe_object(cube, frame=60)
    ctx.note("frames", _key_frames(ctx))
    ctx.note("loc_30", _loc(ctx, 30))
    ctx.note("loc_45", _loc(ctx, 45))
    ctx.note("loc_60", _loc(ctx, 60))
    ctx.a.set_frame(30)
    ctx.note("rot_z_30", round(float(cube.rotation_euler[2]), 4))
    ctx.note("range", (ctx.bpy.context.scene.frame_start,
                        ctx.bpy.context.scene.frame_end))


def _bl23_summary_check(ctx):
    loc45 = ctx.evidence.get("loc_45") or (0, 0, 0)
    return [
        ("キーを全削除してF1/F30/F60へ打ち直した",
         ctx.evidence.get("frames") == [1, 30, 60]
         and ctx.evidence.get("range") == (1, 60), ""),
        ("F30で位置と回転が頂点になった",
         ctx.evidence.get("loc_30") == (2.0, 0.0, 1.0)
         and abs(ctx.evidence.get("rot_z_30", 0) - 1.5708) < 0.01, ""),
        ("F60で往復して元へ戻った",
         ctx.evidence.get("loc_60") == (0.0, 0.0, 0.0)
         and 0.0 < loc45[0] < 2.0, ""),
    ]


SOLUTIONS = {
    "BL-23-01": Solution(_bl23_01_solve, check=_bl23_01_check),
    "BL-23-02": Solution(_bl23_02_solve, check=_bl23_02_check),
    "BL-23-03": Solution(_bl23_03_solve, setup=_setup_move,
                         check=_bl23_03_check),
    "BL-23-04": Solution(_bl23_04_solve, setup=_setup_move,
                         check=_bl23_04_check),
    "BL-23-05": Solution(_bl23_05_solve, setup=_setup_move,
                         check=_bl23_05_check),
    "BL-23-06": Solution(_bl23_06_solve, setup=_setup_move,
                         check=_bl23_06_check),
    "BL-23-07": Solution(_bl23_07_solve, setup=_setup_move,
                         check=_bl23_07_check),
    "BL-23-SUMMARY": Solution(_bl23_summary_solve, setup=_setup_move,
                              check=_bl23_summary_check),
}
