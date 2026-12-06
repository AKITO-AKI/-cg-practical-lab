"""BL-06（Mesh・Edit Mode基礎）の解答。"""

from ..harness import Solution


def _top_face(ctx, obj):
    """法線が +Z の面index。"""
    mesh = obj.data
    for i, poly in enumerate(mesh.polygons):
        if mesh.face_normal(poly)[2] > 0.9:
            return i
    raise AssertionError("上面が見つからない")


def _top_verts(ctx, obj):
    """上面の頂点index（z最大の4つ）。"""
    mesh = obj.data
    zmax = max(v.co[2] for v in mesh.vertices)
    return [i for i, v in enumerate(mesh.vertices)
            if abs(v.co[2] - zmax) < 1e-6]


def _stats3(ctx, obj):
    return obj.data.stats()


# BL-06-01 MeshとObjectの違い -------------------------------------------------

def _bl06_01_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.select_only(cube)
    ctx.a.properties_context("DATA")
    ctx.note("mesh_name", cube.data.name)
    ctx.note("object_name", cube.name)
    ctx.note("verts_before", _stats3(ctx, cube))
    ctx.a.set_location(cube, (2.0, 0.0, 0.0))
    ctx.note("loc_moved", tuple(float(v) for v in cube.location))
    ctx.note("verts_after_move", _stats3(ctx, ctx.obj("Cube")))
    ctx.a.set_location(ctx.obj("Cube"), (0.0, 0.0, 0.0))


def _bl06_01_check(ctx):
    return [
        ("メッシュ名が Cube", ctx.evidence.get("mesh_name") == "Cube",
         f"{ctx.evidence.get('mesh_name')}"),
        ("オブジェクト名とメッシュ名が一致",
         ctx.evidence.get("object_name") == ctx.evidence.get("mesh_name"),
         ""),
        ("位置が (2,0,0) へ変更された",
         ctx.evidence.get("loc_moved") == (2.0, 0.0, 0.0), ""),
        ("移動しても形（要素数）は不変",
         ctx.evidence.get("verts_before")
         == ctx.evidence.get("verts_after_move"), ""),
        ("位置が (0,0,0) に戻っている",
         tuple(float(v) for v in ctx.obj("Cube").location)
         == (0.0, 0.0, 0.0), ""),
    ]


# BL-06-02 Edit Mode -----------------------------------------------------------

def _bl06_02_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.note("mode_edit", ctx.bpy.context.mode)
    ctx.note("verts_visible", len(cube.data.vertices))
    ctx.a.select_verts(cube, [0])
    before = tuple(cube.data.vertices[0].co)
    ctx.a.translate_verts(cube, (0.3, 0.0, 0.3))
    ctx.note("vert_moved", tuple(cube.data.vertices[0].co) != before)
    ctx.a.undo()
    cube = ctx.obj("Cube")
    ctx.note("vert_restored", tuple(cube.data.vertices[0].co) == before)
    ctx.a.exit_edit()
    ctx.note("mode_object", ctx.bpy.context.mode)


def _bl06_02_check(ctx):
    return [
        ("Edit Mode に入れた", ctx.evidence.get("mode_edit") == "EDIT_MESH",
         f"{ctx.evidence.get('mode_edit')}"),
        ("頂点が見えた（8つ）", ctx.evidence.get("verts_visible") == 8, ""),
        ("頂点を動かして形が変わった",
         ctx.evidence.get("vert_moved") is True, ""),
        ("Ctrl+Z で頂点が戻った",
         ctx.evidence.get("vert_restored") is True, ""),
        ("Object Mode に戻れた",
         ctx.evidence.get("mode_object") == "OBJECT", ""),
    ]


# BL-06-03 Vertex・Edge・Face --------------------------------------------------

