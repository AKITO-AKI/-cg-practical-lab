"""BL-22（Constraint・IK・FK）の解答。"""

import math

from ..harness import Solution


def _arm(ctx):
    return ctx.obj("Armature")


def _setup_chain(ctx):
    arm = ctx.a.add_armature((0.0, 0.0, 0.0))
    ctx.a.extrude_bone(arm, (0.0, 0.0, 1.0))
    ctx.a.extrude_bone(arm, (0.0, 0.0, 1.0))
    ctx.a.rename_bone(arm, "Bone", "Spine")
    ctx.a.rename_bone(arm, "Bone.001", "Chest")
    ctx.a.rename_bone(arm, "Bone.002", "Head")
    ctx.a.set_mode("OBJECT")


def _pose(ctx):
    return ctx.a.evaluate_pose(_arm(ctx))


def _head(ctx, name):
    return tuple(round(float(v), 4) for v in _pose(ctx)[name]["head"])


def _tail(ctx, name):
    return tuple(round(float(v), 4) for v in _pose(ctx)[name]["tail"])


def _world_rot_x(ctx, name):
    return round(float(_pose(ctx)[name]["rotation"][0]), 4)


def _add_ik_target(ctx):
    arm = _arm(ctx)
    ctx.a.add_bone(arm, "IK_Target", (0.0, 0.0, 3.0), (0.0, 0.0, 3.5),
                   parent=None, use_connect=False)
    return arm


def _setup_ik(ctx, chain_count=0):
    _setup_chain(ctx)
    arm = _add_ik_target(ctx)
    con = ctx.a.add_bone_constraint(arm, "Head", "IK")
    ctx.a.set_constraint(con, target=arm, subtarget="IK_Target",
                         chain_count=chain_count)
    return con


def _ik_constraint(ctx):
    for con in _arm(ctx).data.pose_bones["Head"].constraints:
        if con.type == "IK":
            return con
    return None


# BL-22-01 Limit Rotation ---------------------------------------------------------

def _bl22_01_solve(ctx):
    arm = _arm(ctx)
    con = ctx.a.add_bone_constraint(arm, "Chest", "LIMIT_ROTATION")
    limit = math.radians(30.0)
    ctx.a.set_constraint(con, use_limit_x=True, min_x=-limit,
                         max_x=limit)
    ctx.a.set_pose_rotation(arm, "Chest", 0, 60.0)
    ctx.note("rot_clamped_high", _world_rot_x(ctx, "Chest"))
    ctx.a.set_pose_rotation(arm, "Chest", 0, -60.0)
    ctx.note("rot_clamped_low", _world_rot_x(ctx, "Chest"))
    ctx.a.set_pose_rotation(arm, "Chest", 0, 20.0)
    ctx.note("rot_inside", _world_rot_x(ctx, "Chest"))
    ctx.note("limits", (con.min_x, con.max_x, con.use_limit_x))


def _bl22_01_check(ctx):
    limit = round(math.radians(30.0), 4)
    return [
        ("X軸±30度の制限を設定した",
         ctx.evidence.get("limits") == (-limit, limit, True)
         or ctx.evidence.get("limits")
         == (-math.radians(30.0), math.radians(30.0), True), ""),
        ("60度回しても30度で止まった",
         abs(ctx.evidence.get("rot_clamped_high", 0) - limit) < 0.01
         and abs(ctx.evidence.get("rot_clamped_low", 0) + limit) < 0.01,
         ""),
        ("範囲内の20度はそのまま効いた",
         abs(ctx.evidence.get("rot_inside", 0)
             - math.radians(20.0)) < 0.01, ""),
    ]


# BL-22-02 Child Of ---------------------------------------------------------------

def _setup_child_of(ctx):
    _setup_chain(ctx)
    cube = ctx.obj("Cube")
    ctx.a.set_location(cube, (0.5, 0.0, 2.5))
    ctx.a.set_scale(cube, (0.3, 0.3, 0.3))


