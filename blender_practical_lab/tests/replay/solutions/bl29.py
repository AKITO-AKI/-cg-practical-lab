"""BL-29（Geometry Nodes応用）の解答。"""

from ..harness import Solution


def _cube(ctx):
    return ctx.obj("Cube")


def _setup_gn(ctx):
    cube = _cube(ctx)
    mod, tree = ctx.a.add_gn_modifier(cube)
    return mod, tree


def _tree(ctx):
    return ctx.a.gn_tree(_cube(ctx))


def _gi(ctx):
    return _tree(ctx).find("GROUP_INPUT")


def _go(ctx):
    return _tree(ctx).find("GROUP_OUTPUT")


def _eval(ctx):
    result = ctx.a.evaluated(_cube(ctx))
    bbox = result["bbox"]
    scales = []
    for scale in result.get("instance_scales") or []:
        if scale is not None:
            scales.append(tuple(round(float(v), 3) for v in scale))
    return {
        "verts": result["verts"],
        "faces": result["faces"],
        "instances": result["instances"],
        "bbox_min": tuple(round(float(v), 4) for v in bbox[0]),
        "bbox_max": tuple(round(float(v), 4) for v in bbox[1]),
        "scales": scales,
    }


def _to_output(ctx, node, socket="Mesh"):
    tree = _tree(ctx)
    ctx.a.unlink_input(tree, _go(ctx), "Geometry")
    ctx.a.link_nodes(tree, node, socket, _go(ctx), "Geometry")


def _make_scatter(ctx, density=5.0, radius=0.05, subdivisions=1):
    tree = _tree(ctx)
    grid = ctx.a.add_node(tree, "MESH_GRID", "Grid")
    ctx.a.set_node_input(grid, "Size X", 2.0)
    ctx.a.set_node_input(grid, "Size Y", 2.0)
    ctx.a.set_node_input(grid, "Vertices X", 11)
    ctx.a.set_node_input(grid, "Vertices Y", 11)
    distribute = ctx.a.add_node(tree, "DISTRIBUTE_POINTS_ON_FACES",
                                "Distribute Points on Faces")
    ctx.a.set_node_input(distribute, "Density", density)
    ctx.a.set_node_input(distribute, "Seed", 0)
    ico = ctx.a.add_node(tree, "MESH_ICO_SPHERE", "Ico Sphere")
    ctx.a.set_node_input(ico, "Subdivisions", subdivisions)
    ctx.a.set_node_input(ico, "Radius", radius)
    instance = ctx.a.add_node(tree, "INSTANCE_ON_POINTS",
                              "Instance on Points")
    ctx.a.link_nodes(tree, grid, "Mesh", distribute, "Mesh")
    ctx.a.link_nodes(tree, distribute, "Points", instance, "Points")
    ctx.a.link_nodes(tree, ico, "Mesh", instance, "Instance")
    _to_output(ctx, instance, "Instances")
    return grid, distribute, ico, instance


# BL-29-01 プリミティブ生成 -------------------------------------------------------

def _bl29_01_solve(ctx):
    tree = _tree(ctx)
    grid = ctx.a.add_node(tree, "MESH_GRID", "Grid")
    ctx.a.set_node_input(grid, "Vertices X", 8)
    ctx.a.set_node_input(grid, "Vertices Y", 8)
    _to_output(ctx, grid, "Mesh")
    ctx.note("eval_grid", _eval(ctx))
    sphere = ctx.a.add_node(tree, "MESH_UV_SPHERE", "UV Sphere")
    ctx.a.set_node_input(sphere, "Segments", 32)
    ctx.a.set_node_input(sphere, "Rings", 16)
    ctx.a.set_node_input(sphere, "Radius", 1.0)
    _to_output(ctx, sphere, "Mesh")
    ctx.note("eval_sphere", _eval(ctx))
    _to_output(ctx, grid, "Mesh")
    ctx.note("eval_back", _eval(ctx))


