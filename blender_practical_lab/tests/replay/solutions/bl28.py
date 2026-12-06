"""BL-28（Geometry Nodes基礎）の解答。"""

import math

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
    return {
        "verts": result["verts"],
        "faces": result["faces"],
        "instances": result["instances"],
        "bbox_min": tuple(round(float(v), 4) for v in bbox[0]),
        "bbox_max": tuple(round(float(v), 4) for v in bbox[1]),
    }


def _insert_transform(ctx):
    tree = _tree(ctx)
    transform = ctx.a.add_node(tree, "TRANSFORM_GEOMETRY",
                               "Transform Geometry")
    ctx.a.unlink_input(tree, _go(ctx), "Geometry")
    ctx.a.link_nodes(tree, _gi(ctx), "Geometry", transform, "Geometry")
    ctx.a.link_nodes(tree, transform, "Geometry", _go(ctx), "Geometry")
    return transform


def _link_from(ctx, node, socket="Geometry"):
    link = _tree(ctx).link_from(node, socket)
    return link.from_node.type if link else None


# BL-28-01 Geometry Nodesとは -----------------------------------------------------

def _bl28_01_solve(ctx):
    cube = _cube(ctx)
    ctx.note("verts_before", len(cube.data.vertices))
    mod, tree = ctx.a.add_gn_modifier(cube)
    ctx.note("modifier_type", mod.type)
    ctx.note("node_types", sorted(node.type for node in tree.nodes))
    ctx.note("go_link", _link_from(ctx, _go(ctx)))
    ctx.note("eval", _eval(ctx))
    ctx.note("verts_after", len(cube.data.vertices))


def _bl28_01_check(ctx):
    ev = ctx.evidence.get("eval") or {}
    return [
        ("GNモディファイアを追加した",
         ctx.evidence.get("modifier_type") == "NODES"
         and ctx.evidence.get("node_types")
         == ["GROUP_INPUT", "GROUP_OUTPUT"], ""),
        ("入力→出力の素通しで形は変わらない",
         ctx.evidence.get("go_link") == "GROUP_INPUT"
         and ev.get("verts") == 8 and ev.get("faces") == 6, ""),
        ("元データは書き換わっていない（非破壊）",
         ctx.evidence.get("verts_before") == ctx.evidence.get("verts_after")
         == 8, ""),
    ]


# BL-28-02 Geometry Node Editor ---------------------------------------------------

def _bl28_02_solve(ctx):
    tree = _tree(ctx)
    node = ctx.a.add_node(tree, "TRANSFORM_GEOMETRY",
                          "Transform Geometry")
    ctx.note("added_type", node.type)
    ctx.a.set_node_prop(node, location=ctx.stub.Vec([120.0, 40.0, 0.0]))
    ctx.note("location_moved",
             tuple(round(float(v), 1) for v in node.location))
    ctx.a.undo()
    tree = _tree(ctx)
    restored = tree.find("TRANSFORM_GEOMETRY")
    ctx.note("location_restored",
             tuple(round(float(v), 1) for v in restored.location)
             if restored else None)
    tree.remove_node(restored)
    ctx.note("node_types_final",
             sorted(n.type for n in tree.nodes))
    ctx.note("eval", _eval(ctx))


def _bl28_02_check(ctx):
    return [
        ("検索相当で変換ノードを追加できた",
         ctx.evidence.get("added_type") == "TRANSFORM_GEOMETRY", ""),
        ("ノード移動をUndoで戻せた",
         ctx.evidence.get("location_moved") == (120.0, 40.0, 0.0)
         and ctx.evidence.get("location_restored") == (0.0, 0.0, 0.0),
         ""),
        ("整理後は素通しツリーに戻った",
         ctx.evidence.get("node_types_final")
         == ["GROUP_INPUT", "GROUP_OUTPUT"]
         and (ctx.evidence.get("eval") or {}).get("verts") == 8, ""),
    ]


# BL-28-03 Nodeの基本構造 ---------------------------------------------------------

def _bl28_03_solve(ctx):
    tree = _tree(ctx)
    gi = _gi(ctx)
    go = _go(ctx)
    ctx.note("gi_out_type", gi.outputs["Geometry"].type)
    ctx.note("go_in_type", go.inputs["Geometry"].type)
    transform = ctx.a.add_node(tree, "TRANSFORM_GEOMETRY",
                               "Transform Geometry")
    ctx.note("transform_inputs", sorted(transform.inputs.keys()))
    ctx.note("transform_outputs", sorted(transform.outputs.keys()))
    ctx.a.push_undo()
    tree.remove_node(transform)
    ctx.note("after_delete", tree.find("TRANSFORM_GEOMETRY") is None)
    ctx.a.undo()
    ctx.note("after_undo",
             _tree(ctx).find("TRANSFORM_GEOMETRY") is not None)


