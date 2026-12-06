"""BL-16（Texture・Shader Node）の解答。"""

import math
import os

from ..harness import Solution


def _cube(ctx):
    return ctx.obj("Cube")


def _material(ctx):
    return _cube(ctx).data.materials[0]


def _tree(ctx):
    return _material(ctx).node_tree


def _bsdf(ctx):
    return _material(ctx).principled()


def _node(ctx, type_):
    return _tree(ctx).find(type_)


def _stats(ctx):
    stats = ctx.a.render_stats()
    return {key: round(float(value), 5) for key, value in stats.items()}


def _setup_material(ctx):
    cube = _cube(ctx)
    ctx.a.new_material(cube, "Material")
    ctx.a.set_shading("MATERIAL")


def _setup_empty_texture(ctx):
    _setup_material(ctx)
    tree = _tree(ctx)
    tex = ctx.a.add_node(tree, "TEX_IMAGE", "Image Texture")
    ctx.a.link_nodes(tree, tex, "Color", _bsdf(ctx), "Base Color")


def _setup_textured(ctx, with_coord=False, with_mapping=False):
    _setup_empty_texture(ctx)
    tree = _tree(ctx)
    tex = _node(ctx, "TEX_IMAGE")
    image = ctx.a.load_image(ctx.path("checker.png"))
    ctx.a.set_texture_image(tex, image)
    if with_coord or with_mapping:
        coord = ctx.a.add_node(tree, "TEX_COORD", "Texture Coordinate")
        if with_mapping:
            mapping = ctx.a.add_node(tree, "MAPPING", "Mapping")
            ctx.a.link_nodes(tree, coord, "UV", mapping, "Vector")
            ctx.a.link_nodes(tree, mapping, "Vector", tex, "Vector")
        else:
            ctx.a.link_nodes(tree, coord, "UV", tex, "Vector")


def _link_from(ctx, node, socket):
    link = _tree(ctx).link_from(node, socket)
    if link is None:
        return None
    return (link.from_node.type, link.from_socket)


def _island_center(ctx, obj, island_id):
    bounds = ctx.a.island_bounds(obj, island_id)
    return ((bounds[0] + bounds[2]) / 2.0, (bounds[1] + bounds[3]) / 2.0)


def _grid(ctx):
    ctx.a.render_still(write_still=False)
    return [list(row) for row in ctx.bpy.context.scene.render_result.pixels]


def _diff_count(grid_a, grid_b):
    count = 0
    for row_a, row_b in zip(grid_a, grid_b):
        for px_a, px_b in zip(row_a, row_b):
            if max(abs(a - b) for a, b in zip(px_a, px_b)) > 0.01:
                count += 1
    return count


# BL-16-01 Textureの基本 ---------------------------------------------------------

def _bl16_01_solve(ctx):
    ctx.a.workspace("Shading")
    tree = _tree(ctx)
    ctx.note("stats_before", _stats(ctx))
    tex = ctx.a.add_node(tree, "TEX_IMAGE", "Image Texture")
    ctx.a.link_nodes(tree, tex, "Color", _bsdf(ctx), "Base Color")
    ctx.note("stats_after", _stats(ctx))
    ctx.note("link", _link_from(ctx, _bsdf(ctx), "Base Color"))
    ctx.note("image_is_none", tex.image is None)


def _bl16_01_check(ctx):
    before = ctx.evidence.get("stats_before") or {}
    after = ctx.evidence.get("stats_after") or {}
    return [
        ("画像テクスチャノードを追加して接続した",
         ctx.evidence.get("link") == ("TEX_IMAGE", "Color")
         and ctx.evidence.get("image_is_none") is True, ""),
        ("画像未読み込みではマゼンタになった（緑成分が大きく下がった）",
         before.get("mean_g", 0) - after.get("mean_g", 0) > 0.1
         and after.get("mean_r", 0) > after.get("mean_g", 0) + 0.1
         and after.get("mean_b", 0) > after.get("mean_g", 0) + 0.1,
         f"before={before} after={after}"),
    ]


# BL-16-02 Image Textureの接続 ---------------------------------------------------

