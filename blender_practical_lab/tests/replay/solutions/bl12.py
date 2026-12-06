"""BL-12（Sculpting）の解答。

共通の下地：UV球＋Subdivision（レベル3）適用の細かい網目。
"""

import math

from ..harness import Solution


def _dense_sphere(ctx):
    sphere = ctx.a.add_primitive("uv_sphere")
    mod = ctx.a.add_modifier(sphere, "SUBSURF")
    ctx.a.set_modifier(sphere, mod.name, levels=3)
    ctx.a.apply_modifier(sphere, mod.name)
    ctx.a.set_mode("SCULPT")
    return sphere


def _positions(obj):
    return [tuple(v.co) for v in obj.data.vertices]


def _displacements(before, after):
    return [math.dist(b, a) for b, a in zip(before, after)]


def _radius_at(obj, point):
    """point に最も近い頂点の原点からの距離。"""
    best = min(obj.data.vertices,
               key=lambda v: math.dist(v.co, point))
    return math.dist(best.co, (0.0, 0.0, 0.0))


def _region_indices(positions, center, radius):
    return [i for i, p in enumerate(positions)
            if math.dist(p, center) <= radius]


def _mean_radius(obj, indices):
    vals = [math.dist(obj.data.vertices[i].co, (0.0, 0.0, 0.0))
            for i in indices]
    return sum(vals) / len(vals)


def _max_radius(obj, indices):
    return max(math.dist(obj.data.vertices[i].co, (0.0, 0.0, 0.0))
               for i in indices)


def _radius_std(obj, indices):
    vals = [math.dist(obj.data.vertices[i].co, (0.0, 0.0, 0.0))
            for i in indices]
    mean = sum(vals) / len(vals)
    return (sum((x - mean) ** 2 for x in vals) / len(vals)) ** 0.5


def _edge_std(obj):
    return obj.data.edge_length_stats()[1]


def _region_edge_cv(obj, center, radius):
    """領域内の辺長の変動係数（std/mean）。"""
    lengths = []
    for e in obj.data.edges:
        a, b = e.vertices
        mid = tuple((obj.data.vertices[a].co[k]
                     + obj.data.vertices[b].co[k]) / 2.0 for k in range(3))
        if math.dist(mid, center) <= radius:
            lengths.append(math.dist(obj.data.vertices[a].co,
                                     obj.data.vertices[b].co))
    if not lengths:
        return 0.0
    mean = sum(lengths) / len(lengths)
    std = (sum((x - mean) ** 2 for x in lengths) / len(lengths)) ** 0.5
    return std / mean


def _right_half_cv(obj):
    lo, hi = obj.data.bbox()
    center_x = (lo[0] + hi[0]) / 2.0
    lengths = []
    for e in obj.data.edges:
        a, b = e.vertices
        mid_x = (obj.data.vertices[a].co[0]
                 + obj.data.vertices[b].co[0]) / 2.0
        if mid_x > center_x:
            lengths.append(math.dist(obj.data.vertices[a].co,
                                     obj.data.vertices[b].co))
    mean = sum(lengths) / len(lengths)
    std = (sum((x - mean) ** 2 for x in lengths) / len(lengths)) ** 0.5
    return std / mean


# BL-12-01 Sculpt Mode ---------------------------------------------------------

def _bl12_01_solve(ctx):
    sphere = _dense_sphere(ctx)
    ctx.note("mode", ctx.bpy.context.mode)
    ctx.note("faces", len(sphere.data.polygons))
    before = _positions(sphere)
    region = _region_indices(before, (0, 0, 1), 0.3)
    ctx.note("radius_before", round(_max_radius(sphere, region), 4))
    ctx.a.set_brush(brush="DRAW", strength=0.5)
    ctx.a.sculpt_stroke(sphere, (0.0, 0.0, 1.0), radius=0.5)
    ctx.note("radius_raised", round(_max_radius(sphere, region), 4))
    # Ctrl+なでる（反転＝へこみ）
    ctx.a.sculpt_stroke(sphere, (0.0, 0.0, 1.0), radius=0.5,
                        strength=-0.5)
    ctx.note("radius_dented", round(_max_radius(sphere, region), 4))
    ctx.a.set_mode("OBJECT")
    ctx.a.undo_until(lambda c: _positions(c.obj("Sphere")) == before)
    ctx.note("restored", _positions(ctx.obj("Sphere")) == before)


