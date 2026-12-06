"""BL-08（Modifier）の解答。各 Module は素の Cube から始める。"""

from ..harness import Solution


def _mod_names(obj):
    return [m.name for m in obj.modifiers]


def _mod_types(obj):
    return [m.type for m in obj.modifiers]


def _eval_faces(ctx, obj):
    return ctx.a.evaluated(obj)["faces"]


def _eval_bbox(ctx, obj):
    lo, hi = ctx.a.evaluated(obj)["bbox"]
    return (tuple(round(float(c), 4) for c in lo),
            tuple(round(float(c), 4) for c in hi))


def _max_radius(ctx, obj):
    """評価形状の頂点の原点からの最大距離（丸さの指標）。"""
    positions = ctx.a.evaluated(obj)["positions"]
    return max(sum(float(c) ** 2 for c in p) ** 0.5 for p in positions)


# BL-08-01 Modifierの概念 ------------------------------------------------------

def _bl08_01_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.select_only(cube)
    ctx.a.properties_context("MODIFIER")
    ctx.note("mods_before", _mod_names(cube))
    ctx.note("faces_before", _eval_faces(ctx, cube))
    mod = ctx.a.add_modifier(cube, "SUBSURF")
    ctx.note("mod_added", mod.type)
    ctx.note("faces_subdiv", _eval_faces(ctx, cube))
    ctx.note("radius_subdiv", round(_max_radius(ctx, cube), 4))
    ctx.a.enter_edit(cube)
    ctx.note("cage_verts", len(cube.data.vertices))
    ctx.note("cage_faces", len(cube.data.polygons))
    ctx.a.exit_edit()
    ctx.a.remove_modifier(cube, mod.name)
    ctx.note("mods_after", _mod_names(cube))
    ctx.note("faces_after", _eval_faces(ctx, cube))


def _bl08_01_check(ctx):
    return [
        ("最初はモディファイアー無し", ctx.evidence.get("mods_before") == [],
         ""),
        ("Subdiv 追加で面数が増えた（丸み）",
         ctx.evidence.get("faces_subdiv") is not None
         and ctx.evidence["faces_subdiv"] > ctx.evidence["faces_before"],
         f"{ctx.evidence.get('faces_before')} -> {ctx.evidence.get('faces_subdiv')}"),
        ("Edit Mode のケージは元の立方体（8頂点6面）",
         ctx.evidence.get("cage_verts") == 8
         and ctx.evidence.get("cage_faces") == 6, ""),
        ("削除で素の Cube に戻った",
         ctx.evidence.get("mods_after") == []
         and ctx.evidence.get("faces_after")
         == ctx.evidence.get("faces_before"), ""),
    ]


# BL-08-02 Modifier Stack ------------------------------------------------------

def _bl08_02_solve(ctx):
    cube = ctx.obj("Cube")
    bevel = ctx.a.add_modifier(cube, "BEVEL")
    subdiv = ctx.a.add_modifier(cube, "SUBSURF")
    ctx.note("stack", _mod_types(cube))
    ctx.note("faces_both", _eval_faces(ctx, cube))
    ctx.note("radius_both", round(_max_radius(ctx, cube), 4))
    ctx.a.set_modifier(cube, bevel.name, show_viewport=False)
    ctx.note("faces_bevel_off", _eval_faces(ctx, cube))
    ctx.note("radius_bevel_off", round(_max_radius(ctx, cube), 4))
    ctx.a.set_modifier(cube, bevel.name, show_viewport=True)
    ctx.note("faces_bevel_on", _eval_faces(ctx, cube))
    ctx.note("radius_bevel_on", round(_max_radius(ctx, cube), 4))
    ctx.a.move_modifier(cube, subdiv.name, -1)
    ctx.note("stack_swapped", _mod_types(cube))
    ctx.note("faces_swapped", _eval_faces(ctx, cube))
    ctx.a.remove_modifier(cube, bevel.name)
    ctx.a.remove_modifier(cube, subdiv.name)
    ctx.note("stack_final", _mod_types(cube))
    ctx.note("faces_final", _eval_faces(ctx, cube))


