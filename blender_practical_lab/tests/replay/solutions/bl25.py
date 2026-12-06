"""BL-25（アニメーション原則・ポージング）の解答。"""

import math

from ..harness import Solution


def _arm(ctx):
    return ctx.obj("Armature")


def _make_chain(ctx):
    arm = ctx.a.add_armature((0.0, 0.0, 0.0))
    ctx.a.extrude_bone(arm, (0.0, 0.0, 1.0))
    ctx.a.extrude_bone(arm, (0.0, 0.0, 1.0))
    ctx.a.rename_bone(arm, "Bone", "Spine")
    ctx.a.rename_bone(arm, "Bone.001", "Chest")
    ctx.a.rename_bone(arm, "Bone.002", "Head")
    ctx.a.set_mode("OBJECT")
    return arm


def _make_biped(ctx, arms=False, tail=False):
    arm = ctx.a.add_armature((0.0, 0.0, 1.0))
    ctx.a.rename_bone(arm, "Bone", "Hips")
    ctx.a.set_bone_head_tail(arm, "Hips", tail=(0.0, 0.0, 1.3))
    ctx.a.add_bone(arm, "Spine", (0.0, 0.0, 1.3), (0.0, 0.0, 1.7),
                   parent="Hips", use_connect=True)
    ctx.a.add_bone(arm, "Chest", (0.0, 0.0, 1.7), (0.0, 0.0, 2.0),
                   parent="Spine", use_connect=True)
    ctx.a.add_bone(arm, "Head", (0.0, 0.0, 2.0), (0.0, 0.0, 2.3),
                   parent="Chest", use_connect=True)
    ctx.a.add_bone(arm, "Thigh.L", (-0.2, 0.0, 1.0), (-0.2, 0.0, 0.5),
                   parent="Hips", use_connect=False)
    ctx.a.add_bone(arm, "Shin.L", (-0.2, 0.0, 0.5), (-0.2, 0.0, 0.0),
                   parent="Thigh.L", use_connect=True)
    if arms:
        ctx.a.add_bone(arm, "UpperArm.L", (-0.3, 0.0, 1.9),
                       (-0.7, 0.0, 1.9), parent="Chest",
                       use_connect=False)
        ctx.a.add_bone(arm, "Forearm.L", (-0.7, 0.0, 1.9),
                       (-1.1, 0.0, 1.9), parent="UpperArm.L",
                       use_connect=True)
    if tail:
        ctx.a.add_bone(arm, "Tail.001", (0.0, 0.0, 2.0), (0.0, 0.5, 2.0),
                       parent="Head", use_connect=False)
        ctx.a.add_bone(arm, "Tail.002", (0.0, 0.5, 2.0), (0.0, 1.0, 2.0),
                       parent="Tail.001", use_connect=True)
    ctx.a.select_only(arm)
    ctx.a.set_mode("EDIT")
    ctx.bpy.ops.armature.symmetrize()
    ctx.a.set_mode("OBJECT")
    return arm


def _key_pose(ctx, frame, rotations=None, locations=None):
    arm = _arm(ctx)
    ctx.a.set_frame(frame)
    ctx.a.clear_pose(arm)
    for name, degrees in (rotations or {}).items():
        ctx.a.set_pose_rotation(arm, name, 0, degrees)
    for name, location in (locations or {}).items():
        ctx.a.set_pose_location(arm, name, location)
    ctx.a.keyframe_pose(arm, frame=frame)


def _pose_at(ctx, frame):
    ctx.a.set_frame(frame)
    return ctx.a.evaluate_pose(_arm(ctx))


def _tail_at(ctx, frame, name):
    return tuple(round(float(v), 4) for v in _pose_at(ctx, frame)[name]["tail"])


def _head_at(ctx, frame, name):
    return tuple(round(float(v), 4) for v in _pose_at(ctx, frame)[name]["head"])


def _fc_value(ctx, obj, path, index, frame):
    fc = ctx.a.fcurve(obj, path, index)
    return round(float(fc.evaluate(frame)), 4) if fc else None


# BL-25-01 3ポーズ ---------------------------------------------------------------

