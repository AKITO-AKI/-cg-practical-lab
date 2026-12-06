"""BL-05（Transform）の解答。"""

import math

from ..harness import Solution


def _loc(obj):
    return tuple(float(v) for v in obj.location)


def _rot_deg(obj):
    return tuple(round(math.degrees(float(v)), 4)
                 for v in obj.rotation_euler)


def _scale(obj):
    return tuple(float(v) for v in obj.scale)


def _is_identity_transform(ctx):
    cube = ctx.obj("Cube")
    return (_loc(cube) == (0.0, 0.0, 0.0)
            and _rot_deg(cube) == (0.0, 0.0, 0.0)
            and _scale(cube) == (1.0, 1.0, 1.0))


# BL-05-01 Move --------------------------------------------------------------

def _bl05_01_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.select_only(cube)
    ctx.note("loc_initial", _loc(cube))
    ctx.a.move(cube, (1.5, 0.8, 0.0))
    ctx.note("loc_moved", _loc(ctx.obj("Cube")))
    ctx.a.grab_cancel(ctx.obj("Cube"), (0.5, 0.5, 0.0))
    ctx.note("loc_after_cancel", _loc(ctx.obj("Cube")))
    ctx.a.set_location(ctx.obj("Cube"), (0.0, 0.0, 0.0))


def _bl05_01_check(ctx):
    return [
        ("開始位置が (0,0,0)", ctx.evidence.get("loc_initial")
         == (0.0, 0.0, 0.0), ""),
        ("G で移動して数値が連動した",
         ctx.evidence.get("loc_moved") == (1.5, 0.8, 0.0),
         f"{ctx.evidence.get('loc_moved')}"),
        ("右クリック取り消しで元の位置に戻った",
         ctx.evidence.get("loc_after_cancel")
         == ctx.evidence.get("loc_moved"), ""),
        ("数値入力で (0,0,0) に戻っている",
         _loc(ctx.obj("Cube")) == (0.0, 0.0, 0.0), ""),
    ]


# BL-05-02 Rotate ------------------------------------------------------------

def _bl05_02_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.rotate(cube, "Z", 50.0)
    ctx.a.rotate(ctx.obj("Cube"), "X", 20.0)
    ctx.note("rot_free", _rot_deg(ctx.obj("Cube")))
    ctx.a.undo_until(
        lambda c: _rot_deg(c.obj("Cube")) == (0.0, 0.0, 0.0))
    ctx.note("rot_after_undo", _rot_deg(ctx.obj("Cube")))
    ctx.a.view_axis("TOP")
    ctx.a.rotate(ctx.obj("Cube"), "Z", 30.0)
    ctx.note("rot_from_top", _rot_deg(ctx.obj("Cube")))
    ctx.a.undo()  # 右クリック取り消し相当


def _bl05_02_check(ctx):
    return [
        ("フリー回転で数値が変わった",
         ctx.evidence.get("rot_free") == (20.0, 0.0, 50.0),
         f"{ctx.evidence.get('rot_free')}"),
        ("Ctrl+Z で回転が0に戻った",
         ctx.evidence.get("rot_after_undo") == (0.0, 0.0, 0.0), ""),
        ("Top では Z 軸中心に回った",
         ctx.evidence.get("rot_from_top") == (0.0, 0.0, 30.0),
         f"{ctx.evidence.get('rot_from_top')}"),
        ("最後は回転0に戻っている",
         _rot_deg(ctx.obj("Cube")) == (0.0, 0.0, 0.0), ""),
    ]


# BL-05-03 Scale -------------------------------------------------------------

def _bl05_03_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.scale(cube, 2.0)
    ctx.note("scale_up", _scale(ctx.obj("Cube")))
    ctx.a.scale(ctx.obj("Cube"), 0.25)
    ctx.note("scale_down", _scale(ctx.obj("Cube")))
    ctx.a.set_scale(ctx.obj("Cube"), (1.0, 1.0, 1.0))


