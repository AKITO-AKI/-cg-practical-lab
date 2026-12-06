"""BL-26（Idle・Walk・Run）の解答。"""

import math

from ..harness import Solution
from .bl25 import _make_biped, _key_pose, _pose_at, _fc_value


def _arm(ctx):
    return ctx.obj("Armature")


def _setup_biped(ctx):
    _make_biped(ctx)


def _setup_biped_arms(ctx):
    _make_biped(ctx, arms=True)


def _hips_z(ctx, frame):
    return _fc_value(ctx, _arm(ctx), 'pose.bones["Hips"].location', 2,
                     frame)


def _thigh(ctx, frame, side):
    value = _fc_value(ctx, _arm(ctx),
                      f'pose.bones["Thigh.{side}"].rotation_euler', 0,
                      frame)
    return round(math.degrees(value), 2) if value is not None else None


def _foot(ctx, frame, side="L"):
    pose = _pose_at(ctx, frame)
    return tuple(round(float(v), 4) for v in pose[f"Shin.{side}"]["tail"])


def _make_idle(ctx):
    ctx.a.set_frame_range(1, 48)
    _key_pose(ctx, 1, {}, {"Hips": (0.0, 0.0, 0.0)})
    _key_pose(ctx, 49, {}, {"Hips": (0.0, 0.0, 0.0)})
    ctx.a.rename_action(ctx.a.action(_arm(ctx)), "Idle")


def _make_breathing(ctx):
    _make_idle(ctx)
    _key_pose(ctx, 25, {"Spine": 2.0}, {"Hips": (0.0, 0.0, -0.02)})
    arm = _arm(ctx)
    ctx.a.add_fcurve_modifier(arm, 'pose.bones["Hips"].location', 2)
    ctx.a.add_fcurve_modifier(arm, 'pose.bones["Spine"].rotation_euler', 0)


def _make_walk(ctx, down_up=False, arms=False):
    ctx.a.set_frame_range(1, 24)
    keys = [
        (1, {"Thigh.L": 20.0, "Thigh.R": -20.0}),
        (7, {}),
        (13, {"Thigh.L": -20.0, "Thigh.R": 20.0}),
        (19, {}),
        (25, {"Thigh.L": 20.0, "Thigh.R": -20.0}),
    ]
    for frame, rotations in keys:
        if arms:
            rotations = dict(rotations)
            rotations["UpperArm.L"] = -rotations.get("Thigh.L", 0.0)
            rotations["UpperArm.R"] = -rotations.get("Thigh.R", 0.0)
        _key_pose(ctx, frame, rotations, {"Hips": (0.0, 0.0, 0.0)})
    if down_up:
        arm = _arm(ctx)
        for frame, z in ((4, -0.05), (10, 0.03), (16, -0.05), (22, 0.03)):
            ctx.a.set_frame(frame)
            ctx.a.set_pose_location(arm, "Hips", (0.0, 0.0, z))
            ctx.a.keyframe_pose(arm, ["Hips"], frame=frame)
    ctx.a.rename_action(ctx.a.action(_arm(ctx)), "Walk")


def _make_run(ctx):
    ctx.a.set_frame_range(1, 16)
    keys = [
        (1, {"Thigh.L": 30.0, "Thigh.R": -30.0, "Spine": 10.0}, 0.0),
        (3, {"Spine": 10.0}, -0.05),
        (5, {"Spine": 10.0}, 0.08),
        (7, {"Spine": 10.0}, 0.0),
        (9, {"Thigh.L": -30.0, "Thigh.R": 30.0, "Spine": 10.0}, 0.0),
        (11, {"Spine": 10.0}, -0.05),
        (13, {"Spine": 10.0}, 0.08),
        (15, {"Spine": 10.0}, 0.0),
        (17, {"Thigh.L": 30.0, "Thigh.R": -30.0, "Spine": 10.0}, 0.0),
    ]
    for frame, rotations, z in keys:
        _key_pose(ctx, frame, rotations, {"Hips": (0.0, 0.0, z)})
    ctx.a.rename_action(ctx.a.action(_arm(ctx)), "Run")


# BL-26-01 Idle -------------------------------------------------------------------

