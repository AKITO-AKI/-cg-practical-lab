"""BL-20（Rigging基礎）の解答。"""

import math

from ..harness import Solution


def _arm(ctx):
    return ctx.obj("Armature")


def _setup_armature(ctx):
    ctx.a.add_armature((0.0, 0.0, 0.0))


def _setup_chain(ctx):
    _setup_armature(ctx)
    arm = _arm(ctx)
    ctx.a.extrude_bone(arm, (0.0, 0.0, 1.0))
    ctx.a.extrude_bone(arm, (0.0, 0.0, 1.0))


def _names(ctx):
    return _arm(ctx).data.bone_names()


def _pose(ctx):
    return ctx.a.evaluate_pose(_arm(ctx))


def _head(ctx, name):
    return tuple(round(float(v), 4) for v in _pose(ctx)[name]["head"])


def _tail(ctx, name):
    return tuple(round(float(v), 4) for v in _pose(ctx)[name]["tail"])


def _rest(ctx, name):
    bone = _arm(ctx).data.get_bone(name)
    return (tuple(round(float(v), 4) for v in bone.head),
            tuple(round(float(v), 4) for v in bone.tail))


def _length(ctx, name):
    head, tail = _rest(ctx, name)
    return round(math.dist(head, tail), 4)


def _edge_lengths(obj):
    return sorted(round(math.dist(tuple(obj.data.vertices[a].co),
                                  tuple(obj.data.vertices[b].co)), 4)
                  for a, b in (edge.vertices for edge in obj.data.edges))


# BL-20-01 リギングとは ----------------------------------------------------------

def _bl20_01_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.note("edges_before", _edge_lengths(cube))
    ctx.a.rotate(cube, "X", 30.0)
    ctx.note("edges_after", _edge_lengths(cube))
    ctx.note("cube_rotation_x", round(float(cube.rotation_euler[0]), 4))
    ctx.a.add_armature((0.0, 0.0, 0.0))
    ctx.note("object_names", sorted(obj.name for obj in ctx.objects()))
    ctx.note("bone_names", _names(ctx))
    ctx.note("armature_type", _arm(ctx).type)


def _bl20_01_check(ctx):
    return [
        ("Cubeは回転しても形が曲がらなかった",
         ctx.evidence.get("edges_before") == ctx.evidence.get("edges_after")
         and abs(ctx.evidence.get("cube_rotation_x", 0)
                 - math.radians(30.0)) < 0.01, ""),
        ("単一ボーンのアーマチュアを追加した",
         ctx.evidence.get("armature_type") == "ARMATURE"
         and ctx.evidence.get("bone_names") == ["Bone"]
         and "Armature" in (ctx.evidence.get("object_names") or []), ""),
    ]


# BL-20-02 Armature --------------------------------------------------------------

def _bl20_02_solve(ctx):
    arm = _arm(ctx)
    ctx.a.select_only(arm)
    ctx.note("properties_context", ctx.a.properties_context("DATA"))
    ctx.note("rest_before", _rest(ctx, "Bone"))
    ctx.a.set_armature_display(arm, display_type="STICK")
    ctx.note("display_stick", arm.data.display_type)
    ctx.a.set_armature_display(arm, show_in_front=True)
    ctx.note("show_in_front", arm.data.show_in_front)
    ctx.note("rest_after", _rest(ctx, "Bone"))


def _bl20_02_check(ctx):
    return [
        ("表示方法をスティックにした",
         ctx.evidence.get("display_stick") == "STICK"
         and ctx.evidence.get("properties_context") == "DATA", ""),
        ("前面表示を有効にした",
         ctx.evidence.get("show_in_front") is True, ""),
        ("表示変更で骨格自体は変わらなかった",
         ctx.evidence.get("rest_before") == ctx.evidence.get("rest_after"),
         ""),
    ]


# BL-20-03 Bone ------------------------------------------------------------------

