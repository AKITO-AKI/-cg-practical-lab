"""BL-04（オブジェクト管理）の解答。

Module 間の引き継ぎ（追加したオブジェクト等）は setup で前 Module の
到達状態を再現する。
"""

from ..harness import Solution, identity


def _primitive_of(ctx, obj):
    descriptor = identity.descriptor_from_object(
        obj, list(ctx.bpy.data.collections))
    return descriptor.get("primitive")


def _after_04_02(ctx):
    ctx.a.add_primitive("cube")
    ctx.a.add_primitive("uv_sphere")
    ctx.a.add_primitive("cylinder")


def _after_04_03(ctx):
    _after_04_02(ctx)
    ctx.a.move_axis(ctx.obj("Cube.001"), "X", 2.0)
    ctx.a.move_axis(ctx.obj("Sphere"), "Y", 2.0)
    ctx.a.move_axis(ctx.obj("Cylinder"), "X", -2.0)
    ctx.a.deselect_all()


def _after_04_05(ctx):
    _after_04_03(ctx)
    sphere = ctx.obj("Sphere")
    ctx.a.duplicate(sphere, linked=False, offset=(3.0, 0.0, 0.0))
    ctx.a.duplicate(ctx.obj("Sphere"), linked=True, offset=(0.0, -3.0, 0.0))


def _after_04_06(ctx):
    _after_04_05(ctx)
    ctx.a.delete(ctx.obj("Sphere.001"))
    ctx.a.delete(ctx.obj("Sphere.002"))


def _after_04_08(ctx):
    _after_04_06(ctx)
    ctx.a.rename(ctx.obj("Sphere"), "Ball")
    ctx.a.rename(ctx.obj("Cylinder"), "Pillar")


# BL-04-01 Object Mode -----------------------------------------------------

def _bl04_01_solve(ctx):
    ctx.a.select_only(ctx.obj("Cube"))
    ctx.note("mode_before", ctx.bpy.context.mode)
    ctx.a.tab()
    ctx.note("mode_edit", ctx.bpy.context.mode)
    ctx.note("verts", len(ctx.obj("Cube").data.vertices))
    ctx.a.tab()


def _bl04_01_check(ctx):
    return [
        ("Tab で Edit Mode へ切り替わった",
         ctx.evidence.get("mode_edit") == "EDIT_MESH",
         f"{ctx.evidence.get('mode_edit')}"),
        ("頂点が表示される状態（メッシュに頂点がある）",
         ctx.evidence.get("verts") == 8, f"{ctx.evidence.get('verts')}"),
        ("Object Mode に戻っている",
         ctx.bpy.context.mode == "OBJECT", ctx.bpy.context.mode),
    ]


# BL-04-02 オブジェクトの追加 ----------------------------------------------

def _bl04_02_solve(ctx):
    _after_04_02(ctx)


def _bl04_02_check(ctx):
    names = sorted(o.name for o in ctx.objects())
    return [
        ("オブジェクトが合計6個",
         names == ["Camera", "Cube", "Cube.001", "Cylinder", "Light",
                   "Sphere"], f"{names}"),
        ("Cube.001 は立方体", _primitive_of(ctx, ctx.obj("Cube.001"))
         == "cube", ""),
        ("Sphere は UV球", _primitive_of(ctx, ctx.obj("Sphere"))
         == "uv_sphere", ""),
        ("Cylinder は円柱", _primitive_of(ctx, ctx.obj("Cylinder"))
         == "cylinder", ""),
    ]


# BL-04-03 単体選択 --------------------------------------------------------

def _bl04_03_setup(ctx):
    _after_04_02(ctx)


def _bl04_03_solve(ctx):
    ctx.a.move_axis(ctx.obj("Cube.001"), "X", 2.0)
    ctx.a.move_axis(ctx.obj("Sphere"), "Y", 2.0)
    ctx.a.move_axis(ctx.obj("Cylinder"), "X", -2.0)
    ctx.a.select_only(ctx.obj("Sphere"))
    ctx.note("selected_sphere", [o.name for o in ctx.selected()])
    ctx.a.select_only(ctx.obj("Cylinder"))  # Outliner で選択
    ctx.note("selected_cylinder", [o.name for o in ctx.selected()])
    ctx.a.deselect_all()


