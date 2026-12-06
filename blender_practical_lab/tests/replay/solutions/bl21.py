"""BL-21（Skinning・Weight Paint）の解答。"""

import math
import os

from ..harness import Solution


def _cyl(ctx):
    return ctx.obj("Cylinder")


def _arm(ctx):
    return ctx.obj("Armature")


def _make_cylinder(ctx):
    cube = ctx.find_obj("Cube")
    if cube is not None:
        ctx.a.delete(cube)
    cyl = ctx.a.add_primitive("cylinder", location=(0.0, 0.0, 0.0),
                              vertices=32, radius=1.0, depth=2.0)
    for z in (-0.66, -0.33, 0.33, 0.66):
        ctx.a.loopcut_at(cyl, 2, z)
    ctx.a.exit_edit()
    return cyl


def _make_chain(ctx):
    arm = ctx.a.add_armature((0.0, 0.0, -1.0))
    ctx.a.set_bone_head_tail(arm, "Bone", tail=(0.0, 0.0, -0.33))
    ctx.a.extrude_bone(arm, (0.0, 0.0, 0.66))
    ctx.a.extrude_bone(arm, (0.0, 0.0, 0.67))
    ctx.a.rename_bone(arm, "Bone", "Spine")
    ctx.a.rename_bone(arm, "Bone.001", "Chest")
    ctx.a.rename_bone(arm, "Bone.002", "Head")
    ctx.a.set_mode("OBJECT")
    return arm


def _setup_cylinder_chain(ctx):
    _make_cylinder(ctx)
    _make_chain(ctx)


def _setup_auto(ctx):
    _setup_cylinder_chain(ctx)
    ctx.a.parent_armature_auto(_cyl(ctx), _arm(ctx))


def _setup_leak(ctx):
    _setup_auto(ctx)
    cyl = _cyl(ctx)
    bottom = [i for i, v in enumerate(cyl.data.vertices)
              if v.co[2] < -0.99]
    ctx.a.set_weight(cyl, "Head", bottom, 0.5)


def _z_levels(obj):
    return sorted({round(float(v.co[2]), 2) for v in obj.data.vertices})


def _positions(ctx, obj):
    result = ctx.a.evaluated(obj)
    return [tuple(round(float(c), 4) for c in p)
            for p in result["positions"]]


def _top_moved(before, after):
    return max(math.dist(a, b) for a, b in zip(before, after))


def _bottom_moved(obj, before, after):
    moves = [math.dist(a, b) for v, a, b in zip(obj.data.vertices,
                                                before, after)
             if v.co[2] < -0.99]
    return max(moves) if moves else 0.0


def _vert_at(obj, target):
    best = None
    best_dist = None
    for i, vert in enumerate(obj.data.vertices):
        dist = math.dist(tuple(vert.co), target)
        if best_dist is None or dist < best_dist:
            best = i
            best_dist = dist
    return best


# BL-21-01 練習用メッシュ ---------------------------------------------------------

def _bl21_01_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.delete(cube)
    cyl = ctx.a.add_primitive("cylinder", location=(0.0, 0.0, 0.0),
                              vertices=32, radius=1.0, depth=2.0)
    ctx.note("verts_before", len(cyl.data.vertices))
    for z in (-0.66, -0.33, 0.33, 0.66):
        ctx.a.loopcut_at(cyl, 2, z)
    ctx.note("verts_after", len(cyl.data.vertices))
    ctx.note("z_levels", _z_levels(cyl))
    ring = [i for i, v in enumerate(cyl.data.vertices)
            if abs(v.co[2] - 0.33) < 0.01]
    ctx.a.enter_edit(cyl)
    ctx.a.select_verts(cyl, ring)
    ctx.note("selected_ring", len(ctx.a.selected_verts(cyl)))
    ctx.a.exit_edit()
    ctx.note("cube_exists", ctx.find_obj("Cube") is not None)
    ctx.note("cylinder_exists", ctx.find_obj("Cylinder") is not None)


