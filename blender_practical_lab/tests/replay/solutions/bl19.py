"""BL-19（Compositor・画像仕上げ）の解答。"""

import os

from ..harness import Solution


def _stats(ctx):
    stats = ctx.a.render_stats()
    return {key: round(float(value), 5) for key, value in stats.items()}


def _setup_cube(ctx):
    cube = ctx.obj("Cube")
    mat = ctx.a.new_material(cube, "Material")
    ctx.a.set_base_color(mat, (0.9, 0.3, 0.2, 1.0))
    ctx.a.set_bsdf(mat, roughness=0.25)


def _tree(ctx):
    return ctx.bpy.context.scene.node_tree


def _node(ctx, type_):
    return _tree(ctx).find(type_)


def _link_from(ctx, node, socket="Image"):
    link = _tree(ctx).link_from(node, socket)
    return link.from_node.type if link else None


def _enable(ctx):
    ctx.a.set_compositor_enabled(True)
    return _tree(ctx)


def _insert(ctx, node_type, name=None):
    """Render Layers と Composite の間にノードを挟む。"""
    tree = _tree(ctx)
    layers = _node(ctx, "R_LAYERS")
    composite = _node(ctx, "COMPOSITE")
    node = ctx.a.add_node(tree, node_type, name or node_type)
    ctx.a.unlink_input(tree, composite, "Image")
    ctx.a.link_nodes(tree, layers, "Image", node, "Image")
    ctx.a.link_nodes(tree, node, "Image", composite, "Image")
    return node


# BL-19-01 Compositingワークスペース ----------------------------------------------

def _bl19_01_solve(ctx):
    ctx.a.workspace("Compositing")
    ctx.note("use_nodes_before", ctx.bpy.context.scene.use_nodes)
    tree = _enable(ctx)
    ctx.note("use_nodes_after", ctx.bpy.context.scene.use_nodes)
    ctx.note("node_types", sorted(node.type for node in tree.nodes))
    ctx.note("composite_link", _link_from(ctx, _node(ctx, "COMPOSITE")))
    ctx.note("stats", _stats(ctx))


def _bl19_01_check(ctx):
    return [
        ("Use Nodesを有効にした",
         ctx.evidence.get("use_nodes_before") is False
         and ctx.evidence.get("use_nodes_after") is True, ""),
        ("Render LayersとCompositeが用意された",
         ctx.evidence.get("node_types") == ["COMPOSITE", "R_LAYERS"]
         and ctx.evidence.get("composite_link") == "R_LAYERS", ""),
    ]


# BL-19-02 素通し接続 ------------------------------------------------------------

def _bl19_02_solve(ctx):
    ctx.note("stats_off", _stats(ctx))
    tree = _enable(ctx)
    composite = _node(ctx, "COMPOSITE")
    ctx.note("stats_direct", _stats(ctx))
    ctx.a.unlink_input(tree, composite, "Image")
    ctx.note("link_after_unlink", _link_from(ctx, composite))
    ctx.note("stats_unlinked", _stats(ctx))
    ctx.a.link_nodes(tree, _node(ctx, "R_LAYERS"), "Image",
                     composite, "Image")
    ctx.note("link_final", _link_from(ctx, composite))
    ctx.note("stats_final", _stats(ctx))


def _bl19_02_check(ctx):
    off = ctx.evidence.get("stats_off") or {}
    direct = ctx.evidence.get("stats_direct") or {}
    final = ctx.evidence.get("stats_final") or {}
    return [
        ("素通しではレンダー結果がそのまま出た",
         abs(off.get("mean", 0) - direct.get("mean", 0)) < 1e-6
         and abs(off.get("variance", 0) - direct.get("variance", 0)) < 1e-6,
         ""),
        ("線を外して付け直せた",
         ctx.evidence.get("link_after_unlink") is None
         and ctx.evidence.get("link_final") == "R_LAYERS"
         and abs(final.get("mean", 0) - off.get("mean", 0)) < 1e-6, ""),
    ]