def _bl28_03_check(ctx):
    return [
        ("入出力のジオメトリソケットが同型",
         ctx.evidence.get("gi_out_type") == "GEOMETRY"
         and ctx.evidence.get("go_in_type") == "GEOMETRY", ""),
        ("変換ノードは入力・加工・出力の形をしている",
         {"Geometry", "Translation", "Rotation", "Scale"}
         <= set(ctx.evidence.get("transform_inputs") or [])
         and ctx.evidence.get("transform_outputs") == ["Geometry"], ""),
        ("削除をUndoで戻せた",
         ctx.evidence.get("after_delete") is True
         and ctx.evidence.get("after_undo") is True, ""),
    ]


# BL-28-04 Group Input・Output ----------------------------------------------------

def _bl28_04_solve(ctx):
    transform = _insert_transform(ctx)
    ctx.note("eval_before", _eval(ctx))
    ctx.a.expose_gn_input(_tree(ctx), transform, "Scale", name="Scale",
                          default=(1.0, 1.0, 1.0))
    ctx.note("group_inputs",
             [entry["name"] for entry in _tree(ctx).group_inputs])
    ctx.a.set_gn_value(_cube(ctx), "Scale", (2.0, 1.0, 1.0))
    ctx.note("eval_after", _eval(ctx))


def _bl28_04_check(ctx):
    before = ctx.evidence.get("eval_before") or {}
    after = ctx.evidence.get("eval_after") or {}
    return [
        ("スケールをグループ入力へ公開した",
         ctx.evidence.get("group_inputs") == ["Scale"], ""),
        ("パネル側の値でX方向へ2倍になった",
         before.get("bbox_max") == (1.0, 1.0, 1.0)
         and after.get("bbox_max") == (2.0, 1.0, 1.0)
         and after.get("bbox_min") == (-2.0, -1.0, -1.0), ""),
    ]


# BL-28-05 Geometryの受け渡し -----------------------------------------------------

def _bl28_05_solve(ctx):
    tree = _tree(ctx)
    first = _insert_transform(ctx)
    ctx.a.set_node_input(first, "Translation", (1.0, 0.0, 0.0))
    ctx.note("eval_moved", _eval(ctx))
    second = ctx.a.add_node(tree, "TRANSFORM_GEOMETRY",
                            "Transform Geometry.001")
    ctx.a.unlink_input(tree, _go(ctx), "Geometry")
    ctx.a.link_nodes(tree, first, "Geometry", second, "Geometry")
    ctx.a.link_nodes(tree, second, "Geometry", _go(ctx), "Geometry")
    ctx.a.set_node_input(second, "Rotation",
                         (0.0, 0.0, math.radians(45.0)))
    ctx.note("eval_rotated", _eval(ctx))
    ctx.a.set_node_prop(second, mute=True)
    ctx.note("eval_muted", _eval(ctx))
    ctx.a.set_node_prop(second, mute=False)
    ctx.a.push_undo()
    tree.remove_node(second)
    ctx.a.link_nodes(tree, first, "Geometry", _go(ctx), "Geometry")
    ctx.note("eval_deleted", _eval(ctx))
    ctx.a.undo()  # 再接続を取り消す
    ctx.a.undo()  # 削除を取り消す
    tree = _tree(ctx)
    ctx.note("second_restored",
             tree.find("TRANSFORM_GEOMETRY") is not None
             and len([n for n in tree.nodes
                      if n.type == "TRANSFORM_GEOMETRY"]) == 2)


def _bl28_05_check(ctx):
    moved = ctx.evidence.get("eval_moved") or {}
    rotated = ctx.evidence.get("eval_rotated") or {}
    muted = ctx.evidence.get("eval_muted") or {}
    deleted = ctx.evidence.get("eval_deleted") or {}
    return [
        ("変換でXへ1m移動した",
         moved.get("bbox_min") == (0.0, -1.0, -1.0)
         and moved.get("bbox_max") == (2.0, 1.0, 1.0), ""),
        ("2つ目の変換で回転が加わった",
         (rotated.get("bbox_max") or (0,))[0] > 2.0, ""),
        ("ミュートで回転だけが飛ばされた",
         muted.get("bbox_max") == (2.0, 1.0, 1.0), ""),
        ("削除とUndoで戻せた",
         deleted.get("bbox_max") == (2.0, 1.0, 1.0)
         and ctx.evidence.get("second_restored") is True, ""),
    ]


# BL-28-06 Transform系Node --------------------------------------------------------

