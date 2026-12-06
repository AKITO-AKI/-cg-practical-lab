"""BL-13（UV展開基礎）の解答。"""

from ..harness import Solution


def _cube(ctx):
    return ctx.obj("Cube")


def _bottom_edges(obj):
    lo, _hi = obj.data.bbox()
    return [i for i, e in enumerate(obj.data.edges)
            if all(abs(obj.data.vertices[v].co[2] - lo[2]) < 1e-6
                   for v in e.vertices)]


def _vertical_edges(obj):
    result = []
    for i, e in enumerate(obj.data.edges):
        a, b = (obj.data.vertices[v].co for v in e.vertices)
        if abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) < 1e-6 \
                and abs(a[2] - b[2]) > 1e-6:
            result.append(i)
    return result


def _face_with_normal(obj, axis, sign):
    for i, poly in enumerate(obj.data.polygons):
        n = obj.data.face_normal(poly)
        if sign > 0 and n[axis] > 0.9:
            return i
        if sign < 0 and n[axis] < -0.9:
            return i
    raise KeyError("face not found")


def _bounds(ctx, obj, island_id):
    return tuple(round(float(v), 4)
                 for v in ctx.a.island_bounds(obj, island_id))


def _center(bounds):
    return ((bounds[0] + bounds[2]) / 2.0,
            (bounds[1] + bounds[3]) / 2.0)


def _size(bounds):
    return (bounds[2] - bounds[0], bounds[3] - bounds[1])


def _uv_space(ctx):
    for area in ctx.a.areas():
        if area.type == "IMAGE_EDITOR":
            return area.space
    return None


def _setup_uv_cube(ctx):
    ctx.a.workspace("UV Editing")
    cube = _cube(ctx)
    ctx.a.enter_edit(cube)
    ctx.a.select_all_elements(cube)


def _setup_seamed_cube(ctx):
    ctx.a.workspace("UV Editing")
    cube = _cube(ctx)
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("EDGE")
    ctx.a.select_edges(cube, _bottom_edges(cube) + _vertical_edges(cube)[:1])
    ctx.a.mark_seams(cube, ctx.a.selected_edges(cube))


def _setup_seamed_unwrap(ctx):
    _setup_seamed_cube(ctx)
    cube = _cube(ctx)
    ctx.a.select_all_elements(cube)
    ctx.a.uv_op("unwrap")


def _setup_overlap_uv(ctx):
    _setup_seamed_unwrap(ctx)
    cube = _cube(ctx)
    islands = ctx.a.uv_islands(cube)
    body_id = next(iid for iid, faces in islands.items() if len(faces) == 5)
    bottom_id = next(iid for iid, faces in islands.items() if len(faces) == 1)
    body_center = _center(_bounds(ctx, cube, body_id))
    bottom_center = _center(_bounds(ctx, cube, bottom_id))
    ctx.a.uv_transform_island(
        cube, bottom_id,
        delta=(body_center[0] - bottom_center[0] + 0.05,
               body_center[1] - bottom_center[1]))


def _cylinder_seams(obj):
    rim = []
    vertical = []
    for i, e in enumerate(obj.data.edges):
        a, b = (obj.data.vertices[v].co for v in e.vertices)
        if abs(a[2] - b[2]) < 1e-6:
            rim.append(i)
        else:
            vertical.append(i)
    return rim, vertical[:1]


# BL-13-01 UVとは ---------------------------------------------------------------

def _bl13_01_solve(ctx):
    ctx.a.workspace("UV Editing")
    ctx.note("area_types", ctx.a.area_types())
    cube = _cube(ctx)
    ctx.a.enter_edit(cube)
    ctx.a.select_all_elements(cube)
    layer = ctx.a.uv_layer(cube)
    ctx.note("selected_faces_all", len(ctx.a.selected_faces(cube)))
    ctx.note("uv_face_count", len([uvs for uvs in layer.face_uvs if uvs]))
    ctx.note("island_count", len(ctx.a.uv_islands(cube)))
    top = _face_with_normal(cube, 2, 1)
    ctx.a.select_mode("FACE")
    ctx.a.select_faces(cube, [top])
    layer = ctx.a.uv_layer(cube)
    island_id = layer.face_islands[top]
    ctx.note("clicked_face", top)
    ctx.note("clicked_island", island_id)
    ctx.note("clicked_bounds", _bounds(ctx, cube, island_id))
    ctx.note("selected_after_click", ctx.a.selected_faces(cube))