def _bl21_01_check(ctx):
    levels = ctx.evidence.get("z_levels") or []
    return [
        ("Cubeを消して円柱を用意した",
         ctx.evidence.get("cube_exists") is False
         and ctx.evidence.get("cylinder_exists") is True, ""),
        ("ループカット4本で高さ方向に分割された",
         all(z in levels for z in (-0.66, -0.33, 0.33, 0.66))
         and ctx.evidence.get("verts_after", 0)
         > ctx.evidence.get("verts_before", 0), f"{levels}"),
        ("ループを1周選択できた",
         ctx.evidence.get("selected_ring") == 32, ""),
    ]


# BL-21-02 Armature Modifier ------------------------------------------------------

def _bl21_02_solve(ctx):
    cyl = _cyl(ctx)
    arm = _arm(ctx)
    mod = ctx.a.add_modifier(cyl, "ARMATURE")
    ctx.a.set_modifier(cyl, mod.name, object=arm)
    ctx.note("modifier_object",
             mod.object.name if getattr(mod, "object", None) else None)
    before = _positions(ctx, cyl)
    ctx.a.set_pose_rotation(arm, "Spine", 0, 30.0)
    after = _positions(ctx, cyl)
    ctx.note("max_move", round(_top_moved(before, after), 5))
    ctx.note("groups", ctx.a.vertex_group_names(cyl))
    ctx.a.clear_pose(arm)


def _bl21_02_check(ctx):
    return [
        ("Armatureモディファイアへ骨格を設定した",
         ctx.evidence.get("modifier_object") == "Armature", ""),
        ("ウェイトが無いのでまだ曲がらない",
         ctx.evidence.get("groups") == []
         and ctx.evidence.get("max_move", 1) < 1e-4,
         f"move={ctx.evidence.get('max_move')}"),
    ]


# BL-21-03 自動ウェイト -----------------------------------------------------------

def _bl21_03_solve(ctx):
    cyl = _cyl(ctx)
    arm = _arm(ctx)
    ctx.a.parent_armature_auto(cyl, arm)
    ctx.note("groups", sorted(ctx.a.vertex_group_names(cyl)))
    mods = [(m.type, m.object.name if getattr(m, "object", None) else None)
            for m in cyl.modifiers]
    ctx.note("modifiers", mods)
    before = _positions(ctx, cyl)
    ctx.a.set_pose_rotation(arm, "Spine", 0, 30.0)
    after = _positions(ctx, cyl)
    ctx.note("max_move", round(_top_moved(before, after), 4))
    ctx.note("bottom_move", round(_bottom_moved(cyl, before, after), 4))
    ctx.a.clear_pose(arm)


def _bl21_03_check(ctx):
    return [
        ("ボーンと同名の頂点グループが生成された",
         ctx.evidence.get("groups") == ["Chest", "Head", "Spine"]
         and ("ARMATURE", "Armature")
         in (ctx.evidence.get("modifiers") or []), ""),
        ("ポーズでメッシュが曲がるようになった",
         ctx.evidence.get("max_move", 0) > 0.1, ""),
        ("根元側の動きは先端より小さい",
         ctx.evidence.get("bottom_move", 9)
         < ctx.evidence.get("max_move", 0) * 0.6, ""),
    ]


# BL-21-04 頂点グループ -----------------------------------------------------------

def _bl21_04_solve(ctx):
    cyl = _cyl(ctx)
    ranges = {}
    for name in ("Spine", "Chest", "Head"):
        indices = ctx.a.select_vertex_group(cyl, name)
        zs = [round(float(cyl.data.vertices[i].co[2]), 2) for i in indices]
        ranges[name] = (len(indices), min(zs), max(zs))
        ctx.a.deselect_elements(cyl)
        ctx.note(f"after_deselect_{name}", len(ctx.a.selected_verts(cyl)))
    ctx.a.exit_edit()
    ctx.note("ranges", ranges)