def _bl16_02_solve(ctx):
    tex = _node(ctx, "TEX_IMAGE")
    image = ctx.a.load_image(ctx.path("checker.png"))
    ctx.a.set_texture_image(tex, image)
    ctx.a.set_shading("MATERIAL")
    ctx.note("stats", _stats(ctx))
    layer = ctx.a.uv_layer(_cube(ctx))
    ctx.note("island_count", len(set(layer.face_islands)))
    ctx.note("image_name", image.name)
    ctx.note("image_filepath", image.filepath)


def _bl16_02_check(ctx):
    stats = ctx.evidence.get("stats") or {}
    return [
        ("画像を開いてノードへ設定した",
         str(ctx.evidence.get("image_filepath", "")).endswith("checker.png"),
         ""),
        ("模様が表面に出た",
         stats.get("variance", 0) > 0.001
         and stats.get("mean_r", 0) > stats.get("mean_g", 0)
         and stats.get("mean_b", 0) > stats.get("mean_g", 0),
         f"{stats}"),
        ("面ごとにUVどおり繰り返される",
         ctx.evidence.get("island_count") == 6, ""),
    ]


# BL-16-03 Texture Coordinate ----------------------------------------------------

def _bl16_03_solve(ctx):
    tree = _tree(ctx)
    tex = _node(ctx, "TEX_IMAGE")
    coord = ctx.a.add_node(tree, "TEX_COORD", "Texture Coordinate")
    ctx.note("coord_outputs", sorted(coord.outputs.keys()))
    ctx.a.link_nodes(tree, coord, "UV", tex, "Vector")
    grid_uv = _grid(ctx)
    ctx.note("stats_uv", _stats(ctx))
    ctx.note("link_uv", _link_from(ctx, tex, "Vector"))
    ctx.a.unlink_input(tree, tex, "Vector")
    ctx.a.link_nodes(tree, coord, "Generated", tex, "Vector")
    ctx.note("diff_uv_generated", _diff_count(grid_uv, _grid(ctx)))
    ctx.note("stats_generated", _stats(ctx))
    ctx.note("link_generated", _link_from(ctx, tex, "Vector"))


def _bl16_03_check(ctx):
    uv = ctx.evidence.get("stats_uv") or {}
    gen = ctx.evidence.get("stats_generated") or {}
    return [
        ("テクスチャ座標ノードに複数出力がある",
         {"UV", "Generated", "Object"}
         <= set(ctx.evidence.get("coord_outputs") or []), ""),
        ("UV出力を明示接続した",
         ctx.evidence.get("link_uv") == ("TEX_COORD", "UV"), ""),
        ("生成出力へ差し替えると貼られ方が変わった",
         ctx.evidence.get("link_generated") == ("TEX_COORD", "Generated")
         and ctx.evidence.get("diff_uv_generated", 0) > 10,
         f"diff={ctx.evidence.get('diff_uv_generated')}"),
    ]


# BL-16-04 UVとImage Texture -----------------------------------------------------

def _bl16_04_solve(ctx):
    cube = _cube(ctx)
    ctx.a.workspace("UV Editing")
    ctx.a.enter_edit(cube)
    ctx.a.select_all_elements(cube)
    image = _node(ctx, "TEX_IMAGE").image
    ctx.a.set_uv_background_image(image)
    space = None
    for area in ctx.bpy.context.screen.areas:
        if area.type == "IMAGE_EDITOR":
            space = area.space
    ctx.note("background_image",
             space.uv_image.name if space and space.uv_image else None)
    bounds_before = ctx.a.island_bounds(cube, 0)
    center_before = _island_center(ctx, cube, 0)
    ctx.note("sample_before", tuple(round(v, 3) for v in
                                     image.sample(*center_before)))
    ctx.a.uv_transform_island(cube, 0, delta=(0.2, 0.0))
    bounds_after = ctx.a.island_bounds(cube, 0)
    center_after = _island_center(ctx, cube, 0)
    ctx.note("bounds_before", bounds_before)
    ctx.note("bounds_after", bounds_after)
    ctx.note("sample_after", tuple(round(v, 3) for v in
                                    image.sample(*center_after)))
    ctx.a.undo()
    cube = _cube(ctx)
    ctx.note("bounds_restored", ctx.a.island_bounds(cube, 0))
    ctx.a.exit_edit()