def _bl04_03_check(ctx):
    positions = {
        name: tuple(float(v) for v in ctx.obj(name).location)
        for name in ("Cube.001", "Sphere", "Cylinder")
    }
    return [
        ("3つが重ならないよう配置された",
         positions == {"Cube.001": (2.0, 0.0, 0.0),
                       "Sphere": (0.0, 2.0, 0.0),
                       "Cylinder": (-2.0, 0.0, 0.0)}, f"{positions}"),
        ("ビューポートで Sphere だけ選択できた",
         ctx.evidence.get("selected_sphere") == ["Sphere"], ""),
        ("Outliner で Cylinder だけ選択できた",
         ctx.evidence.get("selected_cylinder") == ["Cylinder"], ""),
        ("選択をすべて解除できた", ctx.selected() == [], ""),
    ]


# BL-04-04 複数選択とアクティブオブジェクト --------------------------------

def _bl04_04_setup(ctx):
    _after_04_03(ctx)


def _bl04_04_solve(ctx):
    ctx.a.select_only(ctx.obj("Cube.001"))
    ctx.a.select_add(ctx.obj("Sphere"))
    ctx.note("active_after_second", ctx.active().name)
    ctx.note("two_selected", sorted(o.name for o in ctx.selected()))
    ctx.a.select_add(ctx.obj("Cylinder"))
    ctx.note("three_selected", sorted(o.name for o in ctx.selected()))
    ctx.a.select_toggle(ctx.obj("Sphere"))


def _bl04_04_check(ctx):
    return [
        ("2つ目追加でアクティブが Sphere になった",
         ctx.evidence.get("active_after_second") == "Sphere"
         and ctx.evidence.get("two_selected") == ["Cube.001", "Sphere"],
         ""),
        ("3つ選択できた",
         ctx.evidence.get("three_selected")
         == ["Cube.001", "Cylinder", "Sphere"], ""),
        ("Sphere だけ選択から外れた",
         sorted(o.name for o in ctx.selected())
         == ["Cube.001", "Cylinder"],
         f"{[o.name for o in ctx.selected()]}"),
    ]


# BL-04-05 複製とリンク複製 ------------------------------------------------

def _bl04_05_setup(ctx):
    _after_04_03(ctx)


def _bl04_05_solve(ctx):
    sphere = ctx.obj("Sphere")
    plain = ctx.a.duplicate(sphere, linked=False, offset=(3.0, 0.0, 0.0))
    ctx.note("plain_name", plain.name)
    linked = ctx.a.duplicate(ctx.obj("Sphere"), linked=True,
                             offset=(0.0, -3.0, 0.0))
    ctx.note("linked_name", linked.name)
    original_v0 = tuple(float(v) for v in
                        ctx.obj("Sphere").data.vertices[0].co)
    ctx.note("v0_before", original_v0)
    # リンク複製を編集して追従を確認する
    ctx.a.enter_edit(ctx.obj("Sphere.002"))
    ctx.a.select_verts(ctx.obj("Sphere.002"), [0])
    ctx.a.translate_verts(ctx.obj("Sphere.002"), (0.3, 0.0, 0.0))
    ctx.a.exit_edit()
    ctx.note("sphere_v0_after_edit", tuple(float(v) for v in
                                           ctx.obj("Sphere").data.vertices[0].co))
    ctx.note("plain_v0_after_edit", tuple(float(v) for v in
                                          ctx.obj("Sphere.001").data.vertices[0].co))
    ctx.a.undo()  # 変形を Ctrl+Z で戻す


