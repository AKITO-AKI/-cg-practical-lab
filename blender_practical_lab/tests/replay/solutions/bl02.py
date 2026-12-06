"""BL-02（3D Viewportと空間認識）の解答。"""

import math

from ..harness import Solution


def _forward(ctx):
    """視点の前方ベクトル（カメラの向き）を返す。"""
    region = ctx.a.region_3d()
    euler = ctx.stub._quat_to_euler(region.view_rotation)
    rot = ctx.stub._mat_from_euler(euler)
    return tuple(float(v) for v in ctx.stub._mat_vec(
        rot, ctx.stub.Vec([0.0, 0.0, -1.0])))


def _close(vec, expected, tol=0.05):
    return all(abs(a - b) <= tol for a, b in zip(vec, expected))


# BL-02-01 XYZ座標系 -------------------------------------------------------

def _bl02_01_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.select_only(cube)
    ctx.note("location", tuple(float(v) for v in cube.location))
    ctx.note("rotation_before", tuple(ctx.a.region_3d().view_rotation))
    ctx.a.orbit(yaw_degrees=25, pitch_degrees=15)


def _bl02_01_check(ctx):
    overlay = ctx.a.view_space().overlay
    return [
        ("Cube が原点 (0,0,0) にある",
         ctx.evidence.get("location") == (0.0, 0.0, 0.0),
         f"{ctx.evidence.get('location')}"),
        ("床と X/Y 軸線が表示されている",
         overlay.show_floor and overlay.show_axis_x and overlay.show_axis_y,
         ""),
        ("視点を回して Z が上であることを確認した（視点が変化）",
         tuple(ctx.a.region_3d().view_rotation)
         != ctx.evidence.get("rotation_before"), ""),
    ]


# BL-02-02 グリッドと軸表示 ------------------------------------------------

def _bl02_02_solve(ctx):
    overlay = ctx.a.view_space().overlay
    ctx.a.set_overlay(show_floor=False)
    ctx.note("floor_off", overlay.show_floor)
    ctx.a.set_overlay(show_floor=True)
    ctx.a.set_overlay(show_axis_x=False, show_axis_y=False)
    ctx.note("axes_off", (overlay.show_axis_x, overlay.show_axis_y))
    ctx.a.set_overlay(show_axis_x=True, show_axis_y=True)


def _bl02_02_check(ctx):
    overlay = ctx.a.view_space().overlay
    return [
        ("床を消せた", ctx.evidence.get("floor_off") is False, ""),
        ("X/Y 軸線を消せた",
         ctx.evidence.get("axes_off") == (False, False), ""),
        ("すべて表示に戻っている",
         overlay.show_floor and overlay.show_axis_x and overlay.show_axis_y,
         ""),
    ]


# BL-02-03 Orbit -----------------------------------------------------------

def _bl02_03_solve(ctx):
    ctx.note("rotation_initial", tuple(ctx.a.region_3d().view_rotation))
    ctx.a.orbit(yaw_degrees=60, pitch_degrees=40)
    ctx.note("forward_side", _forward(ctx))
    ctx.a.view_axis("TOP")
    ctx.note("forward_top", _forward(ctx))
    ctx.a.view_axis("BACK")
    ctx.note("forward_back", _forward(ctx))
    # テンキー段階回転
    rotations = []
    for _ in range(4):
        ctx.a.orbit(yaw_degrees=15)
        rotations.append(tuple(ctx.a.region_3d().view_rotation))
    ctx.note("numpad_rotations", rotations)
    ctx.a.view_axis("FRONT")
    ctx.a.orbit(yaw_degrees=10, pitch_degrees=-5)


