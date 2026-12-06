"""BL-09（トポロジーとメッシュ構造）の解答。"""

from ..harness import Solution


def _top_face(obj):
    mesh = obj.data
    for i, poly in enumerate(mesh.polygons):
        if mesh.face_normal(poly)[2] > 0.9:
            return i
    raise AssertionError("上面が見つからない")


def _outward_flags(ctx, obj):
    mesh = obj.data
    return [ctx.stub.face_is_outward(mesh, p) for p in mesh.polygons]


def _valence(obj, vi):
    return obj.data.vertex_degree(vi)


# BL-09-01 トポロジーとは ------------------------------------------------------

def _bl09_01_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.set_shading("WIREFRAME")
    ctx.note("shading", ctx.a.view_space().shading.type)
    ctx.a.enter_edit(cube)
    ctx.note("stats", cube.data.stats())
    ctx.note("all_quads",
             all(len(p.vertices) == 4 for p in cube.data.polygons))
    ctx.a.exit_edit()
    mod = ctx.a.add_modifier(cube, "SUBSURF")
    ctx.a.set_modifier(cube, mod.name, levels=2)
    ev = ctx.a.evaluated(cube)
    ctx.note("subdiv_faces", ev["faces"])
    ctx.note("subdiv_all_quads",
             all(len(p.vertices) == 4 for p in ev["mesh"].polygons))
    valences = [ev["mesh"].vertex_degree(i)
                for i in range(len(ev["mesh"].vertices))]
    ctx.note("valence4_ratio",
             round(valences.count(4) / len(valences), 3))
    ctx.a.remove_modifier(cube, mod.name)
    ctx.a.set_shading("SOLID")
    ctx.note("shading_restored", ctx.a.view_space().shading.type)


def _bl09_01_check(ctx):
    return [
        ("ワイヤーフレーム表示になった",
         ctx.evidence.get("shading") == "WIREFRAME", ""),
        ("立方体の網目は 8/12/6 で全て Quad",
         ctx.evidence.get("stats") == (8, 12, 6)
         and ctx.evidence.get("all_quads") is True, ""),
        ("細分化で面が増えた（96面）",
         ctx.evidence.get("subdiv_faces") == 96,
         f"{ctx.evidence.get('subdiv_faces')}"),
        ("細分化後も全て Quad で規則正しい",
         ctx.evidence.get("subdiv_all_quads") is True
         and (ctx.evidence.get("valence4_ratio") or 0) > 0.8,
         f"{ctx.evidence.get('valence4_ratio')}"),
        ("ソリッドに戻した",
         ctx.evidence.get("shading_restored") == "SOLID", ""),
    ]


# BL-09-02 Quad・Triangle・N-gon ----------------------------------------------

def _bl09_02_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("FACE")
    ctx.a.select_faces(cube, [0])
    ctx.note("quad_verts", len(cube.data.polygons[0].vertices))
    ctx.a.exit_edit()
    cone = ctx.a.add_primitive("cone")
    ctx.a.enter_edit(cone)
    ctx.a.select_mode("FACE")
    ngon = [i for i, p in enumerate(cone.data.polygons)
            if len(p.vertices) > 4]
    ctx.note("ngon_faces", ngon)
    ctx.note("ngon_verts",
             len(cone.data.polygons[ngon[0]].vertices) if ngon else 0)
    ctx.a.exit_edit()
    ctx.a.delete(cone)
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("FACE")
    ctx.a.select_faces(cube, [_top_face(cube)])
    ctx.a.mesh_op("triangulate")
    tris = [p for p in cube.data.polygons if len(p.vertices) == 3]
    ctx.note("triangles", len(tris))
    ctx.note("faces_after_tri", len(cube.data.polygons))
    ctx.a.undo()
    cube = ctx.obj("Cube")
    ctx.note("restored_faces", len(cube.data.polygons))
    ctx.a.exit_edit()


def _bl09_02_check(ctx):
    return [
        ("Cube の面は Quad（頂点4つ）",
         ctx.evidence.get("quad_verts") == 4, ""),
        ("円錐の底面は N-gon（頂点5つ以上）",
         (ctx.evidence.get("ngon_verts") or 0) >= 5,
         f"{ctx.evidence.get('ngon_verts')}"),
        ("三角化で三角形2つに割れた",
         ctx.evidence.get("triangles") == 2
         and ctx.evidence.get("faces_after_tri") == 7,
         f"{ctx.evidence.get('faces_after_tri')}"),
        ("Ctrl+Z で Quad に戻った",
         ctx.evidence.get("restored_faces") == 6, ""),
    ]