def _bl22_02_solve(ctx):
    arm = _arm(ctx)
    cube = ctx.obj("Cube")
    con = ctx.a.add_object_constraint(cube, "CHILD_OF")
    head_rest = arm.data.get_bone("Head").head
    offset = tuple(float(cube.location[k] - head_rest[k]) for k in range(3))
    ctx.a.set_constraint(con, target=arm, subtarget="Head",
                         inverse_offset=ctx.stub.Vec(offset))
    ctx.note("loc_before",
             tuple(round(float(v), 4) for v in ctx.a.evaluated_location(cube)))
    ctx.note("head_before", _head(ctx, "Head"))
    ctx.a.set_pose_rotation(arm, "Spine", 0, 30.0)
    ctx.note("loc_after",
             tuple(round(float(v), 4) for v in ctx.a.evaluated_location(cube)))
    ctx.note("head_after", _head(ctx, "Head"))
    ctx.note("target", (con.target.name, con.subtarget))
    ctx.a.clear_pose(arm)


def _bl22_02_check(ctx):
    before = ctx.evidence.get("loc_before")
    after = ctx.evidence.get("loc_after")
    head_before = ctx.evidence.get("head_before")
    head_after = ctx.evidence.get("head_after")
    return [
        ("CubeをHeadへChild Ofした",
         ctx.evidence.get("target") == ("Armature", "Head"), ""),
        ("ボーンを動かすとCubeが追従した",
         before is not None and after is not None
         and math.dist(before, after) > 0.1
         and head_before != head_after, f"{before} -> {after}"),
    ]


# BL-22-03 Copy Rotation・Copy Location -------------------------------------------

def _bl22_03_solve(ctx):
    arm = _arm(ctx)
    copy_rot = ctx.a.add_bone_constraint(arm, "Chest", "COPY_ROTATION")
    ctx.a.set_constraint(copy_rot, target=arm, subtarget="Spine")
    copy_loc = ctx.a.add_bone_constraint(arm, "Head", "COPY_LOCATION")
    ctx.a.set_constraint(copy_loc, target=arm, subtarget="Chest")
    ctx.a.set_pose_rotation(arm, "Spine", 0, 20.0)
    ctx.note("spine_rot", _world_rot_x(ctx, "Spine"))
    ctx.note("chest_rot_copied", _world_rot_x(ctx, "Chest"))
    ctx.note("chest_head", _head(ctx, "Chest"))
    ctx.note("head_head", _head(ctx, "Head"))
    ctx.a.set_constraint(copy_rot, mute=True)
    ctx.note("chest_rot_muted", _world_rot_x(ctx, "Chest"))
    ctx.a.set_constraint(copy_rot, mute=False)
    ctx.note("copy_rot_mute_final", copy_rot.mute)
    ctx.a.clear_pose(arm)


def _bl22_03_check(ctx):
    return [
        ("Copy RotationでChestの回転が二重に効いた",
         abs(ctx.evidence.get("chest_rot_copied", 0)
             - math.radians(40.0)) < 0.02
         and abs(ctx.evidence.get("spine_rot", 0)
                 - math.radians(20.0)) < 0.01, ""),
        ("Copy LocationでHeadの位置がChestへ一致した",
         ctx.evidence.get("head_head") == ctx.evidence.get("chest_head"),
         ""),
        ("目アイコン相当の無効化でコピーが止まった",
         abs(ctx.evidence.get("chest_rot_muted", 0)
             - math.radians(20.0)) < 0.01
         and ctx.evidence.get("copy_rot_mute_final") is False, ""),
    ]


# BL-22-04 FK ---------------------------------------------------------------------

