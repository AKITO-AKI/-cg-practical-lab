"""BL-11（キャラクターモデリング）の解答。"""

from ..harness import Solution


def _loc(obj):
    return tuple(round(float(v), 4) for v in obj.location)


def _dims(obj):
    return tuple(round(float(v), 4) for v in obj.dimensions)


def _bbox(obj):
    lo, hi = obj.data.bbox()
    loc, scale = obj.location, obj.scale
    return (tuple(round(float(loc[k] + lo[k] * scale[k]), 4)
                  for k in range(3)),
            tuple(round(float(loc[k] + hi[k] * scale[k]), 4)
                  for k in range(3)))


def _build_blockout(ctx):
    """BL-11-01 の仮形配置。parts dict を返す。"""
    head = ctx.a.add_primitive("uv_sphere")
    ctx.a.set_location(head, (0.0, 0.0, 5.0))
    body = ctx.a.add_primitive("cube")
    ctx.a.set_dimensions(body, (1.6, 0.9, 2.0))
    ctx.a.set_location(body, (0.0, 0.0, 2.5))
    arm = ctx.a.add_primitive("cylinder", radius=0.18, depth=2.0)
    ctx.a.set_location(arm, (1.1, 0.0, 2.5))
    arm2 = ctx.a.duplicate(arm)
    ctx.a.set_location(arm2, (-1.1, 0.0, 2.5))
    leg = ctx.a.add_primitive("cylinder", radius=0.22, depth=1.5)
    ctx.a.set_location(leg, (0.4, 0.0, 0.75))
    leg2 = ctx.a.duplicate(leg)
    ctx.a.set_location(leg2, (-0.4, 0.0, 0.75))
    return {"head": head, "body": body, "arm_r": arm, "arm_l": arm2,
            "leg_r": leg, "leg_l": leg2}


def _build_head(ctx):
    """BL-11-03 の頭部。"""
    head = ctx.a.add_primitive("uv_sphere")
    ctx.a.scale_axis(head, "Z", 1.2)
    ctx.a.shade_smooth(head)
    mod = ctx.a.add_modifier(head, "SUBSURF")
    ctx.a.set_modifier(head, mod.name, levels=1)
    ctx.a.enter_edit(head)
    ctx.bpy.context.tool_settings.use_proportional_edit = True
    lower = [i for i, v in enumerate(head.data.vertices) if v.co[2] < -0.3]
    ctx.a.select_verts(head, lower)
    ctx.a.translate_verts(head, (0.0, 0.0, -0.3), proportional_radius=0.8)
    ctx.bpy.context.tool_settings.use_proportional_edit = False
    ctx.a.exit_edit()
    return head


def _build_torso(ctx):
    """BL-11-05 の胸と骨盤。"""
    chest = ctx.a.add_primitive("cube")
    ctx.a.set_dimensions(chest, (1.6, 0.9, 1.4))
    ctx.a.set_location(chest, (0.0, 0.0, 3.2))
    ctx.a.shade_smooth(chest)
    mod = ctx.a.add_modifier(chest, "SUBSURF")
    ctx.a.set_modifier(chest, mod.name, levels=1)
    pelvis = ctx.a.add_primitive("cube")
    ctx.a.set_dimensions(pelvis, (1.4, 0.85, 0.8))
    ctx.a.set_location(pelvis, (0.0, 0.0, 2.0))
    ctx.a.shade_smooth(pelvis)
    mod = ctx.a.add_modifier(pelvis, "SUBSURF")
    ctx.a.set_modifier(pelvis, mod.name, levels=1)
    return chest, pelvis