def _bl20_03_solve(ctx):
    arm = _arm(ctx)
    ctx.a.select_only(arm)
    ctx.a.set_mode("EDIT")
    ctx.a.select_bone(arm, "Bone")
    ctx.note("rest_initial", _rest(ctx, "Bone"))
    ctx.a.set_bone_head_tail(arm, "Bone", tail=(0.0, 0.0, 1.5))
    ctx.note("rest_tail_moved", _rest(ctx, "Bone"))
    ctx.note("length_tail_moved", _length(ctx, "Bone"))
    ctx.a.move_bone(arm, "Bone", (0.2, 0.0, 0.0))
    ctx.note("rest_head_moved", _rest(ctx, "Bone"))
    ctx.note("length_head_moved", _length(ctx, "Bone"))
    ctx.a.undo()
    ctx.note("rest_after_undo", _rest(ctx, "Bone"))


def _bl20_03_check(ctx):
    initial = ctx.evidence.get("rest_initial")
    tail_moved = ctx.evidence.get("rest_tail_moved")
    head_moved = ctx.evidence.get("rest_head_moved")
    return [
        ("先端だけを動かしてボーンを伸ばした",
         initial is not None and tail_moved is not None
         and tail_moved[0] == initial[0]
         and tail_moved[1] == (0.0, 0.0, 1.5)
         and ctx.evidence.get("length_tail_moved") == 1.5, ""),
        ("根元を動かすと全体が平行移動し長さは不変",
         head_moved is not None
         and head_moved[0] == (0.2, 0.0, 0.0)
         and ctx.evidence.get("length_head_moved") == 1.5, ""),
        ("Undoで根元の移動が戻った",
         ctx.evidence.get("rest_after_undo") == tail_moved, ""),
    ]


# BL-20-04 Edit ModeとPose Mode ---------------------------------------------------

def _bl20_04_solve(ctx):
    arm = _arm(ctx)
    ctx.a.set_pose_rotation(arm, "Bone", 0, 30.0)
    ctx.note("pose_tail_rotated", _tail(ctx, "Bone"))
    ctx.a.set_mode("EDIT")
    ctx.note("rest_in_edit", _rest(ctx, "Bone"))
    ctx.a.set_mode("POSE")
    ctx.note("pose_tail_back", _tail(ctx, "Bone"))
    ctx.a.clear_pose(arm)
    ctx.note("pose_tail_cleared", _tail(ctx, "Bone"))
    ctx.note("pose_rotation",
             tuple(round(float(v), 4)
                   for v in arm.data.pose_bones["Bone"].rotation_euler))


def _bl20_04_check(ctx):
    rotated = ctx.evidence.get("pose_tail_rotated")
    return [
        ("Pose回転で先端が根元を支点に動いた",
         rotated is not None and rotated[1] < -0.4
         and abs(rotated[2] - 0.866) < 0.01, f"{rotated}"),
        ("Editではレストポーズのままだった",
         ctx.evidence.get("rest_in_edit") == ((0.0, 0.0, 0.0),
                                              (0.0, 0.0, 1.0)), ""),
        ("Poseへ戻ると回転が残り、リセットで戻った",
         ctx.evidence.get("pose_tail_back") == rotated
         and ctx.evidence.get("pose_tail_cleared") == (0.0, 0.0, 1.0)
         and ctx.evidence.get("pose_rotation") == (0.0, 0.0, 0.0), ""),
    ]


# BL-20-05 骨格の基本構造 ---------------------------------------------------------

def _bl20_05_solve(ctx):
    arm = _arm(ctx)
    ctx.a.extrude_bone(arm, (0.0, 0.0, 1.0))
    ctx.a.extrude_bone(arm, (0.0, 0.0, 1.0))
    ctx.note("names", _names(ctx))
    bones = arm.data.edit_bones
    ctx.note("joints", [(tuple(round(float(v), 4) for v in b.head),
                          tuple(round(float(v), 4) for v in b.tail),
                          b.parent, b.use_connect) for b in bones])
    ctx.note("tip_tail_rest", _tail(ctx, "Bone.002"))
    ctx.a.set_pose_rotation(arm, "Bone", 0, 20.0)
    ctx.note("tip_tail_rotated", _tail(ctx, "Bone.002"))