def _bl12_01_check(ctx):
    return [
        ("Sculpt Mode に入れた", ctx.evidence.get("mode") == "SCULPT", ""),
        ("細かい網目になった（面数 > 1000）",
         (ctx.evidence.get("faces") or 0) > 1000,
         f"{ctx.evidence.get('faces')}"),
        ("Draw で盛り上がった",
         (ctx.evidence.get("radius_raised") or 0)
         > (ctx.evidence.get("radius_before") or 0),
         f"{ctx.evidence.get('radius_before')} -> {ctx.evidence.get('radius_raised')}"),
        ("Ctrl でへこんだ",
         (ctx.evidence.get("radius_dented") or 9)
         < ctx.evidence.get("radius_raised", 0), ""),
        ("Ctrl+Z で球に戻った", ctx.evidence.get("restored") is True, ""),
    ]


# BL-12-02 ブラシ操作の基本 ----------------------------------------------------

def _bl12_02_solve(ctx):
    sphere = _dense_sphere(ctx)
    ctx.a.set_brush(brush="DRAW", strength=0.5)
    big = ctx.a.sculpt_stroke(sphere, (1.0, 0.0, 0.0), radius=0.8)
    ctx.note("big_affected", len(big))
    small = ctx.a.sculpt_stroke(sphere, (-1.0, 0.0, 0.0), radius=0.25)
    ctx.note("small_affected", len(small))
    before = _positions(sphere)
    ctx.a.sculpt_stroke(sphere, (0.0, 1.0, 0.0), radius=0.4, strength=1.0)
    strong = max(_displacements(before, _positions(sphere)))
    before = _positions(sphere)
    ctx.a.sculpt_stroke(sphere, (0.0, -1.0, 0.0), radius=0.4, strength=0.2)
    weak = max(_displacements(before, _positions(sphere)))
    ctx.note("strong_disp", round(strong, 4))
    ctx.note("weak_disp", round(weak, 4))
    # 大きく弱く＝全体、小さく強く＝細部
    wide = ctx.a.sculpt_stroke(sphere, (0.0, 0.0, 1.0), radius=0.9,
                               strength=0.15)
    ctx.note("wide_affected", len(wide))


def _bl12_02_check(ctx):
    return [
        ("半径を大きくすると広範囲が動く",
         (ctx.evidence.get("big_affected") or 0)
         > (ctx.evidence.get("small_affected") or 0),
         f"{ctx.evidence.get('big_affected')} vs {ctx.evidence.get('small_affected')}"),
        ("強さ1.0は0.2より深く変形する",
         (ctx.evidence.get("strong_disp") or 0)
         > (ctx.evidence.get("weak_disp") or 0),
         f"{ctx.evidence.get('strong_disp')} vs {ctx.evidence.get('weak_disp')}"),
        ("大きく弱くで全体に効いた",
         (ctx.evidence.get("wide_affected") or 0)
         > (ctx.evidence.get("small_affected") or 0), ""),
    ]


# BL-12-03 Draw・Clay系ブラシ --------------------------------------------------

def _top_flatness(obj, indices):
    """頂点群の半径方向距離のばらつき。小さいほど平ら。"""
    return _radius_std(obj, indices)