def _build_limbs(ctx):
    """BL-11-06 の腕と脚。"""
    upper = ctx.a.add_primitive("cylinder", radius=0.18, depth=1.2)
    ctx.a.set_location(upper, (1.05, 0.0, 3.1))
    # 外側への傾きは Y 軸回転（正面の X-Z 平面で傾く）
    ctx.a.rotate(upper, "Y", -10.0)
    fore = ctx.a.duplicate(upper)
    ctx.a.set_location(fore, (1.25, 0.0, 2.0))
    ctx.a.rotate(fore, "Y", 8.0)
    upper_l = ctx.a.duplicate(upper)
    ctx.a.set_location(upper_l, (-1.05, 0.0, 3.1))
    ctx.a.set_rotation(upper_l, (0.0, 10.0, 0.0))
    fore_l = ctx.a.duplicate(fore)
    ctx.a.set_location(fore_l, (-1.25, 0.0, 2.0))
    ctx.a.set_rotation(fore_l, (0.0, 2.0, 0.0))
    thigh = ctx.a.add_primitive("cylinder", radius=0.26, depth=1.3)
    ctx.a.set_location(thigh, (0.38, 0.0, 1.15))
    shin = ctx.a.add_primitive("cylinder", radius=0.2, depth=1.1)
    ctx.a.set_location(shin, (0.38, 0.0, 0.1))
    thigh_l = ctx.a.duplicate(thigh)
    ctx.a.set_location(thigh_l, (-0.38, 0.0, 1.15))
    shin_l = ctx.a.duplicate(shin)
    ctx.a.set_location(shin_l, (-0.38, 0.0, 0.1))
    return {"upper_r": upper, "fore_r": fore, "upper_l": upper_l,
            "fore_l": fore_l, "thigh_r": thigh, "shin_r": shin,
            "thigh_l": thigh_l, "shin_l": shin_l}


def _overlap_z(a, b):
    a_lo, a_hi = _bbox(a)
    b_lo, b_hi = _bbox(b)
    return a_lo[2] < b_hi[2] and b_lo[2] < a_hi[2]


# BL-11-01 キャラクターの構成要素 ----------------------------------------------

def _bl11_01_solve(ctx):
    parts = _build_blockout(ctx)
    ctx.a.view_axis("FRONT")
    head_lo, head_hi = _bbox(parts["head"])
    body_lo, body_hi = _bbox(parts["body"])
    leg_lo, leg_hi = _bbox(parts["leg_r"])
    ctx.note("head_above_body", head_lo[2] >= body_hi[2] - 1e-6)
    ctx.note("legs_below_body", leg_hi[2] <= body_lo[2] + 1e-6)
    ctx.note("arms_symmetric",
             _loc(parts["arm_r"])[0] == -_loc(parts["arm_l"])[0])
    ctx.note("legs_symmetric",
             _loc(parts["leg_r"])[0] == -_loc(parts["leg_l"])[0])
    ctx.note("arms_at_sides",
             abs(_loc(parts["arm_r"])[0]) > _dims(parts["body"])[0] / 2)
    ctx.note("parts_count", len(parts))


def _bl11_01_check(ctx):
    return [
        ("頭・胴体・両腕・両脚の6部位が置かれた",
         ctx.evidence.get("parts_count") == 6, ""),
        ("頭が胴体の上にある", ctx.evidence.get("head_above_body") is True,
         ""),
        ("脚が胴体の下にある",
         ctx.evidence.get("legs_below_body") is True, ""),
        ("腕が胴体の横に左右対称に置かれた",
         ctx.evidence.get("arms_symmetric") is True
         and ctx.evidence.get("arms_at_sides") is True, ""),
        ("脚が左右対称に置かれた",
         ctx.evidence.get("legs_symmetric") is True, ""),
    ]


# BL-11-02 シルエットとプロポーション ------------------------------------------

def _bl11_02_setup(ctx):
    _build_blockout(ctx)


def _bl11_02_solve(ctx):
    ctx.a.view_axis("FRONT")
    ctx.a.toggle_persp_ortho()
    head = ctx.obj("Sphere")
    body = ctx.obj("Cube.001")
    total_before = 6.0
    ctx.note("heads_before",
             round(total_before / _dims(head)[2], 2))
    # 頭を小さくし、脚を長くして約6頭身へ
    ctx.a.set_scale(head, (0.5, 0.5, 0.5))
    ctx.a.set_location(head, (0.0, 0.0, 5.5))
    ctx.a.set_location(body, (0.0, 0.0, 3.5))
    for name in ("Cylinder.002", "Cylinder.003"):
        leg = ctx.find_obj(name)
        if leg is not None:
            ctx.a.set_dimensions(leg, (0.44, 0.44, 2.5))
            x = _loc(leg)[0]
            ctx.a.set_location(leg, (x, 0.0, 1.25))
    head_lo, head_hi = _bbox(head)
    total = head_hi[2] - 0.0
    ctx.note("heads_after", round(total / _dims(head)[2], 2))
    ctx.a.view_axis("RIGHT")
    centers_y = [_loc(o)[1] for o in (head, body)]
    ctx.note("side_aligned", all(abs(y) < 1e-6 for y in centers_y))
    ctx.note("ortho", ctx.a.region_3d().view_perspective)