def _bl22_04_solve(ctx):
    arm = _arm(ctx)
    ctx.note("tip_rest", _tail(ctx, "Head"))
    ctx.a.set_pose_rotation(arm, "Spine", 0, 20.0)
    ctx.a.set_pose_rotation(arm, "Chest", 0, 20.0)
    ctx.a.set_pose_rotation(arm, "Head", 0, 20.0)
    ctx.note("tip_fk", _tail(ctx, "Head"))
    ctx.note("head_world_rot", _world_rot_x(ctx, "Head"))
    ctx.note("chest_world_rot", _world_rot_x(ctx, "Chest"))
    ctx.note("local_rots",
             [round(float(arm.data.pose_bones[n].rotation_euler[0]), 4)
              for n in ("Spine", "Chest", "Head")])


def _bl22_04_check(ctx):
    twenty = round(math.radians(20.0), 4)
    return [
        ("各関節を20度ずつ曲げた",
         ctx.evidence.get("local_rots") == [twenty, twenty, twenty], ""),
        ("回転が累積して先端は60度分傾いた",
         abs(ctx.evidence.get("head_world_rot", 0)
             - math.radians(60.0)) < 0.02
         and abs(ctx.evidence.get("chest_world_rot", 0)
                 - math.radians(40.0)) < 0.02, ""),
        ("先端位置が大きく動いた",
         ctx.evidence.get("tip_fk") != ctx.evidence.get("tip_rest")
         and (ctx.evidence.get("tip_fk") or (0, 0, 0))[1] < -1.0, ""),
    ]


# BL-22-05 IK Target --------------------------------------------------------------

def _bl22_05_solve(ctx):
    arm = _add_ik_target(ctx)
    bone = arm.data.get_bone("IK_Target")
    ctx.note("target_parent", bone.parent)
    ctx.note("target_head", _head(ctx, "IK_Target"))
    ctx.note("tip_before", _tail(ctx, "Head"))
    ctx.a.set_pose_location(arm, "IK_Target", (0.0, -1.0, -0.5))
    ctx.note("target_head_moved", _head(ctx, "IK_Target"))
    ctx.note("tip_after_target_move", _tail(ctx, "Head"))
    ctx.a.set_pose_rotation(arm, "Spine", 0, 20.0)
    ctx.note("tip_after_spine", _tail(ctx, "Head"))
    ctx.note("target_head_after_spine", _head(ctx, "IK_Target"))
    ctx.a.clear_pose(arm)


def _bl22_05_check(ctx):
    return [
        ("IK_Targetを親なしで作成した",
         ctx.evidence.get("target_parent") is None
         and ctx.evidence.get("target_head") == (0.0, 0.0, 3.0), ""),
        ("未設定ではターゲットを動かしても追従しない",
         ctx.evidence.get("target_head_moved") == (0.0, -1.0, 2.5)
         and ctx.evidence.get("tip_after_target_move")
         == ctx.evidence.get("tip_before"), ""),
        ("ターゲット自体は骨格の回転に巻き込まれない",
         ctx.evidence.get("tip_after_spine")
         != ctx.evidence.get("tip_before")
         and ctx.evidence.get("target_head_after_spine")
         == (0.0, -1.0, 2.5), ""),
    ]


# BL-22-06 IK設定 -----------------------------------------------------------------

def _setup_bl22_06(ctx):
    _setup_chain(ctx)
    _add_ik_target(ctx)


def _bl22_06_solve(ctx):
    arm = _arm(ctx)
    con = ctx.a.add_bone_constraint(arm, "Head", "IK")
    ctx.a.set_constraint(con, target=arm, subtarget="IK_Target",
                         chain_count=2)
    ctx.a.set_pose_location(arm, "IK_Target", (0.0, -1.0, -0.5))
    ctx.note("target1", _head(ctx, "IK_Target"))
    ctx.note("tip_chain2", _tail(ctx, "Head"))
    ctx.note("spine_head_chain2", _head(ctx, "Spine"))
    ctx.a.set_constraint(con, chain_count=0)
    ctx.a.set_pose_location(arm, "IK_Target", (0.0, -1.0, -1.0))
    ctx.note("target2", _head(ctx, "IK_Target"))
    ctx.note("tip_chain0", _tail(ctx, "Head"))
    ctx.note("spine_head_chain0", _head(ctx, "Spine"))
    ctx.note("chain_count", con.chain_count)
    ctx.a.clear_pose(arm)


