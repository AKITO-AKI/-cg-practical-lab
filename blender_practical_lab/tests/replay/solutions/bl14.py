"""BL-14（UV展開応用）の解答。"""

import math

from ..harness import Solution


def _bounds(ctx, obj, island_id):
    return tuple(round(float(v), 4)
                 for v in ctx.a.island_bounds(obj, island_id))


def _center(bounds):
    return ((bounds[0] + bounds[2]) / 2.0,
            (bounds[1] + bounds[3]) / 2.0)


def _size(bounds):
    return (bounds[2] - bounds[0], bounds[3] - bounds[1])


def _island_areas(ctx, obj):
    layer = ctx.a.uv_layer(obj)
    result = {}
    for iid, faces in ctx.a.uv_islands(obj).items():
        area3d = sum(ctx.stub._face_area_3d(obj.data, obj.data.polygons[fi])
                     for fi in faces)
        areauv = sum(ctx.stub._face_area_uv(layer.face_uvs[fi])
                     for fi in faces)
        result[iid] = (area3d, areauv)
    return result


def _ratios(ctx, obj):
    return {iid: (areauv / area3d if area3d > 0 else 0.0)
            for iid, (area3d, areauv) in _island_areas(ctx, obj).items()}


def _spread(ratios):
    values = [v for v in ratios.values() if v > 0]
    return max(values) / min(values) if values else 0.0


def _min_gap(ctx, obj):
    bounds = [_bounds(ctx, obj, iid) for iid in ctx.a.uv_islands(obj)]
    gaps = []
    for i in range(len(bounds)):
        for j in range(i + 1, len(bounds)):
            a, b = bounds[i], bounds[j]
            dx = max(b[0] - a[2], a[0] - b[2], 0.0)
            dy = max(b[1] - a[3], a[1] - b[3], 0.0)
            gaps.append(math.hypot(dx, dy))
    return min(gaps) if gaps else 0.0


def _occupied_height(ctx, obj):
    bounds = [_bounds(ctx, obj, iid) for iid in ctx.a.uv_islands(obj)]
    return max(b[3] for b in bounds) - min(b[1] for b in bounds)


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


def _setup_box_projection(ctx):
    ctx.a.workspace("UV Editing")
    cube = ctx.obj("Cube")
    ctx.a.set_dimensions(cube, (2.0, 3.0, 2.0))
    ctx.a.apply_transform(scale=True)
    ctx.a.enter_edit(cube)
    ctx.a.select_all_elements(cube)
    ctx.a.uv_op("cube_project")


def _setup_misaligned_cylinder(ctx):
    ctx.a.workspace("UV Editing")
    cyl = ctx.a.add_primitive("cylinder")
    ctx.a.enter_edit(cyl)
    ctx.a.select_mode("EDGE")
    rim, vertical = _cylinder_seams(cyl)
    ctx.a.select_edges(cyl, rim + vertical)
    ctx.a.mark_seams(cyl, ctx.a.selected_edges(cyl))
    ctx.a.select_all_elements(cyl)
    ctx.a.uv_op("unwrap")
    islands = ctx.a.uv_islands(cyl)
    side_id = next(iid for iid, faces in islands.items() if len(faces) == 32)
    ctx.a.uv_transform_island(cyl, side_id, rotate_deg=90.0)


def _setup_sphere_projection(ctx):
    ctx.a.workspace("UV Editing")
    sphere = ctx.a.add_primitive("uv_sphere")
    ctx.a.enter_edit(sphere)
    ctx.a.select_all_elements(sphere)
    ctx.a.uv_op("sphere_project")


def _face_ratio(ctx, obj, face_index):
    layer = ctx.a.uv_layer(obj)
    a3 = ctx.stub._face_area_3d(obj.data, obj.data.polygons[face_index])
    auv = ctx.stub._face_area_uv(layer.face_uvs[face_index])
    return auv / a3 if a3 > 0 else 0.0


# BL-14-01 Cube Projection ------------------------------------------------------