def _bl04_05_check(ctx):
    sphere = ctx.obj("Sphere")
    plain = ctx.obj("Sphere.001")
    linked = ctx.obj("Sphere.002")
    v0_after_undo = tuple(float(v) for v in sphere.data.vertices[0].co)
    return [
        ("通常複製 Sphere.001 が作られた",
         ctx.evidence.get("plain_name") == "Sphere.001", ""),
        ("リンク複製 Sphere.002 が作られた",
         ctx.evidence.get("linked_name") == "Sphere.002", ""),
        ("リンク複製の編集が元 Sphere に追従した",
         ctx.evidence.get("sphere_v0_after_edit")
         != ctx.evidence.get("v0_before")
         and abs(ctx.evidence["sphere_v0_after_edit"][0]
                 - ctx.evidence["v0_before"][0] - 0.3) < 1e-6,
         f"{ctx.evidence.get('v0_before')} -> "
         f"{ctx.evidence.get('sphere_v0_after_edit')}"),
        ("通常複製は編集に追従しなかった",
         ctx.evidence.get("plain_v0_after_edit")
         == ctx.evidence.get("v0_before"), ""),
        ("Sphere と Sphere.002 がメッシュを共有している",
         sphere.data is linked.data and sphere.data.name == "Sphere", ""),
        ("Sphere.001 は別メッシュ",
         plain.data is not sphere.data
         and plain.data.name == "Sphere.001", ""),
        ("Ctrl+Z で変形が戻った", v0_after_undo
         == ctx.evidence.get("v0_before"), f"{v0_after_undo}"),
    ]


# BL-04-06 オブジェクトの削除 ----------------------------------------------

def _bl04_06_setup(ctx):
    _after_04_05(ctx)


def _bl04_06_solve(ctx):
    ctx.a.delete(ctx.obj("Sphere.001"))
    ctx.note("after_first_delete", sorted(o.name for o in ctx.objects()))
    ctx.a.delete(ctx.obj("Sphere.002"))


def _bl04_06_check(ctx):
    names = sorted(o.name for o in ctx.objects())
    return [
        ("Sphere.001 が削除された",
         "Sphere.001" not in ctx.evidence.get("after_first_delete", [])
         and "Sphere" in ctx.evidence.get("after_first_delete", []), ""),
        ("元の6つのオブジェクトがすべて残っている",
         names == ["Camera", "Cube", "Cube.001", "Cylinder", "Light",
                   "Sphere"], f"{names}"),
    ]


# BL-04-07 非表示・再表示 --------------------------------------------------

def _bl04_07_setup(ctx):
    _after_04_06(ctx)


def _bl04_07_solve(ctx):
    cylinder = ctx.obj("Cylinder")
    ctx.a.select_only(cylinder)
    ctx.a.hide(cylinder)
    ctx.note("hidden_by_h", ctx.obj("Cylinder").hide_get())
    ctx.a.unhide_all()
    ctx.note("shown_by_alt_h", ctx.obj("Cylinder").hide_get())
    ctx.a.set_visible(ctx.obj("Cylinder"), False)  # 目のアイコン
    ctx.note("hidden_by_eye", ctx.obj("Cylinder").hide_get())
    ctx.a.set_visible(ctx.obj("Cylinder"), True)


def _bl04_07_check(ctx):
    return [
        ("H で非表示にできた", ctx.evidence.get("hidden_by_h") is True, ""),
        ("Alt+H で再表示できた",
         ctx.evidence.get("shown_by_alt_h") is False, ""),
        ("目アイコンで非表示にできた",
         ctx.evidence.get("hidden_by_eye") is True, ""),
        ("すべてのオブジェクトが表示されている",
         all(not o.hide_get() for o in ctx.objects()), ""),
    ]


# BL-04-08 名前変更 --------------------------------------------------------

def _bl04_08_setup(ctx):
    _after_04_06(ctx)


def _bl04_08_solve(ctx):
    ctx.a.rename(ctx.obj("Sphere"), "Ball")
    ctx.a.rename(ctx.obj("Cylinder"), "Pillar")


def _bl04_08_check(ctx):
    ball = ctx.find_obj("Ball")
    pillar = ctx.find_obj("Pillar")
    return [
        ("球の名前が Ball になっている", ball is not None, ""),
        ("円柱の名前が Pillar になっている", pillar is not None, ""),
        ("メッシュデータ名は元のまま",
         ball is not None and pillar is not None
         and ball.data.name == "Sphere"
         and pillar.data.name == "Cylinder",
         f"{ball.data.name if ball else None} / "
         f"{pillar.data.name if pillar else None}"),
    ]


# BL-04-09 Collection による整理 -------------------------------------------

def _bl04_09_setup(ctx):
    _after_04_08(ctx)