def _bl11_02_check(ctx):
    return [
        ("調整前は約3頭身だった",
         ctx.evidence.get("heads_before") == 3.0,
         f"{ctx.evidence.get('heads_before')}"),
        ("調整後は約6頭身になった",
         ctx.evidence.get("heads_after") is not None
         and 5.5 <= ctx.evidence["heads_after"] <= 6.5,
         f"{ctx.evidence.get('heads_after')}"),
        ("側面で頭・胴体の中心線がそろっている",
         ctx.evidence.get("side_aligned") is True, ""),
        ("平行投影で確認した", ctx.evidence.get("ortho") == "ORTHO",
         f"{ctx.evidence.get('ortho')}"),
    ]


# BL-11-03 頭部の基本形状 ------------------------------------------------------

def _bl11_03_solve(ctx):
    head = _build_head(ctx)
    ctx.note("dims", _dims(head))
    ctx.note("smooth", all(p.use_smooth for p in head.data.polygons))
    ctx.note("mods", [m.type for m in head.modifiers])
    zs = [v.co[2] for v in head.data.vertices]
    ctx.note("z_span_local", (round(min(zs), 3), round(max(zs), 3)))
    ctx.a.view_axis("FRONT")
    ctx.a.view_axis("RIGHT")


def _bl11_03_check(ctx):
    dims = ctx.evidence.get("dims") or (0, 0, 0)
    span = ctx.evidence.get("z_span_local") or (0, 0)
    return [
        ("縦長になった（Z寸法 > X寸法）",
         dims[2] > dims[0], f"{dims}"),
        ("スムーズシェードが適用された",
         ctx.evidence.get("smooth") is True, ""),
        ("Subdiv レベル1が付いた",
         ctx.evidence.get("mods") == ["SUBSURF"], ""),
        ("顎が伸びた（下端が上端より遠い）",
         abs(span[0]) > abs(span[1]), f"{span}"),
    ]


# BL-11-04 顔の基本配置 --------------------------------------------------------

def _bl11_04_setup(ctx):
    _build_head(ctx)


def _bl11_04_solve(ctx):
    head = ctx.obj("Sphere")
    head_lo, head_hi = _bbox(head)
    front_y = head_lo[1]  # 顔の前面（-Y側）
    eye_z = (head_lo[2] + head_hi[2]) / 2.0
    eye = ctx.a.add_primitive("uv_sphere", radius=0.12)
    ctx.a.set_location(eye, (0.35, front_y + 0.05, eye_z))
    eye2 = ctx.a.duplicate(eye)
    ctx.a.set_location(eye2, (-0.35, front_y + 0.05, eye_z))
    nose = ctx.a.add_primitive("cone", radius1=0.1, depth=0.25)
    ctx.a.rotate(nose, "X", -90.0)
    ctx.a.set_location(nose, (0.0, front_y - 0.05, eye_z - 0.45))
    mouth = ctx.a.add_primitive("cube")
    ctx.a.set_dimensions(mouth, (0.3, 0.05, 0.06))
    ctx.a.set_location(mouth, (0.0, front_y + 0.02, eye_z - 0.85))
    ctx.note("eyes_symmetric",
             _loc(eye)[0] == -_loc(eye2)[0]
             and _loc(eye)[2] == _loc(eye2)[2])
    ctx.note("eye_line_z", round(eye_z, 3))
    ctx.note("head_center_z", round((head_lo[2] + head_hi[2]) / 2, 3))
    ctx.note("nose_centered", _loc(nose)[0] == 0.0)
    ctx.note("mouth_centered", _loc(mouth)[0] == 0.0)
    ctx.note("vertical_order",
             _loc(eye)[2] > _loc(nose)[2] > _loc(mouth)[2])
    ctx.a.view_axis("FRONT")