def _bl13_01_check(ctx):
    bounds = ctx.evidence.get("clicked_bounds") or (0, 0, 0, 0)
    return [
        ("UV Editing ワークスペースが開いた",
         "IMAGE_EDITOR" in (ctx.evidence.get("area_types") or [])
         and "VIEW_3D" in (ctx.evidence.get("area_types") or []), ""),
        ("全選択で Cube の UV が表示された",
         ctx.evidence.get("selected_faces_all") == 6
         and ctx.evidence.get("uv_face_count") == 6
         and ctx.evidence.get("island_count") == 6, ""),
        ("面と UV が1対1で対応した",
         ctx.evidence.get("selected_after_click")
         == [ctx.evidence.get("clicked_face")]
         and _size(bounds)[0] > 0 and _size(bounds)[1] > 0,
         f"face={ctx.evidence.get('clicked_face')} "
         f"island={ctx.evidence.get('clicked_island')}"),
    ]


# BL-13-02 UV Editorの基本操作 --------------------------------------------------

def _bl13_02_solve(ctx):
    cube = _cube(ctx)
    island_id = sorted(ctx.a.uv_islands(cube))[0]
    before = _bounds(ctx, cube, island_id)
    dims_before = tuple(round(float(v), 4) for v in cube.dimensions)
    ctx.a.set_uv_select_mode("FACE")
    ctx.a.uv_transform_island(cube, island_id, delta=(0.05, 0.0))
    after_move = _bounds(ctx, cube, island_id)
    ctx.a.uv_transform_island(cube, island_id, rotate_deg=30.0, scale=0.8)
    after_rs = _bounds(ctx, cube, island_id)
    for mode in ("VERTEX", "EDGE", "FACE", "ISLAND"):
        ctx.a.set_uv_select_mode(mode)
    space = _uv_space(ctx)
    ctx.note("bounds_before", before)
    ctx.note("bounds_after_move", after_move)
    ctx.note("bounds_after_rs", after_rs)
    ctx.note("dims_before", dims_before)
    ctx.note("dims_after", tuple(round(float(v), 4) for v in cube.dimensions))
    ctx.note("final_uv_mode", space.uv_select_mode if space else None)
    ctx.note("within_bounds", ctx.stub.uv_within_bounds(cube.data))
    ctx.note("overlap", ctx.stub.uv_overlap_count(cube.data))


def _bl13_02_check(ctx):
    before = ctx.evidence.get("bounds_before") or (0, 0, 0, 0)
    moved = ctx.evidence.get("bounds_after_move") or (0, 0, 0, 0)
    after_rs = ctx.evidence.get("bounds_after_rs") or (0, 0, 0, 0)
    return [
        ("UV を移動した",
         abs((_center(moved)[0] - _center(before)[0]) - 0.05) < 1e-3,
         f"{_center(before)} -> {_center(moved)}"),
        ("UV を回転・拡大縮小した",
         _size(after_rs) != _size(moved)
         and _size(after_rs)[0] < _size(moved)[0], ""),
        ("3D側の形は変わっていない",
         ctx.evidence.get("dims_before") == ctx.evidence.get("dims_after"),
         ""),
        ("アイランド選択モードへ切り替えた",
         ctx.evidence.get("final_uv_mode") == "ISLAND", ""),
        ("UV が枠内に収まっている",
         ctx.evidence.get("within_bounds") is True
         and ctx.evidence.get("overlap") == 0, ""),
    ]


# BL-13-03 UV Mapの作成・管理 ---------------------------------------------------

def _bl13_03_solve(ctx):
    cube = _cube(ctx)
    ctx.a.select_only(cube)
    ctx.note("properties_context", ctx.a.properties_context("DATA"))
    layer = ctx.a.uv_layer(cube)
    ctx.note("initial_names", [item.name for item in cube.data.uv_layers])
    before_uvs = [list(uvs) for uvs in layer.face_uvs]
    before_islands = list(layer.face_islands)
    new_layer = ctx.a.add_uv_map(cube, "UVMap_Practice")
    ctx.note("copied", new_layer.face_uvs == before_uvs
             and new_layer.face_islands == before_islands)
    sequence = [cube.data.active_uv_index]
    ctx.a.set_active_uv_map(cube, 0)
    sequence.append(cube.data.active_uv_index)
    ctx.a.set_active_uv_map(cube, 1)
    sequence.append(cube.data.active_uv_index)
    ctx.note("active_sequence", sequence)
    ctx.note("names", [item.name for item in cube.data.uv_layers])
    ctx.note("render_map", next(
        (item.name for item in cube.data.uv_layers if item.active_render),
        None))