def _bl12_03_solve(ctx):
    sphere = _dense_sphere(ctx)
    before = _positions(sphere)
    draw_region = _region_indices(before, (1, 0, 0), 0.25)
    clay_region = _region_indices(before, (-1, 0, 0), 0.25)
    ctx.note("radius_before", round(_max_radius(sphere, draw_region), 4))
    ctx.a.set_brush(brush="DRAW", strength=0.8)
    ctx.a.sculpt_stroke(sphere, (1.0, 0.0, 0.0), radius=0.5)
    ctx.a.sculpt_stroke(sphere, (1.0, 0.0, 0.0), radius=0.5)
    ctx.note("draw_peak", round(_max_radius(sphere, draw_region), 4))
    ctx.note("draw_flatness", round(_top_flatness(sphere, draw_region), 4))
    ctx.a.set_brush(brush="CLAY", strength=0.8)
    ctx.a.sculpt_stroke(sphere, (-1.0, 0.0, 0.0), radius=0.5)
    ctx.a.sculpt_stroke(sphere, (-1.0, 0.0, 0.0), radius=0.5)
    ctx.note("clay_peak", round(_max_radius(sphere, clay_region), 4))
    ctx.note("clay_flatness",
             round(_top_flatness(sphere, clay_region), 4))
    ctx.a.orbit(30.0, 10.0)
    ctx.a.undo_until(
        lambda c: _positions(c.obj("Sphere")) == before)
    ctx.note("restored", _positions(ctx.obj("Sphere")) == before)


def _bl12_03_check(ctx):
    return [
        ("Draw で盛り上がった",
         (ctx.evidence.get("draw_peak") or 0)
         > (ctx.evidence.get("radius_before") or 0), ""),
        ("Clay でも盛り上がった",
         (ctx.evidence.get("clay_peak") or 0)
         > (ctx.evidence.get("radius_before") or 0), ""),
        ("Clay の頂点は Draw より平ら",
         (ctx.evidence.get("clay_flatness") or 9)
         < (ctx.evidence.get("draw_flatness") or 0),
         f"draw={ctx.evidence.get('draw_flatness')} clay={ctx.evidence.get('clay_flatness')}"),
        ("Ctrl+Z で跡が消えた", ctx.evidence.get("restored") is True, ""),
    ]


# BL-12-04 Smooth・Grab --------------------------------------------------------

def _roughness(obj, center, radius):
    vals = [math.dist(v.co, (0.0, 0.0, 0.0)) for v in obj.data.vertices
            if math.dist(v.co, center) <= radius]
    mean = sum(vals) / len(vals)
    return (sum((x - mean) ** 2 for x in vals) / len(vals)) ** 0.5


def _bl12_04_solve(ctx):
    sphere = _dense_sphere(ctx)
    ctx.a.set_brush(brush="DRAW", strength=0.9)
    for center in ((1.0, 0.0, 0.0), (0.9, 0.3, 0.2), (0.9, -0.3, -0.2)):
        ctx.a.sculpt_stroke(sphere, center, radius=0.3)
    ctx.note("rough_before", round(_roughness(sphere, (1, 0, 0), 0.5), 4))
    ctx.a.set_brush(brush="SMOOTH", strength=0.8)
    ctx.a.sculpt_stroke(sphere, (1.0, 0.0, 0.0), radius=0.6)
    ctx.a.sculpt_stroke(sphere, (1.0, 0.0, 0.0), radius=0.6)
    ctx.note("rough_after", round(_roughness(sphere, (1, 0, 0), 0.5), 4))
    before = _positions(sphere)
    ctx.a.set_brush(brush="GRAB", strength=1.0)
    ctx.a.sculpt_stroke(sphere, (-1.0, 0.0, 0.0), radius=0.7,
                        delta=(-0.6, 0.0, 0.0))
    after = _positions(sphere)
    moved = [a for b, a in zip(before, after) if math.dist(b, a) > 0.05]
    ctx.note("grab_moved", len(moved))
    ctx.note("grab_extent", round(min(p[0] for p in after), 3))


def _bl12_04_check(ctx):
    return [
        ("でこぼこが付いた",
         (ctx.evidence.get("rough_before") or 0) > 0.005,
         f"{ctx.evidence.get('rough_before')}"),
        ("Smooth で凹凸がならされた",
         (ctx.evidence.get("rough_after") or 9)
         < ctx.evidence.get("rough_before", 0),
         f"{ctx.evidence.get('rough_before')} -> {ctx.evidence.get('rough_after')}"),
        ("Grab で形が引っ張られた",
         (ctx.evidence.get("grab_moved") or 0) > 10
         and (ctx.evidence.get("grab_extent") or 0) < -1.2,
         f"extent={ctx.evidence.get('grab_extent')}"),
    ]