def _bl08_02_check(ctx):
    return [
        ("ベベル→細分化の順で積まれた",
         ctx.evidence.get("stack") == ["BEVEL", "SUBSURF"], ""),
        ("ベベルOFFでベベルの効果だけ消えた（角が戻る）",
         ctx.evidence.get("radius_bevel_off") is not None
         and ctx.evidence["radius_bevel_off"]
         > ctx.evidence["radius_both"],
         f"{ctx.evidence.get('radius_both')} -> {ctx.evidence.get('radius_bevel_off')}"),
        ("ベベルONで元に戻った",
         ctx.evidence.get("radius_bevel_on")
         == ctx.evidence.get("radius_both"), ""),
        ("順番が細分化→ベベルに入れ替わった",
         ctx.evidence.get("stack_swapped") == ["SUBSURF", "BEVEL"], ""),
        ("両方削除で素の Cube（6面）に戻った",
         ctx.evidence.get("stack_final") == []
         and ctx.evidence.get("faces_final") == 6, ""),
    ]


# BL-08-03 Mirror Modifier -----------------------------------------------------

def _bl08_03_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    # 手順どおり、まず中心（X=0）へループカットして継ぎ目を作る
    ctx.a.loopcut_at(cube, 0, 0.0)
    ctx.note("after_loopcut_verts", len(cube.data.vertices))
    ctx.a.select_mode("VERT")
    plus = [i for i, v in enumerate(cube.data.vertices) if v.co[0] > 0]
    ctx.a.select_verts(cube, plus)
    ctx.a.mesh_op("delete", type="VERT")
    ctx.note("half_verts", len(cube.data.vertices))
    ctx.note("half_faces", len(cube.data.polygons))
    ctx.note("half_center_verts",
             len([v for v in cube.data.vertices if abs(v.co[0]) < 1e-6]))
    ctx.a.exit_edit()
    mod = ctx.a.add_modifier(cube, "MIRROR")
    ctx.note("mirror_axis", tuple(mod.use_axis))
    ev = ctx.a.evaluated(cube)
    ctx.note("eval_verts", ev["verts"])
    ctx.note("eval_bbox", _eval_bbox(ctx, cube))
    ctx.a.set_modifier(cube, mod.name, use_clip=True)
    ctx.a.enter_edit(cube)
    # 中心付近の頂点（x が最も 0 に近いもの）を中心を越えて動かそうとする
    center_verts = sorted(
        range(len(cube.data.vertices)),
        key=lambda i: abs(cube.data.vertices[i].co[0]))[:1]
    ctx.note("center_vert_x",
             cube.data.vertices[center_verts[0]].co[0])
    ctx.a.select_verts(cube, center_verts)
    ctx.a.translate_verts_clipped(cube, (0.5, 0.0, 0.0), mirror_axis=0)
    ctx.note("clipped_x", cube.data.vertices[center_verts[0]].co[0])
    ctx.note("merge_on", mod.use_mirror_merge)
    ctx.a.exit_edit()
    ev = ctx.a.evaluated(cube)
    xs = [p[0] for p in ev["positions"]]
    ctx.note("eval_x_span", (round(min(xs), 4), round(max(xs), 4)))
    ctx.note("eval_faces_final", ev["faces"])
    ctx.note("eval_boundary", len(ev["mesh"].boundary_edges())
             if ev["mesh"] is not None else None)


def _bl08_03_check(ctx):
    return [
        ("ループカットで中心に頂点ができた（12頂点）",
         ctx.evidence.get("after_loopcut_verts") == 12,
         f"{ctx.evidence.get('after_loopcut_verts')}"),
        ("半分削除で中心面の頂点が残った（8頂点・5面・中心頂点4つ）",
         ctx.evidence.get("half_verts") == 8
         and ctx.evidence.get("half_faces") == 5
         and ctx.evidence.get("half_center_verts") == 4,
         f"verts={ctx.evidence.get('half_verts')} "
         f"faces={ctx.evidence.get('half_faces')} "
         f"center={ctx.evidence.get('half_center_verts')}"),
        ("ミラー軸はX", ctx.evidence.get("mirror_axis") == (True, False, False),
         ""),
        ("ミラーで箱が補完された（X範囲 -1〜1）",
         ctx.evidence.get("eval_x_span") == (-1.0, 1.0),
         f"{ctx.evidence.get('eval_x_span')}"),
        ("完全な箱に戻った（閉じた10面・境界辺なし）",
         ctx.evidence.get("eval_faces_final") == 10
         and ctx.evidence.get("eval_boundary") == 0,
         f"faces={ctx.evidence.get('eval_faces_final')} bnd={ctx.evidence.get('eval_boundary')}"),
        ("中心面の頂点が存在しクリッピングで越えなかった",
         ctx.evidence.get("center_vert_x") == 0.0
         and ctx.evidence.get("clipped_x") == 0.0,
         f"center_x={ctx.evidence.get('center_vert_x')} clipped={ctx.evidence.get('clipped_x')}"),
        ("マージがON", ctx.evidence.get("merge_on") is True, ""),
    ]