def _bl13_03_check(ctx):
    return [
        ("既定の UVMap が1つあった",
         ctx.evidence.get("initial_names") == ["UVMap"], ""),
        ("UVMap_Practice を追加した",
         ctx.evidence.get("names") == ["UVMap", "UVMap_Practice"], ""),
        ("新しい UVマップは元の UV のコピーだった",
         ctx.evidence.get("copied") is True, ""),
        ("アクティブを切り替えた",
         ctx.evidence.get("active_sequence") == [1, 0, 1],
         f"{ctx.evidence.get('active_sequence')}"),
        ("レンダー用 UV は UVMap のまま確認できた",
         ctx.evidence.get("render_map") == "UVMap"
         and ctx.evidence.get("properties_context") == "DATA", ""),
    ]


# BL-13-04 Seamの概念 -----------------------------------------------------------

def _bl13_04_solve(ctx):
    cube = _cube(ctx)
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("EDGE")
    bottom = _bottom_edges(cube)
    ctx.a.select_edges(cube, [bottom[0]])
    ctx.note("selected_edges", ctx.a.selected_edges(cube))
    ctx.note("bottom_edges", bottom)
    ctx.note("boundary_edges", len(cube.data.boundary_edges()))
    ctx.note("manifold", cube.data.is_manifold())
    ctx.a.orbit(0.0, 120.0)
    ctx.note("bottom_edge_count", len(bottom))


def _bl13_04_check(ctx):
    selected = ctx.evidence.get("selected_edges") or []
    bottom = ctx.evidence.get("bottom_edges") or []
    return [
        ("辺を1本選んでシーム単位を確認した",
         len(selected) == 1 and selected[0] in bottom, f"{selected}"),
        ("閉じた箱なので切れ目が必要だと分かった",
         ctx.evidence.get("manifold") is True
         and ctx.evidence.get("boundary_edges") == 0, ""),
        ("底面まわりの辺4本を置き場所として確認した",
         ctx.evidence.get("bottom_edge_count") == 4, ""),
    ]


# BL-13-05 Mark/Clear Seam ------------------------------------------------------

def _bl13_05_solve(ctx):
    cube = _cube(ctx)
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("EDGE")
    bottom = _bottom_edges(cube)
    ctx.a.select_edges(cube, bottom)
    ctx.a.mark_seams(cube, ctx.a.selected_edges(cube))
    ctx.note("seams_marked", sorted(ctx.a.seam_edges(cube)))
    ctx.a.mark_seams(cube, bottom, clear=True)
    ctx.note("seams_cleared", sorted(ctx.a.seam_edges(cube)))
    ctx.a.select_edges(cube, bottom)
    ctx.a.mark_seams(cube, ctx.a.selected_edges(cube))
    vertical = _vertical_edges(cube)[0]
    ctx.a.select_edges(cube, [vertical])
    ctx.a.mark_seams(cube, [vertical])
    ctx.note("bottom_edges", bottom)
    ctx.note("vertical_edge", vertical)
    ctx.note("seams_final", sorted(ctx.a.seam_edges(cube)))


def _bl13_05_check(ctx):
    bottom = set(ctx.evidence.get("bottom_edges") or [])
    final = set(ctx.evidence.get("seams_final") or [])
    return [
        ("底面4辺にシームを付けた",
         set(ctx.evidence.get("seams_marked") or []) == bottom, ""),
        ("シームを外した",
         ctx.evidence.get("seams_cleared") == [], ""),
        ("底面＋縦1本の切れ目になった",
         len(final) == 5 and bottom.issubset(final)
         and ctx.evidence.get("vertical_edge") in final,
         f"{sorted(final)}"),
    ]


# BL-13-06 Unwrap ---------------------------------------------------------------