def _bl02_03_check(ctx):
    rotations = ctx.evidence.get("numpad_rotations", [])
    cube = ctx.obj("Cube")
    return [
        ("横から見られた（前方ベクトルが水平）",
         abs(ctx.evidence["forward_side"][2]) < 0.9,
         f"{ctx.evidence.get('forward_side')}"),
        ("上から見られた", _close(ctx.evidence["forward_top"], (0, 0, -1)),
         f"{ctx.evidence.get('forward_top')}"),
        ("裏側から見られた", _close(ctx.evidence["forward_back"], (0, -1, 0)),
         f"{ctx.evidence.get('forward_back')}"),
        ("テンキーで段階的に回転した",
         len(rotations) == 4 and len(set(rotations)) == 4, ""),
        ("視点が初期状態から変化している",
         tuple(ctx.a.region_3d().view_rotation)
         != ctx.evidence.get("rotation_initial"), ""),
        ("オブジェクトではなく視点が動いた（Cube は原点のまま）",
         tuple(float(v) for v in cube.location) == (0.0, 0.0, 0.0), ""),
    ]


# BL-02-04 Pan -------------------------------------------------------------

def _bl02_04_solve(ctx):
    ctx.a.pan(dx=2.0, dy=0.0)
    ctx.a.pan(dx=3.0, dy=-2.0)
    loc = ctx.a.region_3d().view_location
    ctx.note("edge_offset", math.sqrt(sum(float(v) ** 2 for v in loc)))
    ctx.a.pan(dx=-4.0, dy=1.5)


def _bl02_04_check(ctx):
    loc = ctx.a.region_3d().view_location
    dist = math.sqrt(sum(float(v) ** 2 for v in loc))
    cube = ctx.obj("Cube")
    return [
        ("Cube を画面端へずらせた（視点中心が大きく移動）",
         ctx.evidence.get("edge_offset", 0) > 3.0,
         f"{ctx.evidence.get('edge_offset')}"),
        ("中央付近へ戻せた（初期位置からは変化している）",
         0.1 < dist < 2.5, f"dist={dist}"),
        ("Cube 自体の位置は変わっていない",
         tuple(float(v) for v in cube.location) == (0.0, 0.0, 0.0), ""),
    ]


# BL-02-05 ズーム ----------------------------------------------------------

def _bl02_05_solve(ctx):
    region = ctx.a.region_3d()
    ctx.note("distance_initial", region.view_distance)
    ctx.a.zoom(0.5)
    ctx.note("distance_in", region.view_distance)
    ctx.a.zoom(3.0)
    ctx.note("distance_out", region.view_distance)
    ctx.a.zoom(0.4)  # Ctrl+中ボタンドラッグ相当
    ctx.note("distance_smooth", region.view_distance)
    ctx.a.zoom(5.0 / region.view_distance)


def _bl02_05_check(ctx):
    region = ctx.a.region_3d()
    return [
        ("近づけた", ctx.evidence["distance_in"]
         < ctx.evidence["distance_initial"],
         f"{ctx.evidence.get('distance_in')}"),
        ("離れられた", ctx.evidence["distance_out"]
         > ctx.evidence["distance_initial"],
         f"{ctx.evidence.get('distance_out')}"),
        ("滑らかなズームもできた",
         ctx.evidence["distance_smooth"] < ctx.evidence["distance_out"],
         ""),
        ("距離が初期状態から変化し、作業しやすい距離で終えている",
         3.0 < region.view_distance < 8.0
         and region.view_distance != ctx.evidence["distance_initial"],
         f"{region.view_distance}"),
    ]


# BL-02-06 正面・側面・上面ビュー ------------------------------------------

def _bl02_06_solve(ctx):
    ctx.a.view_axis("FRONT")
    ctx.note("front", _forward(ctx))
    ctx.a.view_axis("RIGHT")
    ctx.note("right", _forward(ctx))
    ctx.a.view_axis("TOP")
    ctx.note("top", _forward(ctx))
    ctx.a.view_axis("BOTTOM")  # テンキー9（反対側）
    ctx.note("bottom", _forward(ctx))
    ctx.a.view_axis("LEFT")    # ギズモクリック相当
    ctx.note("left", _forward(ctx))
    ctx.a.orbit(yaw_degrees=20, pitch_degrees=10)