def _bl05_03_check(ctx):
    return [
        ("拡大できた（3軸とも1より大きい）",
         ctx.evidence.get("scale_up") == (2.0, 2.0, 2.0), ""),
        ("縮小できた", ctx.evidence.get("scale_down") == (0.5, 0.5, 0.5),
         f"{ctx.evidence.get('scale_down')}"),
        ("数値入力で (1,1,1) に戻っている",
         _scale(ctx.obj("Cube")) == (1.0, 1.0, 1.0), ""),
    ]


# BL-05-04 軸制約 ------------------------------------------------------------

def _bl05_04_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.move_axis(cube, "X", 1.7)
    ctx.note("loc_x_only", _loc(ctx.obj("Cube")))
    ctx.a.undo()
    ctx.a.rotate(ctx.obj("Cube"), "Z", 45.0)
    ctx.note("rot_z_only", _rot_deg(ctx.obj("Cube")))
    ctx.a.undo()
    ctx.a.scale_axis(ctx.obj("Cube"), "Y", 2.0)
    ctx.note("scale_y_only", _scale(ctx.obj("Cube")))
    ctx.a.undo()


def _bl05_04_check(ctx):
    return [
        ("G→X で X だけが変わった",
         ctx.evidence.get("loc_x_only") == (1.7, 0.0, 0.0),
         f"{ctx.evidence.get('loc_x_only')}"),
        ("R→Z で Z 回転だけが変わった",
         ctx.evidence.get("rot_z_only") == (0.0, 0.0, 45.0), ""),
        ("S→Y で Y スケールだけが変わった",
         ctx.evidence.get("scale_y_only") == (1.0, 2.0, 1.0), ""),
        ("すべて初期値に戻っている", _is_identity_transform(ctx), ""),
    ]


# BL-05-05 数値入力による変形 ------------------------------------------------

def _bl05_05_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.move_axis(cube, "X", 2.0)
    ctx.a.rotate(ctx.obj("Cube"), "Z", 45.0)
    ctx.a.scale(ctx.obj("Cube"), 2.0)
    cube = ctx.obj("Cube")
    ctx.note("loc", _loc(cube))
    ctx.note("rot", _rot_deg(cube))
    ctx.note("scale", _scale(cube))
    ctx.a.set_transform(cube, location=(0.0, 0.0, 0.0),
                        rotation_degrees=(0.0, 0.0, 0.0),
                        scale=(1.0, 1.0, 1.0))


def _bl05_05_check(ctx):
    return [
        ("位置 X=2 を数値どおり実行できた",
         ctx.evidence.get("loc") == (2.0, 0.0, 0.0), ""),
        ("回転 Z=45° を数値どおり実行できた",
         ctx.evidence.get("rot") == (0.0, 0.0, 45.0), ""),
        ("スケール2倍を数値どおり実行できた",
         ctx.evidence.get("scale") == (2.0, 2.0, 2.0), ""),
        ("すべて初期値に戻っている", _is_identity_transform(ctx), ""),
    ]


# BL-05-06 Global と Local ---------------------------------------------------

def _bl05_06_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.rotate(cube, "Z", 45.0)
    ctx.a.move_axis(ctx.obj("Cube"), "X", 1.0)
    ctx.note("global_delta", _loc(ctx.obj("Cube")))
    ctx.a.undo()
    ctx.a.move_local(ctx.obj("Cube"), "X", 1.0)
    ctx.note("local_delta", _loc(ctx.obj("Cube")))
    ctx.a.undo()
    ctx.a.set_transform(ctx.obj("Cube"), location=(0.0, 0.0, 0.0),
                        rotation_degrees=(0.0, 0.0, 0.0))