def _bl13_06_solve(ctx):
    cube = _cube(ctx)
    ctx.a.enter_edit(cube)
    ctx.a.select_all_elements(cube)
    ctx.a.uv_op("unwrap")
    layer = ctx.a.uv_layer(cube)
    islands = ctx.a.uv_islands(cube)
    bottom_face = _face_with_normal(cube, 2, -1)
    bottom_id = layer.face_islands[bottom_face]
    body_id = next(iid for iid in islands if iid != bottom_id)
    ctx.note("island_count_before", len(islands))
    ctx.note("bottom_island_faces", sorted(islands[bottom_id]))
    ctx.note("body_island_faces", sorted(islands[body_id]))
    ctx.note("bottom_face", bottom_face)
    uvs_before = [list(uvs) for uvs in layer.face_uvs]
    bottom_edge = _bottom_edges(cube)[0]
    ctx.a.select_mode("EDGE")
    ctx.a.select_edges(cube, [bottom_edge])
    ctx.a.mark_seams(cube, [bottom_edge], clear=True)
    ctx.a.select_all_elements(cube)
    ctx.a.uv_op("unwrap")
    layer = ctx.a.uv_layer(cube)
    ctx.note("island_count_after", len(ctx.a.uv_islands(cube)))
    ctx.note("uvs_changed", layer.face_uvs != uvs_before)
    ctx.note("seam_count_after", len(ctx.a.seam_edges(cube)))


def _bl13_06_check(ctx):
    return [
        ("全選択して展開できた",
         ctx.evidence.get("island_count_before") == 2, ""),
        ("底面が本体から切り離された",
         ctx.evidence.get("bottom_island_faces")
         == [ctx.evidence.get("bottom_face")]
         and len(ctx.evidence.get("body_island_faces") or []) == 5, ""),
        ("シームを1本外して再展開すると形が変わった",
         ctx.evidence.get("seam_count_after") == 4
         and ctx.evidence.get("island_count_after") == 1
         and ctx.evidence.get("uvs_changed") is True, ""),
    ]


# BL-13-07 UV Island ------------------------------------------------------------

def _bl13_07_solve(ctx):
    cube = _cube(ctx)
    ctx.a.enter_edit(cube)
    ctx.a.set_uv_select_mode("ISLAND")
    islands = ctx.a.uv_islands(cube)
    body_id = next(iid for iid, faces in islands.items() if len(faces) == 5)
    bottom_id = next(iid for iid, faces in islands.items() if len(faces) == 1)
    ctx.note("island_count", len(islands))
    ctx.note("island_sizes", sorted(len(faces) for faces in islands.values()))
    ctx.a.select_faces(cube, sorted(islands[body_id]))
    ctx.note("selected_body", ctx.a.selected_faces(cube))
    ctx.note("body_faces", sorted(islands[body_id]))
    ctx.a.select_faces(cube, sorted(islands[bottom_id]))
    ctx.note("selected_bottom", ctx.a.selected_faces(cube))
    ctx.note("bottom_faces", sorted(islands[bottom_id]))
    ctx.note("clicked_islands", [body_id, bottom_id])


def _bl13_07_check(ctx):
    return [
        ("島が2つあることを数えた",
         ctx.evidence.get("island_count") == 2
         and ctx.evidence.get("island_sizes") == [1, 5], ""),
        ("アイランド選択で本体の島全体が選ばれた",
         ctx.evidence.get("selected_body") == ctx.evidence.get("body_faces"),
         ""),
        ("別の島も一括で選ばれた",
         ctx.evidence.get("selected_bottom")
         == ctx.evidence.get("bottom_faces")
         and len(ctx.evidence.get("clicked_islands") or []) == 2, ""),
    ]


# BL-13-08 UVのTransform --------------------------------------------------------