def _bl16_04_check(ctx):
    before = ctx.evidence.get("bounds_before")
    after = ctx.evidence.get("bounds_after")
    restored = ctx.evidence.get("bounds_restored")
    return [
        ("UVエディター背景に画像を表示した",
         ctx.evidence.get("background_image") is not None, ""),
        ("島を動かすと使う画像位置がずれた",
         before is not None and after is not None
         and abs(after[0] - before[0] - 0.2) < 0.01
         and ctx.evidence.get("sample_before")
         != ctx.evidence.get("sample_after"), ""),
        ("Undoで島位置が戻った",
         before is not None and restored is not None
         and abs(restored[0] - before[0]) < 0.01, ""),
    ]


# BL-16-05 Mapping Node ----------------------------------------------------------

def _bl16_05_solve(ctx):
    tree = _tree(ctx)
    tex = _node(ctx, "TEX_IMAGE")
    coord = _node(ctx, "TEX_COORD")
    mapping = ctx.a.add_node(tree, "MAPPING", "Mapping")
    ctx.a.unlink_input(tree, tex, "Vector")
    ctx.a.link_nodes(tree, coord, "UV", mapping, "Vector")
    ctx.a.link_nodes(tree, mapping, "Vector", tex, "Vector")
    grid1 = _grid(ctx)
    ctx.note("stats_scale1", _stats(ctx))
    ctx.a.set_node_input(mapping, "Scale", (3.0, 3.0, 3.0))
    grid3 = _grid(ctx)
    ctx.note("diff_scale", _diff_count(grid1, grid3))
    ctx.note("stats_scale3", _stats(ctx))
    ctx.a.set_node_input(mapping, "Location", (0.25, 0.0, 0.0))
    ctx.a.set_node_input(mapping, "Rotation", (0.0, 0.0, 0.5))
    ctx.note("diff_loc_rot", _diff_count(grid3, _grid(ctx)))
    ctx.note("stats_loc_rot", _stats(ctx))
    ctx.a.set_node_input(mapping, "Location", (0.0, 0.0, 0.0))
    ctx.a.set_node_input(mapping, "Rotation", (0.0, 0.0, 0.0))
    ctx.note("scale", tuple(mapping.inputs["Scale"].default_value))
    ctx.note("location", tuple(mapping.inputs["Location"].default_value))
    ctx.note("rotation", tuple(mapping.inputs["Rotation"].default_value))
    ctx.note("link_tex", _link_from(ctx, tex, "Vector"))
    ctx.note("link_mapping", _link_from(ctx, mapping, "Vector"))


def _bl16_05_check(ctx):
    s1 = ctx.evidence.get("stats_scale1") or {}
    s3 = ctx.evidence.get("stats_scale3") or {}
    slr = ctx.evidence.get("stats_loc_rot") or {}
    return [
        ("座標→マッピング→画像の配線になった",
         ctx.evidence.get("link_tex") == ("MAPPING", "Vector")
         and ctx.evidence.get("link_mapping") == ("TEX_COORD", "UV"), ""),
        ("スケール3で模様の密度が変わった",
         ctx.evidence.get("scale") == (3.0, 3.0, 3.0)
         and ctx.evidence.get("diff_scale", 0) > 10,
         f"diff={ctx.evidence.get('diff_scale')}"),
        ("位置・回転も効き、最後に戻した",
         ctx.evidence.get("diff_loc_rot", 0) > 10
         and ctx.evidence.get("location") == (0.0, 0.0, 0.0)
         and ctx.evidence.get("rotation") == (0.0, 0.0, 0.0), ""),
    ]


# BL-16-06 Textureの見え方調整 ---------------------------------------------------

def _setup_bl16_06(ctx):
    _setup_textured(ctx, with_mapping=True)
    tex = _node(ctx, "TEX_IMAGE")
    ctx.a.set_node_prop(tex, extension="CLIP")