def _bl20_05_check(ctx):
    joints = ctx.evidence.get("joints") or []
    return [
        ("押し出しで3本チェーンになった",
         ctx.evidence.get("names") == ["Bone", "Bone.001", "Bone.002"]
         and len(joints) == 3, ""),
        ("関節が接続され親子関係になっている",
         len(joints) == 3 and joints[1][0] == joints[0][1]
         and joints[2][0] == joints[1][1]
         and joints[1][2] == "Bone" and joints[2][2] == "Bone.001"
         and joints[1][3] is True and joints[2][3] is True, f"{joints}"),
        ("根元の回転で先端まで連動した",
         ctx.evidence.get("tip_tail_rotated")
         != ctx.evidence.get("tip_tail_rest"), ""),
    ]


# BL-20-06 Boneの配置 -------------------------------------------------------------

def _setup_bl20_06(ctx):
    cube = ctx.obj("Cube")
    ctx.a.set_dimensions(cube, (2.0, 2.0, 6.0))


def _bl20_06_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.view_axis("FRONT")
    arm = ctx.a.add_armature((0.0, 0.0, -3.0))
    ctx.a.set_armature_display(arm, show_in_front=True)
    ctx.a.set_bone_head_tail(arm, "Bone", tail=(0.0, 0.0, -1.0))
    ctx.a.extrude_bone(arm, (0.0, 0.0, 2.0))
    ctx.a.extrude_bone(arm, (0.0, 0.0, 2.0))
    ctx.note("dims", tuple(round(float(v), 3) for v in cube.dimensions))
    ctx.note("joints", [_rest(ctx, name)[0] for name in _names(ctx)])
    ctx.note("tip", _rest(ctx, "Bone.002")[1])
    ctx.note("perspective", ctx.a.region_3d().view_perspective)
    ctx.note("show_in_front", arm.data.show_in_front)


def _bl20_06_check(ctx):
    return [
        ("直方体の高さ6mに対して関節を1/3・2/3へ置いた",
         ctx.evidence.get("dims") == (2.0, 2.0, 6.0)
         and ctx.evidence.get("joints")
         == [(0.0, 0.0, -3.0), (0.0, 0.0, -1.0), (0.0, 0.0, 1.0)]
         and ctx.evidence.get("tip") == (0.0, 0.0, 3.0), ""),
        ("骨格が側面中心（x=y=0）にある",
         all(j[0] == 0.0 and j[1] == 0.0
             for j in (ctx.evidence.get("joints") or [])), ""),
        ("正面・平行投影で前面表示にした",
         ctx.evidence.get("perspective") == "ORTHO"
         and ctx.evidence.get("show_in_front") is True, ""),
    ]


# BL-20-07 Boneの親子関係 ---------------------------------------------------------