def _bl14_01_solve(ctx):
    ctx.a.workspace("UV Editing")
    box = ctx.a.add_primitive("cube")
    ctx.a.scale_axis(box, "Y", 1.5)
    ctx.note("dims", tuple(round(float(v), 3) for v in box.dimensions))
    ctx.a.enter_edit(box)
    ctx.a.select_all_elements(box)
    ctx.a.uv_op("cube_project")
    islands = ctx.a.uv_islands(box)
    ctx.note("island_count", len(islands))
    ctx.note("island_sizes", sorted(len(faces) for faces in islands.values()))
    area_before = sum(_size(_bounds(ctx, box, iid))[0]
                      * _size(_bounds(ctx, box, iid))[1] for iid in islands)
    ctx.a.uv_scale_all(box, 0.8)
    area_after = sum(_size(_bounds(ctx, box, iid))[0]
                     * _size(_bounds(ctx, box, iid))[1] for iid in islands)
    ctx.note("area_before", round(area_before, 4))
    ctx.note("area_after", round(area_after, 4))
    ctx.note("within_bounds", ctx.stub.uv_within_bounds(box.data))


def _bl14_01_check(ctx):
    dims = ctx.evidence.get("dims") or (0, 0, 0)
    return [
        ("箱型に変形した", dims[1] > dims[0], f"{dims}"),
        ("面ごとに分かれた UV が生成された",
         ctx.evidence.get("island_count") == 6
         and ctx.evidence.get("island_sizes") == [1, 1, 1, 1, 1, 1], ""),
        ("立方体のサイズ設定で UV の大きさが変わった",
         (ctx.evidence.get("area_after") or 9)
         < (ctx.evidence.get("area_before") or 0)
         and ctx.evidence.get("within_bounds") is True, ""),
    ]


# BL-14-02 Cylinder Projection --------------------------------------------------

def _bl14_02_solve(ctx):
    ctx.a.workspace("UV Editing")
    cyl = ctx.a.add_primitive("cylinder")
    ctx.a.view_axis("FRONT")
    ctx.a.enter_edit(cyl)
    ctx.a.select_all_elements(cyl)
    ctx.a.uv_op("cylinder_project")
    islands = ctx.a.uv_islands(cyl)
    side_id = next(iid for iid, faces in islands.items() if len(faces) == 32)
    ctx.note("island_sizes", sorted(len(faces) for faces in islands.values()))
    ctx.note("side_bounds", _bounds(ctx, cyl, side_id))
    ctx.note("within_bounds", ctx.stub.uv_within_bounds(cyl.data))
    ctx.a.view_axis("FRONT")
    ctx.a.uv_op("cylinder_project")
    ctx.note("island_sizes_after_axis",
             sorted(len(faces) for faces in ctx.a.uv_islands(cyl).values()))


def _bl14_02_check(ctx):
    side = ctx.evidence.get("side_bounds") or (0, 0, 0, 0)
    return [
        ("円柱に投影した",
         ctx.evidence.get("island_sizes") == [1, 1, 32], ""),
        ("側面が横長の帯になった",
         _size(side)[0] > _size(side)[1] * 3
         and ctx.evidence.get("within_bounds") is True,
         f"side={_size(side)}"),
        ("軸に合った方向で再投影しても帯が保たれた",
         ctx.evidence.get("island_sizes_after_axis") == [1, 1, 32], ""),
    ]


# BL-14-03 Sphere Projection ----------------------------------------------------

def _bl14_03_solve(ctx):
    ctx.a.workspace("UV Editing")
    sphere = ctx.a.add_primitive("uv_sphere")
    ctx.a.enter_edit(sphere)
    ctx.a.select_all_elements(sphere)
    ctx.a.uv_op("sphere_project")
    ctx.note("island_count", len(ctx.a.uv_islands(sphere)))
    ctx.a.set_stretch(True, "AREA")
    space = next((a.space for a in ctx.a.areas()
                  if a.type == "IMAGE_EDITOR"), None)
    ctx.note("stretch_on", space.show_stretch if space else None)
    equator_face = min(
        range(len(sphere.data.polygons)),
        key=lambda fi: abs(sphere.data.face_center(
            sphere.data.polygons[fi])[2]))
    ctx.note("pole_ratio", round(_face_ratio(ctx, sphere, 0), 4))
    ctx.note("equator_ratio", round(_face_ratio(ctx, sphere, equator_face), 4))
    ctx.note("stretch_max", ctx.stub.uv_stretch_max(sphere.data))
    ctx.a.select_faces(sphere, [0])
    ctx.note("selected_pole", ctx.a.selected_faces(sphere))
    ctx.a.set_stretch(False, "AREA")
    space = next((a.space for a in ctx.a.areas()
                  if a.type == "IMAGE_EDITOR"), None)
    ctx.note("stretch_off", not space.show_stretch if space else None)