# BL-19-03 Viewer ----------------------------------------------------------------

def _bl19_03_solve(ctx):
    tree = _enable(ctx)
    layers = _node(ctx, "R_LAYERS")
    viewer = ctx.a.add_node(tree, "VIEWER", "Viewer")
    ctx.a.link_nodes(tree, layers, "Image", viewer, "Image")
    ctx.a.render_still(write_still=False)
    viewed = viewer.viewed
    ctx.note("viewed_direct",
             ctx.stub.grid_stats(viewed)["mean"] if viewed else None)
    glare = _insert(ctx, "GLARE", "Glare")
    ctx.a.set_node_prop(glare, glare_type="FOG_GLOW", threshold=0.2,
                        size=8)
    ctx.a.unlink_input(tree, viewer, "Image")
    ctx.a.link_nodes(tree, glare, "Image", viewer, "Image")
    ctx.a.render_still(write_still=False)
    viewed_glare = viewer.viewed
    ctx.note("viewed_glare",
             ctx.stub.grid_stats(viewed_glare)["mean"]
             if viewed_glare else None)
    ctx.note("viewer_link", _link_from(ctx, viewer))


def _bl19_03_check(ctx):
    return [
        ("Viewerへ接続して途中結果を見られた",
         ctx.evidence.get("viewed_direct") is not None, ""),
        ("Viewerの接続先をGlareへ付け替えると結果が変わった",
         ctx.evidence.get("viewer_link") == "GLARE"
         and ctx.evidence.get("viewed_glare", 0)
         > ctx.evidence.get("viewed_direct", 0), ""),
    ]


# BL-19-04 Glare -----------------------------------------------------------------

def _bl19_04_solve(ctx):
    _enable(ctx)
    glare = _insert(ctx, "GLARE", "Glare")
    ctx.a.set_node_prop(glare, glare_type="FOG_GLOW", threshold=1.0,
                        size=8)
    ctx.note("stats_high_threshold", _stats(ctx))
    ctx.a.set_node_prop(glare, threshold=0.2)
    ctx.note("stats_low_threshold", _stats(ctx))
    ctx.a.set_node_prop(glare, threshold=0.5)
    ctx.note("glare_type", glare.glare_type)
    ctx.note("threshold", glare.threshold)


def _bl19_04_check(ctx):
    high = ctx.evidence.get("stats_high_threshold") or {}
    low = ctx.evidence.get("stats_low_threshold") or {}
    return [
        ("GlareをFOG_GLOWで挟んだ",
         ctx.evidence.get("glare_type") == "FOG_GLOW", ""),
        ("しきい値を下げると輝きが強くなった",
         low.get("mean", 0) > high.get("mean", 0)
         and low.get("max", 0) >= high.get("max", 0),
         f"high={high} low={low}"),
        ("最終しきい値を0.5にした",
         ctx.evidence.get("threshold") == 0.5, ""),
    ]


# BL-19-05 Blur ------------------------------------------------------------------

def _bl19_05_solve(ctx):
    _enable(ctx)
    blur = _insert(ctx, "BLUR", "Blur")
    ctx.a.set_node_prop(blur, size_x=5, size_y=5, use_relative=False)
    ctx.note("stats_5", _stats(ctx))
    ctx.a.set_node_prop(blur, size_x=50, size_y=50)
    ctx.note("stats_50", _stats(ctx))
    ctx.a.set_node_prop(blur, size_x=25, size_y=25, use_relative=True)
    ctx.note("stats_relative", _stats(ctx))
    ctx.note("size_x", blur.size_x)
    ctx.note("use_relative", blur.use_relative)