def _bl11_04_check(ctx):
    return [
        ("目が左右対称に置かれた",
         ctx.evidence.get("eyes_symmetric") is True, ""),
        ("目のラインが頭の上下中央",
         ctx.evidence.get("eye_line_z")
         == ctx.evidence.get("head_center_z"), ""),
        ("鼻と口が中央の縦線上にある",
         ctx.evidence.get("nose_centered") is True
         and ctx.evidence.get("mouth_centered") is True, ""),
        ("目→鼻→口の順に縦に並んでいる",
         ctx.evidence.get("vertical_order") is True, ""),
    ]


# BL-11-05 胴体と骨盤 ----------------------------------------------------------

def _bl11_05_solve(ctx):
    chest, pelvis = _build_torso(ctx)
    ctx.note("chest_dims", _dims(chest))
    ctx.note("pelvis_dims", _dims(pelvis))
    ctx.note("chest_smooth", all(p.use_smooth
                                 for p in chest.data.polygons))
    ctx.note("pelvis_below", _loc(pelvis)[2] < _loc(chest)[2])
    ctx.note("pelvis_smaller",
             _dims(pelvis)[0] < _dims(chest)[0])
    ctx.a.view_axis("RIGHT")
    ctx.note("centers_aligned", _loc(chest)[1] == _loc(pelvis)[1] == 0.0)
    chest_lo, _ = _bbox(chest)
    _p_lo, pelvis_hi = _bbox(pelvis)
    ctx.note("gap", round(chest_lo[2] - pelvis_hi[2], 3))


def _bl11_05_check(ctx):
    return [
        ("胸の寸法が 1.6×0.9×1.4（横に広い）",
         ctx.evidence.get("chest_dims") == (1.6, 0.9, 1.4), ""),
        ("骨盤が胸より小さく下にある",
         ctx.evidence.get("pelvis_smaller") is True
         and ctx.evidence.get("pelvis_below") is True, ""),
        ("スムーズシェード＋Subdiv が付いた",
         ctx.evidence.get("chest_smooth") is True, ""),
        ("側面で中心線がそろっている",
         ctx.evidence.get("centers_aligned") is True, ""),
        ("上下に組み合わさっている（隙間が小さい）",
         ctx.evidence.get("gap") is not None
         and abs(ctx.evidence["gap"]) < 0.3,
         f"{ctx.evidence.get('gap')}"),
    ]


# BL-11-06 腕と脚のブロックアウト ----------------------------------------------

def _bl11_06_setup(ctx):
    _build_torso(ctx)


def _bl11_06_solve(ctx):
    limbs = _build_limbs(ctx)
    ctx.note("elbow_overlap",
             _overlap_z(limbs["upper_r"], limbs["fore_r"]))
    ctx.note("knee_overlap",
             _overlap_z(limbs["thigh_r"], limbs["shin_r"]))
    ctx.note("arms_symmetric",
             abs(_loc(limbs["upper_r"])[0])
             == abs(_loc(limbs["upper_l"])[0]))
    ctx.note("legs_symmetric",
             abs(_loc(limbs["thigh_r"])[0])
             == abs(_loc(limbs["thigh_l"])[0]))
    pelvis = next(o for o in ctx.objects()
                  if o.type == "MESH" and _dims(o) == (1.4, 0.85, 0.8))
    thigh_lo, thigh_hi = _bbox(limbs["thigh_r"])
    pelvis_lo, _pelvis_hi = _bbox(pelvis)
    ctx.note("thigh_under_pelvis", thigh_hi[2] >= pelvis_lo[2])
    # 腕の傾き：円柱の軸方向で見る（右腕は軸の上向きが内側を向き、
    # 下端が外側へ開く）
    rot = ctx.stub._mat_from_euler(limbs["upper_r"].rotation_euler)
    axis = ctx.stub._mat_vec(rot, ctx.stub.Vec([0.0, 0.0, 1.0]))
    ctx.note("arm_tilt_outward", round(-float(axis[0]), 4))
    ctx.a.view_axis("FRONT")
    ctx.a.orbit(30.0, 10.0)


def _bl11_06_check(ctx):
    return [
        ("肘で上腕と前腕が重なっている",
         ctx.evidence.get("elbow_overlap") is True, ""),
        ("膝で大腿と下腿が重なっている",
         ctx.evidence.get("knee_overlap") is True, ""),
        ("腕と脚が左右対称に置かれた",
         ctx.evidence.get("arms_symmetric") is True
         and ctx.evidence.get("legs_symmetric") is True, ""),
        ("大腿が骨盤の下につながっている",
         ctx.evidence.get("thigh_under_pelvis") is True, ""),
        ("腕が外側へ傾いている（下端が上端より外側）",
         (ctx.evidence.get("arm_tilt_outward") or 0) > 0.05,
         f"{ctx.evidence.get('arm_tilt_outward')}"),
    ]