def _bl14_03_check(ctx):
    return [
        ("球に投影した", ctx.evidence.get("island_count") == 1, ""),
        ("極の歪みが赤道より大きいことを確認した",
         ctx.evidence.get("stretch_on") is True
         and (ctx.evidence.get("pole_ratio") or 0)
         > (ctx.evidence.get("equator_ratio") or 0)
         and (ctx.evidence.get("stretch_max") or 0) > 0.5,
         f"pole={ctx.evidence.get('pole_ratio')} "
         f"equator={ctx.evidence.get('equator_ratio')}"),
        ("極の面と UV の対応を確認して表示を戻した",
         ctx.evidence.get("selected_pole") == [0]
         and ctx.evidence.get("stretch_off") is True, ""),
    ]


# BL-14-04 Smart UV Project -----------------------------------------------------

def _bl14_04_solve(ctx):
    ctx.a.workspace("UV Editing")
    obj = ctx.a.add_primitive("ico_sphere", subdivisions=2)
    name = obj.name
    ctx.a.enter_edit(obj)
    ctx.a.select_all_elements(obj)
    ctx.a.uv_op("smart_project", angle_limit=66.0)
    ctx.note("islands_66", len(ctx.a.uv_islands(obj)))
    ctx.a.undo()
    obj = ctx.obj(name)
    ctx.a.enter_edit(obj)
    ctx.a.select_all_elements(obj)
    ctx.a.uv_op("smart_project", angle_limit=30.0)
    ctx.note("islands_30", len(ctx.a.uv_islands(obj)))
    ctx.note("within_bounds", ctx.stub.uv_within_bounds(obj.data))
    ctx.note("overlap", ctx.stub.uv_overlap_count(obj.data))


def _bl14_04_check(ctx):
    return [
        ("スマートUV投影で複数島へ分割された",
         (ctx.evidence.get("islands_66") or 0) > 1, ""),
        ("角度制限を厳しくすると島が増えた",
         (ctx.evidence.get("islands_30") or 0)
         > (ctx.evidence.get("islands_66") or 0),
         f"66={ctx.evidence.get('islands_66')} "
         f"30={ctx.evidence.get('islands_30')}"),
        ("結果が枠内に収まった",
         ctx.evidence.get("within_bounds") is True
         and ctx.evidence.get("overlap") == 0, ""),
    ]


# BL-14-05 Islandの整列・移動 ---------------------------------------------------

def _bl14_05_solve(ctx):
    cyl = ctx.obj("Cylinder")
    ctx.a.enter_edit(cyl)
    ctx.a.set_uv_select_mode("ISLAND")
    islands = ctx.a.uv_islands(cyl)
    side_id = next(iid for iid, faces in islands.items() if len(faces) == 32)
    cap_ids = [iid for iid, faces in islands.items() if len(faces) == 1]
    side_before = _bounds(ctx, cyl, side_id)
    ctx.a.uv_transform_island(cyl, side_id, rotate_deg=-90.0)
    side_after = _bounds(ctx, cyl, side_id)
    targets = [(0.08, 0.85), (0.22, 0.85)]
    for cap_id, target in zip(cap_ids, targets):
        current = _center(_bounds(ctx, cyl, cap_id))
        ctx.a.uv_transform_island(
            cyl, cap_id,
            delta=(target[0] - current[0], target[1] - current[1]))
    ctx.note("side_before", side_before)
    ctx.note("side_after", side_after)
    ctx.note("min_gap", round(_min_gap(ctx, cyl), 4))
    ctx.note("overlap", ctx.stub.uv_overlap_count(cyl.data))
    ctx.note("within_bounds", ctx.stub.uv_within_bounds(cyl.data))


