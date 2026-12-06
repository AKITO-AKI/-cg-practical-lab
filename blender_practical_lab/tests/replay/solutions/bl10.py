"""BL-10（基本モデリング）の解答。"""

from ..harness import Solution


def _dims(obj):
    return tuple(round(float(v), 4) for v in obj.dimensions)


def _loc(obj):
    return tuple(round(float(v), 4) for v in obj.location)


def _bbox(obj):
    lo, hi = obj.data.bbox()
    loc = obj.location
    scale = obj.scale
    world_lo = tuple(round(float(loc[k] + lo[k] * scale[k]), 4)
                     for k in range(3))
    world_hi = tuple(round(float(loc[k] + hi[k] * scale[k]), 4)
                     for k in range(3))
    return world_lo, world_hi


def _add_cube_sized(ctx, dims, location):
    obj = ctx.a.add_primitive("cube")
    ctx.a.set_dimensions(obj, dims)
    ctx.a.set_location(obj, location)
    return obj


def _build_house(ctx):
    """BL-10-04 の手順どおり家を作る。(base, body, roof, door)"""
    base = _add_cube_sized(ctx, (6.0, 5.0, 0.3), (0.0, 0.0, 0.0))
    body = _add_cube_sized(ctx, (5.0, 4.0, 2.5), (0.0, 0.0, 1.4))
    roof = ctx.a.add_primitive("cube")
    # 屋根は Y（前後方向の軸）で45度回し、正面断面をひし形にする
    ctx.a.rotate(roof, "Y", 45.0)
    ctx.a.set_scale(roof, (2.2, 2.2, 2.2))
    # 立方体の中心を本体天面（Z=2.65）に合わせて沈める
    ctx.a.set_location(roof, (0.0, 0.0, 2.65))
    door = _add_cube_sized(ctx, (0.9, 0.1, 1.8), (0.0, -2.05, 1.05))
    return base, body, roof, door


def _build_table(ctx, origin=(0.0, 0.0)):
    """BL-10-06 の手順どおり机を作る。(top, legs)"""
    ox, oy = origin
    top = _add_cube_sized(ctx, (2.4, 1.4, 0.1), (ox, oy, 1.5))
    leg = _add_cube_sized(ctx, (0.12, 0.12, 1.45), (ox + 1.0, oy + 0.5, 0.725))
    leg2 = ctx.a.duplicate(leg)
    ctx.a.set_location(leg2, (ox - 1.0, oy + 0.5, 0.725))
    legs = [leg, leg2]
    for src in (leg, leg2):
        dup = ctx.a.duplicate(src)
        x, y, z = _loc(src)
        ctx.a.set_location(dup, (x, 2 * oy - y, z))
        legs.append(dup)
    return top, legs


def _build_chair(ctx, origin=(0.0, 0.0)):
    """BL-10-05 の手順どおり椅子を作る。(seat, legs, back)"""
    ox, oy = origin
    seat = _add_cube_sized(ctx, (1.2, 1.2, 0.1), (ox, oy, 0.9))
    leg = _add_cube_sized(ctx, (0.1, 0.1, 0.9), (ox + 0.5, oy + 0.5, 0.45))
    leg2 = ctx.a.duplicate(leg)
    ctx.a.set_location(leg2, (ox - 0.5, oy + 0.5, 0.45))
    legs = [leg, leg2]
    for src in (leg, leg2):
        dup = ctx.a.duplicate(src)
        x, y, z = _loc(src)
        ctx.a.set_location(dup, (x, 2 * oy - y, z))
        legs.append(dup)
    back = _add_cube_sized(ctx, (1.2, 0.1, 1.0), (ox, oy - 0.55, 1.45))
    return seat, legs, back


# BL-10-01 Primitiveの使い分け -------------------------------------------------