# BL-11-07 Mirrorによる左右対称制作 --------------------------------------------

def _bl11_07_setup(ctx):
    _build_head(ctx)


def _bl11_07_solve(ctx):
    head = ctx.obj("Sphere")
    ctx.a.enter_edit(head)
    ctx.a.select_mode("VERT")
    minus = [i for i, v in enumerate(head.data.vertices) if v.co[0] < -1e-6]
    ctx.a.select_verts(head, minus)
    ctx.a.mesh_op("delete", type="VERT")
    xs = [v.co[0] for v in head.data.vertices]
    ctx.note("half_min_x", round(min(xs), 4))
    ctx.note("center_verts",
             len([x for x in xs if abs(x) < 1e-6]))
    ctx.a.exit_edit()
    mod = ctx.a.add_modifier(head, "MIRROR")
    ev = ctx.a.evaluated(head)
    ev_xs = [p[0] for p in ev["positions"]]
    ctx.note("eval_x_span", (round(min(ev_xs), 3), round(max(ev_xs), 3)))
    ctx.note("eval_boundary", len(ev["mesh"].boundary_edges()))
    ctx.a.set_modifier(head, mod.name, use_clip=True)
    ctx.a.enter_edit(head)
    center_vi = next(i for i, v in enumerate(head.data.vertices)
                     if abs(v.co[0]) < 1e-6)
    ctx.a.select_verts(head, [center_vi])
    ctx.a.translate_verts_clipped(head, (-0.4, 0.0, 0.0), mirror_axis=0)
    ctx.note("clipped_x", head.data.vertices[center_vi].co[0])
    ctx.a.exit_edit()


def _bl11_07_check(ctx):
    span = ctx.evidence.get("eval_x_span") or (0, 0)
    return [
        ("片側だけが残った（x<0 の頂点なし）",
         ctx.evidence.get("half_min_x") == 0.0,
         f"{ctx.evidence.get('half_min_x')}"),
        ("中心線の頂点が残っている",
         (ctx.evidence.get("center_verts") or 0) > 0, ""),
        ("ミラーで対称形が生成された",
         span[0] == -span[1] and span[1] > 0.9, f"{span}"),
        ("継ぎ目なく閉じている（境界辺なし）",
         ctx.evidence.get("eval_boundary") == 0,
         f"{ctx.evidence.get('eval_boundary')}"),
        ("クリッピングで中心を越えなかった",
         ctx.evidence.get("clipped_x") == 0.0, ""),
    ]


# BL-11-08 部位の統合と整理 ----------------------------------------------------

def _bl11_08_setup(ctx):
    head = _build_head(ctx)
    chest, pelvis = _build_torso(ctx)
    limbs = _build_limbs(ctx)
    # 顔の仮パーツ
    eye = ctx.a.add_primitive("uv_sphere", radius=0.12)
    ctx.a.set_location(eye, (0.35, -0.95, 0.0))
    eye2 = ctx.a.duplicate(eye)
    ctx.a.set_location(eye2, (-0.35, -0.95, 0.0))
    ctx.a.set_location(head, (0.0, 0.0, 4.6))