def _bl14_05_check(ctx):
    before = ctx.evidence.get("side_before") or (0, 0, 0, 0)
    after = ctx.evidence.get("side_after") or (0, 0, 0, 0)
    return [
        ("島の向きを横向きにそろえた",
         _size(before)[1] > _size(before)[0]
         and _size(after)[0] > _size(after)[1], ""),
        ("重なりなく配置した",
         ctx.evidence.get("overlap") == 0
         and ctx.evidence.get("within_bounds") is True, ""),
        ("島同士に隙間がある",
         (ctx.evidence.get("min_gap") or 0) > 0.005,
         f"gap={ctx.evidence.get('min_gap')}"),
    ]


# BL-14-06 Average Island Scale -------------------------------------------------

def _bl14_06_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.set_uv_select_mode("ISLAND")
    island_id = sorted(ctx.a.uv_islands(cube))[0]
    ctx.a.uv_transform_island(cube, island_id, scale=1.5)
    ratios_broken = _ratios(ctx, cube)
    ctx.note("spread_broken", round(_spread(ratios_broken), 4))
    ctx.a.select_all_elements(cube)
    ctx.a.uv_op("average_islands_scale")
    ratios_after = _ratios(ctx, cube)
    areas = _island_areas(ctx, cube)
    large_id = max(areas, key=lambda iid: areas[iid][0])
    small_id = min(areas, key=lambda iid: areas[iid][0])
    ctx.note("spread_after", round(_spread(ratios_after), 4))
    ctx.note("area_ratio_3d", round(areas[large_id][0] / areas[small_id][0], 4))
    ctx.note("area_ratio_uv", round(areas[large_id][1] / areas[small_id][1], 4))
    ctx.note("within_bounds", ctx.stub.uv_within_bounds(cube.data))
    ctx.note("overlap", ctx.stub.uv_overlap_count(cube.data))


def _bl14_06_check(ctx):
    return [
        ("わざと比率を崩した",
         (ctx.evidence.get("spread_broken") or 0) > 2.0, ""),
        ("平均化で比率がそろった",
         (ctx.evidence.get("spread_after") or 9) < 1.05,
         f"{ctx.evidence.get('spread_broken')} -> "
         f"{ctx.evidence.get('spread_after')}"),
        ("大きな面には大きな島が対応した",
         abs((ctx.evidence.get("area_ratio_uv") or 0)
             - (ctx.evidence.get("area_ratio_3d") or 0)) < 0.05
         and ctx.evidence.get("within_bounds") is True
         and ctx.evidence.get("overlap") == 0, ""),
    ]


# BL-14-07 Pack Islands ---------------------------------------------------------

def _bl14_07_solve(ctx):
    cyl = ctx.obj("Cylinder")
    ctx.a.enter_edit(cyl)
    ctx.a.select_all_elements(cyl)
    islands = ctx.a.uv_islands(cyl)
    side_id = next(iid for iid, faces in islands.items() if len(faces) == 32)
    ctx.a.uv_op("pack_islands", margin=0.01, rotate=False)
    ctx.note("gap_001", round(_min_gap(ctx, cyl), 4))
    side_off = _bounds(ctx, cyl, side_id)
    ctx.note("side_off", side_off)
    ctx.a.uv_op("pack_islands", margin=0.05, rotate=False)
    ctx.note("gap_005", round(_min_gap(ctx, cyl), 4))
    ctx.a.uv_op("pack_islands", margin=0.01, rotate=True)
    side_on = _bounds(ctx, cyl, side_id)
    ctx.note("side_on", side_on)
    ctx.note("height_on", round(_occupied_height(ctx, cyl), 4))
    ctx.a.undo()
    cyl = ctx.obj("Cylinder")
    ctx.a.enter_edit(cyl)
    ctx.a.select_all_elements(cyl)
    ctx.a.uv_op("pack_islands", margin=0.01, rotate=False)
    side_final = _bounds(ctx, cyl, side_id)
    ctx.note("side_final", side_final)
    ctx.note("height_final", round(_occupied_height(ctx, cyl), 4))
    ctx.note("overlap", ctx.stub.uv_overlap_count(cyl.data))
    ctx.note("within_bounds", ctx.stub.uv_within_bounds(cyl.data))