def _bl05_06_check(ctx):
    global_delta = ctx.evidence.get("global_delta", (0, 0, 0))
    local_delta = ctx.evidence.get("local_delta", (0, 0, 0))
    cos45 = math.cos(math.radians(45))
    sin45 = math.sin(math.radians(45))
    return [
        ("Global の X 移動は世界の X 方向",
         global_delta == (1.0, 0.0, 0.0), f"{global_delta}"),
        ("Local の X 移動は傾いた自身の X 方向",
         abs(local_delta[0] - cos45) < 1e-6
         and abs(local_delta[1] - sin45) < 1e-6
         and abs(local_delta[2]) < 1e-6, f"{local_delta}"),
        ("2つの移動方向が異なる", global_delta != local_delta, ""),
        ("位置・回転が初期値に戻っている", _is_identity_transform(ctx), ""),
    ]


# BL-05-07 Pivot Point --------------------------------------------------------

def _bl05_07_setup(ctx):
    ctx.a.add_primitive("cube")
    ctx.a.move_axis(ctx.obj("Cube.001"), "X", 3.0)


def _bl05_07_solve(ctx):
    ctx.a.select_only(ctx.obj("Cube"))
    ctx.a.select_add(ctx.obj("Cube.001"))
    ctx.a.set_pivot("MEDIAN_POINT")
    ctx.a.rotate_selected(40.0, axis="Z")
    ctx.note("median_cube_loc", _loc(ctx.obj("Cube")))
    ctx.note("median_cube001_loc", _loc(ctx.obj("Cube.001")))
    ctx.a.undo()
    ctx.a.set_pivot("INDIVIDUAL_ORIGINS")
    ctx.a.rotate_selected(40.0, axis="Z")
    ctx.note("individual_cube_loc", _loc(ctx.obj("Cube")))
    ctx.note("individual_cube_rot", _rot_deg(ctx.obj("Cube")))
    ctx.a.undo()
    ctx.a.set_pivot("MEDIAN_POINT")
    ctx.a.deselect_all()


def _bl05_07_check(ctx):
    return [
        ("中間点では2つがペアとして回った（位置が動いた）",
         ctx.evidence.get("median_cube_loc") != (0.0, 0.0, 0.0)
         and ctx.evidence.get("median_cube001_loc") != (3.0, 0.0, 0.0),
         f"{ctx.evidence.get('median_cube_loc')} / "
         f"{ctx.evidence.get('median_cube001_loc')}"),
        ("個別の原点ではその場で回った（位置不変・回転のみ）",
         ctx.evidence.get("individual_cube_loc") == (0.0, 0.0, 0.0)
         and ctx.evidence.get("individual_cube_rot") == (0.0, 0.0, 40.0),
         f"{ctx.evidence.get('individual_cube_loc')} "
         f"{ctx.evidence.get('individual_cube_rot')}"),
        ("中間点に戻っている",
         ctx.bpy.context.tool_settings.transform_pivot_point
         == "MEDIAN_POINT", ""),
        ("選択が解除され、位置も元に戻っている",
         ctx.selected() == []
         and _loc(ctx.obj("Cube")) == (0.0, 0.0, 0.0)
         and _loc(ctx.obj("Cube.001")) == (3.0, 0.0, 0.0), ""),
    ]


# BL-05-08 Originの設定 -------------------------------------------------------

def _bl05_08_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.move_axis(cube, "X", 3.0)
    ctx.a.set_origin("ORIGIN_CURSOR")
    cube = ctx.obj("Cube")
    ctx.note("loc_after_origin_cursor", _loc(cube))
    ctx.note("center_after_origin_cursor",
             tuple(float(v) for v in cube.geometry_center_world()))
    ctx.a.rotate(cube, "Z", 30.0)
    ctx.note("center_after_rotate",
             tuple(float(v) for v in
                   ctx.obj("Cube").geometry_center_world()))
    ctx.a.undo()
    ctx.a.set_origin("ORIGIN_GEOMETRY")
    cube = ctx.obj("Cube")
    ctx.note("loc_after_origin_geometry", _loc(cube))
    ctx.note("offset_after_origin_geometry",
             tuple(float(v) for v in cube.origin_offset))
    ctx.a.set_location(cube, (0.0, 0.0, 0.0))