def _bl02_06_check(ctx):
    region = ctx.a.region_3d()
    forward = _forward(ctx)
    axis_aligned = any(
        _close(forward, axis)
        for axis in ((0, 1, 0), (0, -1, 0), (1, 0, 0), (-1, 0, 0),
                     (0, 0, 1), (0, 0, -1)))
    return [
        ("Front（正面図）", _close(ctx.evidence["front"], (0, 1, 0)),
         f"{ctx.evidence.get('front')}"),
        ("Right（右側面図）", _close(ctx.evidence["right"], (-1, 0, 0)),
         f"{ctx.evidence.get('right')}"),
        ("Top（上面図）", _close(ctx.evidence["top"], (0, 0, -1)),
         f"{ctx.evidence.get('top')}"),
        ("反対側（Bottom）", _close(ctx.evidence["bottom"], (0, 0, 1)),
         f"{ctx.evidence.get('bottom')}"),
        ("ギズモで Left へ", _close(ctx.evidence["left"], (1, 0, 0)),
         f"{ctx.evidence.get('left')}"),
        ("User Perspective の斜め視点に戻っている",
         region.view_perspective == "PERSP" and not axis_aligned,
         f"{region.view_perspective} {forward}"),
    ]


# BL-02-07 Perspective と Orthographic --------------------------------------

def _bl02_07_solve(ctx):
    ctx.a.orbit(yaw_degrees=30, pitch_degrees=20)
    ctx.note("persp", ctx.a.region_3d().view_perspective)
    ctx.a.toggle_persp_ortho()
    ctx.note("ortho", ctx.a.region_3d().view_perspective)
    ctx.a.toggle_persp_ortho()


def _bl02_07_check(ctx):
    return [
        ("Perspective で開始した", ctx.evidence.get("persp") == "PERSP", ""),
        ("Orthographic へ切り替わった",
         ctx.evidence.get("ortho") == "ORTHO", ""),
        ("Perspective に戻っている",
         ctx.a.region_3d().view_perspective == "PERSP", ""),
    ]


# BL-02-08 選択物へ視点を合わせる ------------------------------------------

def _bl02_08_solve(ctx):
    ctx.a.pan(dx=6.0, dy=4.0)
    ctx.a.zoom(2.5)
    ctx.note("lost_distance", ctx.a.region_3d().view_distance)
    ctx.a.select_only(ctx.obj("Cube"))  # Outliner で選択
    ctx.a.frame_selected()
    region = ctx.a.region_3d()
    ctx.note("framed_location", tuple(float(v) for v in region.view_location))
    ctx.note("framed_distance", region.view_distance)
    ctx.a.deselect_all()
    ctx.a.frame_all()


def _bl02_08_check(ctx):
    region = ctx.a.region_3d()
    return [
        ("見失った状態を作れた", ctx.evidence.get("lost_distance", 0) > 10,
         f"{ctx.evidence.get('lost_distance')}"),
        ("フレームで Cube が中央に収まった",
         _close(ctx.evidence["framed_location"], (0, 0, 0), tol=0.01)
         and ctx.evidence["framed_distance"] < 10,
         f"{ctx.evidence.get('framed_location')} "
         f"d={ctx.evidence.get('framed_distance')}"),
        ("全てにフレームで全体が収まる距離になった",
         region.view_distance > ctx.evidence["framed_distance"],
         f"{region.view_distance}"),
    ]


# BL-02-09 3D Cursor --------------------------------------------------------

def _bl02_09_solve(ctx):
    ctx.a.set_cursor((2.3, 1.7, 0.0))  # カーソルツールでクリック
    ctx.a.set_cursor((1.0, 1.0, 0.0))  # Sidebar 数値入力
    ctx.a.cursor_to_center()
    ctx.note("cursor_center",
             tuple(float(v) for v in ctx.a.scene.cursor.location))
    ctx.a.set_cursor((1.0, 1.0, 0.0))