def _bl13_08_solve(ctx):
    cube = _cube(ctx)
    ctx.a.enter_edit(cube)
    ctx.a.set_uv_select_mode("ISLAND")
    islands = ctx.a.uv_islands(cube)
    body_id = next(iid for iid, faces in islands.items() if len(faces) == 5)
    bottom_id = next(iid for iid, faces in islands.items() if len(faces) == 1)
    bottom_face = islands[bottom_id][0]
    layer = ctx.a.uv_layer(cube)
    bottom_uvs_before = list(layer.face_uvs[bottom_face])
    body_before = _bounds(ctx, cube, body_id)
    bottom_before = _bounds(ctx, cube, bottom_id)
    ctx.a.uv_transform_island(cube, bottom_id, delta=(0.0, -0.12))
    bottom_after_move = _bounds(ctx, cube, bottom_id)
    ctx.a.uv_transform_island(cube, bottom_id, rotate_deg=90.0)
    layer = ctx.a.uv_layer(cube)
    ctx.note("bottom_uvs_changed",
             layer.face_uvs[bottom_face] != bottom_uvs_before)
    ctx.a.uv_transform_island(cube, body_id, scale=0.9)
    body_after = _bounds(ctx, cube, body_id)
    ctx.note("body_before", body_before)
    ctx.note("body_after", body_after)
    ctx.note("bottom_before", bottom_before)
    ctx.note("bottom_after_move", bottom_after_move)
    ctx.note("within_bounds", ctx.stub.uv_within_bounds(cube.data))
    ctx.note("overlap", ctx.stub.uv_overlap_count(cube.data))


def _bl13_08_check(ctx):
    body_before = ctx.evidence.get("body_before") or (0, 0, 0, 0)
    body_after = ctx.evidence.get("body_after") or (0, 0, 0, 0)
    bottom_before = ctx.evidence.get("bottom_before") or (0, 0, 0, 0)
    bottom_after = ctx.evidence.get("bottom_after_move") or (0, 0, 0, 0)
    return [
        ("島を移動した",
         abs((_center(bottom_after)[1] - _center(bottom_before)[1]) + 0.12)
         < 1e-3, ""),
        ("島を90度回転した",
         ctx.evidence.get("bottom_uvs_changed") is True, ""),
        ("島の大きさを調整した",
         _size(body_after)[0] < _size(body_before)[0]
         and _size(body_after)[1] < _size(body_before)[1], ""),
        ("全島が枠内に重なりなく収まった",
         ctx.evidence.get("within_bounds") is True
         and ctx.evidence.get("overlap") == 0, ""),
    ]


# BL-13-09 UVの表示と確認 -------------------------------------------------------

def _worst_stretch_face(ctx, obj):
    layer = ctx.a.uv_layer(obj)
    ratios = []
    for fi, poly in enumerate(obj.data.polygons):
        a3 = ctx.stub._face_area_3d(obj.data, poly)
        auv = ctx.stub._face_area_uv(layer.face_uvs[fi])
        if a3 > 0 and auv > 0:
            ratios.append((fi, auv / a3))
    mean = sum(r for _fi, r in ratios) / len(ratios)
    import math
    return max(ratios, key=lambda item: abs(math.log(item[1] / mean)))[0]


def _bl13_09_solve(ctx):
    cube = _cube(ctx)
    ctx.a.enter_edit(cube)
    ctx.a.set_stretch(True, "AREA")
    space = _uv_space(ctx)
    ctx.note("stretch_on", space.show_stretch if space else None)
    ctx.note("stretch_type", space.stretch_type if space else None)
    ctx.note("stretch_max", ctx.stub.uv_stretch_max(cube.data))
    ctx.note("worst_face", _worst_stretch_face(ctx, cube))
    ctx.note("overlap_before", ctx.stub.uv_overlap_count(cube.data))
    islands = ctx.a.uv_islands(cube)
    bottom_id = next(iid for iid, faces in islands.items() if len(faces) == 1)
    current = _center(_bounds(ctx, cube, bottom_id))
    target = (0.87, 0.14)
    ctx.a.set_uv_select_mode("ISLAND")
    ctx.a.uv_transform_island(
        cube, bottom_id,
        delta=(target[0] - current[0], target[1] - current[1]))
    ctx.note("overlap_after", ctx.stub.uv_overlap_count(cube.data))
    ctx.note("within_bounds", ctx.stub.uv_within_bounds(cube.data))
    ctx.a.set_stretch(False, "AREA")
    space = _uv_space(ctx)
    ctx.note("stretch_off", not space.show_stretch if space else None)