def _bl05_08_check(ctx):
    cube = ctx.obj("Cube")
    center = tuple(float(v) for v in cube.geometry_center_world())
    arc = ctx.evidence.get("center_after_rotate", (0, 0, 0))
    expected_arc = (3.0 * math.cos(math.radians(30)),
                    3.0 * math.sin(math.radians(30)), 0.0)
    return [
        ("原点だけがカーソル（原点）へ移動した（形は不動）",
         ctx.evidence.get("loc_after_origin_cursor") == (0.0, 0.0, 0.0)
         and ctx.evidence.get("center_after_origin_cursor")
         == (3.0, 0.0, 0.0),
         f"{ctx.evidence.get('loc_after_origin_cursor')} / "
         f"{ctx.evidence.get('center_after_origin_cursor')}"),
        ("遠くの原点を中心に弧を描いて回った",
         all(abs(a - b) < 1e-6 for a, b in zip(arc, expected_arc)),
         f"{arc}"),
        ("原点がジオメトリ中心へ戻った",
         ctx.evidence.get("loc_after_origin_geometry") == (3.0, 0.0, 0.0)
         and ctx.evidence.get("offset_after_origin_geometry")
         == (0.0, 0.0, 0.0), ""),
        ("最終状態: 位置 (0,0,0)・原点が中心",
         _loc(cube) == (0.0, 0.0, 0.0) and center == (0.0, 0.0, 0.0),
         f"{_loc(cube)} / {center}"),
    ]


# BL-05-09 Snap ---------------------------------------------------------------

def _bl05_09_setup(ctx):
    ctx.a.add_primitive("cube")
    ctx.a.move_axis(ctx.obj("Cube.001"), "X", 3.0)


def _bl05_09_solve(ctx):
    ctx.a.set_snap(True, {"INCREMENT"})
    ctx.a.move_with_snap(ctx.obj("Cube"), (1.3, 0.6, 0.0))
    ctx.note("increment_loc", _loc(ctx.obj("Cube")))
    ctx.a.set_snap(True, {"VERTEX"})
    ctx.a.move_with_snap(ctx.obj("Cube"), (0.6, -0.2, 0.0))
    cube = ctx.obj("Cube")
    other = ctx.obj("Cube.001")
    min_dist = min(
        ctx.stub._vlen(ctx.stub._vsub(a, b))
        for a in cube.world_vertices() for b in other.world_vertices())
    ctx.note("vertex_min_dist", min_dist)
    ctx.a.set_snap(False)
    ctx.a.set_location(ctx.obj("Cube"), (0.0, 0.0, 0.0))


def _bl05_09_check(ctx):
    increment_loc = ctx.evidence.get("increment_loc", (0, 0, 0))
    return [
        ("増分スナップでグリッドに吸着した（整数座標）",
         all(float(v).is_integer() for v in increment_loc)
         and increment_loc != (0.0, 0.0, 0.0), f"{increment_loc}"),
        ("頂点スナップで頂点同士が一致した",
         ctx.evidence.get("vertex_min_dist", 1.0) < 1e-6,
         f"{ctx.evidence.get('vertex_min_dist')}"),
        ("スナップが OFF に戻り、位置も (0,0,0)",
         ctx.bpy.context.tool_settings.use_snap is False
         and _loc(ctx.obj("Cube")) == (0.0, 0.0, 0.0), ""),
    ]


# BL-05-10 Apply Transform ----------------------------------------------------

def _bl05_10_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.scale(cube, 2.0)
    ctx.a.apply_transform(scale=True)
    cube = ctx.obj("Cube")
    ctx.note("scale_after_apply", _scale(cube))
    ctx.note("dimensions_after_apply",
             tuple(float(v) for v in cube.dimensions))
    ctx.a.rotate(cube, "Z", 30.0)
    ctx.a.apply_transform(rotation=True)
    cube = ctx.obj("Cube")
    ctx.note("rot_after_apply", _rot_deg(cube))
    ctx.note("verts_after_rot_apply", sorted(
        tuple(round(float(v), 4) for v in vert.co)
        for vert in cube.data.vertices))

    def _restored(c):
        cube_now = c.obj("Cube")
        verts = sorted(
            tuple(round(float(v), 4) for v in vert.co)
            for vert in cube_now.data.vertices)
        expected = sorted(
            (x, y, z) for x in (-1.0, 1.0) for y in (-1.0, 1.0)
            for z in (-1.0, 1.0))
        return _is_identity_transform(c) and verts == expected

    ctx.a.undo_until(_restored)
    ctx.note("restored", _restored(ctx))