# BL-12-05 Crease・Inflate -----------------------------------------------------

def _bl12_05_solve(ctx):
    sphere = _dense_sphere(ctx)
    before = _positions(sphere)
    groove_region = _region_indices(before, (0.7, 0, 0.6), 0.2)
    inflate_region = _region_indices(before, (-0.7, 0, 0.6), 0.25)
    ctx.note("radius_before",
             round(_mean_radius(sphere, groove_region), 4))
    ctx.a.set_brush(brush="CREASE", strength=0.8)
    ctx.a.sculpt_stroke(sphere, (0.7, -0.4, 0.6), radius=0.25,
                        end=(0.7, 0.4, 0.6))
    ctx.note("groove_radius",
             round(_mean_radius(sphere, groove_region), 4))
    ctx.a.set_brush(brush="INFLATE", strength=0.8)
    ctx.a.sculpt_stroke(sphere, (-0.7, 0.0, 0.6), radius=0.4)
    ctx.note("inflate_radius",
             round(_mean_radius(sphere, inflate_region), 4))
    ctx.note("inflate_before",
             round(sum(math.dist(before[i], (0, 0, 0))
                       for i in inflate_region) / len(inflate_region), 4))
    ctx.a.undo_until(
        lambda c: _positions(c.obj("Sphere")) == before)
    ctx.note("restored", _positions(ctx.obj("Sphere")) == before)


def _bl12_05_check(ctx):
    return [
        ("Crease で溝が彫られた（半径が縮んだ）",
         (ctx.evidence.get("groove_radius") or 9)
         < (ctx.evidence.get("radius_before") or 0),
         f"{ctx.evidence.get('radius_before')} -> {ctx.evidence.get('groove_radius')}"),
        ("Inflate で膨らんだ（半径が伸びた）",
         (ctx.evidence.get("inflate_radius") or 0)
         > (ctx.evidence.get("inflate_before") or 0),
         f"{ctx.evidence.get('inflate_before')} -> {ctx.evidence.get('inflate_radius')}"),
        ("Ctrl+Z で跡が消えた", ctx.evidence.get("restored") is True, ""),
    ]


# BL-12-06 ブラシ設定・ストローク ----------------------------------------------

def _path_dottedness(before, after, start, end, samples=33):
    """経路上の変位の山の数（点々具合）。多いほど点々。"""
    disp = _displacements(before, after)
    vals = []
    for i in range(samples):
        t = i / (samples - 1)
        point = tuple(start[k] + (end[k] - start[k]) * t for k in range(3))
        nearest = min(range(len(before)),
                      key=lambda j: math.dist(before[j], point))
        vals.append(disp[nearest])
    peak = max(vals)
    if peak <= 0:
        return 0
    peaks = 0
    for i in range(1, samples - 1):
        if vals[i] > vals[i - 1] and vals[i] >= vals[i + 1] \
                and vals[i] > 0.5 * peak:
            peaks += 1
    return peaks