def _bl22_06_check(ctx):
    tip2 = ctx.evidence.get("tip_chain2")
    target1 = ctx.evidence.get("target1")
    tip0 = ctx.evidence.get("tip_chain0")
    target2 = ctx.evidence.get("target2")
    return [
        ("Chain Length 2で先端がターゲットへ届いた",
         tip2 is not None and target1 is not None
         and math.dist(tip2, target1) < 0.05, f"{tip2} vs {target1}"),
        ("Chain Length 0でも届き、根元は固定された",
         tip0 is not None and target2 is not None
         and math.dist(tip0, target2) < 0.05
         and ctx.evidence.get("spine_head_chain0") == (0.0, 0.0, 0.0)
         and ctx.evidence.get("chain_count") == 0, ""),
    ]


# BL-22-07 Pole Target ------------------------------------------------------------

def _setup_bl22_07(ctx):
    _setup_ik(ctx, chain_count=0)


def _bl22_07_solve(ctx):
    arm = _arm(ctx)
    ctx.a.add_bone(arm, "IK_Pole", (0.0, -2.0, 1.5), (0.0, -2.0, 2.0),
                   parent=None, use_connect=False)
    con = _ik_constraint(ctx)
    ctx.a.set_constraint(con, pole_subtarget="IK_Pole", pole_angle=0.0)
    ctx.a.set_pose_location(arm, "IK_Target", (0.0, -1.0, -0.5))
    ctx.note("elbow_front", _head(ctx, "Chest"))
    ctx.note("tip_front", _tail(ctx, "Head"))
    ctx.a.set_pose_location(arm, "IK_Pole", (0.0, 4.0, 0.0))
    ctx.note("elbow_back", _head(ctx, "Chest"))
    ctx.note("tip_back", _tail(ctx, "Head"))
    ctx.note("pole", (con.pole_subtarget, con.pole_angle))
    ctx.a.clear_pose(arm)


def _bl22_07_check(ctx):
    front = ctx.evidence.get("elbow_front") or (0, 0, 0)
    back = ctx.evidence.get("elbow_back") or (0, 0, 0)
    return [
        ("ポールを前方に置くと肘が前へ出た",
         ctx.evidence.get("pole") == ("IK_Pole", 0.0)
         and front[1] < 0, f"front={front}"),
        ("ポールを後方へ移すと肘の向きが反転した",
         back[1] > 0, f"back={back}"),
        ("どちらの場合も先端はターゲット付近に届いた",
         math.dist(ctx.evidence.get("tip_front") or (0, 0, 0),
                   (0.0, -1.0, 2.5)) < 0.1
         and math.dist(ctx.evidence.get("tip_back") or (0, 0, 0),
                       (0.0, -1.0, 2.5)) < 0.1, ""),
    ]


# BL-22-08 IKとFKの使い分け --------------------------------------------------------

def _bl22_08_solve(ctx):
    arm = _arm(ctx)
    con = _ik_constraint(ctx)
    ctx.a.set_pose_location(arm, "IK_Target", (0.0, -1.0, -0.5))
    ctx.note("tip_ik", _tail(ctx, "Head"))
    ctx.note("target", _head(ctx, "IK_Target"))
    ctx.a.set_constraint(con, mute=True)
    ctx.a.set_pose_rotation(arm, "Chest", 0, 20.0)
    ctx.note("tip_fk", _tail(ctx, "Head"))
    ctx.a.set_constraint(con, mute=False)
    ctx.note("tip_ik_again", _tail(ctx, "Head"))
    ctx.note("mute_final", con.mute)
    ctx.a.clear_pose(arm)