def _bl05_10_check(ctx):
    axis_aligned = sorted(
        (x, y, z) for x in (-2.0, 2.0) for y in (-2.0, 2.0)
        for z in (-2.0, 2.0))
    return [
        ("スケール適用で数値が1に戻った",
         ctx.evidence.get("scale_after_apply") == (1.0, 1.0, 1.0), ""),
        ("見た目の大きさは変わらない（寸法 4×4×4）",
         ctx.evidence.get("dimensions_after_apply") == (4.0, 4.0, 4.0),
         f"{ctx.evidence.get('dimensions_after_apply')}"),
        ("回転適用で数値が0に戻った",
         ctx.evidence.get("rot_after_apply") == (0.0, 0.0, 0.0), ""),
        ("傾いた姿勢がジオメトリに焼き込まれている",
         ctx.evidence.get("verts_after_rot_apply") != axis_aligned, ""),
        ("Ctrl+Z で初期状態に戻った",
         ctx.evidence.get("restored") is True
         and _is_identity_transform(ctx), ""),
    ]


# BL-05-SUMMARY ---------------------------------------------------------------

def _bl05_summary_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.set_location(cube, (2.0, 1.0, 0.0))
    ctx.a.rotate(ctx.obj("Cube"), "Z", 30.0)
    ctx.a.scale(ctx.obj("Cube"), 1.5)
    ctx.a.apply_transform(location=True, rotation=True, scale=True)


def _bl05_summary_check(ctx):
    cube = ctx.obj("Cube")
    center = tuple(float(v) for v in cube.geometry_center_world())
    cos30 = math.cos(math.radians(30))
    sin30 = math.sin(math.radians(30))
    expected_vertex = (
        2.0 + 1.5 * cos30 - 1.5 * sin30,
        1.0 + 1.5 * sin30 + 1.5 * cos30,
        1.5,
    )
    world_verts = [tuple(float(v) for v in vert)
                   for vert in cube.world_vertices()]
    has_expected = any(
        all(abs(a - b) < 1e-6 for a, b in zip(vert, expected_vertex))
        for vert in world_verts)
    return [
        ("数値がすべて初期値に戻っている", _is_identity_transform(ctx), ""),
        ("見た目は変形後のまま（中心が (2,1,0)）",
         all(abs(a - b) < 1e-6 for a, b in zip(center, (2.0, 1.0, 0.0))),
         f"{center}"),
        ("回転・拡大がジオメトリに焼き込まれている",
         has_expected, f"expected {expected_vertex}"),
    ]


SOLUTIONS = {
    "BL-05-01": Solution(_bl05_01_solve, check=_bl05_01_check),
    "BL-05-02": Solution(_bl05_02_solve, check=_bl05_02_check),
    "BL-05-03": Solution(_bl05_03_solve, check=_bl05_03_check),
    "BL-05-04": Solution(_bl05_04_solve, check=_bl05_04_check),
    "BL-05-05": Solution(_bl05_05_solve, check=_bl05_05_check),
    "BL-05-06": Solution(_bl05_06_solve, check=_bl05_06_check),
    "BL-05-07": Solution(_bl05_07_solve, setup=_bl05_07_setup,
                         check=_bl05_07_check),
    "BL-05-08": Solution(_bl05_08_solve, check=_bl05_08_check),
    "BL-05-09": Solution(_bl05_09_solve, setup=_bl05_09_setup,
                         check=_bl05_09_check),
    "BL-05-10": Solution(_bl05_10_solve, check=_bl05_10_check),
    "BL-05-SUMMARY": Solution(_bl05_summary_solve,
                              check=_bl05_summary_check),
}