def _bl12_06_solve(ctx):
    sphere = _dense_sphere(ctx)
    start, end = (0.6, -0.6, 0.6), (0.6, 0.6, 0.6)
    before = _positions(sphere)
    ctx.a.set_brush(brush="DRAW", strength=0.7, spacing=0.5)
    ctx.a.sculpt_stroke(sphere, start, radius=0.3, end=end)
    ctx.note("dotted_variance",
             round(_path_dottedness(before, _positions(sphere),
                                    start, end), 4))
    start2, end2 = (-0.6, -0.6, 0.6), (-0.6, 0.6, 0.6)
    before = _positions(sphere)
    ctx.a.set_brush(spacing=0.1)
    ctx.a.sculpt_stroke(sphere, start2, radius=0.3, end=end2)
    ctx.note("smooth_variance",
             round(_path_dottedness(before, _positions(sphere),
                                    start2, end2), 4))
    ctx.a.set_brush(stabilize=True)
    ctx.note("stabilize",
             ctx.bpy.context.tool_settings.sculpt.use_stabilize_stroke)
    ctx.a.sculpt_stroke(sphere, (0.0, -0.8, 0.5), radius=0.3,
                        end=(0.0, 0.8, 0.5))
    # フォールオフ比較
    before = _positions(sphere)
    ctx.a.set_brush(falloff="SMOOTH")
    ctx.a.sculpt_stroke(sphere, (0.0, 0.0, -1.0), radius=0.5)
    smooth_disp = _displacements(before, _positions(sphere))
    mid_smooth = [d for v, d in zip(sphere.data.vertices, smooth_disp)
                  if 0.2 < math.dist(v.co, (0, 0, -1)) < 0.35]
    ctx.a.undo()
    sphere = ctx.obj("Sphere")
    before = _positions(sphere)
    ctx.a.set_brush(falloff="SPHERE")
    ctx.a.sculpt_stroke(sphere, (0.0, 0.0, -1.0), radius=0.5)
    sphere_disp = _displacements(before, _positions(sphere))
    mid_sphere = [d for v, d in zip(sphere.data.vertices, sphere_disp)
                  if 0.2 < math.dist(v.co, (0, 0, -1)) < 0.35]
    ctx.note("falloff_differs",
             abs((sum(mid_smooth) / max(1, len(mid_smooth)))
                 - (sum(mid_sphere) / max(1, len(mid_sphere)))) > 0.001)


def _bl12_06_check(ctx):
    return [
        ("間隔50%では跡が点々になる（山が多い）",
         (ctx.evidence.get("dotted_variance") or 0)
         > (ctx.evidence.get("smooth_variance") or 0),
         f"peaks {ctx.evidence.get('dotted_variance')} vs {ctx.evidence.get('smooth_variance')}"),
        ("ストローク安定化をONにできた",
         ctx.evidence.get("stabilize") is True, ""),
        ("フォールオフで縁の効きが変わる",
         ctx.evidence.get("falloff_differs") is True, ""),
    ]


# BL-12-07 X Symmetry ----------------------------------------------------------

def _bl12_07_solve(ctx):
    sphere = _dense_sphere(ctx)
    ctx.a.set_brush(brush="DRAW", strength=0.7, symmetry_x=True)
    ctx.note("symmetry_on",
             ctx.bpy.context.tool_settings.sculpt.use_symmetry_x)
    before = _positions(sphere)
    ctx.a.sculpt_stroke(sphere, (0.8, 0.0, 0.5), radius=0.4)
    after = _positions(sphere)
    disp = _displacements(before, after)
    right = max(d for v, d in zip(sphere.data.vertices, disp)
                if v.co[0] > 0.3)
    left = max(d for v, d in zip(sphere.data.vertices, disp)
               if v.co[0] < -0.3)
    ctx.note("sym_disp", (round(right, 4), round(left, 4)))
    ctx.a.set_brush(symmetry_x=False)
    before = _positions(sphere)
    ctx.a.sculpt_stroke(sphere, (0.55, 0.65, -0.45), radius=0.4)
    after = _positions(sphere)
    disp = _displacements(before, after)
    left2 = max((d for v, d in zip(sphere.data.vertices, disp)
                 if v.co[0] < -0.3), default=0.0)
    ctx.note("asym_left_disp", round(left2, 4))
    ctx.a.set_brush(symmetry_x=True)
    ctx.note("symmetry_back",
             ctx.bpy.context.tool_settings.sculpt.use_symmetry_x)


def _bl12_07_check(ctx):
    sym = ctx.evidence.get("sym_disp") or (0, 0)
    return [
        ("X対称をONにできた", ctx.evidence.get("symmetry_on") is True, ""),
        ("片側のストロークが両側に現れた",
         sym[0] > 0.01 and abs(sym[0] - sym[1]) < 0.01, f"{sym}"),
        ("OFFでは片側だけが変わる",
         ctx.evidence.get("asym_left_disp") is not None
         and ctx.evidence["asym_left_disp"] < 0.001,
         f"{ctx.evidence.get('asym_left_disp')}"),
        ("ONに戻した", ctx.evidence.get("symmetry_back") is True, ""),
    ]