def _bl10_01_solve(ctx):
    # 手順どおり、初期 Cube を削除してから追加し直す
    ctx.a.delete(ctx.obj("Cube"))
    ctx.note("initial_cube_deleted", ctx.find_obj("Cube") is None)
    cube = ctx.a.add_primitive("cube")
    ctx.note("added_cube_name", cube.name)
    ctx.a.move_axis(cube, "X", 3.0)
    cyl = ctx.a.add_primitive("cylinder")
    ctx.note("cylinder_name", cyl.name)
    ctx.a.move_axis(cyl, "X", 3.0)
    sphere = ctx.a.add_primitive("uv_sphere")
    ctx.a.move_axis(sphere, "X", -3.0)
    plane = ctx.a.add_primitive("plane")
    ctx.a.move_axis(plane, "Y", 3.0)
    ctx.a.orbit(30.0, 15.0)
    for obj in (cube, cyl, sphere, plane):
        ctx.a.select_only(obj)
    names = sorted(o.name for o in ctx.objects() if o.type == "MESH")
    ctx.note("mesh_names", names)
    cubes = [o for o in ctx.objects()
             if o.type == "MESH" and o.data.stats() == (8, 12, 6)]
    ctx.note("cube_count", len(cubes))


def _bl10_01_check(ctx):
    return [
        ("初期Cubeを削除してから始めた",
         ctx.evidence.get("initial_cube_deleted") is True, ""),
        ("追加した立方体が Cube として表示される",
         ctx.evidence.get("added_cube_name") == "Cube",
         f"{ctx.evidence.get('added_cube_name')}"),
        ("円柱が Cylinder として増えた",
         ctx.evidence.get("cylinder_name") == "Cylinder", ""),
        ("4種類が各1個ずつ存在する",
         ctx.evidence.get("cube_count") == 1
         and ctx.evidence.get("mesh_names")
         == ["Cube", "Cylinder", "Plane", "Sphere"],
         f"names={ctx.evidence.get('mesh_names')} cubes={ctx.evidence.get('cube_count')}"),
    ]


# BL-10-02 基本形状の寸法調整 --------------------------------------------------

def _bl10_02_solve(ctx):
    cube = ctx.a.add_primitive("cube")
    ctx.a.set_dimensions(cube, (3.0, 2.0, 2.0))
    ctx.note("dims_x3", _dims(cube))
    ctx.a.set_dimensions(cube, (3.0, 1.0, 0.5))
    ctx.note("dims_final", _dims(cube))
    cyl = ctx.a.add_primitive("cylinder", radius=0.5, depth=2.5)
    ctx.note("cyl_dims", _dims(cyl))


def _bl10_02_check(ctx):
    return [
        ("オペレーターパネルで X=3 にできた",
         ctx.evidence.get("dims_x3") == (3.0, 2.0, 2.0),
         f"{ctx.evidence.get('dims_x3')}"),
        ("Nパネルで Y=1・Z=0.5 にできた",
         ctx.evidence.get("dims_final") == (3.0, 1.0, 0.5),
         f"{ctx.evidence.get('dims_final')}"),
        ("円柱の寸法が X/Y=1.0・Z=2.5",
         ctx.evidence.get("cyl_dims") == (1.0, 1.0, 2.5),
         f"{ctx.evidence.get('cyl_dims')}"),
    ]


# BL-10-03 複数形状による構成 --------------------------------------------------