# BL-08-04 Subdivision Surface -------------------------------------------------

def _bl08_04_solve(ctx):
    cube = ctx.obj("Cube")
    mod = ctx.a.add_modifier(cube, "SUBSURF")
    ctx.note("level_default", mod.levels)
    ctx.note("faces_l1", _eval_faces(ctx, cube))
    ctx.note("radius_l1", round(_max_radius(ctx, cube), 4))
    ctx.a.set_modifier(cube, mod.name, levels=2)
    ctx.note("faces_l2", _eval_faces(ctx, cube))
    ctx.note("radius_l2", round(_max_radius(ctx, cube), 4))
    ctx.a.set_modifier(cube, mod.name, render_levels=2)
    ctx.note("render_levels", mod.render_levels)
    ctx.note("viewport_levels", mod.levels)
    ctx.a.remove_modifier(cube, mod.name)
    ctx.note("faces_final", _eval_faces(ctx, cube))


def _bl08_04_check(ctx):
    return [
        ("初期レベルは1", ctx.evidence.get("level_default") == 1, ""),
        ("レベル2で面数が増えた",
         ctx.evidence.get("faces_l2") is not None
         and ctx.evidence["faces_l2"] > ctx.evidence["faces_l1"],
         f"{ctx.evidence.get('faces_l1')} -> {ctx.evidence.get('faces_l2')}"),
        ("レベル2の方が丸い（最大半径が小さい）",
         ctx.evidence.get("radius_l2") is not None
         and ctx.evidence["radius_l2"] < ctx.evidence["radius_l1"],
         f"{ctx.evidence.get('radius_l1')} -> {ctx.evidence.get('radius_l2')}"),
        ("レンダーレベルを別に設定できた",
         ctx.evidence.get("render_levels") == 2
         and ctx.evidence.get("viewport_levels") == 2, ""),
        ("削除で素の Cube に戻った", ctx.evidence.get("faces_final") == 6,
         ""),
    ]


# BL-08-05 Bevel Modifier ------------------------------------------------------

def _bl08_05_solve(ctx):
    cube = ctx.obj("Cube")
    mod = ctx.a.add_modifier(cube, "BEVEL")
    ctx.note("faces_default", _eval_faces(ctx, cube))
    ctx.note("radius_default", round(_max_radius(ctx, cube), 4))
    ctx.a.set_modifier(cube, mod.name, width=0.1)
    ctx.note("width_set", mod.width)
    ctx.note("radius_w01", round(_max_radius(ctx, cube), 4))
    ctx.a.set_modifier(cube, mod.name, segments=3)
    ctx.note("faces_seg3", _eval_faces(ctx, cube))
    ctx.a.set_modifier(cube, mod.name, limit_method="ANGLE")
    ctx.note("limit_method", mod.limit_method)
    ctx.a.remove_modifier(cube, mod.name)
    ctx.note("faces_final", _eval_faces(ctx, cube))


def _bl08_05_check(ctx):
    return [
        ("ベベル追加で面が増えた（角に斜め面）",
         ctx.evidence.get("faces_default") is not None
         and ctx.evidence["faces_default"] > 6, ""),
        ("幅0.1に設定できた", ctx.evidence.get("width_set") == 0.1, ""),
        ("セグメント3で面がさらに増えた",
         ctx.evidence.get("faces_seg3") is not None
         and ctx.evidence["faces_seg3"] > ctx.evidence["faces_default"],
         f"{ctx.evidence.get('faces_default')} -> {ctx.evidence.get('faces_seg3')}"),
        ("制限方法「角度」を設定できた",
         ctx.evidence.get("limit_method") == "ANGLE", ""),
        ("削除で素の Cube に戻った", ctx.evidence.get("faces_final") == 6,
         ""),
    ]