def _bl20_07_solve(ctx):
    arm = _arm(ctx)
    ctx.a.select_bone(arm, "Bone.002")
    ctx.a.disconnect_bone(arm, "Bone.002")
    ctx.note("disconnected_connect",
             arm.data.get_bone("Bone.002").use_connect)
    ctx.note("disconnected_parent", arm.data.get_bone("Bone.002").parent)
    # 接続が外れたので、根元を離して隙間を作れる
    ctx.a.set_bone_head_tail(arm, "Bone.002", head=(0.0, 0.0, 2.3))
    parent_tail = _rest(ctx, "Bone.001")[1]
    tip_head = _rest(ctx, "Bone.002")[0]
    ctx.note("gap", round(tip_head[2] - parent_tail[2], 4))
    ctx.note("tip_head_rest", _head(ctx, "Bone.002"))
    # Disconnect でも親子関係は残るため追従する
    ctx.a.set_pose_rotation(arm, "Bone", 0, 30.0)
    ctx.note("tip_head_disconnected", _head(ctx, "Bone.002"))
    ctx.a.clear_pose(arm)
    # Clear Parent で親子関係そのものを外すと追従が切れる
    ctx.a.set_mode("EDIT")
    ctx.a.select_bone(arm, "Bone.002")
    ctx.a.clear_bone_parent(arm, "Bone.002")
    ctx.note("cleared_parent", arm.data.get_bone("Bone.002").parent)
    ctx.a.set_pose_rotation(arm, "Bone", 0, 30.0)
    ctx.note("tip_head_cleared", _head(ctx, "Bone.002"))
    ctx.a.clear_pose(arm)
    # Keep Offset で付け直す（最後に選択した Bone.001 が親）
    ctx.a.set_mode("EDIT")
    ctx.a.select_bone(arm, "Bone.002")
    ctx.a.select_bone(arm, "Bone.001", add=True)
    ctx.note("active_bone", arm.data.active_bone)
    ctx.a.set_bone_parent(arm, "Bone.002", "Bone.001",
                          use_connect=False)
    ctx.note("rest_head_reparented", _rest(ctx, "Bone.002")[0])
    ctx.a.set_pose_rotation(arm, "Bone.001", 0, 30.0)
    ctx.note("tip_head_reparented", _head(ctx, "Bone.002"))
    ctx.note("final_parent", arm.data.get_bone("Bone.002").parent)


def _bl20_07_check(ctx):
    rest = ctx.evidence.get("tip_head_rest")
    disconnected = ctx.evidence.get("tip_head_disconnected")
    cleared = ctx.evidence.get("tip_head_cleared")
    reparented = ctx.evidence.get("tip_head_reparented")
    return [
        ("Disconnectで接続が外れ、隙間を作れた",
         ctx.evidence.get("disconnected_connect") is False
         and ctx.evidence.get("gap") == 0.3,
         f"gap={ctx.evidence.get('gap')}"),
        ("Disconnectでも追従した（親子関係が残っている）",
         ctx.evidence.get("disconnected_parent") == "Bone.001"
         and disconnected != rest,
         f"rest={rest} disconnected={disconnected} "
         f"parent={ctx.evidence.get('disconnected_parent')}"),
        ("Clear Parentで親子関係が切れた",
         ctx.evidence.get("cleared_parent") is None, ""),
        ("Clear Parent後は付いてこない",
         cleared == rest,
         f"rest={rest} cleared={cleared}"),
        ("Keep Offsetで隙間を保ったまま追従が戻った",
         ctx.evidence.get("final_parent") == "Bone.001"
         and ctx.evidence.get("active_bone") == "Bone.001"
         and ctx.evidence.get("rest_head_reparented") == (0.0, 0.0, 2.3)
         and reparented != rest, ""),
    ]


# BL-20-08 Boneの名前と整理 -------------------------------------------------------

def _bl20_08_solve(ctx):
    arm = _arm(ctx)
    selected = []
    ctx.a.rename_bone(arm, "Bone", "Spine")
    ctx.a.select_bone(arm, "Spine")
    selected.append(arm.data.active_bone)
    ctx.a.rename_bone(arm, "Bone.001", "Chest")
    ctx.a.select_bone(arm, "Chest")
    selected.append(arm.data.active_bone)
    ctx.a.rename_bone(arm, "Bone.002", "Head")
    ctx.a.select_bone(arm, "Head")
    selected.append(arm.data.active_bone)
    ctx.a.set_armature_display(arm, show_names=True)
    ctx.note("names", _names(ctx))
    ctx.note("selected", selected)
    ctx.note("show_names", arm.data.show_names)
    ctx.note("pose_names", sorted(arm.data.pose_bones.keys()))