def _bl29_01_check(ctx):
    grid = ctx.evidence.get("eval_grid") or {}
    sphere = ctx.evidence.get("eval_sphere") or {}
    back = ctx.evidence.get("eval_back") or {}
    return [
        ("Grid生成で8×8頂点になった",
         grid.get("verts") == 64 and grid.get("faces") == 49, ""),
        ("UV球へ差し替えると球になった",
         sphere.get("verts") == 482 and sphere.get("faces") == 512, ""),
        ("Gridへ戻せた", back.get("verts") == 64, ""),
    ]


# BL-29-02 カーブからチューブ -----------------------------------------------------

def _bl29_02_solve(ctx):
    tree = _tree(ctx)
    segment = ctx.a.add_node(tree, "CURVE_BEZIER_SEGMENT",
                             "Bezier Segment")
    ctx.a.set_node_input(segment, "Start", (0.0, 0.0, 0.0))
    ctx.a.set_node_input(segment, "End", (2.0, 0.0, 0.0))
    circle = ctx.a.add_node(tree, "CURVE_CIRCLE", "Curve Circle")
    ctx.a.set_node_input(circle, "Radius", 0.1)
    to_mesh = ctx.a.add_node(tree, "CURVE_TO_MESH", "Curve to Mesh")
    ctx.a.link_nodes(tree, segment, "Curve", to_mesh, "Curve")
    ctx.a.link_nodes(tree, circle, "Curve", to_mesh, "Profile Curve")
    _to_output(ctx, to_mesh, "Mesh")
    ctx.note("eval", _eval(ctx))
    ctx.note("radius", circle.inputs["Radius"].default_value)


def _bl29_02_check(ctx):
    ev = ctx.evidence.get("eval") or {}
    return [
        ("Curve to Meshでチューブができた",
         ev.get("verts", 0) > 0 and ev.get("faces", 0) > 0
         and ctx.evidence.get("radius") == 0.1, f"{ev}"),
        ("長さ2mの管になった",
         (ev.get("bbox_max") or (0,))[0] >= 1.9, ""),
    ]


# BL-29-03 Instanceの概念 ---------------------------------------------------------

def _bl29_03_solve(ctx):
    _grid, _dist, _ico, instance = _make_scatter(ctx)
    ctx.note("eval_instances", _eval(ctx))
    tree = _tree(ctx)
    realize = ctx.a.add_node(tree, "REALIZE_INSTANCES",
                             "Realize Instances")
    ctx.a.link_nodes(tree, instance, "Instances", realize, "Geometry")
    _to_output(ctx, realize, "Geometry")
    ctx.note("eval_realized", _eval(ctx))


def _bl29_03_check(ctx):
    inst = ctx.evidence.get("eval_instances") or {}
    real = ctx.evidence.get("eval_realized") or {}
    return [
        ("インスタンスとして複数配置された",
         inst.get("instances", 0) > 1, f"{inst}"),
        ("Realizeで実ジオメトリ化して頂点が増えた",
         real.get("verts", 0) > inst.get("verts", 0)
         and real.get("faces", 0) > 0, f"{real}"),
    ]


# BL-29-04 Distribute Points ------------------------------------------------------