def _bl06_03_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("VERT")
    ctx.note("mode_vert", ctx.bpy.context.tool_settings.mesh_select_mode)
    ctx.a.select_verts(cube, [0])
    ctx.note("vert_selected", ctx.a.selected_verts(cube))
    ctx.a.select_mode("EDGE")
    ctx.note("mode_edge", ctx.bpy.context.tool_settings.mesh_select_mode)
    ctx.a.select_edges(cube, [0])
    ctx.note("edge_selected", ctx.a.selected_edges(cube))
    ctx.note("edge_verts_lit", ctx.a.selected_verts(cube))
    ctx.a.select_mode("FACE")
    ctx.note("mode_face", ctx.bpy.context.tool_settings.mesh_select_mode)
    ctx.a.select_faces(cube, [0])
    ctx.note("face_selected", ctx.a.selected_faces(cube))
    ctx.a.select_mode("VERT")
    ctx.note("mode_back", ctx.bpy.context.tool_settings.mesh_select_mode)
    ctx.a.exit_edit()


def _bl06_03_check(ctx):
    return [
        ("頂点モードになった",
         ctx.evidence.get("mode_vert") == (True, False, False), ""),
        ("頂点を1つ選択できた", ctx.evidence.get("vert_selected") == [0],
         ""),
        ("辺モードになった",
         ctx.evidence.get("mode_edge") == (False, True, False), ""),
        ("辺を1本選択できた", ctx.evidence.get("edge_selected") == [0], ""),
        ("辺の両端頂点もハイライトされた",
         len(ctx.evidence.get("edge_verts_lit") or []) == 2, ""),
        ("面モードになった",
         ctx.evidence.get("mode_face") == (False, False, True), ""),
        ("面を1つ選択できた", ctx.evidence.get("face_selected") == [0], ""),
        ("頂点モードに戻った",
         ctx.evidence.get("mode_back") == (True, False, False), ""),
    ]


# BL-06-04 要素の選択操作 ------------------------------------------------------

def _bl06_04_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("VERT")
    ctx.a.select_all_elements(cube)
    ctx.note("sel_all", len(ctx.a.selected_verts(cube)))
    ctx.a.deselect_elements(cube)
    ctx.note("sel_none", len(ctx.a.selected_verts(cube)))
    ctx.a.select_verts(cube, [0])
    ctx.a.invert_element_selection(cube)
    ctx.note("sel_inverted", ctx.a.selected_verts(cube))
    # Shift+クリックで未選択の頂点0を追加
    ctx.a.select_verts_toggle(cube, [0])
    ctx.note("sel_after_add", ctx.a.selected_verts(cube))
    # 選択中の頂点1を Shift+クリックで外す
    ctx.a.select_verts_toggle(cube, [1])
    ctx.note("sel_after_remove", ctx.a.selected_verts(cube))
    ctx.a.deselect_elements(cube)
    ctx.note("sel_final", ctx.a.selected_verts(cube))
    ctx.a.exit_edit()


def _bl06_04_check(ctx):
    return [
        ("A で全頂点8つが選択された", ctx.evidence.get("sel_all") == 8, ""),
        ("Alt+A で全解除された", ctx.evidence.get("sel_none") == 0, ""),
        ("Ctrl+I で残り7つが選択された",
         ctx.evidence.get("sel_inverted") == [1, 2, 3, 4, 5, 6, 7],
         f"{ctx.evidence.get('sel_inverted')}"),
        ("Shift+クリックで追加された（8つ）",
         ctx.evidence.get("sel_after_add") == list(range(8)), ""),
        ("Shift+クリックで1つだけ外れた（7つ）",
         ctx.evidence.get("sel_after_remove") == [0, 2, 3, 4, 5, 6, 7],
         f"{ctx.evidence.get('sel_after_remove')}"),
        ("最後は全解除されている", ctx.evidence.get("sel_final") == [], ""),
    ]


# BL-06-05 Edit Mode内での追加 -------------------------------------------------

def _bl06_05_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.note("objects_before", len(ctx.objects()))
    ctx.a.enter_edit(cube)
    ctx.a.add_primitive("cube")
    ctx.note("verts_after_add", _stats3(ctx, cube))
    ctx.note("added_selected", len(ctx.a.selected_verts(cube)))
    ctx.a.translate_verts(cube, (3.0, 0.0, 0.0))
    ctx.note("objects_after", len(ctx.objects()))
    ctx.a.exit_edit()
    cube = ctx.obj("Cube")
    xs = [v[0] for v in cube.world_vertices()]
    ctx.note("x_span", (min(xs), max(xs)))