# BL-09-03 Edge Flow -----------------------------------------------------------

def _bl09_03_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.mesh_op("loopcut", axis=0, cuts=2)
    ctx.note("after_cuts", cube.data.stats())
    ctx.a.select_mode("EDGE")
    loop_edge = next(i for i, e in enumerate(cube.data.edges)
                     if e.loop_id is not None)
    selected = ctx.a.select_loop(cube, loop_edge)
    ctx.note("vertical_loop", len(selected))
    v_zs = sorted({round(cube.data.vertices[v].co[2], 4)
                   for i in selected for v in cube.data.edges[i].vertices})
    ctx.note("vertical_loop_zs", v_zs)
    # 横方向：上面の縁の辺を Alt+クリック
    top_edge = next(
        i for i, e in enumerate(cube.data.edges)
        if all(abs(cube.data.vertices[v].co[2] - 1.0) < 1e-6
               for v in e.vertices)
        and abs(cube.data.vertices[e.vertices[0]].co[1] + 1.0) < 1e-6)
    selected2 = ctx.a.select_loop(cube, top_edge)
    ctx.note("horizontal_loop", len(selected2))
    h_zs = sorted({round(cube.data.vertices[v].co[2], 4)
                   for i in selected2 for v in cube.data.edges[i].vertices})
    ctx.note("horizontal_loop_zs", h_zs)
    ctx.a.orbit(30.0, 15.0)
    ctx.a.exit_edit()


def _bl09_03_check(ctx):
    return [
        ("縦ループが一周選択できた（4辺）",
         ctx.evidence.get("vertical_loop") == 4,
         f"{ctx.evidence.get('vertical_loop')}"),
        ("縦ループは上下を通る（z が複数値）",
         len(ctx.evidence.get("vertical_loop_zs") or []) > 1,
         f"{ctx.evidence.get('vertical_loop_zs')}"),
        ("横ループも一周選択できた",
         (ctx.evidence.get("horizontal_loop") or 0) >= 4,
         f"{ctx.evidence.get('horizontal_loop')}"),
        ("横ループは同一高さで一周する",
         ctx.evidence.get("horizontal_loop_zs") == [1.0],
         f"{ctx.evidence.get('horizontal_loop_zs')}"),
    ]


# BL-09-04 Poleと頂点接続数 ----------------------------------------------------

def _bl09_04_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("VERT")
    ctx.a.select_verts(cube, [0])
    ctx.note("corner_valence", _valence(cube, 0))
    corner_pos = tuple(cube.data.vertices[0].co)
    ctx.a.exit_edit()
    mod = ctx.a.add_modifier(cube, "SUBSURF")
    ctx.a.set_modifier(cube, mod.name, levels=1)
    ctx.a.apply_modifier(cube, mod.name)
    ctx.note("applied_faces", len(cube.data.polygons))
    ctx.a.enter_edit(cube)
    # 元の角にあたる頂点：角方向に最も外側の頂点
    mesh = cube.data
    corner_vi = max(
        range(len(mesh.vertices)),
        key=lambda i: sum(mesh.vertices[i].co[k] * corner_pos[k]
                          for k in range(3)))
    ctx.a.select_verts(cube, [corner_vi])
    ctx.note("subdiv_corner_valence", _valence(cube, corner_vi))
    valences = [mesh.vertex_degree(i) for i in range(len(mesh.vertices))]
    ctx.note("valence_hist",
             {v: valences.count(v) for v in sorted(set(valences))})
    # 面の中央付近の通常頂点（4本接続）も数える
    face_center_vi = next(
        i for i in range(len(mesh.vertices)) if _valence(cube, i) == 4)
    ctx.a.select_verts(cube, [face_center_vi])
    ctx.note("regular_valence", _valence(cube, face_center_vi))
    ctx.a.exit_edit()
    ctx.a.undo_until(lambda c: len(c.obj("Cube").data.polygons) == 6
                     and not c.obj("Cube").modifiers)
    ctx.note("restored", len(ctx.obj("Cube").data.polygons))


def _bl09_04_check(ctx):
    return [
        ("立方体の角は3本ポール",
         ctx.evidence.get("corner_valence") == 3,
         f"{ctx.evidence.get('corner_valence')}"),
        ("細分化が適用された（24面）",
         ctx.evidence.get("applied_faces") == 24,
         f"{ctx.evidence.get('applied_faces')}"),
        ("細分化後も元の角は3本ポールのまま",
         ctx.evidence.get("subdiv_corner_valence") == 3,
         f"valence={ctx.evidence.get('subdiv_corner_valence')} hist={ctx.evidence.get('valence_hist')}"),
        ("新しく生まれた頂点は通常の4本接続（3本ポール8・4本18）",
         ctx.evidence.get("regular_valence") == 4
         and ctx.evidence.get("valence_hist") == {3: 8, 4: 18},
         f"regular={ctx.evidence.get('regular_valence')} hist={ctx.evidence.get('valence_hist')}"),
        ("Ctrl+Z で素の Cube に戻った",
         ctx.evidence.get("restored") == 6, ""),
    ]