def _bl25_01_solve(ctx):
    ctx.a.set_frame_range(1, 40)
    _key_pose(ctx, 1, {})
    _key_pose(ctx, 20, {"Spine": 20.0, "Chest": 20.0, "Head": -10.0})
    _key_pose(ctx, 40, {"Spine": -15.0, "Chest": -10.0, "Head": 15.0})
    ctx.note("tip_stand", _tail_at(ctx, 1, "Head"))
    ctx.note("tip_crouch", _tail_at(ctx, 20, "Head"))
    ctx.note("tip_leanback", _tail_at(ctx, 40, "Head"))
    action = ctx.a.action(_arm(ctx))
    ctx.note("frames", action.keyframe_frames())


def _bl25_01_check(ctx):
    stand = ctx.evidence.get("tip_stand") or (0, 0, 0)
    crouch = ctx.evidence.get("tip_crouch") or (0, 0, 0)
    lean = ctx.evidence.get("tip_leanback") or (0, 0, 0)
    return [
        ("F1立ち・F20かがみ・F40のけぞりを打った",
         ctx.evidence.get("frames") == [1, 20, 40], ""),
        ("かがみで先端が下がって前へ出た",
         crouch[2] < stand[2] and crouch[1] < 0, ""),
        ("のけぞりで先端が後ろへ倒れた",
         lean[1] > 0, f"lean={lean}"),
    ]


# BL-25-02 二足リグ ---------------------------------------------------------------

def _bl25_02_solve(ctx):
    arm = _make_biped(ctx)
    ctx.note("bones", sorted(arm.data.bone_names()))
    _key_pose(ctx, 1,
              {"Thigh.L": 30.0, "Shin.L": -60.0,
               "Thigh.R": 30.0, "Shin.R": -60.0},
              {"Hips": (0.0, 0.0, -0.1)})
    ctx.note("foot_l", _tail_at(ctx, 1, "Shin.L"))
    ctx.note("foot_r", _tail_at(ctx, 1, "Shin.R"))
    ctx.note("hips", _head_at(ctx, 1, "Hips"))


def _bl25_02_check(ctx):
    bones = set(ctx.evidence.get("bones") or [])
    foot_l = ctx.evidence.get("foot_l") or (0, 0, 9)
    foot_r = ctx.evidence.get("foot_r") or (0, 0, 9)
    return [
        ("Symmetrizeで.R側が生成された",
         {"Hips", "Thigh.L", "Shin.L", "Thigh.R", "Shin.R"} <= bones, ""),
        ("構えポーズで両足が地面付近にある",
         abs(foot_l[2]) < 0.1 and abs(foot_r[2]) < 0.1
         and (ctx.evidence.get("hips") or (0, 0, 0))[2] == 0.9,
         f"L={foot_l} R={foot_r}"),
    ]


# BL-25-03 重心と支持範囲 ---------------------------------------------------------

def _setup_biped(ctx):
    _make_biped(ctx)


def _inside_support(point):
    return -0.2 <= point[0] <= 0.2 and -0.1 <= point[1] <= 0.1


def _bl25_03_solve(ctx):
    cog = ctx.a.add_empty("COG", location=(0.0, 0.0, 1.0))
    ctx.note("inside_center", _inside_support(tuple(cog.location)))
    ctx.a.set_location(cog, (0.5, 0.0, 1.0))
    ctx.note("inside_outside", _inside_support(tuple(cog.location)))
    ctx.a.set_location(cog, (0.0, 0.0, 1.0))
    ctx.note("cog_final", tuple(round(float(v), 3) for v in cog.location))
    ctx.note("foot_l", _tail_at(ctx, 1, "Shin.L"))
    ctx.note("foot_r", _tail_at(ctx, 1, "Shin.R"))


def _bl25_03_check(ctx):
    return [
        ("COGマーカーを置いた",
         ctx.evidence.get("cog_final") == (0.0, 0.0, 1.0), ""),
        ("支持範囲内では安定、外では不安定になる位置関係を確認した",
         ctx.evidence.get("inside_center") is True
         and ctx.evidence.get("inside_outside") is False, ""),
        ("両足が支持範囲の両端にある",
         (ctx.evidence.get("foot_l") or (0, 0, 0))[0] == -0.2
         and (ctx.evidence.get("foot_r") or (0, 0, 0))[0] == 0.2, ""),
    ]