# BL-08-06 Solidify Modifier ---------------------------------------------------

def _bl08_06_solve(ctx):
    plane = ctx.a.add_primitive("plane")
    ctx.note("plane_stats", plane.data.stats())
    ctx.a.orbit(0.0, 80.0)
    mod = ctx.a.add_modifier(plane, "SOLIDIFY")
    ctx.note("faces_solid", _eval_faces(ctx, plane))
    ctx.a.set_modifier(plane, mod.name, thickness=0.05)
    ev = ctx.a.evaluated(plane)
    zs = [p[2] for p in ev["positions"]]
    ctx.note("z_span", (round(min(zs), 4), round(max(zs), 4)))
    ctx.note("thickness", mod.thickness)
    ctx.a.orbit(45.0, -30.0)
    ctx.a.delete(plane)
    ctx.note("plane_gone", ctx.find_obj("Plane") is None)


def _bl08_06_check(ctx):
    return [
        ("平面は1面の板", ctx.evidence.get("plane_stats") == (4, 4, 1),
         f"{ctx.evidence.get('plane_stats')}"),
        ("ソリッド化で面が増えた",
         ctx.evidence.get("faces_solid") is not None
         and ctx.evidence["faces_solid"] > 1, ""),
        ("厚さ0.05の板になった",
         ctx.evidence.get("z_span") == (0.0, 0.05),
         f"{ctx.evidence.get('z_span')}"),
        ("Plane ごと削除して元に戻った",
         ctx.evidence.get("plane_gone") is True, ""),
    ]


# BL-08-07 Array Modifier ------------------------------------------------------

def _bl08_07_solve(ctx):
    cube = ctx.obj("Cube")
    mod = ctx.a.add_modifier(cube, "ARRAY")
    ctx.note("instances_default", ctx.a.evaluated(cube)["instances"])
    ctx.a.set_modifier(cube, mod.name, count=5)
    ev = ctx.a.evaluated(cube)
    ctx.note("instances_5", ev["instances"])
    ctx.note("object_count", len(ctx.objects()))
    xs = [p[0] for p in ev["positions"]]
    ctx.note("x_span_10", round(max(xs) - min(xs), 4))
    ctx.a.set_modifier(cube, mod.name,
                       relative_offset_displace=(1.2, 0.0, 0.0))
    ev = ctx.a.evaluated(cube)
    xs = sorted({round(p[0], 4) for p in ev["positions"]})
    ctx.note("x_positions", xs)
    # 箱の幅2、間隔 2*1.2=2.4 → 隙間 0.4
    ctx.note("gap", round(xs[2] - xs[1], 4) if len(xs) > 2 else None)
    ctx.a.remove_modifier(cube, mod.name)
    ctx.note("instances_final", ctx.a.evaluated(cube)["instances"])


def _bl08_07_check(ctx):
    return [
        ("初期設定で2つ並んだ", ctx.evidence.get("instances_default") == 2,
         ""),
        ("個数5で5つ並んだ", ctx.evidence.get("instances_5") == 5, ""),
        ("オブジェクト数は増えていない（実体は1つ）",
         ctx.evidence.get("object_count") == 3, ""),
        ("オフセット1.2で隙間0.4が開いた",
         ctx.evidence.get("gap") == 0.4, f"{ctx.evidence.get('gap')}"),
        ("削除で1つに戻った", ctx.evidence.get("instances_final") == 1, ""),
    ]


# BL-08-08 Boolean Modifier ----------------------------------------------------

def _bl08_08_solve(ctx):
    cutter = ctx.a.add_primitive("cube")
    ctx.a.move(cutter, (1.0, 0.0, 0.0))
    ctx.note("cutter_name", cutter.name)
    cube = ctx.obj("Cube")
    mod = ctx.a.add_modifier(cube, "BOOLEAN")
    ctx.note("operation", mod.operation)
    ctx.note("verts_no_operand", ctx.a.evaluated(cube)["verts"])
    ctx.a.set_modifier(cube, mod.name, object=ctx.obj("Cube.001"))
    ev = ctx.a.evaluated(cube)
    ctx.note("verts_cut", ev["verts"])
    ctx.note("faces_cut", ev["faces"])
    ctx.a.set_visible(ctx.obj("Cube.001"), False)
    ctx.note("cutter_hidden", ctx.obj("Cube.001").hide_get())
    ctx.note("verts_still_cut", ctx.a.evaluated(cube)["verts"])
    ctx.a.remove_modifier(cube, mod.name)
    ctx.a.set_visible(ctx.obj("Cube.001"), True)
    ctx.note("verts_restored", ctx.a.evaluated(cube)["verts"])
    ctx.note("cutter_visible", not ctx.obj("Cube.001").hide_get())