# BL-09-05 面密度と均一性 ------------------------------------------------------

def _bl09_05_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    # 左側に狭い間隔でループ3本
    for pos in (-0.9, -0.8, -0.7):
        ctx.a.loopcut_at(cube, 0, pos)
    ctx.note("after_cuts", cube.data.stats())
    ctx.a.set_shading("WIREFRAME")
    # 上面の辺の長さ：左側（密集）と右側（粗い）
    top_edges = []
    for e in cube.data.edges:
        a, b = e.vertices
        if (abs(cube.data.vertices[a].co[2] - 1.0) < 1e-6
                and abs(cube.data.vertices[b].co[2] - 1.0) < 1e-6
                and abs(cube.data.vertices[a].co[1] + 1.0) < 1e-6
                and abs(cube.data.vertices[b].co[1] + 1.0) < 1e-6):
            length = abs(cube.data.vertices[a].co[0]
                         - cube.data.vertices[b].co[0])
            mid_x = (cube.data.vertices[a].co[0]
                     + cube.data.vertices[b].co[0]) / 2.0
            top_edges.append((round(mid_x, 3), round(length, 3)))
    ctx.note("top_edge_lengths", sorted(top_edges))
    # 上面の頂点を持ち上げる
    ctx.a.select_mode("VERT")
    top_verts = [i for i, v in enumerate(cube.data.vertices)
                 if abs(v.co[2] - 1.0) < 1e-6]
    ctx.a.select_verts(cube, top_verts)
    ctx.a.translate_verts(cube, (0.0, 0.0, 0.5))
    ctx.note("raised_z", max(v.co[2] for v in cube.data.vertices))
    # 密集側は変形の刻みが細かい：上面の頂点間隔の最小/最大比
    xs = sorted({round(v.co[0], 3) for v in cube.data.vertices
                 if abs(v.co[2] - 1.5) < 1e-6})
    gaps = [round(xs[i + 1] - xs[i], 3) for i in range(len(xs) - 1)]
    ctx.note("top_gaps", gaps)
    ctx.a.undo_until(lambda c: len(c.obj("Cube").data.polygons) == 6)
    ctx.a.set_shading("SOLID")
    ctx.note("restored", len(ctx.obj("Cube").data.polygons))
    ctx.a.exit_edit()


def _bl09_05_check(ctx):
    gaps = ctx.evidence.get("top_gaps") or []
    return [
        ("ループカット3本で面が増えた",
         ctx.evidence.get("after_cuts") is not None
         and ctx.evidence["after_cuts"][2] > 6,
         f"{ctx.evidence.get('after_cuts')}"),
        ("密集側と粗い側の密度差ができた",
         len(gaps) >= 3 and min(gaps) < max(gaps) / 3.0,
         f"gaps={gaps}"),
        ("上面を持ち上げて変形した",
         ctx.evidence.get("raised_z") == 1.5, ""),
        ("Ctrl+Z で元の立方体に戻った",
         ctx.evidence.get("restored") == 6, ""),
    ]


# BL-09-06 変形を考慮したTopology ----------------------------------------------