def _bl04_09_solve(ctx):
    collection = ctx.a.new_collection("PracticeObjects")
    for name in ("Cube.001", "Ball", "Pillar"):
        ctx.a.move_to_collection(ctx.obj(name), collection)
    # M キーで同じコレクションへ移動（変化なしの確認）
    ctx.a.move_to_collection(ctx.obj("Cube.001"), collection)
    ctx.a.set_collection_visible(collection, False)
    ctx.note("members_hidden", [
        ctx.a.is_visible(ctx.obj(name))
        for name in ("Cube.001", "Ball", "Pillar")])
    ctx.a.set_collection_visible(collection, True)


def _bl04_09_check(ctx):
    collection = next(
        (c for c in ctx.bpy.data.collections
         if c.name == "PracticeObjects"), None)
    members = sorted(o.name for o in collection.objects) if collection else []
    return [
        ("PracticeObjects コレクションが作られた",
         collection is not None, ""),
        ("3つのオブジェクトが中へ整理されている",
         members == ["Ball", "Cube.001", "Pillar"], f"{members}"),
        ("コレクション単位で非表示にできた",
         ctx.evidence.get("members_hidden") == [False, False, False],
         f"{ctx.evidence.get('members_hidden')}"),
        ("表示に戻っている",
         collection is not None and not collection.hide_viewport
         and all(ctx.a.is_visible(ctx.obj(name))
                 for name in ("Cube.001", "Ball", "Pillar")), ""),
    ]


# BL-04-SUMMARY ------------------------------------------------------------

def _bl04_summary_solve(ctx):
    ctx.a.new_file()
    ctx.a.add_primitive("uv_sphere")
    ctx.a.add_primitive("cylinder")
    ctx.a.move_axis(ctx.obj("Sphere"), "Y", 2.0)
    ctx.a.move_axis(ctx.obj("Cylinder"), "Y", -2.0)
    duplicated = ctx.a.duplicate(ctx.obj("Sphere"), linked=False,
                                 offset=(3.0, 0.0, 0.0))
    ctx.a.rename(duplicated, "Ball2")
    collection = ctx.a.new_collection("SummaryObjects")
    for name in ("Sphere", "Ball2", "Cylinder"):
        ctx.a.move_to_collection(ctx.obj(name), collection)
    ctx.a.hide(ctx.obj("Cylinder"))
    ctx.a.unhide_all()


def _bl04_summary_check(ctx):
    collection = next(
        (c for c in ctx.bpy.data.collections
         if c.name == "SummaryObjects"), None)
    members = sorted(o.name for o in collection.objects) if collection else []
    return [
        ("SummaryObjects の中に Sphere・Ball2・Cylinder が整理されている",
         members == ["Ball2", "Cylinder", "Sphere"], f"{members}"),
        ("複製側が Ball2 に名前変更されている",
         ctx.find_obj("Ball2") is not None
         and _primitive_of(ctx, ctx.obj("Ball2")) == "uv_sphere", ""),
        ("すべてのオブジェクトが表示されている",
         all(ctx.a.is_visible(o) for o in ctx.objects()), ""),
    ]


SOLUTIONS = {
    "BL-04-01": Solution(_bl04_01_solve, check=_bl04_01_check),
    "BL-04-02": Solution(_bl04_02_solve, check=_bl04_02_check),
    "BL-04-03": Solution(_bl04_03_solve, setup=_bl04_03_setup,
                         check=_bl04_03_check),
    "BL-04-04": Solution(_bl04_04_solve, setup=_bl04_04_setup,
                         check=_bl04_04_check),
    "BL-04-05": Solution(_bl04_05_solve, setup=_bl04_05_setup,
                         check=_bl04_05_check),
    "BL-04-06": Solution(_bl04_06_solve, setup=_bl04_06_setup,
                         check=_bl04_06_check),
    "BL-04-07": Solution(_bl04_07_solve, setup=_bl04_07_setup,
                         check=_bl04_07_check),
    "BL-04-08": Solution(_bl04_08_solve, setup=_bl04_08_setup,
                         check=_bl04_08_check),
    "BL-04-09": Solution(_bl04_09_solve, setup=_bl04_09_setup,
                         check=_bl04_09_check),
    "BL-04-SUMMARY": Solution(_bl04_summary_solve,
                              check=_bl04_summary_check),
}