def _bl21_04_check(ctx):
    ranges = ctx.evidence.get("ranges") or {}
    spine = ranges.get("Spine", (0, 0, 0))
    chest = ranges.get("Chest", (0, 0, 0))
    head = ranges.get("Head", (0, 0, 0))
    return [
        ("各グループで担当範囲が選択できた",
         spine[0] > 0 and chest[0] > 0 and head[0] > 0, f"{ranges}"),
        ("担当範囲が高さ方向に並んでいる",
         spine[2] <= 0.34 and head[1] >= -0.34
         and spine[1] < chest[1] < head[2], ""),
        ("解除で選択が空になった",
         all(ctx.evidence.get(f"after_deselect_{n}") == 0
             for n in ("Spine", "Chest", "Head")), ""),
    ]


# BL-21-05 Weight Paint -----------------------------------------------------------

def _bl21_05_solve(ctx):
    cyl = _cyl(ctx)
    top = _vert_at(cyl, (1.0, 0.0, 1.0))
    ctx.a.paint_weight(cyl, "Head", (0.0, 0.0, 1.0), 1.1, 1.0)
    ctx.note("weight_painted",
             cyl.data.vertices[top].weights.get("Head", 0.0))
    ctx.note("stats_painted", ctx.a.weight_stats(cyl, "Head"))
    ctx.a.paint_weight(cyl, "Head", (0.0, 0.0, 1.0), 1.1, 0.0)
    ctx.note("weight_erased",
             cyl.data.vertices[top].weights.get("Head", 0.0))
    ctx.a.paint_weight(cyl, "Head", (0.0, 0.0, 1.0), 1.1, 1.0)
    ctx.note("weight_final",
             cyl.data.vertices[top].weights.get("Head", 0.0))
    ctx.note("mode", ctx.bpy.context.mode)


def _bl21_05_check(ctx):
    return [
        ("Weight Paintで1.0を塗れた",
         ctx.evidence.get("weight_painted") == 1.0
         and ctx.evidence.get("mode") == "PAINT_WEIGHT", ""),
        ("0.0で消せた", ctx.evidence.get("weight_erased") == 0.0, ""),
        ("塗り直して最終状態にした",
         ctx.evidence.get("weight_final") == 1.0
         and (ctx.evidence.get("stats_painted") or {}).get("count", 0) > 0,
         ""),
    ]


# BL-21-06 ウェイト分布の点検 -----------------------------------------------------

def _bl21_06_solve(ctx):
    cyl = _cyl(ctx)
    ctx.note("stats", {name: ctx.a.weight_stats(cyl, name)
                        for name in ("Spine", "Chest", "Head")})
    top = _vert_at(cyl, (1.0, 0.0, 1.0))
    middle = _vert_at(cyl, (1.0, 0.0, 0.33))
    bottom = _vert_at(cyl, (1.0, 0.0, -1.0))
    for label, index in (("top", top), ("middle", middle),
                         ("bottom", bottom)):
        weights = cyl.data.vertices[index].weights
        ctx.note(f"weights_{label}",
                 {k: round(float(v), 3) for k, v in weights.items()})
        ctx.note(f"sum_{label}", round(sum(weights.values()), 3))


def _bl21_06_check(ctx):
    stats = ctx.evidence.get("stats") or {}
    top = ctx.evidence.get("weights_top") or {}
    bottom = ctx.evidence.get("weights_bottom") or {}
    return [
        ("3グループとも分布がある",
         all((stats.get(n) or {}).get("count", 0) > 0
             for n in ("Spine", "Chest", "Head")), f"{stats}"),
        ("頂点1個の数値が担当ボーン寄りだった",
         top.get("Head", 0) > 0.9 and bottom.get("Spine", 0) > 0.9, ""),
        ("ウェイト合計がほぼ1に正規化されている",
         all(abs(ctx.evidence.get(f"sum_{n}", 0) - 1.0) < 0.05
             for n in ("top", "middle", "bottom")), ""),
    ]