def _bl10_03_solve(ctx):
    body = ctx.a.add_primitive("cylinder", radius=0.6, depth=3.0)
    ctx.note("body_dims", _dims(body))
    nose = ctx.a.add_primitive("cone", radius1=0.6, depth=1.2)
    ctx.a.set_location(nose, (0.0, 0.0, 2.1))
    fin = ctx.a.add_primitive("cube")
    ctx.a.set_dimensions(fin, (0.08, 0.5, 0.8))
    ctx.a.set_location(fin, (0.6, 0.0, -1.1))
    fin2 = ctx.a.duplicate(fin)
    ctx.a.set_location(fin2, (-0.6, 0.0, -1.1))
    ctx.a.view_axis("FRONT")
    ctx.a.view_axis("RIGHT")
    body_lo, body_hi = _bbox(body)
    nose_lo, nose_hi = _bbox(nose)
    ctx.note("nose_contact", nose_lo[2] == body_hi[2])
    ctx.note("nose_tip", nose_hi[2])
    fin_lo, fin_hi = _bbox(fin)
    ctx.note("fin_overlap",
             fin_lo[0] < body_hi[0] and fin_hi[0] > body_lo[0])
    kinds = {o.data.stats() for o in ctx.objects() if o.type == "MESH"}
    ctx.note("primitive_kinds", len(kinds))
    ctx.note("parts", len([o for o in ctx.objects() if o.type == "MESH"]))


def _bl10_03_check(ctx):
    return [
        ("胴体の寸法が直径1.2・高さ3",
         ctx.evidence.get("body_dims") == (1.2, 1.2, 3.0),
         f"{ctx.evidence.get('body_dims')}"),
        ("頭部が胴体の天面に接している",
         ctx.evidence.get("nose_contact") is True, ""),
        ("尾翼が胴体に重なっている",
         ctx.evidence.get("fin_overlap") is True, ""),
        ("3種類以上の Primitive を使った",
         (ctx.evidence.get("primitive_kinds") or 0) >= 3,
         f"{ctx.evidence.get('primitive_kinds')}"),
        ("部品が4つ以上組み合わさっている",
         (ctx.evidence.get("parts") or 0) >= 4, ""),
    ]


# BL-10-04 家の基本ブロックアウト ----------------------------------------------

def _bl10_04_solve(ctx):
    base, body, roof, door = _build_house(ctx)
    ctx.note("base_dims", _dims(base))
    ctx.note("body_dims", _dims(body))
    body_lo, body_hi = _bbox(body)
    base_lo, base_hi = _bbox(base)
    ctx.note("body_on_base", body_lo[2] == base_hi[2])
    # 屋根の正面シルエット：最上部の頂点数（棟ができていれば辺の2点）
    world = roof.world_vertices()
    zmax = max(v[2] for v in world)
    top_verts = [v for v in world if abs(v[2] - zmax) < 1e-6]
    ctx.note("roof_top_verts", len(top_verts))
    ctx.note("roof_above_body", zmax > body_hi[2])
    # 棟は前後方向（Y）の辺で、屋根幅は本体幅（5）より広い
    ctx.note("ridge_along_y",
             len(top_verts) == 2
             and abs(top_verts[0][1] - top_verts[1][1]) > 1.0
             and abs(top_verts[0][0]) < 0.01)
    ctx.note("roof_x_span",
             round(max(v[0] for v in world) - min(v[0] for v in world), 4))
    door_lo, door_hi = _bbox(door)
    ctx.note("door_on_front",
             abs(door_hi[1] - body_lo[1]) < 0.11
             and door_lo[2] >= body_lo[2])
    ctx.a.view_axis("FRONT")


def _bl10_04_check(ctx):
    return [
        ("土台の寸法が 6×5×0.3",
         ctx.evidence.get("base_dims") == (6.0, 5.0, 0.3),
         f"{ctx.evidence.get('base_dims')}"),
        ("本体が土台の上に載っている",
         ctx.evidence.get("body_on_base") is True, ""),
        ("屋根に棟（最上部の辺）ができている",
         ctx.evidence.get("roof_top_verts") == 2,
         f"top_verts={ctx.evidence.get('roof_top_verts')}"),
        ("棟が前後方向（Y）に通っている",
         ctx.evidence.get("ridge_along_y") is True, ""),
        ("屋根幅が本体幅（5）より広い",
         (ctx.evidence.get("roof_x_span") or 0) > 5.0,
         f"{ctx.evidence.get('roof_x_span')}"),
        ("屋根が本体より上にある",
         ctx.evidence.get("roof_above_body") is True, ""),
        ("玄関が本体前面に貼り付いている",
         ctx.evidence.get("door_on_front") is True, ""),
    ]