def _bl28_06_solve(ctx):
    cube = _cube(ctx)
    transform = _insert_transform(ctx)
    ctx.a.set_node_input(transform, "Scale", (2.0, 2.0, 2.0))
    ctx.note("eval_scaled", _eval(ctx))
    ctx.a.set_node_input(transform, "Rotation",
                         (0.0, 0.0, math.radians(45.0)))
    ctx.note("eval_rotated", _eval(ctx))
    mod = cube.modifiers[-1]
    ctx.a.set_modifier(cube, mod.name, show_viewport=False)
    ctx.note("eval_disabled", _eval(ctx))
    ctx.a.set_modifier(cube, mod.name, show_viewport=True)
    ctx.a.set_node_input(transform, "Scale", (1.0, 1.0, 1.0))
    ctx.a.set_node_input(transform, "Rotation", (0.0, 0.0, 0.0))
    ctx.note("eval_restored", _eval(ctx))
    ctx.note("original_verts", len(cube.data.vertices))


def _bl28_06_check(ctx):
    scaled = ctx.evidence.get("eval_scaled") or {}
    rotated = ctx.evidence.get("eval_rotated") or {}
    disabled = ctx.evidence.get("eval_disabled") or {}
    restored = ctx.evidence.get("eval_restored") or {}
    return [
        ("スケール2で全方向に大きくなった",
         scaled.get("bbox_max") == (2.0, 2.0, 2.0), ""),
        ("45度回転で外接が広がった",
         (rotated.get("bbox_max") or (0,))[0] > 2.5, ""),
        ("モディファイア無効化で元へ戻り、非破壊だった",
         disabled.get("bbox_max") == (1.0, 1.0, 1.0)
         and restored.get("bbox_max") == (1.0, 1.0, 1.0)
         and ctx.evidence.get("original_verts") == 8, ""),
    ]


# BL-28-07 Join・Separate ---------------------------------------------------------

def _bl28_07_solve(ctx):
    tree = _tree(ctx)
    join = ctx.a.add_node(tree, "JOIN_GEOMETRY", "Join Geometry")
    transform = ctx.a.add_node(tree, "TRANSFORM_GEOMETRY",
                               "Transform Geometry")
    ctx.a.set_node_input(transform, "Translation", (2.5, 0.0, 0.0))
    ctx.a.unlink_input(tree, _go(ctx), "Geometry")
    ctx.a.link_nodes(tree, _gi(ctx), "Geometry", join, "Geometry")
    ctx.a.link_nodes(tree, _gi(ctx), "Geometry", transform, "Geometry")
    ctx.a.link_nodes(tree, transform, "Geometry", join, "Geometry")
    ctx.a.link_nodes(tree, join, "Geometry", _go(ctx), "Geometry")
    ctx.note("eval_joined", _eval(ctx))
    separate = ctx.a.add_node(tree, "SEPARATE_GEOMETRY",
                              "Separate Geometry")
    position = ctx.a.add_node(tree, "POSITION", "Position")
    sep_xyz = ctx.a.add_node(tree, "SEPARATE_XYZ", "Separate XYZ")
    compare = ctx.a.add_node(tree, "COMPARE", "Compare")
    ctx.a.set_node_prop(compare, operation="GREATER_THAN")
    ctx.a.set_node_input(compare, "B", 0.0)
    ctx.a.link_nodes(tree, position, "Position", sep_xyz, "Vector")
    ctx.a.link_nodes(tree, sep_xyz, "Z", compare, "A")
    ctx.a.link_nodes(tree, compare, "Result", separate, "Selection")
    ctx.a.link_nodes(tree, _gi(ctx), "Geometry", separate, "Geometry")
    ctx.a.unlink_input(tree, _go(ctx), "Geometry")
    ctx.a.link_nodes(tree, separate, "Selection", _go(ctx), "Geometry")
    ctx.note("eval_separated", _eval(ctx))
    ctx.a.set_node_prop(separate, mute=True)
    ctx.note("eval_muted", _eval(ctx))


def _bl28_07_check(ctx):
    joined = ctx.evidence.get("eval_joined") or {}
    separated = ctx.evidence.get("eval_separated") or {}
    muted = ctx.evidence.get("eval_muted") or {}
    return [
        ("分岐＋統合でCubeが2つになった",
         joined.get("verts") == 16 and joined.get("faces") == 12
         and joined.get("bbox_max") == (3.5, 1.0, 1.0), ""),
        ("Z>0の分離で上半分だけが残った",
         separated.get("verts") == 4 and separated.get("faces") == 1
         and (separated.get("bbox_min") or (0, 0, 0))[2] == 1.0,
         f"{separated}"),
        ("ミュートで全体に戻った",
         muted.get("verts") == 8 and muted.get("faces") == 6, ""),
    ]


# BL-28-08 Node接続とデバッグ -----------------------------------------------------