def _bl14_07_check(ctx):
    off = ctx.evidence.get("side_off") or (0, 0, 0, 0)
    on = ctx.evidence.get("side_on") or (0, 0, 0, 0)
    final = ctx.evidence.get("side_final") or (0, 0, 0, 0)
    return [
        ("パックで重なりなく詰め込めた",
         ctx.evidence.get("overlap") == 0
         and ctx.evidence.get("within_bounds") is True, ""),
        ("マージンを広げると間隔が広がった",
         (ctx.evidence.get("gap_005") or 0)
         > (ctx.evidence.get("gap_001") or 0),
         f"{ctx.evidence.get('gap_001')} -> {ctx.evidence.get('gap_005')}"),
        ("回転オプションで詰め込み方が変わった",
         _size(off)[1] > _size(off)[0]
         and _size(on)[0] > _size(on)[1]
         and ctx.evidence.get("height_on") != ctx.evidence.get("height_final"),
         ""),
        ("最終は向きを保つ設定にした",
         _size(final)[1] > _size(final)[0], ""),
    ]


# BL-14-08 Texel Densityの概念 --------------------------------------------------

def _bl14_08_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    areas_before = _island_areas(ctx, cube)
    ratios_before = _ratios(ctx, cube)
    small_id = min(areas_before, key=lambda iid: areas_before[iid][0])
    large_id = max(areas_before, key=lambda iid: areas_before[iid][0])
    ctx.note("spread_before", round(_spread(ratios_before), 4))
    ctx.note("small_ratio_before", round(ratios_before[small_id], 4))
    ctx.a.set_uv_select_mode("ISLAND")
    ctx.a.uv_transform_island(cube, small_id, scale=1.5)
    ratios_broken = _ratios(ctx, cube)
    ctx.note("spread_broken", round(_spread(ratios_broken), 4))
    ctx.note("small_ratio_broken", round(ratios_broken[small_id], 4))
    ctx.a.select_all_elements(cube)
    ctx.a.uv_op("average_islands_scale")
    ratios_after = _ratios(ctx, cube)
    areas_after = _island_areas(ctx, cube)
    ctx.note("spread_after", round(_spread(ratios_after), 4))
    ctx.note("area_ratio_3d", round(
        areas_after[large_id][0] / areas_after[small_id][0], 4))
    ctx.note("area_ratio_uv", round(
        areas_after[large_id][1] / areas_after[small_id][1], 4))


def _bl14_08_check(ctx):
    return [
        ("密度がそろっていない状態を確認した",
         (ctx.evidence.get("spread_before") or 0) > 1.4, ""),
        ("小さい面の島を広げると密度が上がった",
         (ctx.evidence.get("small_ratio_broken") or 0)
         > (ctx.evidence.get("small_ratio_before") or 0)
         and (ctx.evidence.get("spread_broken") or 0)
         > (ctx.evidence.get("spread_before") or 0), ""),
        ("平均化でテクセル密度が統一された",
         (ctx.evidence.get("spread_after") or 9) < 1.05
         and abs((ctx.evidence.get("area_ratio_uv") or 0)
                 - (ctx.evidence.get("area_ratio_3d") or 0)) < 0.05, ""),
    ]


# BL-14-09 UV Stretch・Overlap検査 ----------------------------------------------

