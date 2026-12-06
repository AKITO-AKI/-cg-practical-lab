"""BL-07（Mesh編集ツール）の解答。

01〜07 は同一 Cube への連続編集（前 Module の到達状態を引き継ぐ）。
"""

from ..harness import Solution


def _top_face(obj):
    mesh = obj.data
    best = None
    for i, poly in enumerate(mesh.polygons):
        if mesh.face_normal(poly)[2] > 0.9:
            c = mesh.face_center(poly)
            if best is None or c[2] > best[1]:
                best = (i, c[2])
    return best[0]


def _inner_top_face(obj):
    """インセット後の内側面（中心に最も近い +Z 面）。"""
    mesh = obj.data
    best = None
    for i, poly in enumerate(mesh.polygons):
        if mesh.face_normal(poly)[2] > 0.9:
            c = mesh.face_center(poly)
            dist = abs(c[0]) + abs(c[1])
            if best is None or dist < best[1]:
                best = (i, dist)
    return best[0]


def _largest_top_face(obj):
    """上面（+Z法線）の中で面積最大の面（インセット対象の「大きな上面」）。"""
    mesh = obj.data
    best = None
    for i, poly in enumerate(mesh.polygons):
        if mesh.face_normal(poly)[2] > 0.9:
            area = mesh.face_area(poly)
            if best is None or area > best[1]:
                best = (i, area)
    return best[0]


def _top_edge(obj):
    """上面の縁の辺index（両端が z 最大の辺）。"""
    mesh = obj.data
    zmax = max(v.co[2] for v in mesh.vertices)
    for i, e in enumerate(mesh.edges):
        a, b = e.vertices
        if (abs(mesh.vertices[a].co[2] - zmax) < 1e-6
                and abs(mesh.vertices[b].co[2] - zmax) < 1e-6):
            return i
    raise AssertionError("上面の辺が見つからない")


def _stats(obj):
    return obj.data.stats()


def _extrude_top(ctx, obj, dz):
    ctx.a.select_faces(obj, [_top_face(obj)])
    ctx.a.mesh_op("extrude_region", offset=(0.0, 0.0, dz))


# BL-07-01 Extrude -------------------------------------------------------------

def _bl07_01_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("FACE")
    ctx.note("before", _stats(cube))
    _extrude_top(ctx, cube, 1.0)
    ctx.note("after_first", _stats(cube))
    ctx.note("z_after_first", max(v.co[2] for v in cube.data.vertices))
    ctx.a.select_mode("EDGE")
    ctx.note("edge_mode", ctx.bpy.context.tool_settings.mesh_select_mode)
    _extrude_top(ctx, cube, 0.5)
    ctx.note("after_second", _stats(cube))
    ctx.note("z_after_second", max(v.co[2] for v in cube.data.vertices))
    ctx.a.exit_edit()


def _bl07_01_check(ctx):
    return [
        ("開始時は 8/12/6", ctx.evidence.get("before") == (8, 12, 6), ""),
        ("1回目の押し出しで面が増えた（12/20/10）",
         ctx.evidence.get("after_first") == (12, 20, 10),
         f"{ctx.evidence.get('after_first')}"),
        ("上面が Z=2 へ上がった", ctx.evidence.get("z_after_first") == 2.0,
         ""),
        ("辺モードで段を確認できた",
         ctx.evidence.get("edge_mode") == (False, True, False), ""),
        ("数値押し出しで2段目が積んだ（16/28/14、Z=2.5）",
         ctx.evidence.get("after_second") == (16, 28, 14)
         and ctx.evidence.get("z_after_second") == 2.5,
         f"{ctx.evidence.get('after_second')}"),
    ]


# BL-07-02 Inset ---------------------------------------------------------------