# BL-12-08 Mask・Face Sets -----------------------------------------------------

def _bl12_08_solve(ctx):
    sphere = _dense_sphere(ctx)
    ctx.a.set_brush(brush="MASK", strength=1.0)
    ctx.a.sculpt_stroke(sphere, (-0.8, 0.0, 0.0), radius=0.7)
    masked = [i for i, v in enumerate(sphere.data.vertices)
              if v.mask > 0.5]
    ctx.note("masked_count", len(masked))
    before = _positions(sphere)
    ctx.a.set_brush(brush="DRAW", strength=0.8)
    ctx.a.sculpt_stroke(sphere, (0.0, 0.0, 1.0), radius=0.9)
    after = _positions(sphere)
    disp = _displacements(before, after)
    masked_disp = max((disp[i] for i in masked), default=0.0)
    free_disp = max(d for v, d in zip(sphere.data.vertices, disp)
                    if v.mask < 0.1)
    ctx.note("masked_disp", round(masked_disp, 4))
    ctx.note("free_disp", round(free_disp, 4))
    ctx.a.set_brush(brush="FACE_SET")
    ctx.a.sculpt_stroke(sphere, (0.0, -0.8, 0.3), radius=0.5)
    face_sets = {p.face_set for p in sphere.data.polygons}
    ctx.note("face_sets", sorted(face_sets))
    ctx.a.clear_mask(sphere)
    ctx.note("mask_cleared",
             all(v.mask == 0.0 for v in sphere.data.vertices))


def _bl12_08_check(ctx):
    return [
        ("マスクを塗れた", (ctx.evidence.get("masked_count") or 0) > 0,
         f"{ctx.evidence.get('masked_count')}"),
        ("マスク部分は変形しない",
         ctx.evidence.get("masked_disp") is not None
         and ctx.evidence["masked_disp"] < 0.001
         and (ctx.evidence.get("free_disp") or 0) > 0.01,
         f"masked={ctx.evidence.get('masked_disp')} free={ctx.evidence.get('free_disp')}"),
        ("フェイスセットが作られた",
         len(ctx.evidence.get("face_sets") or []) >= 2,
         f"{ctx.evidence.get('face_sets')}"),
        ("マスクを全消去できた",
         ctx.evidence.get("mask_cleared") is True, ""),
    ]


# BL-12-09 Voxel Remesh --------------------------------------------------------

def _bl12_09_solve(ctx):
    sphere = _dense_sphere(ctx)
    ctx.a.set_brush(brush="GRAB", strength=1.0)
    ctx.a.sculpt_stroke(sphere, (1.0, 0.0, 0.0), radius=0.7,
                        delta=(0.8, 0.0, 0.0))
    ctx.a.set_shading("WIREFRAME")
    ctx.note("std_before", round(_right_half_cv(sphere), 4))
    ctx.note("faces_before", len(sphere.data.polygons))
    lo, hi = sphere.data.bbox()
    ctx.note("bbox_before", (round(hi[0] - lo[0], 3),
                             round(hi[1] - lo[1], 3)))
    ctx.a.set_mode("OBJECT")
    ctx.a.voxel_remesh(sphere, 0.1)
    ctx.note("std_after", round(_right_half_cv(sphere), 4))
    ctx.note("faces_after", len(sphere.data.polygons))
    lo, hi = sphere.data.bbox()
    ctx.note("bbox_after", (round(hi[0] - lo[0], 3),
                            round(hi[1] - lo[1], 3)))
    # ボクセルサイズの効果：大きくすると粗くなる
    ctx.a.voxel_remesh(sphere, 0.3)
    ctx.note("faces_coarse", len(sphere.data.polygons))