# BL-25-04 片足立ち ---------------------------------------------------------------

def _bl25_04_solve(ctx):
    cog = ctx.a.add_empty("COG", location=(-0.2, 0.0, 1.0))
    _key_pose(ctx, 1,
              {"Thigh.L": 10.0, "Shin.L": -20.0,
               "Thigh.R": 60.0, "Shin.R": -30.0},
              {"Hips": (-0.2, 0.0, -0.05)})
    ctx.note("hips", _head_at(ctx, 1, "Hips"))
    ctx.note("foot_l", _tail_at(ctx, 1, "Shin.L"))
    ctx.note("foot_r", _tail_at(ctx, 1, "Shin.R"))
    ctx.note("cog_x", round(float(cog.location[0]), 3))


def _bl25_04_check(ctx):
    hips = ctx.evidence.get("hips") or (0, 0, 0)
    foot_r = ctx.evidence.get("foot_r") or (0, 0, 0)
    return [
        ("重心を支え足（左足）の上へ移した",
         hips[0] == -0.2 and ctx.evidence.get("cog_x") == -0.2, ""),
        ("右足が浮いた片足立ちになった",
         foot_r[2] > 0.15, f"foot_r={foot_r}"),
    ]


# BL-25-05 落下のタイミング -------------------------------------------------------

def _setup_cube(ctx):
    pass


def _bl25_05_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.set_frame(1)
    ctx.a.set_location(cube, (0.0, 0.0, 5.0))
    ctx.a.keyframe(cube, "location", frame=1)
    ctx.a.set_frame(10)
    ctx.a.set_location(cube, (0.0, 0.0, 0.0))
    ctx.a.keyframe(cube, "location", frame=10)
    ctx.a.set_interpolation(cube, "location", 2, "LINEAR")
    ctx.a.rename_action(ctx.a.action(cube), "FallFast")
    ctx.note("fast_z5", _fc_value(ctx, cube, "location", 2, 5))
    ctx.a.new_action(cube, "FallSlow", duplicate=True)
    ctx.a.move_keyframes(cube, 20, frames={10})
    ctx.note("slow_z5", _fc_value(ctx, cube, "location", 2, 5))
    ctx.note("slow_frames", ctx.a.action(cube).keyframe_frames())


def _bl25_05_check(ctx):
    return [
        ("10F落下は30F落下より早く落ちる",
         ctx.evidence.get("fast_z5", 9) < ctx.evidence.get("slow_z5", 0)
         and ctx.evidence.get("slow_frames") == [1, 30],
         f"fast={ctx.evidence.get('fast_z5')} "
         f"slow={ctx.evidence.get('slow_z5')}"),
    ]


# BL-25-06 加速する落下 -----------------------------------------------------------

def _bl25_06_solve(ctx):
    cube = ctx.obj("Cube")
    keys = [(1, 6.0), (3, 5.5), (6, 4.5), (10, 3.0), (15, 1.0)]
    for frame, z in keys:
        ctx.a.set_frame(frame)
        ctx.a.set_location(cube, (0.0, 0.0, z))
        ctx.a.keyframe(cube, "location", frame=frame)
    ctx.a.set_interpolation(cube, "location", 2, "LINEAR")
    speeds = []
    for (f1, z1), (f2, z2) in zip(keys, keys[1:]):
        speeds.append(round((z1 - z2) / (f2 - f1), 4))
    ctx.note("speeds", speeds)
    ctx.note("values", [_fc_value(ctx, cube, "location", 2, f)
                         for f, _z in keys])


def _bl25_06_check(ctx):
    speeds = ctx.evidence.get("speeds") or []
    return [
        ("指定キー配置で落下速度が増えていく",
         speeds == [0.25, 0.3333, 0.375, 0.4]
         and speeds == sorted(speeds), f"{speeds}"),
        ("カーブ値がキーどおり",
         ctx.evidence.get("values") == [6.0, 5.5, 4.5, 3.0, 1.0], ""),
    ]


# BL-25-07 ジャンプ予備動作 -------------------------------------------------------