# BL-10-05 椅子の基本ブロックアウト --------------------------------------------

def _bl10_05_solve(ctx):
    seat, legs, back = _build_chair(ctx)
    ctx.note("seat_dims", _dims(seat))
    ctx.note("leg_positions", sorted(_loc(l) for l in legs))
    seat_lo, seat_hi = _bbox(seat)
    leg_tops = [_bbox(l)[1][2] for l in legs]
    ctx.note("legs_touch_seat",
             all(seat_lo[2] - 1e-6 <= t <= seat_hi[2] + 1e-6
                 for t in leg_tops))
    back_lo, back_hi = _bbox(back)
    ctx.note("back_on_seat",
             abs(back_lo[2] - seat_hi[2]) < 1e-6
             and abs(back_hi[1] - seat_lo[1]) < 0.11)
    ctx.a.view_axis("TOP")
    ctx.a.view_axis("RIGHT")


def _bl10_05_check(ctx):
    positions = ctx.evidence.get("leg_positions") or []
    return [
        ("座面の寸法が 1.2×1.2×0.1",
         ctx.evidence.get("seat_dims") == (1.2, 1.2, 0.1), ""),
        ("脚が4本そろっている", len(positions) == 4,
         f"{positions}"),
        ("脚が四隅に対称配置されている",
         positions == [(-0.5, -0.5, 0.45), (-0.5, 0.5, 0.45),
                       (0.5, -0.5, 0.45), (0.5, 0.5, 0.45)],
         f"{positions}"),
        ("脚が座面に接している",
         ctx.evidence.get("legs_touch_seat") is True, ""),
        ("背もたれが座面後端に立っている",
         ctx.evidence.get("back_on_seat") is True, ""),
    ]


# BL-10-06 テーブルの基本ブロックアウト ----------------------------------------

def _bl10_06_solve(ctx):
    top, legs = _build_table(ctx)
    ctx.note("top_dims", _dims(top))
    ctx.note("top_loc", _loc(top))
    ctx.note("leg_positions", sorted(_loc(l) for l in legs))
    top_lo, top_hi = _bbox(top)
    inside = True
    touch = True
    for leg in legs:
        lo, hi = _bbox(leg)
        if lo[0] < top_lo[0] or hi[0] > top_hi[0] \
                or lo[1] < top_lo[1] or hi[1] > top_hi[1]:
            inside = False
        if abs(hi[2] - top_lo[2]) > 1e-6:
            touch = False
    ctx.note("legs_inside_top", inside)
    ctx.note("legs_touch_top", touch)
    ctx.a.view_axis("TOP")
    ctx.a.view_axis("FRONT")


def _bl10_06_check(ctx):
    positions = ctx.evidence.get("leg_positions") or []
    return [
        ("天板の寸法と位置が数値どおり",
         ctx.evidence.get("top_dims") == (2.4, 1.4, 0.1)
         and ctx.evidence.get("top_loc") == (0.0, 0.0, 1.5), ""),
        ("脚が数値で対称配置されている",
         positions == [(-1.0, -0.5, 0.725), (-1.0, 0.5, 0.725),
                       (1.0, -0.5, 0.725), (1.0, 0.5, 0.725)],
         f"{positions}"),
        ("脚が天板の輪郭内に収まっている",
         ctx.evidence.get("legs_inside_top") is True, ""),
        ("脚が天板に接している",
         ctx.evidence.get("legs_touch_top") is True, ""),
    ]


# BL-10-07 小物のモデリング ----------------------------------------------------