def _bl12_09_check(ctx):
    return [
        ("引き伸ばしで網目が乱れた",
         (ctx.evidence.get("std_before") or 0) > 0.05,
         f"{ctx.evidence.get('std_before')}"),
        ("リメッシュで網目が均一になった",
         (ctx.evidence.get("std_after") or 9)
         < ctx.evidence.get("std_before", 0),
         f"{ctx.evidence.get('std_before')} -> {ctx.evidence.get('std_after')}"),
        ("形（bbox）は保たれた",
         ctx.evidence.get("bbox_after") is not None
         and abs(ctx.evidence["bbox_after"][0]
                 - ctx.evidence["bbox_before"][0]) < 0.3,
         f"{ctx.evidence.get('bbox_before')} -> {ctx.evidence.get('bbox_after')}"),
        ("ボクセルサイズを大きくすると粗くなる",
         (ctx.evidence.get("faces_coarse") or 9e9)
         < (ctx.evidence.get("faces_after") or 0), ""),
    ]


# BL-12-10 Dyntopoの概要と安全な試用 -------------------------------------------

def _bl12_10_solve(ctx):
    sphere = _dense_sphere(ctx)
    ctx.a.set_mode("OBJECT")
    dup = ctx.a.duplicate(sphere)
    ctx.a.move(dup, (2.5, 0.0, 0.0))
    ctx.note("original_faces", len(sphere.data.polygons))
    ctx.a.select_only(dup)
    ctx.a.set_mode("SCULPT")
    ctx.bpy.context.tool_settings.sculpt.use_dyntopo = True
    ctx.note("dyntopo_on",
             ctx.bpy.context.tool_settings.sculpt.use_dyntopo)
    faces_before = len(dup.data.polygons)
    far_before = len([p for p in dup.data.polygons
                      if math.dist(dup.data.face_center(p), (0, 0, 1)) > 0.8])
    ctx.note("far_faces_before", far_before)
    subdivided = ctx.a.dyntopo_stroke(dup, (0.0, 0.0, 1.0), radius=0.4)
    far_after = len([p for p in dup.data.polygons
                     if math.dist(dup.data.face_center(p), (0, 0, 1)) > 0.8])
    ctx.note("far_faces_after", far_after)
    ctx.note("subdivided", subdivided)
    ctx.note("dup_faces_after", len(dup.data.polygons))
    ctx.note("dup_faces_before", faces_before)
    # 局所性：遠い場所の面は細分化されていない（面数の増加は局所分のみ）
    ctx.note("original_unchanged",
             len(ctx.obj("Sphere").data.polygons)
             == ctx.evidence.get("original_faces"))
    ctx.a.set_mode("OBJECT")
    ctx.a.delete(dup)
    ctx.note("dup_gone", ctx.find_obj("Sphere.001") is None)


def _bl12_10_check(ctx):
    return [
        ("Dyntopo をONにできた", ctx.evidence.get("dyntopo_on") is True, ""),
        ("なでた場所だけ細分化された",
         (ctx.evidence.get("subdivided") or 0) > 0
         and (ctx.evidence.get("dup_faces_after") or 0)
         > (ctx.evidence.get("dup_faces_before") or 0),
         f"sub={ctx.evidence.get('subdivided')}"),
        ("細分化は局所的（遠い面は増えていない）",
         ctx.evidence.get("far_faces_after")
         == ctx.evidence.get("far_faces_before"),
         f"far {ctx.evidence.get('far_faces_before')} -> {ctx.evidence.get('far_faces_after')}"),
        ("元の球には触れていない",
         ctx.evidence.get("original_unchanged") is True, ""),
        ("複製を削除して元だけ残った",
         ctx.evidence.get("dup_gone") is True, ""),
    ]


# BL-12-SUMMARY ----------------------------------------------------------------