def _bl29_04_solve(ctx):
    tree = _tree(ctx)
    grid = ctx.a.add_node(tree, "MESH_GRID", "Grid")
    ctx.a.set_node_input(grid, "Size X", 2.0)
    ctx.a.set_node_input(grid, "Size Y", 2.0)
    distribute = ctx.a.add_node(tree, "DISTRIBUTE_POINTS_ON_FACES",
                                "Distribute Points on Faces")
    ctx.a.link_nodes(tree, grid, "Mesh", distribute, "Mesh")
    _to_output(ctx, distribute, "Points")
    ctx.a.set_node_input(distribute, "Density", 1.0)
    ctx.a.set_node_input(distribute, "Seed", 0)
    ctx.note("count_1", _eval(ctx)["instances"])
    positions_seed0 = [tuple(round(float(v), 3) for v in p)
                       for p in ctx.a.evaluated(_cube(ctx))["positions"]]
    ctx.a.set_node_input(distribute, "Density", 10.0)
    ctx.note("count_10", _eval(ctx)["instances"])
    ctx.a.set_node_input(distribute, "Seed", 7)
    positions_seed7 = [tuple(round(float(v), 3) for v in p)
                       for p in ctx.a.evaluated(_cube(ctx))["positions"]]
    ctx.note("seed_changed_positions", positions_seed0 != positions_seed7)
    ctx.a.set_node_input(distribute, "Density", 5.0)
    ctx.note("count_5", _eval(ctx)["instances"])
    ctx.note("density", distribute.inputs["Density"].default_value)


def _bl29_04_check(ctx):
    return [
        ("密度1→10で点が増えた",
         ctx.evidence.get("count_10", 0) > ctx.evidence.get("count_1", 99)
         and ctx.evidence.get("count_1") == 4
         and ctx.evidence.get("count_10") == 40, ""),
        ("シードで配置が変わった",
         ctx.evidence.get("seed_changed_positions") is True, ""),
        ("最終密度を5にした",
         ctx.evidence.get("density") == 5.0
         and ctx.evidence.get("count_5") == 20, ""),
    ]


# BL-29-05 Instance on Points -----------------------------------------------------

def _bl29_05_solve(ctx):
    _grid, distribute, ico, _instance = _make_scatter(ctx)
    ctx.note("eval_base", _eval(ctx))
    ctx.a.set_node_input(distribute, "Density", 10.0)
    ctx.note("eval_dense", _eval(ctx))
    ctx.a.set_node_input(ico, "Radius", 0.1)
    ctx.note("radius", ico.inputs["Radius"].default_value)
    ctx.note("subdivisions", ico.inputs["Subdivisions"].default_value)


def _bl29_05_check(ctx):
    base = ctx.evidence.get("eval_base") or {}
    dense = ctx.evidence.get("eval_dense") or {}
    return [
        ("ICO球が点の数だけ配置された",
         base.get("instances") == 20, f"{base}"),
        ("密度を上げるとインスタンスが増えた",
         dense.get("instances") == 40, ""),
        ("ICO球の半径を設定した",
         ctx.evidence.get("radius") == 0.1
         and ctx.evidence.get("subdivisions") == 1, ""),
    ]


# BL-29-06 Random Value -----------------------------------------------------------

def _bl29_06_solve(ctx):
    tree = _tree(ctx)
    _grid, distribute, _ico, instance = _make_scatter(ctx)
    random_vec = ctx.a.add_node(tree, "RANDOM_VALUE", "Random Value")
    ctx.a.set_node_prop(random_vec, data_type="VECTOR")
    ctx.a.set_node_input(random_vec, "Min", (0.5, 0.5, 0.5))
    ctx.a.set_node_input(random_vec, "Max", (1.8, 1.8, 1.8))
    ctx.a.set_node_input(random_vec, "Seed", 0)
    ctx.a.link_nodes(tree, random_vec, "Value", instance, "Scale")
    ctx.note("eval_seed0", _eval(ctx))
    ctx.a.set_node_input(random_vec, "Seed", 7)
    ctx.note("eval_seed7", _eval(ctx))
    random_bool = ctx.a.add_node(tree, "RANDOM_VALUE",
                                 "Random Value.001")
    ctx.a.set_node_prop(random_bool, data_type="BOOLEAN")
    ctx.a.set_node_input(random_bool, "Probability", 0.5)
    ctx.a.link_nodes(tree, random_bool, "Value", instance, "Selection")
    ctx.note("eval_selected", _eval(ctx))
    ctx.note("bool_type", random_bool.data_type)