def _bl06_05_check(ctx):
    return [
        ("追加後は頂点16・辺24・面12",
         ctx.evidence.get("verts_after_add") == (16, 24, 12),
         f"{ctx.evidence.get('verts_after_add')}"),
        ("追加部分は選択状態だった",
         ctx.evidence.get("added_selected") == 8, ""),
        ("オブジェクト数は増えていない",
         ctx.evidence.get("objects_before")
         == ctx.evidence.get("objects_after"), ""),
        ("移動で2つの箱が離れた（X範囲 -1〜4）",
         ctx.evidence.get("x_span") == (-1.0, 4.0),
         f"{ctx.evidence.get('x_span')}"),
    ]


# BL-06-06 DeleteとDissolve ----------------------------------------------------

def _bl06_06_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("VERT")
    ctx.a.select_verts(cube, [0])
    ctx.a.mesh_op("delete", type="VERT")
    ctx.note("after_delete", _stats3(ctx, cube))
    ctx.note("delete_boundary", len(cube.data.boundary_edges()))
    ctx.a.undo()
    cube = ctx.obj("Cube")
    ctx.note("restored", _stats3(ctx, cube))
    ctx.a.select_verts(cube, [1])
    ctx.a.mesh_op("dissolve", type="VERT")
    ctx.note("after_dissolve", _stats3(ctx, cube))
    ctx.note("dissolve_boundary", len(cube.data.boundary_edges()))
    ctx.a.undo()
    cube = ctx.obj("Cube")
    ctx.a.deselect_elements(cube)
    ctx.note("final_stats", _stats3(ctx, cube))
    ctx.a.exit_edit()


def _bl06_06_check(ctx):
    return [
        ("削除で頂点7・面3（穴が開いた）",
         ctx.evidence.get("after_delete") == (7, 9, 3),
         f"{ctx.evidence.get('after_delete')}"),
        ("削除後は境界辺が存在する（穴）",
         (ctx.evidence.get("delete_boundary") or 0) > 0, ""),
        ("Ctrl+Z で元に戻った", ctx.evidence.get("restored") == (8, 12, 6),
         ""),
        ("溶解で頂点7・面7（面がつながった）",
         ctx.evidence.get("after_dissolve") == (7, 12, 7),
         f"{ctx.evidence.get('after_dissolve')}"),
        ("溶解後は境界辺なし（穴なし）",
         ctx.evidence.get("dissolve_boundary") == 0, ""),
        ("最後は元の立方体に戻っている",
         ctx.evidence.get("final_stats") == (8, 12, 6), ""),
    ]


# BL-06-07 Merge ---------------------------------------------------------------

def _adjacent_pair(ctx, cube):
    """辺でつながった頂点ペア（小さいindex順）。"""
    e = cube.data.edges[0]
    return sorted(e.vertices)


def _bl06_07_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("VERT")
    a, b = _adjacent_pair(ctx, cube)
    pos_a = tuple(cube.data.vertices[a].co)
    pos_b = tuple(cube.data.vertices[b].co)
    ctx.a.select_verts(cube, [a])
    ctx.a.select_verts_add(cube, [b])
    ctx.note("order_center", list(cube.data.selection_order))
    ctx.a.mesh_op("merge", type="CENTER")
    mid = tuple((pos_a[k] + pos_b[k]) / 2.0 for k in range(3))
    merged_pos = [tuple(v.co) for v in cube.data.vertices
                  if tuple(v.co) == mid]
    ctx.note("center_merged_at_mid", len(merged_pos) == 1)
    ctx.note("verts_after_center", len(cube.data.vertices))
    ctx.a.undo()
    cube = ctx.obj("Cube")
    a, b = _adjacent_pair(ctx, cube)
    pos_a = tuple(cube.data.vertices[a].co)
    pos_b = tuple(cube.data.vertices[b].co)
    # 逆順：b を先、a を最後に選択 → 統合先は a の位置
    ctx.a.select_verts(cube, [b])
    ctx.a.select_verts_add(cube, [a])
    ctx.note("order_last", list(cube.data.selection_order))
    ctx.a.mesh_op("merge", type="LAST")
    positions = [tuple(v.co) for v in cube.data.vertices]
    ctx.note("last_kept_a", pos_a in positions and pos_b not in positions)
    ctx.note("verts_after_last", len(cube.data.vertices))
    ctx.a.undo()
    cube = ctx.obj("Cube")
    ctx.a.deselect_elements(cube)
    ctx.note("final_verts", len(cube.data.vertices))
    ctx.a.exit_edit()