def _bl09_06_solve(ctx):
    cyl = ctx.a.add_primitive("cylinder")
    ctx.a.scale_axis(cyl, "Z", 2.0)
    ctx.note("scale_z", float(cyl.scale[2]))
    ctx.a.enter_edit(cyl)
    for pos in (-0.1, 0.0, 0.1):
        ctx.a.loopcut_at(cyl, 2, pos)
    joint_zs = sorted({round(v.co[2], 3) for v in cyl.data.vertices
                       if abs(v.co[2]) <= 0.11})
    ctx.note("joint_zs", joint_zs)
    ctx.a.select_mode("VERT")
    upper = [i for i, v in enumerate(cyl.data.vertices) if v.co[2] > 0.0]
    ctx.a.select_verts(cyl, upper)
    ctx.note("upper_count", len(upper))
    ctx.a.set_cursor((0.0, 0.0, 0.0))
    ctx.a.set_pivot("CURSOR")
    ctx.note("pivot", ctx.bpy.context.tool_settings.transform_pivot_point)
    top_before = max(v.co[2] for v in cyl.data.vertices)
    top_ring = [i for i, v in enumerate(cyl.data.vertices)
                if abs(v.co[2] - 1.0) < 1e-6]
    ctx.a.rotate_verts(cyl, 0, 30.0, pivot=(0.0, 0.0, 0.0))
    # 上端リングの重心（軸上の点）の傾き
    avg_y = sum(cyl.data.vertices[i].co[1] for i in top_ring) / len(top_ring)
    avg_z = sum(cyl.data.vertices[i].co[2] for i in top_ring) / len(top_ring)
    ctx.note("top_tilt", (round(avg_y, 3), round(avg_z, 3)))
    lower = [v for v in cyl.data.vertices if v.co[2] < -0.5]
    ctx.note("lower_unchanged",
             all(abs(v.co[1]) <= 1.0 + 1e-6 for v in lower)
             and min(v.co[2] for v in lower) == -1.0)
    # 関節付近の面の伸び：関節ループ間の辺長 vs 遠い辺長
    ctx.note("top_before", top_before)
    ctx.a.undo()
    cyl = ctx.obj("Cylinder")
    ctx.note("untilted", max(v.co[2] for v in cyl.data.vertices))
    ctx.a.exit_edit()
    ctx.a.delete(cyl)
    ctx.note("cyl_gone", ctx.find_obj("Cylinder") is None)


def _bl09_06_check(ctx):
    tilt = ctx.evidence.get("top_tilt") or (0, 0)
    return [
        ("円柱をZ方向に2倍した", ctx.evidence.get("scale_z") == 2.0, ""),
        ("関節に3本のループが寄った",
         ctx.evidence.get("joint_zs") == [-0.1, 0.0, 0.1],
         f"{ctx.evidence.get('joint_zs')}"),
        ("上半分を選択できた", (ctx.evidence.get("upper_count") or 0) > 0,
         ""),
        ("ピボットは3Dカーソル",
         ctx.evidence.get("pivot") == "CURSOR", ""),
        ("上半分が傾いた（上端がY方向へずれた）",
         abs(tilt[0]) > 0.3, f"{tilt}"),
        ("下半分は動いていない",
         ctx.evidence.get("lower_unchanged") is True, ""),
        ("Ctrl+Z で傾きが戻り、円柱を削除した",
         ctx.evidence.get("untilted") == 1.0
         and ctx.evidence.get("cyl_gone") is True, ""),
    ]


# BL-09-07 法線の基本 ----------------------------------------------------------

def _bl09_07_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.set_overlay(show_normals=True)
    ctx.note("normals_on", ctx.a.view_space().overlay.show_normals)
    ctx.note("all_outward", all(_outward_flags(ctx, cube)))
    ctx.a.properties_context("DATA")
    ctx.note("data_context", ctx.a.properties_context())
    ctx.a.set_overlay(show_normals=False)
    ctx.note("normals_off", ctx.a.view_space().overlay.show_normals)
    ctx.a.exit_edit()


def _bl09_07_check(ctx):
    return [
        ("法線表示がONになった", ctx.evidence.get("normals_on") is True, ""),
        ("全ての面の法線が外向き",
         ctx.evidence.get("all_outward") is True, ""),
        ("データプロパティを確認した",
         ctx.evidence.get("data_context") == "DATA", ""),
        ("法線表示がOFFに戻った",
         ctx.evidence.get("normals_off") is False, ""),
    ]


# BL-09-08 面の向き・反転 ------------------------------------------------------

def _bl09_08_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("FACE")
    ctx.a.select_faces(cube, [0])
    ctx.a.mesh_op("flip_normals")
    flags = _outward_flags(ctx, cube)
    ctx.note("inward_after_flip", flags.count(False))
    ctx.a.set_overlay(show_face_orientation=True)
    ctx.note("orientation_on",
             ctx.a.view_space().overlay.show_face_orientation)
    ctx.a.select_all_elements(cube)
    ctx.a.mesh_op("normals_make_consistent")
    flags = _outward_flags(ctx, cube)
    ctx.note("inward_after_fix", flags.count(False))
    ctx.a.set_overlay(show_face_orientation=False)
    ctx.note("orientation_off",
             ctx.a.view_space().overlay.show_face_orientation)
    ctx.a.exit_edit()


def _bl09_08_check(ctx):
    return [
        ("反転で裏返った面が1つできた",
         ctx.evidence.get("inward_after_flip") == 1,
         f"{ctx.evidence.get('inward_after_flip')}"),
        ("面の方向表示がONになった",
         ctx.evidence.get("orientation_on") is True, ""),
        ("Shift+N で全て外向きに戻った",
         ctx.evidence.get("inward_after_fix") == 0, ""),
        ("面の方向表示がOFFに戻った",
         ctx.evidence.get("orientation_off") is False, ""),
    ]