# BL-21-07 ウェイト修正 -----------------------------------------------------------

def _bl21_07_solve(ctx):
    cyl = _cyl(ctx)
    arm = _arm(ctx)
    bottom = _vert_at(cyl, (1.0, 0.0, -1.0))
    middle = _vert_at(cyl, (1.0, 0.0, 0.33))
    ctx.note("leak_before", cyl.data.vertices[bottom].weights.get("Head", 0.0))
    before = _positions(ctx, cyl)
    ctx.a.set_pose_rotation(arm, "Head", 0, 30.0)
    leaked = _positions(ctx, cyl)
    ctx.note("bottom_move_leaked",
             round(_bottom_moved(cyl, before, leaked), 4))
    ctx.a.clear_pose(arm)
    ctx.a.paint_weight(cyl, "Head", (0.0, 0.0, -1.0), 1.1, 0.0)
    ctx.note("chest_middle_before_blur",
             round(cyl.data.vertices[middle].weights.get("Chest", 0.0), 4))
    ctx.a.blur_weights(cyl, "Chest", (0.0, 0.0, 0.33), 1.2)
    ctx.note("chest_middle_after_blur",
             round(cyl.data.vertices[middle].weights.get("Chest", 0.0), 4))
    ctx.note("leak_after", cyl.data.vertices[bottom].weights.get("Head", 0.0))
    before2 = _positions(ctx, cyl)
    ctx.a.set_pose_rotation(arm, "Head", 0, 30.0)
    fixed = _positions(ctx, cyl)
    ctx.note("bottom_move_fixed",
             round(_bottom_moved(cyl, before2, fixed), 4))
    ctx.note("top_move_fixed", round(_top_moved(before2, fixed), 4))
    ctx.a.clear_pose(arm)


def _bl21_07_check(ctx):
    return [
        ("漏れがあると下端まで引っ張られた",
         ctx.evidence.get("leak_before") == 0.5
         and ctx.evidence.get("bottom_move_leaked", 0) > 0.01, ""),
        ("0塗りで漏れを除去した",
         ctx.evidence.get("leak_after") == 0.0
         and ctx.evidence.get("bottom_move_fixed", 1) < 0.01, ""),
        ("Blurで中間のウェイトが平滑化され、頭は動く",
         ctx.evidence.get("chest_middle_before_blur")
         != ctx.evidence.get("chest_middle_after_blur")
         and ctx.evidence.get("top_move_fixed", 0) > 0.05, ""),
    ]


# BL-21-08 変形テスト -------------------------------------------------------------

def _bl21_08_solve(ctx):
    cyl = _cyl(ctx)
    arm = _arm(ctx)
    before = _positions(ctx, cyl)
    ctx.a.set_pose_rotation(arm, "Chest", 0, 45.0)
    after = _positions(ctx, cyl)
    ctx.note("max_move", round(_top_moved(before, after), 4))
    ratios = []
    for edge in cyl.data.edges:
        a, b = edge.vertices
        old = math.dist(before[a], before[b])
        new = math.dist(after[a], after[b])
        if old > 1e-6:
            ratios.append(new / old)
    ctx.note("min_ratio", round(min(ratios), 4))
    ctx.note("max_ratio", round(max(ratios), 4))
    top_idx = [i for i, v in enumerate(cyl.data.vertices) if v.co[2] > 0.99]
    top_z_before = sum(before[i][2] for i in top_idx) / len(top_idx)
    top_z_after = sum(after[i][2] for i in top_idx) / len(top_idx)
    ctx.note("top_z", (round(top_z_before, 3), round(top_z_after, 3)))
    ctx.a.clear_pose(arm)