def _bl19_05_check(ctx):
    s5 = ctx.evidence.get("stats_5") or {}
    s50 = ctx.evidence.get("stats_50") or {}
    rel = ctx.evidence.get("stats_relative") or {}
    return [
        ("ぼかしを強くすると輪郭が消えた",
         s50.get("variance", 0) < s5.get("variance", 0),
         f"5={s5} 50={s50}"),
        ("相対サイズでもぼかしが効いた",
         rel.get("variance", 0) < s5.get("variance", 0)
         and ctx.evidence.get("use_relative") is True
         and ctx.evidence.get("size_x") == 25, ""),
    ]


# BL-19-06 Color Balance ---------------------------------------------------------

def _bl19_06_solve(ctx):
    _enable(ctx)
    balance = _insert(ctx, "COLOR_BALANCE", "Color Balance")
    ctx.note("stats_neutral", _stats(ctx))
    ctx.a.set_node_prop(balance, gain=(1.3, 1.0, 0.7))
    ctx.note("stats_warm", _stats(ctx))
    ctx.note("gain", tuple(balance.gain))


def _bl19_06_check(ctx):
    neutral = ctx.evidence.get("stats_neutral") or {}
    warm = ctx.evidence.get("stats_warm") or {}
    return [
        ("ゲインで暖色へ寄せた",
         ctx.evidence.get("gain") == (1.3, 1.0, 0.7)
         and warm.get("mean_r", 0) / max(warm.get("mean_b", 0), 1e-6)
         > neutral.get("mean_r", 0) / max(neutral.get("mean_b", 0), 1e-6),
         f"neutral={neutral} warm={warm}"),
    ]


# BL-19-07 ノードの順序 ----------------------------------------------------------

def _bl19_07_solve(ctx):
    tree = _enable(ctx)
    layers = _node(ctx, "R_LAYERS")
    composite = _node(ctx, "COMPOSITE")
    glare = ctx.a.add_node(tree, "GLARE", "Glare")
    blur = ctx.a.add_node(tree, "BLUR", "Blur")
    ctx.a.set_node_prop(glare, glare_type="FOG_GLOW", threshold=0.2,
                        size=8)
    ctx.a.set_node_prop(blur, size_x=3, size_y=3, use_relative=False)
    ctx.a.unlink_input(tree, composite, "Image")
    ctx.a.link_nodes(tree, layers, "Image", glare, "Image")
    ctx.a.link_nodes(tree, glare, "Image", blur, "Image")
    ctx.a.link_nodes(tree, blur, "Image", composite, "Image")
    ctx.note("stats_glare_blur", _stats(ctx))
    ctx.note("order1", [_link_from(ctx, blur), _link_from(ctx, composite)])
    ctx.a.unlink_input(tree, glare, "Image")
    ctx.a.unlink_input(tree, blur, "Image")
    ctx.a.unlink_input(tree, composite, "Image")
    ctx.a.link_nodes(tree, layers, "Image", blur, "Image")
    ctx.a.link_nodes(tree, blur, "Image", glare, "Image")
    ctx.a.link_nodes(tree, glare, "Image", composite, "Image")
    ctx.note("stats_blur_glare", _stats(ctx))
    ctx.note("order2", [_link_from(ctx, glare), _link_from(ctx, composite)])


def _bl19_07_check(ctx):
    a = ctx.evidence.get("stats_glare_blur") or {}
    b = ctx.evidence.get("stats_blur_glare") or {}
    return [
        ("Glare→Blurの順で接続した",
         ctx.evidence.get("order1") == ["GLARE", "BLUR"], ""),
        ("Blur→Glareへ入れ替えると結果が変わった",
         ctx.evidence.get("order2") == ["BLUR", "GLARE"]
         and (abs(a.get("mean", 0) - b.get("mean", 0)) > 0.001
              or abs(a.get("variance", 0) - b.get("variance", 0)) > 0.001),
         f"glare_blur={a} blur_glare={b}"),
    ]


# BL-19-08 再レンダーと保存 ------------------------------------------------------