def _bl16_06_solve(ctx):
    tex = _node(ctx, "TEX_IMAGE")
    mapping = _node(ctx, "MAPPING")
    grid_before = _grid(ctx)
    ctx.note("stats_before", _stats(ctx))
    ctx.a.set_node_prop(tex, extension="REPEAT")
    ctx.a.set_node_input(mapping, "Scale", (2.0, 2.0, 2.0))
    ctx.a.set_node_input(mapping, "Rotation",
                         (0.0, 0.0, math.radians(45.0)))
    ctx.note("diff_pixels", _diff_count(grid_before, _grid(ctx)))
    ctx.note("stats_after", _stats(ctx))
    ctx.note("extension", tex.extension)
    ctx.note("scale", tuple(mapping.inputs["Scale"].default_value))
    ctx.note("rotation_z", mapping.inputs["Rotation"].default_value[2])


def _bl16_06_check(ctx):
    before = ctx.evidence.get("stats_before") or {}
    after = ctx.evidence.get("stats_after") or {}
    return [
        ("拡張を繰り返しにした",
         ctx.evidence.get("extension") == "REPEAT", ""),
        ("スケールと回転を調整した",
         ctx.evidence.get("scale") == (2.0, 2.0, 2.0)
         and abs(ctx.evidence.get("rotation_z", 0)
                 - math.radians(45.0)) < 0.01, ""),
        ("見え方が変わった",
         ctx.evidence.get("diff_pixels", 0) > 10,
         f"diff={ctx.evidence.get('diff_pixels')}"),
    ]


# BL-16-07 Normal Mapの基礎 ------------------------------------------------------

def _bl16_07_solve(ctx):
    tree = _tree(ctx)
    normal_tex = ctx.a.add_node(tree, "TEX_IMAGE", "Normal Texture")
    image = ctx.a.load_image(ctx.path("normal.png"))
    ctx.a.set_texture_image(normal_tex, image, colorspace="Non-Color")
    normal_node = ctx.a.add_node(tree, "NORMAL_MAP", "Normal Map")
    ctx.a.link_nodes(tree, normal_tex, "Color", normal_node, "Color")
    ctx.a.link_nodes(tree, normal_node, "Normal", _bsdf(ctx), "Normal")
    ctx.a.set_node_input(normal_node, "Strength", 0.5)
    ctx.note("stats_low", _stats(ctx))
    ctx.a.set_node_input(normal_node, "Strength", 1.5)
    ctx.note("stats_high", _stats(ctx))
    ctx.a.set_node_input(normal_node, "Strength", 1.0)
    ctx.note("colorspace", getattr(image, "colorspace", None))
    ctx.note("strength", normal_node.inputs["Strength"].default_value)
    ctx.note("link_normal", _link_from(ctx, _bsdf(ctx), "Normal"))
    ctx.note("link_color", _link_from(ctx, normal_node, "Color"))


def _bl16_07_check(ctx):
    low = ctx.evidence.get("stats_low") or {}
    high = ctx.evidence.get("stats_high") or {}
    return [
        ("法線画像をNon-Colorで読み込んだ",
         ctx.evidence.get("colorspace") == "Non-Color"
         and ctx.evidence.get("link_color") == ("TEX_IMAGE", "Color"), ""),
        ("法線マップノード経由で法線へ接続した",
         ctx.evidence.get("link_normal") == ("NORMAL_MAP", "Normal"), ""),
        ("強さで効きが変わり、1.0に戻した",
         ctx.evidence.get("strength") == 1.0
         and (abs(low.get("max", 0) - high.get("max", 0)) > 0.001
              or abs(low.get("variance", 0)
                     - high.get("variance", 0)) > 0.001),
         f"low={low} high={high}"),
    ]


# BL-16-08 Image保存・Pack -------------------------------------------------------