def _bl10_07_solve(ctx):
    cup = ctx.a.add_primitive("cylinder", radius=0.5, depth=1.1)
    ctx.note("cup_dims", _dims(cup))
    mod = ctx.a.add_modifier(cup, "BEVEL")
    ctx.note("faces_before_bevel", ctx.a.evaluated(cup)["faces"])
    ctx.a.set_modifier(cup, mod.name, width=0.06, segments=3)
    ctx.note("bevel_params", (mod.width, mod.segments))
    ctx.note("faces_after_bevel", ctx.a.evaluated(cup)["faces"])
    ctx.a.set_shading("MATERIAL")
    ctx.note("shading", ctx.a.view_space().shading.type)
    saucer = ctx.a.add_primitive("cylinder", radius=0.8, depth=0.08)
    ctx.a.set_location(saucer, (0.0, 0.0, -0.59))
    cup_lo, _cup_hi = _bbox(cup)
    _s_lo, s_hi = _bbox(saucer)
    ctx.note("saucer_contact", abs(s_hi[2] - cup_lo[2]) < 1e-6)
    ctx.note("saucer_wider", _dims(saucer)[0] > _dims(cup)[0])


def _bl10_07_check(ctx):
    return [
        ("コップ本体は半径0.5・深さ1.1",
         ctx.evidence.get("cup_dims") == (1.0, 1.0, 1.1), ""),
        ("ベベルで面が増えた（縁の面取り）",
         ctx.evidence.get("faces_after_bevel") is not None
         and ctx.evidence["faces_after_bevel"]
         > ctx.evidence["faces_before_bevel"],
         f"{ctx.evidence.get('faces_before_bevel')} -> {ctx.evidence.get('faces_after_bevel')}"),
        ("量0.06・セグメント3に設定した",
         ctx.evidence.get("bevel_params") == (0.06, 3), ""),
        ("マテリアルプレビューで確認した",
         ctx.evidence.get("shading") == "MATERIAL", ""),
        ("受け皿がコップの下に接している",
         ctx.evidence.get("saucer_contact") is True
         and ctx.evidence.get("saucer_wider") is True, ""),
    ]


# BL-10-08 オブジェクト整理と仕上げ --------------------------------------------

def _bl10_08_setup(ctx):
    _build_house(ctx)


def _bl10_08_solve(ctx):
    parts = [o for o in ctx.objects()
             if o.type == "MESH" and o.name != "Cube"]
    # 寸法で部品を特定して名前を付ける
    named = {}
    for obj in parts:
        d = _dims(obj)
        if d == (6.0, 5.0, 0.3):
            name = "House_Base"
        elif d == (5.0, 4.0, 2.5):
            name = "House_Body"
        elif d == (0.9, 0.1, 1.8):
            name = "House_Door"
        else:
            name = "House_Roof"
        ctx.a.rename(obj, name)
        named[name] = obj
    ctx.note("names", sorted(named))
    coll = ctx.a.new_collection("House")
    for obj in named.values():
        ctx.a.move_to_collection(obj, coll)
    in_house = sorted(
        o.name for o in ctx.objects()
        if any(c.name == "House" for c in ctx.a.collection_of(o)))
    ctx.note("in_house", in_house)
    body = named["House_Body"]
    ctx.a.select_only(body)
    center_before = body.geometry_center_world()
    ctx.a.set_origin("ORIGIN_GEOMETRY")
    ctx.note("origin_at_center",
             tuple(round(float(v), 4) for v in body.location)
             == tuple(round(float(v), 4) for v in center_before))
    ctx.note("scale_before", tuple(round(float(v), 4)
                                   for v in body.scale))
    dims_before = _dims(body)
    ctx.a.apply_transform(scale=True)
    ctx.note("scale_after", tuple(round(float(v), 4) for v in body.scale))
    ctx.note("dims_unchanged", _dims(body) == dims_before)