def _bl29_06_check(ctx):
    seed0 = ctx.evidence.get("eval_seed0") or {}
    seed7 = ctx.evidence.get("eval_seed7") or {}
    selected = ctx.evidence.get("eval_selected") or {}
    scales = seed0.get("scales") or []
    return [
        ("ランダムスケールが0.5〜1.8の範囲でばらついた",
         len(scales) == 20 and len(set(scales)) > 1
         and all(0.5 <= s[0] <= 1.8 for s in scales), f"{scales[:3]}"),
        ("シード変更でばらつきが変わった",
         seed0.get("scales") != seed7.get("scales"), ""),
        ("Booleanランダムで選択が間引かれた",
         ctx.evidence.get("bool_type") == "BOOLEAN"
         and 0 < selected.get("instances", 99) < 20, f"{selected}"),
    ]


# BL-29-07 Mesh Line --------------------------------------------------------------

def _bl29_07_solve(ctx):
    tree = _tree(ctx)
    line = ctx.a.add_node(tree, "MESH_LINE", "Mesh Line")
    ctx.a.set_node_input(line, "Count", 8)
    ctx.a.set_node_input(line, "Offset", (0.5, 0.0, 0.0))
    pillar = ctx.a.add_node(tree, "MESH_CUBE", "Cube")
    ctx.a.set_node_input(pillar, "Size", (0.08, 0.08, 1.0))
    instance = ctx.a.add_node(tree, "INSTANCE_ON_POINTS",
                              "Instance on Points")
    ctx.a.link_nodes(tree, line, "Mesh", instance, "Points")
    ctx.a.link_nodes(tree, pillar, "Mesh", instance, "Instance")
    _to_output(ctx, instance, "Instances")
    ctx.note("eval_8", _eval(ctx))
    ctx.a.set_node_input(line, "Count", 12)
    ctx.note("eval_12", _eval(ctx))
    ctx.note("size", tuple(pillar.inputs["Size"].default_value))


def _bl29_07_check(ctx):
    e8 = ctx.evidence.get("eval_8") or {}
    e12 = ctx.evidence.get("eval_12") or {}
    return [
        ("柱が8本並んだ",
         e8.get("instances") == 8
         and (e8.get("bbox_max") or (0,))[0] == 3.5, ""),
        ("Count12で12本へ増えた",
         e12.get("instances") == 12
         and (e12.get("bbox_max") or (0,))[0] == 5.5, ""),
        ("柱サイズを設定した",
         ctx.evidence.get("size") == (0.08, 0.08, 1.0), ""),
    ]


# BL-29-08 パラメータ公開 ---------------------------------------------------------

def _bl29_08_solve(ctx):
    tree = _tree(ctx)
    line = ctx.a.add_node(tree, "MESH_LINE", "Mesh Line")
    pillar = ctx.a.add_node(tree, "MESH_CUBE", "Cube")
    ctx.a.set_node_input(pillar, "Size", (0.08, 0.08, 1.0))
    instance = ctx.a.add_node(tree, "INSTANCE_ON_POINTS",
                              "Instance on Points")
    ctx.a.link_nodes(tree, line, "Mesh", instance, "Points")
    ctx.a.link_nodes(tree, pillar, "Mesh", instance, "Instance")
    _to_output(ctx, instance, "Instances")
    ctx.a.expose_gn_input(tree, line, "Count", name="柱の数", default=12,
                          value_range=(2, 32))
    ctx.a.expose_gn_input(tree, line, "Offset", name="間隔",
                          default=(0.5, 0.0, 0.0))
    ctx.note("group_inputs",
             [(entry["name"], entry["default"], entry["min"],
               entry["max"]) for entry in tree.group_inputs])
    ctx.a.set_gn_value(_cube(ctx), "柱の数", 20)
    ctx.note("eval_20", _eval(ctx))
    ctx.a.set_gn_value(_cube(ctx), "柱の数", 100)
    ctx.note("eval_clamped", _eval(ctx))