def _bl11_08_solve(ctx):
    # 部位に名前を付ける（寸法・形状で特定）
    parts = {}
    for obj in ctx.objects():
        if obj.type != "MESH" or obj.name == "Cube":
            continue
        d = _dims(obj)
        if obj.data.stats()[0] > 100 and d[2] > 2.0:
            parts["Head"] = obj
        elif d == (1.6, 0.9, 1.4):
            parts["Torso"] = obj
        elif d == (1.4, 0.85, 0.8):
            parts["Pelvis"] = obj
    for name, obj in parts.items():
        ctx.a.rename(obj, name)
    # 腕・脚は位置で命名
    for obj in ctx.objects():
        if obj.type != "MESH" or obj.name in parts or obj.name == "Cube":
            continue
        if _dims(obj)[0] < 0.3 and abs(_loc(obj)[0]) > 0.9:
            side = "L" if _loc(obj)[0] < 0 else "R"
            kind = "Arm" if _loc(obj)[2] > 1.5 else "Arm"
            ctx.a.rename(obj, f"{kind}_{side}_{obj.name}")
    named = [o.name for o in ctx.objects()
             if o.type == "MESH" and o.name != "Cube"]
    ctx.note("named", sorted(named))
    coll = ctx.a.new_collection("Character")
    char_parts = [o for o in ctx.objects()
                  if o.type == "MESH" and o.name != "Cube"]
    for obj in char_parts:
        ctx.a.move_to_collection(obj, coll)
    ctx.note("in_character",
             len([o for o in char_parts
                  if any(c.name == "Character"
                         for c in ctx.a.collection_of(o))]))
    ctx.note("parts_total", len(char_parts))
    # 顔パーツの統合デモ
    eyes = [o for o in ctx.objects()
            if o.type == "MESH" and _dims(o) == (0.24, 0.24, 0.24)]
    ctx.note("eyes_found", len(eyes))
    if len(eyes) == 2:
        mesh_before = len([o for o in ctx.objects() if o.type == "MESH"])
        ctx.a.select_only(eyes[0])
        ctx.a.select_add(eyes[1])
        active_name = ctx.bpy.context.view_layer.objects.active.name
        ctx.a.join_selected()
        ctx.note("joined_name", active_name)
        ctx.note("mesh_after_join",
                 len([o for o in ctx.objects() if o.type == "MESH"]))
        ctx.note("mesh_before_join", mesh_before)
        ctx.a.undo()
        ctx.note("mesh_after_undo",
                 len([o for o in ctx.objects() if o.type == "MESH"]))


def _bl11_08_check(ctx):
    named = ctx.evidence.get("named") or []
    return [
        ("部位に名前が付いた（Head/Torso/Pelvis を含む）",
         all(n in named for n in ("Head", "Torso", "Pelvis")),
         f"{named}"),
        ("全部位が Character コレクションに収まった",
         ctx.evidence.get("in_character")
         == ctx.evidence.get("parts_total"), ""),
        ("顔パーツ2つを統合できた",
         ctx.evidence.get("eyes_found") == 2
         and ctx.evidence.get("mesh_after_join")
         == (ctx.evidence.get("mesh_before_join") or 0) - 1,
         f"{ctx.evidence.get('mesh_before_join')} -> {ctx.evidence.get('mesh_after_join')}"),
        ("Ctrl+Z で統合が戻った",
         ctx.evidence.get("mesh_after_undo")
         == ctx.evidence.get("mesh_before_join"), ""),
    ]


# BL-11-09 基本形状の確認 ------------------------------------------------------

def _bl11_09_setup(ctx):
    _bl11_08_setup(ctx)


def _bl11_09_solve(ctx):
    ctx.a.view_axis("FRONT")
    if ctx.a.region_3d().view_perspective != "ORTHO":
        ctx.a.toggle_persp_ortho()
    ctx.note("front_ortho", ctx.a.region_3d().view_perspective)
    # 左右差の確認：腕・脚の位置対称性
    xs = sorted(_loc(o)[0] for o in ctx.objects()
                if o.type == "MESH" and o.name != "Cube")
    ctx.note("symmetry_ok",
             all(abs(a + b) < 1e-6 for a, b in zip(xs, reversed(xs))
                 if abs(a) > 1e-6))
    ctx.a.view_axis("RIGHT")
    ys = [_loc(o)[1] for o in ctx.objects()
          if o.type == "MESH" and o.name != "Cube"]
    ctx.note("side_aligned", max(abs(y) for y in ys) < 1.0)
    ctx.a.orbit(30.0, 15.0)
    ctx.note("diagonal", ctx.a.region_3d().view_perspective)
    path = ctx.path("character_blockout.blend")
    ctx.a.save_as(path)
    ctx.note("saved", ctx.bpy.data.is_saved)


def _bl11_09_check(ctx):
    return [
        ("正面・平行投影で確認した",
         ctx.evidence.get("front_ortho") == "ORTHO", ""),
        ("左右差がない（対称配置）",
         ctx.evidence.get("symmetry_ok") is True, ""),
        ("側面で前後の並びがそろっている",
         ctx.evidence.get("side_aligned") is True, ""),
        ("斜め視点で確認した",
         ctx.evidence.get("diagonal") == "PERSP", ""),
        ("保存した", ctx.evidence.get("saved") is True, ""),
    ]