def _bl28_08_solve(ctx):
    tree = _tree(ctx)
    transform = _insert_transform(ctx)
    ctx.a.set_node_input(transform, "Translation", (1.0, 0.0, 0.0))
    viewer = ctx.a.add_node(tree, "GN_VIEWER", "Viewer")
    ctx.a.link_nodes(tree, transform, "Geometry", viewer, "Geometry")
    ctx.a.evaluated(_cube(ctx))
    viewed = viewer.viewed or {}
    ctx.note("viewed_verts", viewed.get("verts"))
    ctx.note("viewed_bbox_max",
             tuple(round(float(v), 3) for v in viewed["bbox"][1])
             if viewed else None)
    rejected = False
    try:
        ctx.a.link_nodes(tree, _gi(ctx), "Geometry", transform,
                         "Translation")
    except ValueError:
        rejected = True
    ctx.note("wrong_connection_rejected", rejected)
    ctx.note("eval_before_mute", _eval(ctx))
    ctx.a.set_node_prop(transform, mute=True)
    ctx.note("eval_after_mute", _eval(ctx))


def _bl28_08_check(ctx):
    before = ctx.evidence.get("eval_before_mute") or {}
    after = ctx.evidence.get("eval_after_mute") or {}
    return [
        ("Viewerで途中結果を見られた",
         ctx.evidence.get("viewed_verts") == 8
         and ctx.evidence.get("viewed_bbox_max") == (2.0, 1.0, 1.0), ""),
        ("型違いの接続は拒否された",
         ctx.evidence.get("wrong_connection_rejected") is True, ""),
        ("ミュートで問題ノードを切り分けられた",
         before.get("bbox_max") == (2.0, 1.0, 1.0)
         and after.get("bbox_max") == (1.0, 1.0, 1.0), ""),
    ]


# BL-28-SUMMARY ------------------------------------------------------------------

def _bl28_summary_solve(ctx):
    tree = _tree(ctx)
    join = ctx.a.add_node(tree, "JOIN_GEOMETRY", "Join Geometry")
    transform = ctx.a.add_node(tree, "TRANSFORM_GEOMETRY",
                               "Transform Geometry")
    ctx.a.unlink_input(tree, _go(ctx), "Geometry")
    ctx.a.link_nodes(tree, _gi(ctx), "Geometry", join, "Geometry")
    ctx.a.link_nodes(tree, _gi(ctx), "Geometry", transform, "Geometry")
    ctx.a.link_nodes(tree, transform, "Geometry", join, "Geometry")
    ctx.a.link_nodes(tree, join, "Geometry", _go(ctx), "Geometry")
    ctx.a.expose_gn_input(tree, transform, "Translation", name="移動",
                          default=(2.5, 0.0, 0.0))
    ctx.a.expose_gn_input(tree, transform, "Scale", name="スケール",
                          default=(1.5, 1.5, 1.5))
    ctx.note("group_inputs",
             [(entry["name"], entry["default"])
              for entry in tree.group_inputs])
    ctx.note("eval", _eval(ctx))


def _bl28_summary_check(ctx):
    ev = ctx.evidence.get("eval") or {}
    return [
        ("分岐・変換・統合で2つのCubeができた",
         ev.get("verts") == 16 and ev.get("faces") == 12, ""),
        ("移動X2.5・スケール1.5を公開した",
         ctx.evidence.get("group_inputs")
         == [("移動", (2.5, 0.0, 0.0)), ("スケール", (1.5, 1.5, 1.5))],
         ""),
        ("変換側のCubeが右へ寄って大きくなった",
         ev.get("bbox_max") == (4.0, 1.5, 1.5)
         and ev.get("bbox_min") == (-1.0, -1.5, -1.5), f"{ev}"),
    ]


SOLUTIONS = {
    "BL-28-01": Solution(_bl28_01_solve, check=_bl28_01_check),
    "BL-28-02": Solution(_bl28_02_solve, setup=_setup_gn,
                         check=_bl28_02_check),
    "BL-28-03": Solution(_bl28_03_solve, setup=_setup_gn,
                         check=_bl28_03_check),
    "BL-28-04": Solution(_bl28_04_solve, setup=_setup_gn,
                         check=_bl28_04_check),
    "BL-28-05": Solution(_bl28_05_solve, setup=_setup_gn,
                         check=_bl28_05_check),
    "BL-28-06": Solution(_bl28_06_solve, setup=_setup_gn,
                         check=_bl28_06_check),
    "BL-28-07": Solution(_bl28_07_solve, setup=_setup_gn,
                         check=_bl28_07_check),
    "BL-28-08": Solution(_bl28_08_solve, setup=_setup_gn,
                         check=_bl28_08_check),
    "BL-28-SUMMARY": Solution(_bl28_summary_solve, setup=_setup_gn,
                              check=_bl28_summary_check),
}