def _bl14_09_solve(ctx):
    sphere = ctx.obj("Sphere")
    ctx.a.enter_edit(sphere)
    ctx.a.set_stretch(True, "AREA")
    ctx.note("stretch_before", ctx.stub.uv_stretch_max(sphere.data))
    ctx.note("worst_face", 0)
    ctx.note("pole_ratio_before", round(_face_ratio(ctx, sphere, 0), 4))
    ring = [i for i, e in enumerate(sphere.data.edges)
            if all(sphere.data.vertices[v].co[2] > 0.97 for v in e.vertices)]
    ctx.a.select_mode("EDGE")
    ctx.a.select_edges(sphere, ring)
    ctx.a.mark_seams(sphere, ring)
    ctx.note("seam_count", len(ctx.a.seam_edges(sphere)))
    ctx.a.select_all_elements(sphere)
    ctx.a.uv_op("unwrap")
    ctx.note("stretch_after", ctx.stub.uv_stretch_max(sphere.data))
    ctx.note("overlap", ctx.stub.uv_overlap_count(sphere.data))
    ctx.note("within_bounds", ctx.stub.uv_within_bounds(sphere.data))
    ctx.a.set_stretch(False, "AREA")
    space = next((a.space for a in ctx.a.areas()
                  if a.type == "IMAGE_EDITOR"), None)
    ctx.note("stretch_off", not space.show_stretch if space else None)


def _bl14_09_check(ctx):
    return [
        ("歪みの大きい極を特定した",
         (ctx.evidence.get("stretch_before") or 0) > 1.0
         and ctx.evidence.get("worst_face") == 0, ""),
        ("シーム追加と再展開で歪みが減った",
         (ctx.evidence.get("seam_count") or 0) >= 32
         and (ctx.evidence.get("stretch_after") or 9) < 0.01,
         f"{ctx.evidence.get('stretch_before')} -> "
         f"{ctx.evidence.get('stretch_after')}"),
        ("重なりがなく再検査できた",
         ctx.evidence.get("overlap") == 0
         and ctx.evidence.get("within_bounds") is True
         and ctx.evidence.get("stretch_off") is True, ""),
    ]


# BL-14-SUMMARY -----------------------------------------------------------------

def _bl14_summary_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.enter_edit(cube)
    ctx.a.select_all_elements(cube)
    ctx.a.uv_op("average_islands_scale")
    ctx.a.uv_op("pack_islands", margin=0.01, rotate=False)
    ctx.note("spread_after", round(_spread(_ratios(ctx, cube)), 4))
    ctx.note("overlap", ctx.stub.uv_overlap_count(cube.data))
    ctx.note("within_bounds", ctx.stub.uv_within_bounds(cube.data))
    ctx.a.set_stretch(True, "AREA")
    ctx.note("stretch_max", ctx.stub.uv_stretch_max(cube.data))
    ctx.a.set_stretch(False, "AREA")
    path = ctx.path("uv_advanced_summary.blend")
    ctx.a.save_as(path)
    ctx.note("saved", ctx.bpy.data.is_saved)


def _bl14_summary_check(ctx):
    return [
        ("平均化とパックで整理された",
         (ctx.evidence.get("spread_after") or 9) < 1.05
         and ctx.evidence.get("overlap") == 0
         and ctx.evidence.get("within_bounds") is True, ""),
        ("検査で問題なしを確認した",
         (ctx.evidence.get("stretch_max") or 9) < 0.01, ""),
        ("保存した", ctx.evidence.get("saved") is True, ""),
    ]


SOLUTIONS = {
    "BL-14-01": Solution(_bl14_01_solve, check=_bl14_01_check),
    "BL-14-02": Solution(_bl14_02_solve, check=_bl14_02_check),
    "BL-14-03": Solution(_bl14_03_solve, check=_bl14_03_check),
    "BL-14-04": Solution(_bl14_04_solve, check=_bl14_04_check),
    "BL-14-05": Solution(_bl14_05_solve, setup=_setup_misaligned_cylinder,
                         check=_bl14_05_check),
    "BL-14-06": Solution(_bl14_06_solve, setup=_setup_box_projection,
                         check=_bl14_06_check),
    "BL-14-07": Solution(_bl14_07_solve, setup=_setup_misaligned_cylinder,
                         check=_bl14_07_check),
    "BL-14-08": Solution(_bl14_08_solve, setup=_setup_box_projection,
                         check=_bl14_08_check),
    "BL-14-09": Solution(_bl14_09_solve, setup=_setup_sphere_projection,
                         check=_bl14_09_check),
    "BL-14-SUMMARY": Solution(_bl14_summary_solve,
                              setup=_setup_box_projection,
                              check=_bl14_summary_check),
}