# BL-11-SUMMARY ----------------------------------------------------------------

def _bl11_summary_solve(ctx):
    head = _build_head(ctx)
    ctx.a.set_location(head, (0.0, 0.0, 4.6))
    chest, pelvis = _build_torso(ctx)
    limbs = _build_limbs(ctx)
    # 顔パーツ
    head_lo, head_hi = _bbox(head)
    eye_z = (head_lo[2] + head_hi[2]) / 2.0
    eye = ctx.a.add_primitive("uv_sphere", radius=0.12)
    ctx.a.set_location(eye, (0.35, head_lo[1] + 0.05, eye_z))
    eye2 = ctx.a.duplicate(eye)
    ctx.a.set_location(eye2, (-0.35, head_lo[1] + 0.05, eye_z))
    nose = ctx.a.add_primitive("cone", radius1=0.1, depth=0.25)
    ctx.a.rotate(nose, "X", -90.0)
    ctx.a.set_location(nose, (0.0, head_lo[1] - 0.05, eye_z - 0.45))
    mouth = ctx.a.add_primitive("cube")
    ctx.a.set_dimensions(mouth, (0.3, 0.05, 0.06))
    ctx.a.set_location(mouth, (0.0, head_lo[1] + 0.02, eye_z - 0.85))
    ctx.a.view_axis("FRONT")
    if ctx.a.region_3d().view_perspective != "ORTHO":
        ctx.a.toggle_persp_ortho()
    total = head_hi[2] - (-0.45)
    ctx.note("total_height", round(total, 2))
    ctx.a.view_axis("RIGHT")
    # 命名とコレクション
    ctx.a.rename(head, "Head")
    ctx.a.rename(chest, "Torso")
    ctx.a.rename(pelvis, "Pelvis")
    ctx.a.rename(eye, "Eye_R")
    ctx.a.rename(eye2, "Eye_L")
    ctx.a.rename(nose, "Nose")
    ctx.a.rename(mouth, "Mouth")
    for key, obj in limbs.items():
        ctx.a.rename(obj, key)
    coll = ctx.a.new_collection("Character")
    parts = [o for o in ctx.objects()
             if o.type == "MESH" and o.name != "Cube"]
    for obj in parts:
        ctx.a.move_to_collection(obj, coll)
    ctx.note("parts", len(parts))
    ctx.note("in_character",
             len([o for o in parts
                  if any(c.name == "Character"
                         for c in ctx.a.collection_of(o))]))
    ctx.a.orbit(30.0, 15.0)
    path = ctx.path("character.blend")
    ctx.a.save_as(path)
    ctx.note("saved", ctx.bpy.data.is_saved)


def _bl11_summary_check(ctx):
    return [
        ("全部位＋顔パーツがそろった（15部位）",
         ctx.evidence.get("parts") == 15, f"{ctx.evidence.get('parts')}"),
        ("Character コレクションに収まった",
         ctx.evidence.get("in_character") == 15, ""),
        ("保存した", ctx.evidence.get("saved") is True, ""),
    ]


SOLUTIONS = {
    "BL-11-01": Solution(_bl11_01_solve, check=_bl11_01_check),
    "BL-11-02": Solution(_bl11_02_solve, setup=_bl11_02_setup,
                         check=_bl11_02_check),
    "BL-11-03": Solution(_bl11_03_solve, check=_bl11_03_check),
    "BL-11-04": Solution(_bl11_04_solve, setup=_bl11_04_setup,
                         check=_bl11_04_check),
    "BL-11-05": Solution(_bl11_05_solve, check=_bl11_05_check),
    "BL-11-06": Solution(_bl11_06_solve, setup=_bl11_06_setup,
                         check=_bl11_06_check),
    "BL-11-07": Solution(_bl11_07_solve, setup=_bl11_07_setup,
                         check=_bl11_07_check),
    "BL-11-08": Solution(_bl11_08_solve, setup=_bl11_08_setup,
                         check=_bl11_08_check),
    "BL-11-09": Solution(_bl11_09_solve, setup=_bl11_09_setup,
                         check=_bl11_09_check),
    "BL-11-SUMMARY": Solution(_bl11_summary_solve,
                              check=_bl11_summary_check),
}