def _bl22_08_check(ctx):
    target = ctx.evidence.get("target") or (0, 0, 0)
    return [
        ("IKでは先端がターゲットへ届いた",
         math.dist(ctx.evidence.get("tip_ik") or (0, 0, 0), target) < 0.05,
         ""),
        ("IKを切るとFKで自由に曲げられた",
         math.dist(ctx.evidence.get("tip_fk") or (0, 0, 0), target) > 0.1,
         ""),
        ("IKを戻すと再びターゲットへ届いた",
         math.dist(ctx.evidence.get("tip_ik_again") or (0, 0, 0),
                   target) < 0.05
         and ctx.evidence.get("mute_final") is False, ""),
    ]


# BL-22-SUMMARY ------------------------------------------------------------------

def _bl22_summary_solve(ctx):
    arm = _arm(ctx)
    ctx.a.add_bone(arm, "IK_Pole", (0.0, -2.0, 1.5), (0.0, -2.0, 2.0),
                   parent=None, use_connect=False)
    con = _ik_constraint(ctx)
    ctx.a.set_constraint(con, pole_subtarget="IK_Pole")
    limit = ctx.a.add_bone_constraint(arm, "Chest", "LIMIT_ROTATION")
    ctx.a.set_constraint(limit, use_limit_x=True,
                         min_x=-math.radians(60.0),
                         max_x=math.radians(60.0))
    ctx.a.set_pose_location(arm, "IK_Target", (0.0, -0.8, -0.3))
    ctx.note("target", _head(ctx, "IK_Target"))
    ctx.note("tip", _tail(ctx, "Head"))
    ctx.note("elbow", _head(ctx, "Chest"))
    ctx.note("bones", sorted(arm.data.bone_names()))
    ctx.note("ik_target", (con.subtarget, con.pole_subtarget))


def _bl22_summary_check(ctx):
    target = ctx.evidence.get("target") or (0, 0, 0)
    elbow = ctx.evidence.get("elbow") or (0, 0, 0)
    return [
        ("IK一式（ターゲット・ポール）が揃った",
         ctx.evidence.get("ik_target") == ("IK_Target", "IK_Pole")
         and {"Spine", "Chest", "Head", "IK_Target", "IK_Pole"}
         <= set(ctx.evidence.get("bones") or []), ""),
        ("ターゲット操作でポーズが決まった",
         math.dist(ctx.evidence.get("tip") or (0, 0, 0), target) < 0.05
         and elbow[1] < 0, ""),
    ]


SOLUTIONS = {
    "BL-22-01": Solution(_bl22_01_solve, setup=_setup_chain,
                         check=_bl22_01_check),
    "BL-22-02": Solution(_bl22_02_solve, setup=_setup_child_of,
                         check=_bl22_02_check),
    "BL-22-03": Solution(_bl22_03_solve, setup=_setup_chain,
                         check=_bl22_03_check),
    "BL-22-04": Solution(_bl22_04_solve, setup=_setup_chain,
                         check=_bl22_04_check),
    "BL-22-05": Solution(_bl22_05_solve, setup=_setup_chain,
                         check=_bl22_05_check),
    "BL-22-06": Solution(_bl22_06_solve, setup=_setup_bl22_06,
                         check=_bl22_06_check),
    "BL-22-07": Solution(_bl22_07_solve, setup=_setup_bl22_07,
                         check=_bl22_07_check),
    "BL-22-08": Solution(_bl22_08_solve,
                         setup=lambda ctx: _setup_ik(ctx, chain_count=2),
                         check=_bl22_08_check),
    "BL-22-SUMMARY": Solution(_bl22_summary_solve,
                              setup=lambda ctx: _setup_ik(ctx,
                                                          chain_count=0),
                              check=_bl22_summary_check),
}