def _bl25_07_solve(ctx):
    ctx.a.set_frame_range(1, 40)
    _key_pose(ctx, 1, {}, {"Hips": (0.0, 0.0, 0.0)})
    _key_pose(ctx, 8, {"Thigh.L": 30.0, "Thigh.R": 30.0,
                       "Shin.L": -60.0, "Shin.R": -60.0},
              {"Hips": (0.0, 0.0, -0.25)})
    _key_pose(ctx, 20, {}, {"Hips": (0.0, 0.0, 0.0)})
    _key_pose(ctx, 26, {"Thigh.L": -10.0, "Thigh.R": -10.0},
              {"Hips": (0.0, 0.0, 0.8)})
    _key_pose(ctx, 40, {}, {"Hips": (0.0, 0.0, 0.0)})
    ctx.note("hips_z8", _head_at(ctx, 8, "Hips")[2])
    ctx.note("hips_z26", _head_at(ctx, 26, "Hips")[2])
    arm = _arm(ctx)
    ctx.a.new_action(arm, "JumpShort", duplicate=True)
    ctx.a.move_keyframes(arm, 6, frames={8})
    ctx.note("short_frames", ctx.a.action(arm).keyframe_frames())
    ctx.a.set_action(arm, "Action")


def _bl25_07_check(ctx):
    return [
        ("跳ぶ前に屈伸（予備動作）が入った",
         ctx.evidence.get("hips_z8") == 0.75, ""),
        ("F26で空中へ跳んだ",
         ctx.evidence.get("hips_z26") == 1.8, ""),
        ("溜めを短縮した比較版では予備動作キーが後ろへ寄った",
         14 in (ctx.evidence.get("short_frames") or [])
         and 8 not in (ctx.evidence.get("short_frames") or []), ""),
    ]


# BL-25-08 フォロースルー ---------------------------------------------------------

def _setup_tail(ctx):
    _make_biped(ctx, tail=True)


def _bl25_08_solve(ctx):
    ctx.a.set_frame_range(1, 42)
    _key_pose(ctx, 1, {})
    _key_pose(ctx, 20, {"Head": 30.0})
    _key_pose(ctx, 24, {"Head": 30.0, "Tail.001": 30.0})
    _key_pose(ctx, 28, {"Head": 30.0, "Tail.001": 30.0,
                        "Tail.002": 30.0})
    _key_pose(ctx, 34, {"Head": 10.0, "Tail.001": -10.0,
                        "Tail.002": 0.0})
    _key_pose(ctx, 42, {})
    arm = _arm(ctx)
    ctx.note("head_rot_20",
             _fc_value(ctx, arm, 'pose.bones["Head"].rotation_euler', 0, 20))
    ctx.note("tail1_rot_20",
             _fc_value(ctx, arm, 'pose.bones["Tail.001"].rotation_euler',
                       0, 20))
    ctx.note("tail1_rot_34",
             _fc_value(ctx, arm, 'pose.bones["Tail.001"].rotation_euler',
                       0, 34))
    ctx.note("tail2_rot_28",
             _fc_value(ctx, arm, 'pose.bones["Tail.002"].rotation_euler',
                       0, 28))


def _bl25_08_check(ctx):
    thirty = round(math.radians(30.0), 4)
    return [
        ("TailはHeadより遅れて追従した",
         abs(ctx.evidence.get("head_rot_20", 0) - thirty) < 0.01
         and abs(ctx.evidence.get("tail1_rot_20", 9)) < thirty, ""),
        ("Tail.002はさらに遅れて最大へ達した",
         abs(ctx.evidence.get("tail2_rot_28", 0) - thirty) < 0.01, ""),
        ("F34で行き過ぎ（負方向）が出た",
         ctx.evidence.get("tail1_rot_34", 0) < 0, ""),
    ]


# BL-25-09 オーバーラッピング -----------------------------------------------------

def _bl25_09_solve(ctx):
    _key_pose(ctx, 1, {})
    _key_pose(ctx, 10, {"Spine": 20.0})
    _key_pose(ctx, 13, {"Spine": 20.0, "Chest": 20.0})
    _key_pose(ctx, 16, {"Spine": 20.0, "Chest": 20.0, "Head": 20.0})
    _key_pose(ctx, 30, {})
    arm = _arm(ctx)
    frames = {}
    for name in ("Spine", "Chest", "Head"):
        fc = ctx.a.fcurve(arm, f'pose.bones["{name}"].rotation_euler', 0)
        frames[name] = [int(kp.co[0]) for kp in fc.keyframe_points
                        if abs(kp.co[1]) > 0.01]
    ctx.note("peak_frames", frames)