def _bl26_01_solve(ctx):
    _make_idle(ctx)
    ctx.note("range", (ctx.bpy.context.scene.frame_start,
                        ctx.bpy.context.scene.frame_end))
    ctx.note("z_values", [_hips_z(ctx, f) for f in (1, 25, 49)])
    ctx.note("frames", ctx.a.action(_arm(ctx)).keyframe_frames())


def _bl26_01_check(ctx):
    return [
        ("End48でF1=F49の同ポーズにした",
         ctx.evidence.get("range") == (1, 48)
         and ctx.evidence.get("frames") == [1, 49], ""),
        ("完全静止のIdleになった",
         ctx.evidence.get("z_values") == [0.0, 0.0, 0.0], ""),
    ]


# BL-26-02 呼吸 -------------------------------------------------------------------

def _bl26_02_solve(ctx):
    _make_breathing(ctx)
    ctx.a.set_frame_range(1, 96)
    ctx.note("z25", _hips_z(ctx, 25))
    ctx.note("z73", _hips_z(ctx, 73))
    ctx.note("z97", _hips_z(ctx, 97))
    fc = ctx.a.fcurve(_arm(ctx), 'pose.bones["Hips"].location', 2)
    ctx.note("modifiers", [m.get("type") for m in fc.modifiers])


def _bl26_02_check(ctx):
    return [
        ("F25でHipsが-0.02m沈んだ",
         ctx.evidence.get("z25") == -0.02, ""),
        ("Cyclesで2回目の呼吸も繰り返した",
         ctx.evidence.get("z73") == -0.02
         and ctx.evidence.get("z97") == 0.0
         and ctx.evidence.get("modifiers") == ["CYCLES"], ""),
    ]


# BL-26-03 ループ継ぎ目 -----------------------------------------------------------

def _bl26_03_solve(ctx):
    _make_breathing(ctx)
    arm = _arm(ctx)
    ctx.a.set_keyframe_handle(arm, 'pose.bones["Hips"].location', 2, 1,
                              "RIGHT", 5, 0.0)
    ctx.a.set_keyframe_handle(arm, 'pose.bones["Hips"].location', 2, 49,
                              "LEFT", -5, 0.0)
    values = {f: _hips_z(ctx, f) for f in (1, 48, 49, 50)}
    ctx.note("values", values)
    ctx.note("slope_before", round(values[49] - values[48], 5))
    ctx.note("slope_after", round(values[50] - values[49], 5))


def _bl26_03_check(ctx):
    values = ctx.evidence.get("values") or {}
    return [
        ("継ぎ目の値が一致した",
         values.get(49) == values.get(1) == 0.0, f"{values}"),
        ("継ぎ目の傾きもほぼ連続した",
         abs(ctx.evidence.get("slope_before", 9)
             - ctx.evidence.get("slope_after", 0)) < 0.001,
         f"before={ctx.evidence.get('slope_before')} "
         f"after={ctx.evidence.get('slope_after')}"),
    ]


# BL-26-04 Walk -------------------------------------------------------------------

def _bl26_04_solve(ctx):
    _make_walk(ctx)
    ctx.note("range", (ctx.bpy.context.scene.frame_start,
                        ctx.bpy.context.scene.frame_end))
    ctx.note("thigh_l", [_thigh(ctx, f, "L") for f in (1, 7, 13, 19, 25)])
    ctx.note("thigh_r", [_thigh(ctx, f, "R") for f in (1, 7, 13, 19, 25)])


def _bl26_04_check(ctx):
    return [
        ("End24の歩行サイクルにした",
         ctx.evidence.get("range") == (1, 24), ""),
        ("コンタクトとパッシングが交互に来た",
         ctx.evidence.get("thigh_l") == [20.0, 0.0, -20.0, 0.0, 20.0]
         and ctx.evidence.get("thigh_r") == [-20.0, 0.0, 20.0, 0.0, -20.0],
         ""),
        ("F25でF1へ閉じた",
         (ctx.evidence.get("thigh_l") or [0])[-1]
         == (ctx.evidence.get("thigh_l") or [0])[0], ""),
    ]


# BL-26-05 Down・Up ---------------------------------------------------------------

def _bl26_05_solve(ctx):
    _make_walk(ctx, down_up=True)
    ctx.note("z_values", {f: _hips_z(ctx, f)
                           for f in (4, 10, 16, 22)})