# BL-09-09 Topology検査・基本修正 ----------------------------------------------

def _bl09_09_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("VERT")
    ctx.a.select_verts(cube, [0])
    ctx.a.duplicate_verts(cube)
    ctx.note("verts_with_dup", len(cube.data.vertices))
    ctx.a.select_all_elements(cube)
    before = len(cube.data.vertices)
    ctx.a.mesh_op("merge_by_distance", threshold=0.0001)
    removed = before - len(cube.data.vertices)
    ctx.note("removed_report", removed)
    ctx.note("verts_after", len(cube.data.vertices))
    found = ctx.stub.mesh_select_non_manifold(cube.data)
    ctx.note("non_manifold_found", found)
    ctx.a.deselect_elements(cube)
    ctx.a.exit_edit()


def _bl09_09_check(ctx):
    return [
        ("重複頂点で頂点が9つになった",
         ctx.evidence.get("verts_with_dup") == 9, ""),
        ("距離で統合で1つ削除された（報告数1）",
         ctx.evidence.get("removed_report") == 1
         and ctx.evidence.get("verts_after") == 8,
         f"removed={ctx.evidence.get('removed_report')}"),
        ("ノンマニフォールド検査で異常なし",
         ctx.evidence.get("non_manifold_found") == 0, ""),
    ]


# BL-09-SUMMARY ----------------------------------------------------------------

def _bl09_summary_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_mode("VERT")
    ctx.a.select_verts(cube, [0])
    ctx.a.duplicate_verts(cube)
    ctx.note("verts_with_dup", len(cube.data.vertices))
    ctx.a.select_mode("FACE")
    side = next(i for i, p in enumerate(cube.data.polygons)
                if abs(cube.data.face_normal(p)[2]) < 0.1)
    ctx.a.select_faces(cube, [side])
    ctx.a.mesh_op("flip_normals")
    ctx.a.set_overlay(show_face_orientation=True)
    ctx.note("inward_found", _outward_flags(ctx, cube).count(False))
    ctx.a.select_all_elements(cube)
    ctx.a.mesh_op("normals_make_consistent")
    ctx.note("inward_after_fix", _outward_flags(ctx, cube).count(False))
    before = len(cube.data.vertices)
    ctx.a.mesh_op("merge_by_distance", threshold=0.0001)
    ctx.note("removed_report", before - len(cube.data.vertices))
    ctx.a.set_overlay(show_face_orientation=False)
    found = ctx.stub.mesh_select_non_manifold(cube.data)
    ctx.note("non_manifold_found", found)
    ctx.note("final_outward", all(_outward_flags(ctx, cube)))
    ctx.note("final_verts", len(cube.data.vertices))
    ctx.a.exit_edit()


def _bl09_summary_check(ctx):
    return [
        ("重複頂点と裏返しを仕込めた",
         ctx.evidence.get("verts_with_dup") == 9
         and ctx.evidence.get("inward_found") == 1, ""),
        ("再計算で面の向きが直った",
         ctx.evidence.get("inward_after_fix") == 0, ""),
        ("距離で統合で重複が掃除された（報告数1）",
         ctx.evidence.get("removed_report") == 1, ""),
        ("最終検査で異常なし（ノンマニフォールド0・全て外向き・8頂点）",
         ctx.evidence.get("non_manifold_found") == 0
         and ctx.evidence.get("final_outward") is True
         and ctx.evidence.get("final_verts") == 8, ""),
    ]


SOLUTIONS = {
    "BL-09-01": Solution(_bl09_01_solve, check=_bl09_01_check),
    "BL-09-02": Solution(_bl09_02_solve, check=_bl09_02_check),
    "BL-09-03": Solution(_bl09_03_solve, check=_bl09_03_check),
    "BL-09-04": Solution(_bl09_04_solve, check=_bl09_04_check),
    "BL-09-05": Solution(_bl09_05_solve, check=_bl09_05_check),
    "BL-09-06": Solution(_bl09_06_solve, check=_bl09_06_check),
    "BL-09-07": Solution(_bl09_07_solve, check=_bl09_07_check),
    "BL-09-08": Solution(_bl09_08_solve, check=_bl09_08_check),
    "BL-09-09": Solution(_bl09_09_solve, check=_bl09_09_check),
    "BL-09-SUMMARY": Solution(_bl09_summary_solve,
                              check=_bl09_summary_check),
}