def _bl25_09_check(ctx):
    frames = ctx.evidence.get("peak_frames") or {}
    return [
        ("ChestはSpineより3F、Headは6F遅れてピークへ達した",
         frames.get("Spine") == [10, 13, 16]
         and frames.get("Chest") == [13, 16]
         and frames.get("Head") == [16], f"{frames}"),
    ]


# BL-25-SUMMARY ------------------------------------------------------------------

def _bl25_summary_solve(ctx):
    ctx.a.set_frame_range(1, 40)
    _key_pose(ctx, 1, {}, {"Hips": (0.0, 0.0, 0.0)})
    _key_pose(ctx, 10, {"Thigh.L": 30.0, "Thigh.R": 30.0,
                        "Shin.L": -60.0, "Shin.R": -60.0},
              {"Hips": (0.0, 0.0, -0.25)})
    _key_pose(ctx, 16, {}, {"Hips": (0.0, 0.0, 0.2)})
    _key_pose(ctx, 24, {"Head": 20.0}, {"Hips": (0.0, 0.0, 0.9)})
    _key_pose(ctx, 28, {"Head": 20.0, "Tail.001": 20.0},
              {"Hips": (0.0, 0.0, 0.4)})
    _key_pose(ctx, 32, {"Thigh.L": 20.0, "Thigh.R": 20.0,
                        "Tail.001": -10.0, "Tail.002": 10.0},
              {"Hips": (0.0, 0.0, -0.1)})
    _key_pose(ctx, 40, {}, {"Hips": (0.0, 0.0, 0.0)})
    arm = _arm(ctx)
    ctx.note("hips_curve",
             [_fc_value(ctx, arm, 'pose.bones["Hips"].location', 2, f)
              for f in (1, 10, 16, 24, 32, 40)])
    ctx.note("tail1_rot_24",
             _fc_value(ctx, arm, 'pose.bones["Tail.001"].rotation_euler',
                       0, 24))
    ctx.note("tail1_rot_28",
             _fc_value(ctx, arm, 'pose.bones["Tail.001"].rotation_euler',
                       0, 28))
    ctx.note("frames", ctx.a.action(arm).keyframe_frames())


def _bl25_summary_check(ctx):
    curve = ctx.evidence.get("hips_curve") or []
    return [
        ("ジャンプの6キーが揃った",
         all(f in (ctx.evidence.get("frames") or [])
             for f in (1, 10, 16, 24, 32, 40)), ""),
        ("Hips Z曲線が沈み→跳躍→着地の形になった",
         curve == [0.0, -0.25, 0.2, 0.9, -0.1, 0.0], f"{curve}"),
        ("Tailが遅れて追従した",
         abs(ctx.evidence.get("tail1_rot_24", 9))
         < abs(ctx.evidence.get("tail1_rot_28", 0)), ""),
    ]


SOLUTIONS = {
    "BL-25-01": Solution(_bl25_01_solve,
                         setup=lambda ctx: _make_chain(ctx),
                         check=_bl25_01_check),
    "BL-25-02": Solution(_bl25_02_solve, check=_bl25_02_check),
    "BL-25-03": Solution(_bl25_03_solve, setup=_setup_biped,
                         check=_bl25_03_check),
    "BL-25-04": Solution(_bl25_04_solve, setup=_setup_biped,
                         check=_bl25_04_check),
    "BL-25-05": Solution(_bl25_05_solve, check=_bl25_05_check),
    "BL-25-06": Solution(_bl25_06_solve, check=_bl25_06_check),
    "BL-25-07": Solution(_bl25_07_solve, setup=_setup_biped,
                         check=_bl25_07_check),
    "BL-25-08": Solution(_bl25_08_solve, setup=_setup_tail,
                         check=_bl25_08_check),
    "BL-25-09": Solution(_bl25_09_solve, setup=_setup_biped,
                         check=_bl25_09_check),
    "BL-25-SUMMARY": Solution(_bl25_summary_solve, setup=_setup_tail,
                              check=_bl25_summary_check),
}