def _bl16_08_solve(ctx):
    image = _node(ctx, "TEX_IMAGE").image
    ctx.note("packed_before", image.packed_file is not None)
    ctx.a.workspace("UV Editing")
    ctx.a.pack_image(image)
    ctx.note("packed_after", image.packed_file is not None)
    path = ctx.path("packed.blend")
    ctx.a.save_as(path)
    ctx.note("file_exists", os.path.exists(path))
    ctx.a.open_file(path)
    reopened = None
    for img in ctx.bpy.data.images:
        if img.name == image.name:
            reopened = img
    ctx.note("reopened_packed",
             reopened.packed_file is not None if reopened else False)
    tex = _node(ctx, "TEX_IMAGE")
    ctx.note("reopened_tex_image",
             tex.image.name if tex is not None and tex.image else None)


def _bl16_08_check(ctx):
    return [
        ("外部参照からパック済みへ変わった",
         ctx.evidence.get("packed_before") is False
         and ctx.evidence.get("packed_after") is True, ""),
        ("保存して開き直してもパックが残った",
         ctx.evidence.get("file_exists") is True
         and ctx.evidence.get("reopened_packed") is True
         and ctx.evidence.get("reopened_tex_image") is not None, ""),
    ]


# BL-16-09 Node Treeの整理 -------------------------------------------------------

def _setup_bl16_09(ctx):
    _setup_textured(ctx, with_mapping=True)
    tree = _tree(ctx)
    for node in tree.nodes:
        node.location = ctx.stub.Vec([0.0, 0.0, 0.0])


def _bl16_09_solve(ctx):
    tree = _tree(ctx)
    coord = _node(ctx, "TEX_COORD")
    mapping = _node(ctx, "MAPPING")
    tex = _node(ctx, "TEX_IMAGE")
    bsdf = _bsdf(ctx)
    output = _node(ctx, "OUTPUT_MATERIAL")
    ctx.a.set_node_prop(coord, location=ctx.stub.Vec([-600.0, 0.0, 0.0]))
    ctx.a.set_node_prop(mapping, location=ctx.stub.Vec([-400.0, 0.0, 0.0]))
    ctx.a.set_node_prop(tex, location=ctx.stub.Vec([-200.0, 0.0, 0.0]))
    ctx.a.set_node_prop(bsdf, location=ctx.stub.Vec([0.0, 0.0, 0.0]))
    ctx.a.set_node_prop(output, location=ctx.stub.Vec([200.0, 0.0, 0.0]))
    ctx.a.rename_node(tex, "ベースカラー用画像")
    ctx.a.rename_node(mapping, "座標変換")
    ctx.a.rename_node(coord, "UV座標")
    frame = ctx.a.add_node(tree, "FRAME", "Frame")
    ctx.a.set_node_prop(frame, label="テクスチャ部")
    for node in (coord, mapping, tex):
        ctx.a.set_node_parent(node, frame)
    ctx.note("xs", [float(n.location[0])
                    for n in (coord, mapping, tex, bsdf, output)])
    ctx.note("names", [coord.name, mapping.name, tex.name])
    ctx.note("frame_label", frame.label)
    ctx.note("parents", [n.parent is frame for n in (coord, mapping, tex)])


def _bl16_09_check(ctx):
    xs = ctx.evidence.get("xs") or []
    return [
        ("左から右の流れに整列した",
         len(xs) == 5 and xs == sorted(xs), f"{xs}"),
        ("役割の分かる名前を付けた",
         ctx.evidence.get("names")
         == ["UV座標", "座標変換", "ベースカラー用画像"], ""),
        ("フレームに入れて見出しを付けた",
         ctx.evidence.get("frame_label") == "テクスチャ部"
         and ctx.evidence.get("parents") == [True, True, True], ""),
    ]


# BL-16-SUMMARY ------------------------------------------------------------------