def _bl07_02_setup(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("FACE")
    _extrude_top(ctx, cube, 1.0)
    _extrude_top(ctx, cube, 0.5)
    ctx.a.exit_edit()


def _bl07_02_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("FACE")
    ctx.note("before", _stats(cube))
    big = _largest_top_face(cube)
    ctx.a.select_faces(cube, [big])
    ctx.a.mesh_op("inset", thickness=0.3)
    ctx.note("after_inset", _stats(cube))
    inner = _inner_top_face(cube)
    ctx.a.select_faces(cube, [inner])
    ctx.note("inner_area_before",
             round(cube.data.face_area(cube.data.polygons[inner]), 4))
    ctx.a.mesh_op("extrude_region", offset=(0.0, 0.0, -0.3))
    ctx.note("after_push", _stats(cube))
    inner = _inner_top_face(cube)
    ctx.note("inner_z", cube.data.face_center(
        cube.data.polygons[inner])[2])
    ctx.a.exit_edit()


def _bl07_02_check(ctx):
    return [
        ("インセットで面が4つ増えた（内側面＋縁4−元1）",
         ctx.evidence.get("after_inset") is not None
         and ctx.evidence["after_inset"][2]
         == ctx.evidence["before"][2] + 4,
         f"{ctx.evidence.get('before')} -> {ctx.evidence.get('after_inset')}"),
        ("押し込みでさらに面が増えた",
         ctx.evidence["after_push"][2] == ctx.evidence["after_inset"][2] + 4,
         f"{ctx.evidence.get('after_push')}"),
        ("窪みの底が上面より下にある",
         ctx.evidence.get("inner_z") is not None
         and ctx.evidence["inner_z"] < 2.5,
         f"{ctx.evidence.get('inner_z')}"),
    ]


# BL-07-03 Bevel ---------------------------------------------------------------

def _bl07_03_setup(ctx):
    _bl07_02_setup(ctx)
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("FACE")
    ctx.a.select_faces(cube, [_largest_top_face(cube)])
    ctx.a.mesh_op("inset", thickness=0.3)
    ctx.a.select_faces(cube, [_inner_top_face(cube)])
    ctx.a.mesh_op("extrude_region", offset=(0.0, 0.0, -0.3))
    ctx.a.exit_edit()


def _bl07_03_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("EDGE")
    ctx.note("before", _stats(cube))
    ctx.note("boundary_before", len(cube.data.boundary_edges()))
    edge = _top_edge(cube)
    ctx.a.select_edges(cube, [edge])
    ctx.a.mesh_op("bevel", offset=0.1, segments=1)
    ctx.note("after_seg1", _stats(cube))
    ctx.note("boundary_seg1", len(cube.data.boundary_edges()))
    ctx.a.undo()
    cube = ctx.obj("Cube")
    ctx.note("restored", _stats(cube))
    edge = _top_edge(cube)
    ctx.a.select_edges(cube, [edge])
    ctx.a.mesh_op("bevel", offset=0.1, segments=3)
    ctx.note("after_seg3", _stats(cube))
    ctx.note("boundary_seg3", len(cube.data.boundary_edges()))
    ctx.a.exit_edit()


def _bl07_03_check(ctx):
    before = ctx.evidence.get("before")
    return [
        ("分割1で斜め面が増えた（穴は開いていない）",
         ctx.evidence.get("after_seg1") is not None
         and ctx.evidence["after_seg1"][2] > before[2]
         and ctx.evidence.get("boundary_seg1")
         == ctx.evidence.get("boundary_before"),
         f"{before} -> {ctx.evidence.get('after_seg1')}"),
        ("Ctrl+Z で戻った", ctx.evidence.get("restored") == before, ""),
        ("分割3は分割1より面が多い（丸みに近づく）",
         ctx.evidence.get("after_seg3") is not None
         and ctx.evidence["after_seg3"][2]
         > ctx.evidence["after_seg1"][2]
         and ctx.evidence.get("boundary_seg3")
         == ctx.evidence.get("boundary_before"),
         f"{before} -> {ctx.evidence.get('after_seg3')}"),
    ]


# BL-07-04 Loop Cut ------------------------------------------------------------

def _bl07_04_setup(ctx):
    _bl07_03_setup(ctx)
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("EDGE")
    ctx.a.select_edges(cube, [_top_edge(cube)])
    ctx.a.mesh_op("bevel", offset=0.1, segments=3)
    ctx.a.exit_edit()


def _bl07_04_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.note("before", _stats(cube))
    ctx.a.mesh_op("loopcut", axis=2, cuts=2)
    ctx.note("after_cut", _stats(cube))
    loops = {}
    for e in cube.data.edges:
        if e.loop_id is not None:
            loops.setdefault(e.loop_id, 0)
            loops[e.loop_id] += 1
    ctx.note("loop_counts", sorted(loops.values()))
    # 新しい輪を Alt+クリックで一周選択
    loop_edge = next(i for i, e in enumerate(cube.data.edges)
                     if e.loop_id is not None)
    ctx.a.select_mode("EDGE")
    selected = ctx.a.select_loop(cube, loop_edge)
    ctx.note("loop_selected", len(selected))
    ctx.note("loop_z",
             sorted({round(cube.data.vertices[v].co[2], 4)
                     for i in selected
                     for v in cube.data.edges[i].vertices}))
    ctx.a.exit_edit()


def _bl07_04_check(ctx):
    before = ctx.evidence.get("before")
    after = ctx.evidence.get("after_cut")
    return [
        ("ループカットで頂点・辺・面が増えた",
         after is not None and after[0] > before[0]
         and after[2] > before[2],
         f"{before} -> {after}"),
        ("輪が2本入った（各4辺）",
         ctx.evidence.get("loop_counts") == [4, 4],
         f"{ctx.evidence.get('loop_counts')}"),
        ("Alt+クリックで輪が一周選択できた（4辺）",
         ctx.evidence.get("loop_selected") == 4,
         f"{ctx.evidence.get('loop_selected')}"),
        ("輪は同一高さで一周している",
         len(ctx.evidence.get("loop_z") or []) == 1,
         f"{ctx.evidence.get('loop_z')}"),
    ]


# BL-07-05 Edge Slide ----------------------------------------------------------

def _bl07_05_setup(ctx):
    _bl07_04_setup(ctx)
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.mesh_op("loopcut", axis=2, cuts=2)
    ctx.a.exit_edit()


def _loop_zs(cube):
    zs = {}
    for e in cube.data.edges:
        if e.loop_id is not None:
            z = round(cube.data.vertices[e.vertices[0]].co[2], 4)
            zs[e.loop_id] = z
    return zs


def _bl07_05_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("EDGE")
    loop_edge = next(i for i, e in enumerate(cube.data.edges)
                     if e.loop_id is not None)
    selected = ctx.a.select_loop(cube, loop_edge)
    ctx.note("loop_selected", len(selected))
    z_before = _loop_zs(cube)
    ctx.note("z_before", z_before)
    ctx.a.edge_slide(cube, 0.3)
    z_after = _loop_zs(cube)
    ctx.note("z_after", z_after)
    slid_id = cube.data.edges[selected[0]].loop_id
    ctx.note("slid_id", slid_id)
    ctx.note("z_moved", z_after[slid_id] != z_before[slid_id])
    # 表面に沿っている：輪の頂点は側面（|x| or |y| が最大付近）にある
    on_surface = True
    for i in selected:
        for v in cube.data.edges[i].vertices:
            co = cube.data.vertices[v].co
            if max(abs(co[0]), abs(co[1])) < 0.9:
                on_surface = False
    ctx.note("on_surface", on_surface)
    # 反対方向へ少し戻す
    ctx.a.edge_slide(cube, -0.15)
    z_back = _loop_zs(cube)
    ctx.note("z_back", z_back[slid_id])
    ctx.note("z_after_value", z_after[slid_id])
    ctx.a.exit_edit()


def _bl07_05_check(ctx):
    return [
        ("ループを一周選択できた", ctx.evidence.get("loop_selected") == 4,
         ""),
        ("GG で輪が移動した", ctx.evidence.get("z_moved") is True,
         f"{ctx.evidence.get('z_before')} -> {ctx.evidence.get('z_after')}"),
        ("輪は表面に沿ったまま（浮いていない）",
         ctx.evidence.get("on_surface") is True, ""),
        ("反対方向へ戻せた",
         ctx.evidence.get("z_back") is not None
         and ctx.evidence["z_back"] != ctx.evidence.get("z_after_value"),
         f"{ctx.evidence.get('z_after_value')} -> {ctx.evidence.get('z_back')}"),
    ]


# BL-07-06 Knife ---------------------------------------------------------------

def _bl07_06_setup(ctx):
    _bl07_05_setup(ctx)
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("EDGE")
    loop_edge = next(i for i, e in enumerate(cube.data.edges)
                     if e.loop_id is not None)
    ctx.a.select_loop(cube, loop_edge)
    ctx.a.edge_slide(cube, 0.3)
    ctx.a.exit_edit()


def _bl07_06_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.note("before", _stats(cube))
    ctx.a.select_mode("FACE")
    top = _top_face(cube)
    ctx.a.select_faces(cube, [top])
    ctx.a.mesh_op("knife")
    ctx.note("after_knife", _stats(cube))
    # 上面が2面に分かれている（+Z法線の面が増えた）
    top_faces = [i for i, p in enumerate(cube.data.polygons)
                 if cube.data.face_normal(p)[2] > 0.9]
    ctx.note("top_faces", len(top_faces))
    ctx.a.exit_edit()


def _bl07_06_check(ctx):
    before = ctx.evidence.get("before")
    after = ctx.evidence.get("after_knife")
    return [
        ("ナイフで面が1つ増えた（分割された）",
         after is not None and after[2] == before[2] + 1,
         f"{before} -> {after}"),
        ("新しい辺ができた", after[1] > before[1], ""),
        ("上面が複数面に分かれている",
         (ctx.evidence.get("top_faces") or 0) >= 2, ""),
    ]


# BL-07-07 Fill ----------------------------------------------------------------

def _bl07_07_setup(ctx):
    _bl07_06_setup(ctx)
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("FACE")
    ctx.a.select_faces(cube, [_top_face(cube)])
    ctx.a.mesh_op("knife")
    ctx.a.exit_edit()


def _side_face(obj):
    mesh = obj.data
    for i, poly in enumerate(mesh.polygons):
        n = mesh.face_normal(poly)
        if abs(n[2]) < 0.1 and len(poly.vertices) == 4:
            return i
    raise AssertionError("側面が見つからない")


def _bl07_07_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("FACE")
    ctx.note("before", _stats(cube))
    ctx.note("boundary_before", len(cube.data.boundary_edges()))
    face = _side_face(cube)
    hole_verts = set(cube.data.polygons[face].vertices)
    ctx.a.select_faces(cube, [face])
    ctx.a.mesh_op("delete", type="FACE")
    ctx.note("after_delete", _stats(cube))
    boundary = cube.data.boundary_edges()
    ctx.note("boundary_count", len(boundary))
    ctx.a.select_mode("EDGE")
    edge_ids = [i for i, e in enumerate(cube.data.edges)
                if set(e.vertices) <= hole_verts and e in boundary]
    ctx.a.select_edges(cube, edge_ids)
    ctx.note("hole_edges_selected", len(ctx.a.selected_edges(cube)))
    ctx.a.mesh_op("edge_face_add")
    ctx.note("after_fill", _stats(cube))
    ctx.note("boundary_after", len(cube.data.boundary_edges()))
    ctx.a.exit_edit()


def _bl07_07_check(ctx):
    before = ctx.evidence.get("before")
    bnd = ctx.evidence.get("boundary_before") or 0
    return [
        ("面削除で穴が開いた（面-1・境界辺+4）",
         ctx.evidence.get("after_delete") is not None
         and ctx.evidence["after_delete"][2] == before[2] - 1
         and ctx.evidence.get("boundary_count") == bnd + 4,
         f"{ctx.evidence.get('after_delete')} bnd={ctx.evidence.get('boundary_count')}"),
        ("穴の縁4辺すべてを選択できた",
         ctx.evidence.get("hole_edges_selected") == 4, ""),
        ("F で面が張り直された（面数が戻り境界辺も元通り）",
         ctx.evidence.get("after_fill") is not None
         and ctx.evidence["after_fill"][2] == before[2]
         and ctx.evidence.get("boundary_after") == bnd,
         f"{ctx.evidence.get('after_fill')}"),
    ]


# BL-07-08 Bridge Edge Loops ---------------------------------------------------

def _facing_face(obj, sign, center_x):
    """x= center_x±1 付近で法線が sign 方向の面。"""
    mesh = obj.data
    for i, poly in enumerate(mesh.polygons):
        n = mesh.face_normal(poly)
        if n[0] * sign > 0.9:
            c = mesh.face_center(poly)
            if abs(c[0] - center_x) < 1.1:
                return i
    raise AssertionError("向かい合う面が見つからない")


def _bl07_08_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.add_primitive("cube")
    ctx.a.translate_verts(cube, (3.0, 0.0, 0.0))
    ctx.note("two_boxes", _stats(cube))
    ctx.a.select_mode("FACE")
    left_face = _facing_face(cube, +1, 0.0)   # 左箱の右向き面
    right_face = _facing_face(cube, -1, 3.0)  # 右箱の左向き面
    ctx.a.select_faces(cube, [left_face, right_face])
    ctx.a.mesh_op("delete", type="FACE")
    ctx.note("after_delete", _stats(cube))
    ctx.note("boundary_count", len(cube.data.boundary_edges()))
    ctx.a.select_mode("EDGE")
    boundary = cube.data.boundary_edges()
    edge_ids = [i for i, e in enumerate(cube.data.edges) if e in boundary]
    # Alt+クリック＋Shift+Alt+クリックで2つの輪を選択（境界辺8本）
    ctx.a.select_edges(cube, edge_ids)
    ctx.note("loops_selected", len(ctx.a.selected_edges(cube)))
    ctx.a.mesh_op("bridge_edge_loops")
    ctx.note("after_bridge", _stats(cube))
    ctx.note("boundary_after", len(cube.data.boundary_edges()))
    ctx.a.exit_edit()


def _bl07_08_check(ctx):
    return [
        ("同じメッシュ内に箱が2つある（16/24/12）",
         ctx.evidence.get("two_boxes") == (16, 24, 12),
         f"{ctx.evidence.get('two_boxes')}"),
        ("向かい合う2面の削除で穴が2つ開いた（境界辺8）",
         ctx.evidence.get("boundary_count") == 8,
         f"{ctx.evidence.get('after_delete')}"),
        ("2つの輪（8辺）を選択できた",
         ctx.evidence.get("loops_selected") == 8, ""),
        ("ブリッジで4面つながり境界辺が消えた",
         ctx.evidence.get("after_bridge") is not None
         and ctx.evidence["after_bridge"][2]
         == ctx.evidence["after_delete"][2] + 4
         and ctx.evidence.get("boundary_after") == 0,
         f"{ctx.evidence.get('after_bridge')}"),
    ]


# BL-07-09 Proportional Editing ------------------------------------------------

def _bl07_09_solve(ctx):
    ctx.a.add_primitive("grid", x_subdivisions=10, y_subdivisions=10)
    grid = ctx.obj("Grid")
    ctx.note("grid_stats", _stats(grid))
    ctx.a.enter_edit(grid)
    ctx.a.select_mode("VERT")
    ctx.bpy.context.tool_settings.use_proportional_edit = True
    ctx.note("prop_on", ctx.bpy.context.tool_settings.use_proportional_edit)
    # 中央付近の頂点
    center = min(range(len(grid.data.vertices)),
                 key=lambda i: sum(c * c for c in grid.data.vertices[i].co))
    ctx.a.select_verts(grid, [center])
    before = [tuple(v.co) for v in grid.data.vertices]
    ctx.a.translate_verts(grid, (0.0, 0.0, 1.0), proportional_radius=1.2)
    after = [tuple(v.co) for v in grid.data.vertices]
    ctx.note("center_z", after[center][2])
    moved = [i for i in range(len(after)) if after[i][2] != before[i][2]]
    ctx.note("moved_count", len(moved))
    # なだらかさ：中心が最も高く、距離とともに下がる
    zs = sorted((after[i][2] for i in moved), reverse=True)
    ctx.note("smooth_gradient", zs[0] == 1.0 and zs[-1] < zs[0]
             and len(set(round(z, 3) for z in zs)) >= 3)
    ctx.bpy.context.tool_settings.use_proportional_edit = False
    ctx.note("prop_off",
             ctx.bpy.context.tool_settings.use_proportional_edit)
    ctx.a.exit_edit()


def _bl07_09_check(ctx):
    return [
        ("グリッドが追加された（頂点121）",
         ctx.evidence.get("grid_stats") is not None
         and ctx.evidence["grid_stats"][0] == 121,
         f"{ctx.evidence.get('grid_stats')}"),
        ("プロポーショナル編集がONになった",
         ctx.evidence.get("prop_on") is True, ""),
        ("中央頂点が Z=1 まで上がった",
         ctx.evidence.get("center_z") == 1.0, ""),
        ("周囲の頂点も追従した（複数移動）",
         (ctx.evidence.get("moved_count") or 0) > 5,
         f"{ctx.evidence.get('moved_count')}"),
        ("なだらかな盛り上がりになった",
         ctx.evidence.get("smooth_gradient") is True, ""),
        ("最後はOFFに戻っている", ctx.evidence.get("prop_off") is False, ""),
    ]


# BL-07-10 Rip・Split ----------------------------------------------------------

def _bl07_10_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("EDGE")
    ctx.note("before", _stats(cube))
    edge = _top_edge(cube)
    ctx.a.select_edges(cube, [edge])
    # カーソル側（上面）の面が裂ける側
    cube.data.polygons[_top_face(cube)].select = True
    ctx.a.mesh_op("rip_edge", offset=(0.3, 0.0, 0.2))
    ctx.note("after_rip", _stats(cube))
    ctx.note("rip_boundary", len(cube.data.boundary_edges()))
    ctx.a.undo()
    cube = ctx.obj("Cube")
    ctx.note("restored", _stats(cube))
    ctx.a.select_mode("FACE")
    ctx.a.select_faces(cube, [_top_face(cube)])
    ctx.a.mesh_op("split", offset=(0.0, 0.0, 0.3))
    ctx.note("after_split", _stats(cube))
    top_z = max(v.co[2] for v in cube.data.vertices)
    ctx.note("split_top_z", top_z)
    ctx.note("split_boundary", len(cube.data.boundary_edges()))
    ctx.a.exit_edit()


def _bl07_10_check(ctx):
    return [
        ("V で頂点が複製され辺が切り開かれた（境界辺発生）",
         ctx.evidence.get("after_rip") is not None
         and ctx.evidence["after_rip"][0] > 8
         and (ctx.evidence.get("rip_boundary") or 0) > 0,
         f"{ctx.evidence.get('after_rip')}"),
        ("Ctrl+Z で元に戻った", ctx.evidence.get("restored") == (8, 12, 6),
         ""),
        ("Y で面が切り離されて浮いた（Z=1.3・境界辺発生）",
         ctx.evidence.get("split_top_z") == 1.3
         and (ctx.evidence.get("split_boundary") or 0) > 0,
         f"{ctx.evidence.get('after_split')}"),
    ]


# BL-07-SUMMARY ----------------------------------------------------------------

def _bl07_summary_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("FACE")
    _extrude_top(ctx, cube, 1.0)
    ctx.note("after_extrude", _stats(cube))
    ctx.a.mesh_op("loopcut", axis=2, cuts=1)
    ctx.note("after_loopcut", _stats(cube))
    # 上面の縁4辺をベベル（分割2）
    ctx.a.select_mode("EDGE")
    zmax = max(v.co[2] for v in cube.data.vertices)
    top_edges = [i for i, e in enumerate(cube.data.edges)
                 if all(abs(cube.data.vertices[v].co[2] - zmax) < 1e-6
                        for v in e.vertices)]
    ctx.a.select_edges(cube, top_edges)
    ctx.a.mesh_op("bevel", offset=0.1, segments=2)
    ctx.note("after_bevel", _stats(cube))
    # 上面インセット＋0.3押し込み
    ctx.a.select_mode("FACE")
    ctx.a.select_faces(cube, [_top_face(cube)])
    ctx.a.mesh_op("inset", thickness=0.3)
    ctx.a.select_faces(cube, [_inner_top_face(cube)])
    ctx.a.mesh_op("extrude_region", offset=(0.0, 0.0, -0.3))
    ctx.note("after_inset", _stats(cube))
    inner = _inner_top_face(cube)
    ctx.note("inner_z",
             cube.data.face_center(cube.data.polygons[inner])[2])
    ctx.a.exit_edit()
    ctx.a.orbit(30.0, 15.0)


def _bl07_summary_check(ctx):
    return [
        ("押し出しで段ができた（面10）",
         ctx.evidence.get("after_extrude") is not None
         and ctx.evidence["after_extrude"][2] == 10, ""),
        ("ループカットで輪が入った",
         ctx.evidence["after_loopcut"][2]
         > ctx.evidence["after_extrude"][2], ""),
        ("ベベルで面が増えた（丸み）",
         ctx.evidence["after_bevel"][2]
         > ctx.evidence["after_loopcut"][2], ""),
        ("インセット＋押し込みで窪みができた",
         ctx.evidence["after_inset"][2]
         > ctx.evidence["after_bevel"][2]
         and ctx.evidence.get("inner_z") is not None
         and ctx.evidence["inner_z"] < 2.0,
         f"{ctx.evidence.get('after_inset')}"),
    ]


SOLUTIONS = {
    "BL-07-01": Solution(_bl07_01_solve, check=_bl07_01_check),
    "BL-07-02": Solution(_bl07_02_solve, setup=_bl07_02_setup,
                         check=_bl07_02_check),
    "BL-07-03": Solution(_bl07_03_solve, setup=_bl07_03_setup,
                         check=_bl07_03_check),
    "BL-07-04": Solution(_bl07_04_solve, setup=_bl07_04_setup,
                         check=_bl07_04_check),
    "BL-07-05": Solution(_bl07_05_solve, setup=_bl07_05_setup,
                         check=_bl07_05_check),
    "BL-07-06": Solution(_bl07_06_solve, setup=_bl07_06_setup,
                         check=_bl07_06_check),
    "BL-07-07": Solution(_bl07_07_solve, setup=_bl07_07_setup,
                         check=_bl07_07_check),
    "BL-07-08": Solution(_bl07_08_solve, check=_bl07_08_check),
    "BL-07-09": Solution(_bl07_09_solve, check=_bl07_09_check),
    "BL-07-10": Solution(_bl07_10_solve, check=_bl07_10_check),
    "BL-07-SUMMARY": Solution(_bl07_summary_solve,
                              check=_bl07_summary_check),
}