def _bl29_08_check(ctx):
    inputs = ctx.evidence.get("group_inputs") or []
    return [
        ("「柱の数」「間隔」を公開した",
         inputs[0][0] == "柱の数" and inputs[0][1] == 12
         and inputs[0][2] == 2 and inputs[0][3] == 32
         and inputs[1][0] == "間隔", f"{inputs}"),
        ("パネル操作で柱が20本になった",
         (ctx.evidence.get("eval_20") or {}).get("instances") == 20, ""),
        ("範囲外の値は32へクランプされた",
         (ctx.evidence.get("eval_clamped") or {}).get("instances") == 32,
         ""),
    ]


# BL-29-SUMMARY ------------------------------------------------------------------

def _bl29_summary_solve(ctx):
    tree = _tree(ctx)
    _grid, distribute, ico, instance = _make_scatter(
        ctx, density=5.0, radius=0.08)
    random_vec = ctx.a.add_node(tree, "RANDOM_VALUE", "Random Value")
    ctx.a.set_node_prop(random_vec, data_type="VECTOR")
    ctx.a.set_node_input(random_vec, "Min", (0.5, 0.5, 0.5))
    ctx.a.set_node_input(random_vec, "Max", (1.8, 1.8, 1.8))
    ctx.a.link_nodes(tree, random_vec, "Value", instance, "Scale")
    ctx.a.expose_gn_input(tree, distribute, "Density", name="岩の密度",
                          default=5.0)
    ctx.a.expose_gn_input(tree, ico, "Radius", name="岩の大きさ",
                          default=0.08)
    ctx.note("group_inputs",
             [entry["name"] for entry in tree.group_inputs])
    ctx.note("eval_v1", _eval(ctx))
    ctx.a.set_node_input(distribute, "Seed", 7)
    ctx.a.set_node_input(random_vec, "Seed", 7)
    ctx.note("eval_v2", _eval(ctx))


def _bl29_summary_check(ctx):
    v1 = ctx.evidence.get("eval_v1") or {}
    v2 = ctx.evidence.get("eval_v2") or {}
    scales = v1.get("scales") or []
    return [
        ("密度と大きさを公開した",
         ctx.evidence.get("group_inputs") == ["岩の密度", "岩の大きさ"],
         ""),
        ("岩が散布され、大きさがばらついた",
         v1.get("instances") == 20 and len(set(scales)) > 1
         and all(0.5 <= s[0] <= 1.8 for s in scales), ""),
        ("シード変更で別バリエーションになった",
         v1.get("scales") != v2.get("scales")
         or v1.get("bbox_max") != v2.get("bbox_max"), ""),
    ]


SOLUTIONS = {
    "BL-29-01": Solution(_bl29_01_solve, setup=_setup_gn,
                         check=_bl29_01_check),
    "BL-29-02": Solution(_bl29_02_solve, setup=_setup_gn,
                         check=_bl29_02_check),
    "BL-29-03": Solution(_bl29_03_solve, setup=_setup_gn,
                         check=_bl29_03_check),
    "BL-29-04": Solution(_bl29_04_solve, setup=_setup_gn,
                         check=_bl29_04_check),
    "BL-29-05": Solution(_bl29_05_solve, setup=_setup_gn,
                         check=_bl29_05_check),
    "BL-29-06": Solution(_bl29_06_solve, setup=_setup_gn,
                         check=_bl29_06_check),
    "BL-29-07": Solution(_bl29_07_solve, setup=_setup_gn,
                         check=_bl29_07_check),
    "BL-29-08": Solution(_bl29_08_solve, setup=_setup_gn,
                         check=_bl29_08_check),
    "BL-29-SUMMARY": Solution(_bl29_summary_solve, setup=_setup_gn,
                              check=_bl29_summary_check),
}