def _bl16_summary_solve(ctx):
    tree = _tree(ctx)
    tex = ctx.a.add_node(tree, "TEX_IMAGE", "ベースカラー用画像")
    image = ctx.a.load_image(ctx.path("checker.png"))
    ctx.a.set_texture_image(tex, image)
    coord = ctx.a.add_node(tree, "TEX_COORD", "UV座標")
    mapping = ctx.a.add_node(tree, "MAPPING", "座標変換")
    ctx.a.link_nodes(tree, coord, "UV", mapping, "Vector")
    ctx.a.link_nodes(tree, mapping, "Vector", tex, "Vector")
    ctx.a.link_nodes(tree, tex, "Color", _bsdf(ctx), "Base Color")
    normal_tex = ctx.a.add_node(tree, "TEX_IMAGE", "法線用画像")
    normal_image = ctx.a.load_image(ctx.path("normal.png"))
    ctx.a.set_texture_image(normal_tex, normal_image,
                            colorspace="Non-Color")
    normal_node = ctx.a.add_node(tree, "NORMAL_MAP", "Normal Map")
    ctx.a.link_nodes(tree, normal_tex, "Color", normal_node, "Color")
    ctx.a.link_nodes(tree, normal_node, "Normal", _bsdf(ctx), "Normal")
    ctx.a.set_node_input(mapping, "Scale", (2.0, 2.0, 2.0))
    ctx.a.set_node_input(mapping, "Rotation", (0.0, 0.0, 0.3))
    ctx.a.set_node_input(normal_node, "Strength", 0.8)
    frame = ctx.a.add_node(tree, "FRAME", "Frame")
    ctx.a.set_node_prop(frame, label="テクスチャ部")
    for node in (coord, mapping, tex, normal_tex, normal_node):
        ctx.a.set_node_parent(node, frame)
    ctx.a.pack_image(image)
    ctx.a.pack_image(normal_image)
    path = ctx.path("bl16_summary.blend")
    ctx.a.save_as(path)
    ctx.note("stats", _stats(ctx))
    ctx.note("file_exists", os.path.exists(path))
    ctx.note("packed", [image.packed_file is not None,
                         normal_image.packed_file is not None])
    ctx.note("links", [_link_from(ctx, _bsdf(ctx), "Base Color"),
                        _link_from(ctx, tex, "Vector"),
                        _link_from(ctx, mapping, "Vector"),
                        _link_from(ctx, _bsdf(ctx), "Normal")])
    ctx.note("normal_colorspace", getattr(normal_image, "colorspace", None))


def _bl16_summary_check(ctx):
    stats = ctx.evidence.get("stats") or {}
    return [
        ("座標→マッピング→画像→ベースカラーが完成した",
         ctx.evidence.get("links")
         == [("TEX_IMAGE", "Color"), ("MAPPING", "Vector"),
             ("TEX_COORD", "UV"), ("NORMAL_MAP", "Normal")], ""),
        ("法線マップをNon-Colorで接続した",
         ctx.evidence.get("normal_colorspace") == "Non-Color", ""),
        ("模様が出て、パックして保存できた",
         stats.get("variance", 0) > 0.001
         and ctx.evidence.get("packed") == [True, True]
         and ctx.evidence.get("file_exists") is True, f"{stats}"),
    ]


SOLUTIONS = {
    "BL-16-01": Solution(_bl16_01_solve, setup=_setup_material,
                         check=_bl16_01_check),
    "BL-16-02": Solution(_bl16_02_solve, setup=_setup_empty_texture,
                         check=_bl16_02_check),
    "BL-16-03": Solution(_bl16_03_solve,
                         setup=lambda ctx: _setup_textured(ctx),
                         check=_bl16_03_check),
    "BL-16-04": Solution(_bl16_04_solve,
                         setup=lambda ctx: _setup_textured(
                             ctx, with_coord=True),
                         check=_bl16_04_check),
    "BL-16-05": Solution(_bl16_05_solve,
                         setup=lambda ctx: _setup_textured(
                             ctx, with_coord=True),
                         check=_bl16_05_check),
    "BL-16-06": Solution(_bl16_06_solve, setup=_setup_bl16_06,
                         check=_bl16_06_check),
    "BL-16-07": Solution(_bl16_07_solve,
                         setup=lambda ctx: _setup_textured(ctx),
                         check=_bl16_07_check),
    "BL-16-08": Solution(_bl16_08_solve,
                         setup=lambda ctx: _setup_textured(ctx),
                         check=_bl16_08_check),
    "BL-16-09": Solution(_bl16_09_solve, setup=_setup_bl16_09,
                         check=_bl16_09_check),
    "BL-16-SUMMARY": Solution(_bl16_summary_solve, setup=_setup_material,
                              check=_bl16_summary_check),
}