def _bl02_09_check(ctx):
    cursor = tuple(float(v) for v in ctx.a.scene.cursor.location)
    return [
        ("Shift+C で原点へ戻せた",
         ctx.evidence.get("cursor_center") == (0.0, 0.0, 0.0), ""),
        ("3D Cursor が (1, 1, 0) にある", cursor == (1.0, 1.0, 0.0),
         f"{cursor}"),
    ]


# BL-02-SUMMARY ------------------------------------------------------------

def _bl02_summary_solve(ctx):
    ctx.a.cursor_to_center()
    ctx.a.view_axis("TOP")
    ctx.note("top", _forward(ctx))
    ctx.a.view_axis("FRONT")
    ctx.note("front", _forward(ctx))
    ctx.a.view_axis("RIGHT")
    ctx.note("right", _forward(ctx))
    # 標準視点（軸ビュー）終了時点では平行投影。手順文どおり
    # 1回目で透視投影、2回目で平行投影へ戻す。
    ctx.note("proj_after_views", ctx.a.region_3d().view_perspective)
    ctx.a.toggle_persp_ortho()
    ctx.note("proj_after_first", ctx.a.region_3d().view_perspective)
    ctx.a.toggle_persp_ortho()
    ctx.note("proj_after_second", ctx.a.region_3d().view_perspective)
    ctx.a.orbit(yaw_degrees=20, pitch_degrees=15)
    ctx.a.pan(dx=-5.0, dy=3.0)
    ctx.a.zoom(2.0)
    ctx.a.select_only(ctx.obj("Cube"))
    ctx.a.frame_selected()
    ctx.a.set_cursor((1.0, 1.0, 0.0))


def _bl02_summary_check(ctx):
    cursor = tuple(float(v) for v in ctx.a.scene.cursor.location)
    region = ctx.a.region_3d()
    return [
        ("標準視点3つを切り替えた",
         _close(ctx.evidence["top"], (0, 0, -1))
         and _close(ctx.evidence["front"], (0, 1, 0))
         and _close(ctx.evidence["right"], (-1, 0, 0)), ""),
        ("標準視点は平行投影で表示されていた",
         ctx.evidence.get("proj_after_views") == "ORTHO",
         f"{ctx.evidence.get('proj_after_views')}"),
        ("投影切り替えを行った（手順文どおり 1回目で透視投影、2回目で平行投影）",
         ctx.evidence.get("proj_after_first") == "PERSP"
         and ctx.evidence.get("proj_after_second") == "ORTHO",
         f"1回目={ctx.evidence.get('proj_after_first')} "
         f"2回目={ctx.evidence.get('proj_after_second')}"),
        ("フレームで復帰できた",
         _close(tuple(float(v) for v in region.view_location),
                (0, 0, 0), tol=0.01), f"{tuple(region.view_location)}"),
        ("3D Cursor が (1, 1, 0) にある", cursor == (1.0, 1.0, 0.0),
         f"{cursor}"),
    ]


SOLUTIONS = {
    "BL-02-01": Solution(_bl02_01_solve, check=_bl02_01_check),
    "BL-02-02": Solution(_bl02_02_solve, check=_bl02_02_check),
    "BL-02-03": Solution(_bl02_03_solve, check=_bl02_03_check),
    "BL-02-04": Solution(_bl02_04_solve, check=_bl02_04_check),
    "BL-02-05": Solution(_bl02_05_solve, check=_bl02_05_check),
    "BL-02-06": Solution(_bl02_06_solve, check=_bl02_06_check),
    "BL-02-07": Solution(_bl02_07_solve, check=_bl02_07_check),
    "BL-02-08": Solution(_bl02_08_solve, check=_bl02_08_check),
    "BL-02-09": Solution(_bl02_09_solve, check=_bl02_09_check),
    "BL-02-SUMMARY": Solution(_bl02_summary_solve,
                              check=_bl02_summary_check),
}