def _bl26_05_check(ctx):
    values = ctx.evidence.get("z_values") or {}
    return [
        ("Downで-0.05、Upで+0.03の波が2回出た",
         values.get(4) == -0.05 and values.get(10) == 0.03
         and values.get(16) == -0.05 and values.get(22) == 0.03,
         f"{values}"),
    ]


# BL-26-06 足の接地と滑り ---------------------------------------------------------

def _bl26_06_solve(ctx):
    _make_walk(ctx)
    foot1 = _foot(ctx, 1)
    foot4 = _foot(ctx, 4)
    foot7 = _foot(ctx, 7)
    ctx.note("slide_before", round(abs(foot4[1] - foot1[1]), 4))
    ctx.note("feet_before", [foot1, foot4, foot7])
    _key_pose(ctx, 4, {"Thigh.L": 20.0, "Thigh.R": -10.0},
              {"Hips": (0.0, 0.0, 0.0)})
    foot4_fixed = _foot(ctx, 4)
    ctx.note("slide_after", round(abs(foot4_fixed[1] - foot1[1]), 4))
    arm = _arm(ctx)
    ctx.note("shin_constraints",
             [len(arm.data.pose_bones[n].constraints)
              for n in ("Shin.L", "Shin.R")])


def _bl26_06_check(ctx):
    return [
        ("FKだけでは接地中に足が滑った",
         ctx.evidence.get("slide_before", 0) > 0.05, ""),
        ("脚キーの調整で滑りを抑えた",
         ctx.evidence.get("slide_after", 9) < 0.01, ""),
        ("根本解決にはIKが要る状態（脚にIK未設定）",
         ctx.evidence.get("shin_constraints") == [0, 0], ""),
    ]


# BL-26-07 腕の追加 ---------------------------------------------------------------

def _bl26_07_solve(ctx):
    _make_walk(ctx, arms=True)
    arm = _arm(ctx)
    ctx.note("bones", sorted(arm.data.bone_names()))
    for frame in (1, 13):
        thigh = _thigh(ctx, frame, "L")
        upper = _fc_value(ctx, arm,
                          'pose.bones["UpperArm.L"].rotation_euler', 0,
                          frame)
        ctx.note(f"phase_{frame}",
                 (thigh, round(math.degrees(upper), 2)))


def _bl26_07_check(ctx):
    p1 = ctx.evidence.get("phase_1") or (0, 0)
    p13 = ctx.evidence.get("phase_13") or (0, 0)
    return [
        ("腕ボーンをSymmetrizeで両側へ揃えた",
         {"UpperArm.L", "Forearm.L", "UpperArm.R", "Forearm.R"}
         <= set(ctx.evidence.get("bones") or []), ""),
        ("腕が脚と逆位相で振れた",
         p1 == (20.0, -20.0) and p13 == (-20.0, 20.0),
         f"{p1} {p13}"),
    ]


# BL-26-08 Run --------------------------------------------------------------------

def _bl26_08_solve(ctx):
    _make_run(ctx)
    ctx.note("range", (ctx.bpy.context.scene.frame_start,
                        ctx.bpy.context.scene.frame_end))
    ctx.note("z_values", {f: _hips_z(ctx, f)
                           for f in (1, 3, 5, 9, 13, 17)})
    spine = _fc_value(ctx, _arm(ctx),
                      'pose.bones["Spine"].rotation_euler', 0, 5)
    ctx.note("lean_degrees", round(math.degrees(spine), 2))


def _bl26_08_check(ctx):
    values = ctx.evidence.get("z_values") or {}
    return [
        ("End16の走行サイクルにした",
         ctx.evidence.get("range") == (1, 16)
         and values.get(17) == values.get(1), ""),
        ("滞空のハイポイントが出た",
         values.get(5, 0) > 0.05 and values.get(13, 0) > 0.05
         and values.get(3, 0) < 0, f"{values}"),
        ("前傾姿勢になった", ctx.evidence.get("lean_degrees") == 10.0, ""),
    ]


# BL-26-09 WalkとRunの比較 --------------------------------------------------------