def _bl10_08_check(ctx):
    return [
        ("全ての部品に内容の分かる名前が付いた",
         ctx.evidence.get("names") == ["House_Base", "House_Body",
                                       "House_Door", "House_Roof"],
         f"{ctx.evidence.get('names')}"),
        ("部品が House コレクションに収まった",
         ctx.evidence.get("in_house") == ctx.evidence.get("names"), ""),
        ("原点が本体の中心へ移った",
         ctx.evidence.get("origin_at_center") is True, ""),
        ("スケール適用で 1.0 に戻り見た目は不変",
         ctx.evidence.get("scale_after") == (1.0, 1.0, 1.0)
         and ctx.evidence.get("dims_unchanged") is True,
         f"{ctx.evidence.get('scale_before')} -> {ctx.evidence.get('scale_after')}"),
    ]


# BL-10-SUMMARY ----------------------------------------------------------------

def _bl10_summary_solve(ctx):
    top, table_legs = _build_table(ctx, origin=(0.0, 0.0))
    seat, chair_legs, back = _build_chair(ctx, origin=(2.5, 0.0))
    ctx.a.rename(top, "Table_Top")
    for i, leg in enumerate(table_legs, 1):
        ctx.a.rename(leg, f"Table_Leg{i}")
    ctx.a.rename(seat, "Chair_Seat")
    for i, leg in enumerate(chair_legs, 1):
        ctx.a.rename(leg, f"Chair_Leg{i}")
    ctx.a.rename(back, "Chair_Back")
    coll = ctx.a.new_collection("DeskSet")
    parts = [top, seat, back] + table_legs + chair_legs
    for obj in parts:
        ctx.a.move_to_collection(obj, coll)
    ctx.note("names", sorted(o.name for o in parts))
    ctx.note("in_deskset",
             len([o for o in parts
                  if any(c.name == "DeskSet"
                         for c in ctx.a.collection_of(o))]))
    seat_top = _bbox(seat)[1][2]
    table_top = _bbox(top)[1][2]
    back_top = _bbox(back)[1][2]
    ctx.note("height_relation", (round(seat_top, 3), round(table_top, 3),
                                 round(back_top, 3)))
    ctx.a.view_axis("FRONT")
    ctx.a.view_axis("RIGHT")
    ctx.a.orbit(30.0, 15.0)
    path = ctx.path("desk_set.blend")
    ctx.a.save_as(path)
    ctx.note("saved", ctx.bpy.data.is_saved)


def _bl10_summary_check(ctx):
    names = ctx.evidence.get("names") or []
    heights = ctx.evidence.get("height_relation") or (0, 0, 0)
    return [
        ("机と椅子の部品11個がそろった", len(names) == 11,
         f"{names}"),
        ("全ての名前に Table_/Chair_ が付いた",
         all(n.startswith(("Table_", "Chair_")) for n in names), ""),
        ("DeskSet コレクションに収まった",
         ctx.evidence.get("in_deskset") == 11, ""),
        ("座面 < 天板 < 背もたれの高さ関係",
         heights[0] < heights[1] < heights[2], f"{heights}"),
        ("ファイルを保存した", ctx.evidence.get("saved") is True, ""),
    ]


SOLUTIONS = {
    "BL-10-01": Solution(_bl10_01_solve, check=_bl10_01_check),
    "BL-10-02": Solution(_bl10_02_solve, check=_bl10_02_check),
    "BL-10-03": Solution(_bl10_03_solve, check=_bl10_03_check),
    "BL-10-04": Solution(_bl10_04_solve, check=_bl10_04_check),
    "BL-10-05": Solution(_bl10_05_solve, check=_bl10_05_check),
    "BL-10-06": Solution(_bl10_06_solve, check=_bl10_06_check),
    "BL-10-07": Solution(_bl10_07_solve, check=_bl10_07_check),
    "BL-10-08": Solution(_bl10_08_solve, setup=_bl10_08_setup,
                         check=_bl10_08_check),
    "BL-10-SUMMARY": Solution(_bl10_summary_solve,
                              check=_bl10_summary_check),
}