def _bl20_08_check(ctx):
    return [
        ("Spine・Chest・Headへ改名した",
         ctx.evidence.get("names") == ["Spine", "Chest", "Head"]
         and ctx.evidence.get("pose_names") == ["Chest", "Head", "Spine"],
         ""),
        ("選択するたび名前欄が切り替わった",
         ctx.evidence.get("selected") == ["Spine", "Chest", "Head"], ""),
        ("名前表示を有効にした",
         ctx.evidence.get("show_names") is True, ""),
    ]


# BL-20-SUMMARY ------------------------------------------------------------------

def _setup_bl20_summary(ctx):
    _setup_chain(ctx)
    arm = _arm(ctx)
    ctx.a.rename_bone(arm, "Bone", "Spine")
    ctx.a.rename_bone(arm, "Bone.001", "Chest")
    ctx.a.rename_bone(arm, "Bone.002", "Head")


def _bl20_summary_solve(ctx):
    old = _arm(ctx)
    ctx.a.delete(old)
    arm = ctx.a.add_armature((0.0, 0.0, 0.0))
    ctx.a.set_armature_display(arm, display_type="STICK",
                               show_in_front=True, show_names=True)
    ctx.a.extrude_bone(arm, (0.0, 0.0, 1.0))
    ctx.a.extrude_bone(arm, (0.0, 0.0, 1.0))
    ctx.a.rename_bone(arm, "Bone", "Spine")
    ctx.a.rename_bone(arm, "Bone.001", "Chest")
    ctx.a.rename_bone(arm, "Bone.002", "Head")
    ctx.note("tip_rest", _tail(ctx, "Head"))
    ctx.a.set_pose_rotation(arm, "Spine", 0, 20.0)
    ctx.a.set_pose_rotation(arm, "Chest", 0, -15.0)
    ctx.a.set_pose_rotation(arm, "Head", 0, 10.0)
    ctx.note("tip_s_pose", _tail(ctx, "Head"))
    ctx.note("chest_head_s", _head(ctx, "Chest"))
    ctx.a.clear_pose(arm)
    ctx.note("tip_cleared", _tail(ctx, "Head"))
    ctx.note("names", _names(ctx))
    ctx.note("display", (arm.data.display_type, arm.data.show_in_front,
                          arm.data.show_names))


def _bl20_summary_check(ctx):
    return [
        ("削除して3本チェーンを再構築・命名した",
         ctx.evidence.get("names") == ["Spine", "Chest", "Head"]
         and ctx.evidence.get("display") == ("STICK", True, True), ""),
        ("S字ポーズで先端が動いた",
         ctx.evidence.get("tip_s_pose") != ctx.evidence.get("tip_rest")
         and (ctx.evidence.get("chest_head_s") or (0, 0, 0))[1] < 0, ""),
        ("リセットでレストへ戻った",
         ctx.evidence.get("tip_cleared") == ctx.evidence.get("tip_rest"),
         ""),
    ]


SOLUTIONS = {
    "BL-20-01": Solution(_bl20_01_solve, check=_bl20_01_check),
    "BL-20-02": Solution(_bl20_02_solve, setup=_setup_armature,
                         check=_bl20_02_check),
    "BL-20-03": Solution(_bl20_03_solve, setup=_setup_armature,
                         check=_bl20_03_check),
    "BL-20-04": Solution(_bl20_04_solve, setup=_setup_armature,
                         check=_bl20_04_check),
    "BL-20-05": Solution(_bl20_05_solve, setup=_setup_armature,
                         check=_bl20_05_check),
    "BL-20-06": Solution(_bl20_06_solve, setup=_setup_bl20_06,
                         check=_bl20_06_check),
    "BL-20-07": Solution(_bl20_07_solve, setup=_setup_chain,
                         check=_bl20_07_check),
    "BL-20-08": Solution(_bl20_08_solve, setup=_setup_chain,
                         check=_bl20_08_check),
    "BL-20-SUMMARY": Solution(_bl20_summary_solve,
                              setup=_setup_bl20_summary,
                              check=_bl20_summary_check),
}