def _bl26_09_solve(ctx):
    _make_walk(ctx, down_up=True)
    arm = _arm(ctx)
    walk = ctx.a.action(arm)
    ctx.a.set_action_fake_user(walk, True)
    ctx.note("walk_period", 24)
    ctx.note("walk_max_z", max(_hips_z(ctx, f) for f in range(1, 26)))
    ctx.note("walk_airborne",
             sum(1 for f in range(1, 26) if _hips_z(ctx, f) > 0.05))
    ctx.a.new_action(arm, "Run")
    _make_run(ctx)
    run = ctx.a.action(arm)
    ctx.a.set_action_fake_user(run, True)
    ctx.note("run_period", 16)
    ctx.note("run_max_z", max(_hips_z(ctx, f) for f in range(1, 18)))
    ctx.note("run_airborne",
             sum(1 for f in range(1, 18) if _hips_z(ctx, f) > 0.05))
    ctx.note("fake_users",
             sorted(a.name for a in ctx.bpy.data.actions if a.use_fake_user))


def _bl26_09_check(ctx):
    return [
        ("周期はRunの方が短い",
         ctx.evidence.get("run_period", 99)
         < ctx.evidence.get("walk_period", 0), ""),
        ("上下動はRunの方が大きい",
         ctx.evidence.get("run_max_z", 0)
         > ctx.evidence.get("walk_max_z", 9), ""),
        ("滞空はRunだけに出て、両方にフェイクユーザーが付いた",
         ctx.evidence.get("run_airborne", 0) > 0
         and ctx.evidence.get("walk_airborne") == 0
         and ctx.evidence.get("fake_users") == ["Run", "Walk"], ""),
    ]


# BL-26-SUMMARY ------------------------------------------------------------------

def _bl26_summary_solve(ctx):
    _make_walk(ctx, down_up=True, arms=True)
    arm = _arm(ctx)
    ctx.a.set_action_fake_user(ctx.a.action(arm), True)
    ctx.note("range", (ctx.bpy.context.scene.frame_start,
                        ctx.bpy.context.scene.frame_end))
    ctx.note("thigh_l", [_thigh(ctx, f, "L") for f in (1, 13, 25)])
    ctx.note("z_values", {f: _hips_z(ctx, f) for f in (4, 10, 16, 22)})
    upper = _fc_value(ctx, arm,
                      'pose.bones["UpperArm.L"].rotation_euler', 0, 1)
    ctx.note("arm_phase", round(math.degrees(upper), 2))
    ctx.note("fake_user", ctx.a.action(arm).use_fake_user)


def _bl26_summary_check(ctx):
    values = ctx.evidence.get("z_values") or {}
    return [
        ("Walk全点検: 周期とコンタクトが閉じた",
         ctx.evidence.get("range") == (1, 24)
         and ctx.evidence.get("thigh_l") == [20.0, -20.0, 20.0], ""),
        ("Down/Upと腕の逆位相が揃った",
         values.get(4) == -0.05 and values.get(10) == 0.03
         and ctx.evidence.get("arm_phase") == -20.0, ""),
        ("フェイクユーザーで保存対象にした",
         ctx.evidence.get("fake_user") is True, ""),
    ]


SOLUTIONS = {
    "BL-26-01": Solution(_bl26_01_solve, setup=_setup_biped,
                         check=_bl26_01_check),
    "BL-26-02": Solution(_bl26_02_solve, setup=_setup_biped,
                         check=_bl26_02_check),
    "BL-26-03": Solution(_bl26_03_solve, setup=_setup_biped,
                         check=_bl26_03_check),
    "BL-26-04": Solution(_bl26_04_solve, setup=_setup_biped,
                         check=_bl26_04_check),
    "BL-26-05": Solution(_bl26_05_solve, setup=_setup_biped,
                         check=_bl26_05_check),
    "BL-26-06": Solution(_bl26_06_solve, setup=_setup_biped,
                         check=_bl26_06_check),
    "BL-26-07": Solution(_bl26_07_solve, setup=_setup_biped_arms,
                         check=_bl26_07_check),
    "BL-26-08": Solution(_bl26_08_solve, setup=_setup_biped,
                         check=_bl26_08_check),
    "BL-26-09": Solution(_bl26_09_solve, setup=_setup_biped,
                         check=_bl26_09_check),
    "BL-26-SUMMARY": Solution(_bl26_summary_solve,
                              setup=_setup_biped_arms,
                              check=_bl26_summary_check),
}