def _bl06_07_check(ctx):
    return [
        ("中心統合：頂点が7つに減った",
         ctx.evidence.get("verts_after_center") == 7, ""),
        ("中心統合：中間位置に統合された",
         ctx.evidence.get("center_merged_at_mid") is True, ""),
        ("最後に統合：頂点が7つに減った",
         ctx.evidence.get("verts_after_last") == 7, ""),
        ("最後に統合：最後に選んだ頂点の位置に吸着した",
         ctx.evidence.get("last_kept_a") is True, ""),
        ("Ctrl+Z で8頂点に戻った", ctx.evidence.get("final_verts") == 8,
         ""),
    ]


# BL-06-08 Separate ------------------------------------------------------------

def _separate_top(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("FACE")
    ctx.a.select_faces(cube, [_top_face(ctx, cube)])
    ctx.a.mesh_op("separate", type="SELECTED")
    ctx.a.exit_edit()
    return ctx.obj("Cube.001")


def _bl06_08_solve(ctx):
    new_obj = _separate_top(ctx)
    ctx.note("new_object", new_obj.name if new_obj else None)
    ctx.note("mesh_object_count",
             len([o for o in ctx.objects() if o.type == "MESH"]))
    ctx.a.select_only(new_obj)
    before = tuple(float(v) for v in new_obj.location)
    ctx.a.move(new_obj, (0.5, 0.0, 0.5))
    ctx.note("moved_independently",
             tuple(float(v) for v in ctx.obj("Cube.001").location) != before
             and tuple(float(v) for v in ctx.obj("Cube").location)
             == (0.0, 0.0, 0.0))
    ctx.a.undo()
    ctx.note("back_to_place",
             tuple(float(v) for v in ctx.obj("Cube.001").location) == before)


def _bl06_08_check(ctx):
    return [
        ("Cube.001 が生まれた", ctx.evidence.get("new_object") == "Cube.001",
         ""),
        ("メッシュオブジェクトが2つになった",
         ctx.evidence.get("mesh_object_count") == 2, ""),
        ("分離した面は独立して動いた",
         ctx.evidence.get("moved_independently") is True, ""),
        ("Ctrl+Z で位置が戻った",
         ctx.evidence.get("back_to_place") is True, ""),
        ("元の Cube は上面を失っている（面5）",
         len(ctx.obj("Cube").data.polygons) == 5, ""),
    ]


# BL-06-09 Join ----------------------------------------------------------------

def _bl06_09_setup(ctx):
    _separate_top(ctx)


def _bl06_09_solve(ctx):
    ctx.note("mesh_before",
             len([o for o in ctx.objects() if o.type == "MESH"]))
    cube = ctx.obj("Cube")
    cube001 = ctx.obj("Cube.001")
    ctx.a.select_only(cube)
    ctx.a.select_add(cube001)  # Cube.001 がアクティブ
    ctx.note("active_before_join",
             ctx.bpy.context.view_layer.objects.active.name)
    ctx.a.join_selected()
    names = [o.name for o in ctx.objects() if o.type == "MESH"]
    ctx.note("mesh_after", names)
    ctx.a.rename(ctx.obj("Cube.001"), "Cube")
    ctx.note("renamed", ctx.obj("Cube") is not None)


def _bl06_09_check(ctx):
    return [
        ("開始時はメッシュ2つ", ctx.evidence.get("mesh_before") == 2, ""),
        ("アクティブは Cube.001",
         ctx.evidence.get("active_before_join") == "Cube.001", ""),
        ("結合後は Cube.001 の1つだけ",
         ctx.evidence.get("mesh_after") == ["Cube.001"],
         f"{ctx.evidence.get('mesh_after')}"),
        ("名前を Cube に戻せた", ctx.evidence.get("renamed") is True, ""),
        ("結合で面が戻った（6面）",
         len(ctx.obj("Cube").data.polygons) == 6, ""),
    ]


# BL-06-10 Mesh統計情報 --------------------------------------------------------

def _bl06_10_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.set_overlay(show_stats=True)
    space = ctx.a.view_space()
    ctx.note("stats_on", space.overlay.show_stats)
    ctx.note("stats_object", _stats3(ctx, cube))
    ctx.a.enter_edit(cube)
    ctx.a.select_all_elements(cube)
    ctx.note("selected_count", len(ctx.a.selected_verts(cube)))
    ctx.note("total_count", len(cube.data.vertices))
    ctx.a.exit_edit()
    ctx.a.set_overlay(show_stats=False)
    ctx.note("stats_off", ctx.a.view_space().overlay.show_stats)


def _bl06_10_check(ctx):
    return [
        ("統計表示がONになった", ctx.evidence.get("stats_on") is True, ""),
        ("頂点8・辺12・面6と読み取れた",
         ctx.evidence.get("stats_object") == (8, 12, 6), ""),
        ("Edit Mode で選択数／総数が読めた",
         ctx.evidence.get("selected_count") == 8
         and ctx.evidence.get("total_count") == 8, ""),
        ("統計表示がOFFに戻った", ctx.evidence.get("stats_off") is False,
         ""),
    ]


# BL-06-SUMMARY ----------------------------------------------------------------

def _bl06_summary_solve(ctx):
    ctx.a.new_file()
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("VERT")
    top = _top_verts(ctx, cube)
    ctx.a.select_verts(cube, top[:1])
    for vi in top[1:]:
        ctx.a.select_verts_add(cube, [vi])
    ctx.a.translate_verts(cube, (0.0, 0.0, 1.0))
    ctx.note("raised_z", max(v.co[2] for v in cube.data.vertices))
    ctx.a.select_mode("FACE")
    ctx.a.select_faces(cube, [_top_face(ctx, cube)])
    ctx.a.mesh_op("separate", type="SELECTED")
    ctx.a.exit_edit()
    ctx.note("mesh_after_separate",
             len([o for o in ctx.objects() if o.type == "MESH"]))
    cube = ctx.obj("Cube")
    cube001 = ctx.obj("Cube.001")
    ctx.a.select_only(cube)
    ctx.a.select_add(cube001)
    ctx.a.join_selected()
    if ctx.find_obj("Cube.001") is not None:
        ctx.a.rename(ctx.obj("Cube.001"), "Cube")
    ctx.note("mesh_final",
             [o.name for o in ctx.objects() if o.type == "MESH"])


def _bl06_summary_check(ctx):
    return [
        ("上面が Z=2 まで持ち上がった",
         ctx.evidence.get("raised_z") == 2.0,
         f"{ctx.evidence.get('raised_z')}"),
        ("分離でメッシュが2つになった",
         ctx.evidence.get("mesh_after_separate") == 2, ""),
        ("結合して Cube 1つに戻った",
         ctx.evidence.get("mesh_final") == ["Cube"],
         f"{ctx.evidence.get('mesh_final')}"),
        ("持ち上げた形は保持されている",
         max(v.co[2] for v in ctx.obj("Cube").data.vertices) == 2.0, ""),
    ]


SOLUTIONS = {
    "BL-06-01": Solution(_bl06_01_solve, check=_bl06_01_check),
    "BL-06-02": Solution(_bl06_02_solve, check=_bl06_02_check),
    "BL-06-03": Solution(_bl06_03_solve, check=_bl06_03_check),
    "BL-06-04": Solution(_bl06_04_solve, check=_bl06_04_check),
    "BL-06-05": Solution(_bl06_05_solve, check=_bl06_05_check),
    "BL-06-06": Solution(_bl06_06_solve, check=_bl06_06_check),
    "BL-06-07": Solution(_bl06_07_solve, check=_bl06_07_check),
    "BL-06-08": Solution(_bl06_08_solve, check=_bl06_08_check),
    "BL-06-09": Solution(_bl06_09_solve, setup=_bl06_09_setup,
                         check=_bl06_09_check),
    "BL-06-10": Solution(_bl06_10_solve, check=_bl06_10_check),
    "BL-06-SUMMARY": Solution(_bl06_summary_solve,
                              check=_bl06_summary_check),
}