def _bl12_summary_solve(ctx):
    sphere = _dense_sphere(ctx)
    top_region = _region_indices(_positions(sphere), (0, 0, 1), 0.3)
    ctx.note("radius_before", round(_max_radius(sphere, top_region), 4))
    ctx.a.set_brush(brush="GRAB", strength=1.0)
    ctx.a.sculpt_stroke(sphere, (0.0, 0.0, 1.0), radius=0.8,
                        delta=(0.0, 0.0, 0.7))
    ctx.note("grabbed_top", round(_max_radius(sphere, top_region), 3))
    ctx.a.set_brush(brush="DRAW", strength=0.6)
    ctx.a.sculpt_stroke(sphere, (0.8, 0.0, 0.4), radius=0.4)
    ctx.a.set_brush(brush="INFLATE", strength=0.6)
    ctx.a.sculpt_stroke(sphere, (-0.8, 0.0, 0.4), radius=0.4)
    before_groove = _positions(sphere)
    groove_region = _region_indices(before_groove, (0.85, 0, 0.3), 0.25)
    groove_before = _mean_radius(sphere, groove_region)
    ctx.a.set_brush(brush="CREASE", strength=0.7)
    ctx.a.sculpt_stroke(sphere, (0.85, -0.4, 0.3), radius=0.2,
                        end=(0.85, 0.4, 0.3))
    ctx.note("groove", round(_mean_radius(sphere, groove_region), 3))
    ctx.note("groove_before", round(groove_before, 3))
    rough_before = _roughness(sphere, (0.8, 0, 0.4), 0.4)
    ctx.a.set_brush(brush="SMOOTH", strength=0.5)
    ctx.a.sculpt_stroke(sphere, (0.8, 0.0, 0.4), radius=0.5)
    ctx.note("rough_before", round(rough_before, 4))
    ctx.note("rough_after", round(_roughness(sphere, (0.8, 0, 0.4), 0.4), 4))
    ctx.note("brushes_used", ["GRAB", "DRAW", "INFLATE", "CREASE", "SMOOTH"])
    ctx.a.orbit(30.0, 15.0)
    path = ctx.path("sculpt.blend")
    ctx.a.save_as(path)
    ctx.note("saved", ctx.bpy.data.is_saved)


def _bl12_summary_check(ctx):
    return [
        ("Grab で大形ができた（上部が伸びた）",
         (ctx.evidence.get("grabbed_top") or 0)
         > (ctx.evidence.get("radius_before") or 0) + 0.2,
         f"{ctx.evidence.get('grabbed_top')}"),
        ("Crease で溝が入った",
         (ctx.evidence.get("groove") or 9)
         < (ctx.evidence.get("groove_before") or 0),
         f"{ctx.evidence.get('groove_before')} -> {ctx.evidence.get('groove')}"),
        ("3種類以上のブラシを使った",
         len(ctx.evidence.get("brushes_used") or []) >= 3, ""),
        ("Smooth で整えた",
         (ctx.evidence.get("rough_after") or 9)
         <= (ctx.evidence.get("rough_before") or 0),
         f"{ctx.evidence.get('rough_before')} -> {ctx.evidence.get('rough_after')}"),
        ("保存した", ctx.evidence.get("saved") is True, ""),
    ]


SOLUTIONS = {
    "BL-12-01": Solution(_bl12_01_solve, check=_bl12_01_check),
    "BL-12-02": Solution(_bl12_02_solve, check=_bl12_02_check),
    "BL-12-03": Solution(_bl12_03_solve, check=_bl12_03_check),
    "BL-12-04": Solution(_bl12_04_solve, check=_bl12_04_check),
    "BL-12-05": Solution(_bl12_05_solve, check=_bl12_05_check),
    "BL-12-06": Solution(_bl12_06_solve, check=_bl12_06_check),
    "BL-12-07": Solution(_bl12_07_solve, check=_bl12_07_check),
    "BL-12-08": Solution(_bl12_08_solve, check=_bl12_08_check),
    "BL-12-09": Solution(_bl12_09_solve, check=_bl12_09_check),
    "BL-12-10": Solution(_bl12_10_solve, check=_bl12_10_check),
    "BL-12-SUMMARY": Solution(_bl12_summary_solve,
                              check=_bl12_summary_check),
}