def _bl13_09_check(ctx):
    return [
        ("ストレッチ表示（面積）をONにした",
         ctx.evidence.get("stretch_on") is True
         and ctx.evidence.get("stretch_type") == "AREA", ""),
        ("歪みの場所を特定した",
         ctx.evidence.get("worst_face") is not None
         and (ctx.evidence.get("stretch_max") or 0) >= 0, ""),
        ("重なりを解消した",
         (ctx.evidence.get("overlap_before") or 0) > 0
         and ctx.evidence.get("overlap_after") == 0
         and ctx.evidence.get("within_bounds") is True,
         f"{ctx.evidence.get('overlap_before')} -> "
         f"{ctx.evidence.get('overlap_after')}"),
        ("ストレッチ表示をOFFに戻した",
         ctx.evidence.get("stretch_off") is True, ""),
    ]


# BL-13-SUMMARY -----------------------------------------------------------------

def _bl13_summary_solve(ctx):
    ctx.a.workspace("UV Editing")
    cyl = ctx.a.add_primitive("cylinder")
    ctx.a.enter_edit(cyl)
    ctx.a.select_mode("EDGE")
    rim, vertical = _cylinder_seams(cyl)
    ctx.a.select_edges(cyl, rim + vertical)
    ctx.a.mark_seams(cyl, ctx.a.selected_edges(cyl))
    ctx.note("seam_count", len(ctx.a.seam_edges(cyl)))
    ctx.a.select_all_elements(cyl)
    ctx.a.uv_op("unwrap")
    islands = ctx.a.uv_islands(cyl)
    side_id = next(iid for iid, faces in islands.items() if len(faces) == 32)
    cap_ids = [iid for iid, faces in islands.items() if len(faces) == 1]
    ctx.note("island_sizes", sorted(len(faces) for faces in islands.values()))
    side_bounds = _bounds(ctx, cyl, side_id)
    ctx.note("side_bounds", side_bounds)
    ctx.a.set_uv_select_mode("ISLAND")
    if cap_ids:
        ctx.a.uv_transform_island(cyl, cap_ids[0], delta=(0.0, 0.03))
    ctx.note("overlap", ctx.stub.uv_overlap_count(cyl.data))
    ctx.note("within_bounds", ctx.stub.uv_within_bounds(cyl.data))
    ctx.a.set_stretch(True, "AREA")
    ctx.note("stretch_max", ctx.stub.uv_stretch_max(cyl.data))
    ctx.a.set_stretch(False, "AREA")
    path = ctx.path("uv_summary.blend")
    ctx.a.save_as(path)
    ctx.note("saved", ctx.bpy.data.is_saved)


def _bl13_summary_check(ctx):
    side = ctx.evidence.get("side_bounds") or (0, 0, 0, 0)
    return [
        ("円柱に縦1本＋上下縁のシームを付けた",
         ctx.evidence.get("seam_count") == 65, ""),
        ("帯＋2つの円として展開された",
         ctx.evidence.get("island_sizes") == [1, 1, 32]
         and _size(side)[0] > _size(side)[1] * 3,
         f"side={_size(side)}"),
        ("島を整理して検査した",
         ctx.evidence.get("overlap") == 0
         and ctx.evidence.get("within_bounds") is True
         and (ctx.evidence.get("stretch_max") or 9) < 0.01, ""),
        ("保存した", ctx.evidence.get("saved") is True, ""),
    ]


SOLUTIONS = {
    "BL-13-01": Solution(_bl13_01_solve, check=_bl13_01_check),
    "BL-13-02": Solution(_bl13_02_solve, setup=_setup_uv_cube,
                         check=_bl13_02_check),
    "BL-13-03": Solution(_bl13_03_solve, check=_bl13_03_check),
    "BL-13-04": Solution(_bl13_04_solve, check=_bl13_04_check),
    "BL-13-05": Solution(_bl13_05_solve, check=_bl13_05_check),
    "BL-13-06": Solution(_bl13_06_solve, setup=_setup_seamed_cube,
                         check=_bl13_06_check),
    "BL-13-07": Solution(_bl13_07_solve, setup=_setup_seamed_unwrap,
                         check=_bl13_07_check),
    "BL-13-08": Solution(_bl13_08_solve, setup=_setup_seamed_unwrap,
                         check=_bl13_08_check),
    "BL-13-09": Solution(_bl13_09_solve, setup=_setup_overlap_uv,
                         check=_bl13_09_check),
    "BL-13-SUMMARY": Solution(_bl13_summary_solve,
                              check=_bl13_summary_check),
}