def _bl19_08_solve(ctx):
    _enable(ctx)
    glare = _insert(ctx, "GLARE", "Glare")
    ctx.a.set_node_prop(glare, glare_type="FOG_GLOW", threshold=0.4,
                        size=8)
    ctx.note("stats", _stats(ctx))
    path = ctx.path("bl19_08.blend")
    ctx.a.save_as(path)
    ctx.note("file_exists", os.path.exists(path))
    ctx.a.open_file(path)
    scene = ctx.bpy.context.scene
    ctx.note("reopened_use_nodes", scene.use_nodes)
    ctx.note("reopened_has_glare",
             scene.node_tree is not None
             and scene.node_tree.find("GLARE") is not None)


def _bl19_08_check(ctx):
    stats = ctx.evidence.get("stats") or {}
    return [
        ("コンポジター込みでレンダーできた",
         stats.get("mean", 0) > 0, ""),
        ("保存して開き直してもノードが残った",
         ctx.evidence.get("file_exists") is True
         and ctx.evidence.get("reopened_use_nodes") is True
         and ctx.evidence.get("reopened_has_glare") is True, ""),
    ]


# BL-19-SUMMARY ------------------------------------------------------------------

def _bl19_summary_solve(ctx):
    tree = _enable(ctx)
    layers = _node(ctx, "R_LAYERS")
    composite = _node(ctx, "COMPOSITE")
    glare = ctx.a.add_node(tree, "GLARE", "Glare")
    balance = ctx.a.add_node(tree, "COLOR_BALANCE", "Color Balance")
    ctx.a.set_node_prop(glare, glare_type="FOG_GLOW", threshold=0.4,
                        size=8)
    ctx.a.set_node_prop(balance, gain=(1.2, 1.0, 0.8))
    ctx.a.unlink_input(tree, composite, "Image")
    ctx.a.link_nodes(tree, layers, "Image", glare, "Image")
    ctx.a.link_nodes(tree, glare, "Image", balance, "Image")
    ctx.a.link_nodes(tree, balance, "Image", composite, "Image")
    ctx.note("stats", _stats(ctx))
    ctx.note("chain", [_link_from(ctx, balance),
                        _link_from(ctx, composite)])
    path = ctx.path("bl19_summary.blend")
    ctx.a.save_as(path)
    ctx.note("file_exists", os.path.exists(path))


def _bl19_summary_check(ctx):
    stats = ctx.evidence.get("stats") or {}
    return [
        ("Glare→Color Balanceの仕上げチェーンが完成した",
         ctx.evidence.get("chain") == ["GLARE", "COLOR_BALANCE"], ""),
        ("暖色の輝きが出て保存できた",
         stats.get("mean_r", 0) > stats.get("mean_b", 0)
         and ctx.evidence.get("file_exists") is True, f"{stats}"),
    ]


SOLUTIONS = {
    "BL-19-01": Solution(_bl19_01_solve, setup=_setup_cube,
                         check=_bl19_01_check),
    "BL-19-02": Solution(_bl19_02_solve, setup=_setup_cube,
                         check=_bl19_02_check),
    "BL-19-03": Solution(_bl19_03_solve, setup=_setup_cube,
                         check=_bl19_03_check),
    "BL-19-04": Solution(_bl19_04_solve, setup=_setup_cube,
                         check=_bl19_04_check),
    "BL-19-05": Solution(_bl19_05_solve, setup=_setup_cube,
                         check=_bl19_05_check),
    "BL-19-06": Solution(_bl19_06_solve, setup=_setup_cube,
                         check=_bl19_06_check),
    "BL-19-07": Solution(_bl19_07_solve, setup=_setup_cube,
                         check=_bl19_07_check),
    "BL-19-08": Solution(_bl19_08_solve, setup=_setup_cube,
                         check=_bl19_08_check),
    "BL-19-SUMMARY": Solution(_bl19_summary_solve, setup=_setup_cube,
                              check=_bl19_summary_check),
}