def _bl08_08_check(ctx):
    return [
        ("2つ目の箱は Cube.001",
         ctx.evidence.get("cutter_name") == "Cube.001", ""),
        ("演算は差分", ctx.evidence.get("operation") == "DIFFERENCE", ""),
        ("オペランド設定でくり抜かれた（頂点が減った）",
         ctx.evidence.get("verts_cut") is not None
         and ctx.evidence["verts_cut"] < ctx.evidence["verts_no_operand"],
         f"{ctx.evidence.get('verts_no_operand')} -> {ctx.evidence.get('verts_cut')}"),
        ("相手を隠しても演算結果は残る",
         ctx.evidence.get("cutter_hidden") is True
         and ctx.evidence.get("verts_still_cut")
         == ctx.evidence.get("verts_cut"), ""),
        ("後始末で元の箱に戻った",
         ctx.evidence.get("verts_restored")
         == ctx.evidence.get("verts_no_operand")
         and ctx.evidence.get("cutter_visible") is True, ""),
    ]


# BL-08-09 ModifierのApply -----------------------------------------------------

def _bl08_09_solve(ctx):
    cube = ctx.obj("Cube")
    mod = ctx.a.add_modifier(cube, "SUBSURF")
    ctx.a.set_modifier(cube, mod.name, levels=2)
    ctx.note("eval_before", ctx.a.evaluated(cube)["faces"])
    ctx.note("cage_before", len(cube.data.polygons))
    ctx.a.apply_modifier(cube, mod.name)
    ctx.note("mods_after_apply", _mod_names(cube))
    ctx.note("eval_after", ctx.a.evaluated(cube)["faces"])
    ctx.a.enter_edit(cube)
    ctx.note("edit_verts", len(cube.data.vertices))
    ctx.note("edit_faces", len(cube.data.polygons))
    ctx.a.exit_edit()
    ctx.a.undo_until(lambda c: len(c.obj("Cube").data.polygons) == 6
                     and not c.obj("Cube").modifiers)
    ctx.note("restored_faces", len(ctx.obj("Cube").data.polygons))


def _bl08_09_check(ctx):
    return [
        ("適用前：評価は細分化済み・ケージは6面",
         ctx.evidence.get("eval_before") is not None
         and ctx.evidence["eval_before"] > 6
         and ctx.evidence.get("cage_before") == 6, ""),
        ("適用でモディファイアーが消えた",
         ctx.evidence.get("mods_after_apply") == [], ""),
        ("適用の瞬間に見た目は変わらない",
         ctx.evidence.get("eval_after") == ctx.evidence.get("eval_before"),
         ""),
        ("Edit Mode で焼き込まれた形が編集対象になった",
         ctx.evidence.get("edit_faces") == ctx.evidence.get("eval_before")
         and (ctx.evidence.get("edit_verts") or 0) > 8,
         f"{ctx.evidence.get('edit_faces')}"),
        ("Ctrl+Z で素の Cube に戻った",
         ctx.evidence.get("restored_faces") == 6, ""),
    ]


# BL-08-10 Modifierの組み合わせ ------------------------------------------------