def _bl21_08_check(ctx):
    top_z = ctx.evidence.get("top_z") or (0, 0)
    return [
        ("45度曲げで上部が大きく動いた",
         ctx.evidence.get("max_move", 0) > 0.2
         and top_z[1] < top_z[0], ""),
        ("潰れ・伸びが許容範囲に収まった",
         ctx.evidence.get("min_ratio", 0) > 0.4
         and ctx.evidence.get("max_ratio", 99) < 1.8,
         f"min={ctx.evidence.get('min_ratio')} "
         f"max={ctx.evidence.get('max_ratio')}"),
    ]


# BL-21-SUMMARY ------------------------------------------------------------------

def _bl21_summary_solve(ctx):
    cyl = _cyl(ctx)
    arm = _arm(ctx)
    bottom = _vert_at(cyl, (1.0, 0.0, -1.0))
    before = _positions(ctx, cyl)
    ctx.a.set_pose_rotation(arm, "Spine", 0, 30.0)
    ctx.a.set_pose_rotation(arm, "Chest", 0, 20.0)
    bent = _positions(ctx, cyl)
    ctx.note("bottom_move_bug", round(_bottom_moved(cyl, before, bent), 4))
    ctx.note("top_move_bug", round(_top_moved(before, bent), 4))
    ctx.a.clear_pose(arm)
    ctx.a.paint_weight(cyl, "Head", (0.0, 0.0, -1.0), 1.1, 0.0)
    ctx.a.blur_weights(cyl, "Chest", (0.0, 0.0, 0.33), 1.2)
    ctx.note("leak_after", cyl.data.vertices[bottom].weights.get("Head", 0.0))
    before2 = _positions(ctx, cyl)
    ctx.a.set_pose_rotation(arm, "Spine", 0, 30.0)
    ctx.a.set_pose_rotation(arm, "Chest", 0, 20.0)
    fixed = _positions(ctx, cyl)
    ctx.note("bottom_move_fixed",
             round(_bottom_moved(cyl, before2, fixed), 4))
    ctx.note("top_move_fixed", round(_top_moved(before2, fixed), 4))
    path = ctx.path("bl21_summary.blend")
    ctx.a.save_as(path)
    ctx.note("file_exists", os.path.exists(path))


def _bl21_summary_check(ctx):
    return [
        ("曲げポーズで不具合（下端の追従）を特定した",
         ctx.evidence.get("bottom_move_bug", 0) > 0.01
         and ctx.evidence.get("top_move_bug", 0) > 0.1, ""),
        ("修正後は同じポーズで漏れ分の追従が消えた",
         ctx.evidence.get("leak_after") == 0.0
         and ctx.evidence.get("bottom_move_fixed", 9)
         < ctx.evidence.get("bottom_move_bug", 0)
         and ctx.evidence.get("top_move_fixed", 0) > 0.1, ""),
        ("保存できた", ctx.evidence.get("file_exists") is True, ""),
    ]


SOLUTIONS = {
    "BL-21-01": Solution(_bl21_01_solve, check=_bl21_01_check),
    "BL-21-02": Solution(_bl21_02_solve, setup=_setup_cylinder_chain,
                         check=_bl21_02_check),
    "BL-21-03": Solution(_bl21_03_solve, setup=_setup_cylinder_chain,
                         check=_bl21_03_check),
    "BL-21-04": Solution(_bl21_04_solve, setup=_setup_auto,
                         check=_bl21_04_check),
    "BL-21-05": Solution(_bl21_05_solve, setup=_setup_auto,
                         check=_bl21_05_check),
    "BL-21-06": Solution(_bl21_06_solve, setup=_setup_auto,
                         check=_bl21_06_check),
    "BL-21-07": Solution(_bl21_07_solve, setup=_setup_leak,
                         check=_bl21_07_check),
    "BL-21-08": Solution(_bl21_08_solve, setup=_setup_auto,
                         check=_bl21_08_check),
    "BL-21-SUMMARY": Solution(_bl21_summary_solve, setup=_setup_leak,
                              check=_bl21_summary_check),
}