def _bl08_10_solve(ctx):
    cube = ctx.obj("Cube")
    bevel = ctx.a.add_modifier(cube, "BEVEL")
    ctx.a.set_modifier(cube, bevel.name, width=0.08, segments=2)
    subdiv = ctx.a.add_modifier(cube, "SUBSURF")
    ctx.a.set_modifier(cube, subdiv.name, levels=2)
    ctx.note("order1", _mod_types(cube))
    ctx.note("faces_order1", _eval_faces(ctx, cube))
    ctx.note("radius_order1", round(_max_radius(ctx, cube), 4))
    ctx.a.move_modifier(cube, subdiv.name, -1)
    ctx.note("order2", _mod_types(cube))
    ctx.note("faces_order2", _eval_faces(ctx, cube))
    ctx.note("radius_order2", round(_max_radius(ctx, cube), 4))
    ctx.a.orbit(30.0, 10.0)
    ctx.a.move_modifier(cube, subdiv.name, 1)
    ctx.note("order_back", _mod_types(cube))
    ctx.a.remove_modifier(cube, bevel.name)
    ctx.a.remove_modifier(cube, subdiv.name)
    ctx.note("faces_final", _eval_faces(ctx, cube))


def _bl08_10_check(ctx):
    return [
        ("ベベル→細分化で設定できた",
         ctx.evidence.get("order1") == ["BEVEL", "SUBSURF"], ""),
        ("細分化→ベベルに入れ替えた",
         ctx.evidence.get("order2") == ["SUBSURF", "BEVEL"], ""),
        ("順番で結果の面数が変わった",
         ctx.evidence.get("faces_order1") != ctx.evidence.get("faces_order2"),
         f"{ctx.evidence.get('faces_order1')} vs {ctx.evidence.get('faces_order2')}"),
        ("順番で角の丸み（最大半径）も変わった",
         ctx.evidence.get("radius_order1")
         != ctx.evidence.get("radius_order2"),
         f"{ctx.evidence.get('radius_order1')} vs {ctx.evidence.get('radius_order2')}"),
        ("削除で素の Cube に戻った", ctx.evidence.get("faces_final") == 6,
         ""),
    ]


# BL-08-SUMMARY ----------------------------------------------------------------

def _bl08_summary_solve(ctx):
    cube = ctx.obj("Cube")
    bevel = ctx.a.add_modifier(cube, "BEVEL")
    ctx.a.set_modifier(cube, bevel.name, width=0.1, segments=3)
    subdiv = ctx.a.add_modifier(cube, "SUBSURF")
    ctx.a.set_modifier(cube, subdiv.name, levels=2)
    array = ctx.a.add_modifier(cube, "ARRAY")
    ctx.a.set_modifier(cube, array.name, count=3,
                       relative_offset_displace=(1.3, 0.0, 0.0))
    ctx.note("stack", _mod_types(cube))
    ev = ctx.a.evaluated(cube)
    ctx.note("instances", ev["instances"])
    ctx.note("object_count", len(ctx.objects()))
    xs = [p[0] for p in ev["positions"]]
    ctx.note("x_span", round(max(xs) - min(xs), 4))
    ctx.note("edit_mode_used", ctx.bpy.context.mode)
    ctx.a.orbit(30.0, 15.0)


def _bl08_summary_check(ctx):
    return [
        ("スタックはベベル→細分化→配列",
         ctx.evidence.get("stack") == ["BEVEL", "SUBSURF", "ARRAY"], ""),
        ("ブロックが3つ並んだ", ctx.evidence.get("instances") == 3, ""),
        ("オブジェクト数は増えていない",
         ctx.evidence.get("object_count") == 3, ""),
        ("Edit Mode を使わずに完成した",
         ctx.evidence.get("edit_mode_used") == "OBJECT", ""),
    ]


SOLUTIONS = {
    "BL-08-01": Solution(_bl08_01_solve, check=_bl08_01_check),
    "BL-08-02": Solution(_bl08_02_solve, check=_bl08_02_check),
    "BL-08-03": Solution(_bl08_03_solve, check=_bl08_03_check),
    "BL-08-04": Solution(_bl08_04_solve, check=_bl08_04_check),
    "BL-08-05": Solution(_bl08_05_solve, check=_bl08_05_check),
    "BL-08-06": Solution(_bl08_06_solve, check=_bl08_06_check),
    "BL-08-07": Solution(_bl08_07_solve, check=_bl08_07_check),
    "BL-08-08": Solution(_bl08_08_solve, check=_bl08_08_check),
    "BL-08-09": Solution(_bl08_09_solve, check=_bl08_09_check),
    "BL-08-10": Solution(_bl08_10_solve, check=_bl08_10_check),
    "BL-08-SUMMARY": Solution(_bl08_summary_solve,
                              check=_bl08_summary_check),
}
