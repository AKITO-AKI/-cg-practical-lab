"""BL-30（FBX Export）の解答。BL-30-05 は Tier1。"""

import json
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
    for z in (-0.33, 0.33):
        ctx.a.loopcut_at(cyl, 2, z)
    ctx.a.exit_edit()
    return cyl


def _make_rig(ctx):
    arm = ctx.a.add_armature((0.0, 0.0, -1.0))
    ctx.a.set_bone_head_tail(arm, "Bone", tail=(0.0, 0.0, -0.33))
    ctx.a.extrude_bone(arm, (0.0, 0.0, 0.66))
    ctx.a.extrude_bone(arm, (0.0, 0.0, 0.67))
    ctx.a.rename_bone(arm, "Bone", "Spine")
    ctx.a.rename_bone(arm, "Bone.001", "Chest")
    ctx.a.rename_bone(arm, "Bone.002", "Head")
    ctx.a.set_mode("OBJECT")
    ctx.a.parent_armature_auto(_cyl(ctx), arm)
    return arm


def _make_animation(ctx):
    arm = _arm(ctx)
    ctx.a.set_frame_range(1, 49)
    for frame, degrees in ((1, 0.0), (25, 20.0), (49, 0.0)):
        ctx.a.set_frame(frame)
        ctx.a.clear_pose(arm)
        ctx.a.set_pose_rotation(arm, "Spine", 0, degrees)
        ctx.a.keyframe_pose(arm, frame=frame)
    ctx.a.rename_action(ctx.a.action(arm), "Wave")
    ctx.a.set_frame(1)


def _make_texture(ctx):
    path = ctx.path("checker.png")
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\nfake")
    cyl = _cyl(ctx)
    mat = ctx.a.new_material(cyl, "Material")
    tree = mat.node_tree
    tex = ctx.a.add_node(tree, "TEX_IMAGE", "Image Texture")
    image = ctx.a.load_image(path)
    ctx.a.set_texture_image(tex, image)
    ctx.a.link_nodes(tree, tex, "Color", mat.principled(), "Base Color")
    return image


def _setup_character(ctx, animated=False, textured=False):
    _make_cylinder(ctx)
    _make_rig(ctx)
    if animated:
        _make_animation(ctx)
    if textured:
        _make_texture(ctx)


def _manifest(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _positions(ctx, obj):
    result = ctx.a.evaluated(obj)
    return [tuple(round(float(c), 4) for c in p)
            for p in result["positions"]]


# BL-30-01 FBXとは ---------------------------------------------------------------

def _bl30_01_solve(ctx):
    path = ctx.path("character.blend")
    ctx.a.save_as(path)
    ctx.note("filepath", ctx.bpy.data.filepath)
    text = ctx.a.new_text("FBXメモ")
    ctx.a.write_text(
        text,
        "FBXで渡すもの: モデル本体 / 骨（Armature） / アニメーション / "
        "テクスチャ\n見た目の細部は渡し先で再調整する。")
    ctx.note("text", text.as_string())
    ctx.note("file_exists", os.path.exists(path))


def _bl30_01_check(ctx):
    text = ctx.evidence.get("text") or ""
    return [
        (".blend形式で保存されている",
         str(ctx.evidence.get("filepath", "")).endswith(".blend")
         and ctx.evidence.get("file_exists") is True, ""),
        ("渡すものを4分類で整理した",
         all(word in text for word in
             ("モデル", "骨", "アニメーション", "テクスチャ")), ""),
    ]


# BL-30-02 Exportの基本 -----------------------------------------------------------

def _bl30_02_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.select_only(cube)
    path = ctx.path("export_test.fbx")
    ctx.a.export_fbx(path, use_selection=False)
    ctx.note("file_exists", os.path.exists(path))
    ctx.note("file_size", ctx.a.file_size(path))
    manifest = _manifest(path)
    ctx.note("objects", sorted(o["name"] for o in manifest["objects"]))


def _bl30_02_check(ctx):
    return [
        ("FBXを書き出した",
         ctx.evidence.get("file_exists") is True
         and ctx.evidence.get("file_size", 0) > 0, ""),
        ("書き出し対象が含まれている",
         "Cube" in (ctx.evidence.get("objects") or []), ""),
    ]


# BL-30-03 Scale・Rotation --------------------------------------------------------

def _setup_transformed(ctx):
    cube = ctx.obj("Cube")
    ctx.a.set_scale(cube, (2.0, 1.0, 1.0))
    ctx.a.set_rotation(cube, (0.0, 0.0, 30.0))


def _bl30_03_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.a.select_only(cube)
    ctx.note("scale", tuple(round(float(v), 3) for v in cube.scale))
    ctx.note("rotation_z", round(float(cube.rotation_euler[2]), 4))
    text = ctx.a.new_text("Transformメモ")
    ctx.a.write_text(text, "Scale (2,1,1) と Rotation Z 30度が残っている。"
                           "次のModuleでApplyする対象。")
    ctx.note("text", text.as_string())


def _bl30_03_check(ctx):
    return [
        ("ScaleとRotationの残りを確認した",
         ctx.evidence.get("scale") == (2.0, 1.0, 1.0)
         and abs(ctx.evidence.get("rotation_z", 0)
                 - math.radians(30.0)) < 0.01, ""),
        ("Apply対象として控えた",
         "Apply" in (ctx.evidence.get("text") or ""), ""),
    ]


# BL-30-04 Apply Transform ---------------------------------------------------------

def _bl30_04_solve(ctx):
    cube = ctx.obj("Cube")
    ctx.note("dims_before",
             tuple(round(float(v), 3) for v in cube.dimensions))
    ctx.a.select_only(cube)
    ctx.a.apply_transform(rotation=True, scale=True)
    ctx.note("scale_after",
             tuple(round(float(v), 3) for v in cube.scale))
    ctx.note("rotation_after",
             tuple(round(float(v), 3) for v in cube.rotation_euler))
    ctx.note("dims_after",
             tuple(round(float(v), 3) for v in cube.dimensions))


def _bl30_04_check(ctx):
    return [
        ("RotationとScaleが初期値へ戻った",
         ctx.evidence.get("scale_after") == (1.0, 1.0, 1.0)
         and ctx.evidence.get("rotation_after") == (0.0, 0.0, 0.0), ""),
        ("見た目の寸法は保たれた",
         ctx.evidence.get("dims_before") == ctx.evidence.get("dims_after"),
         ""),
    ]


# BL-30-05 Armature設定（Tier1） ---------------------------------------------------

def _setup_bl30_05(ctx):
    # 適用前は Armature 無し（自動条件 FAIL）から始める
    _make_cylinder(ctx)


def _bl30_05_solve(ctx):
    cyl = _cyl(ctx)
    arm = _make_rig(ctx)
    mods = [(m.type, m.object.name if getattr(m, "object", None) else None)
            for m in cyl.modifiers]
    ctx.note("modifiers", mods)
    before = _positions(ctx, cyl)
    ctx.a.set_pose_rotation(arm, "Spine", 0, 30.0)
    after = _positions(ctx, cyl)
    ctx.note("max_move",
             round(max(math.dist(a, b) for a, b in zip(before, after)), 4))
    ctx.a.clear_pose(arm)
    ctx.a.select_only(cyl)
    ctx.a.select_add(arm)
    path = ctx.path("rigged.fbx")
    ctx.a.export_fbx(path, use_selection=True)
    manifest = _manifest(path)
    ctx.note("exported",
             sorted(o["name"] for o in manifest["objects"]))


def _bl30_05_check(ctx):
    return [
        ("メッシュとArmatureが揃い、モディファイア参照が正しい",
         ("ARMATURE", "Armature") in (ctx.evidence.get("modifiers") or []),
         ""),
        ("ポーズでメッシュが追随した",
         ctx.evidence.get("max_move", 0) > 0.1, ""),
        ("書き出し対象に両方が入った",
         ctx.evidence.get("exported") == ["Armature", "Cylinder"], ""),
    ]


# BL-30-06 Animation Export --------------------------------------------------------

def _bl30_06_solve(ctx):
    arm = _arm(ctx)
    action = ctx.a.action(arm)
    ctx.note("action_name", action.name if action else None)
    ctx.note("action_frames", action.keyframe_frames() if action else [])
    path = ctx.path("character_walk.fbx")
    ctx.a.export_fbx(path, bake_anim=True)
    ctx.note("file_exists", os.path.exists(path))
    ctx.a.new_file()
    imported = ctx.a.import_fbx(path)
    ctx.note("imported", sorted(imported))
    imported_arm = ctx.find_obj("Armature")
    ctx.note("imported_action_frames",
             ctx.a.action(imported_arm).keyframe_frames()
             if imported_arm and ctx.a.action(imported_arm) else [])
    ctx.a.set_frame(1)
    pose1 = ctx.a.evaluate_pose(imported_arm)["Head"]["tail"]
    ctx.a.set_frame(25)
    pose25 = ctx.a.evaluate_pose(imported_arm)["Head"]["tail"]
    ctx.note("pose_moved",
             round(math.dist(tuple(pose1), tuple(pose25)), 4))


def _bl30_06_check(ctx):
    return [
        ("アニメーション付きで書き出した",
         ctx.evidence.get("action_name") == "Wave"
         and ctx.evidence.get("file_exists") is True, ""),
        ("読み戻して再生で動いた",
         "Armature" in (ctx.evidence.get("imported") or [])
         and ctx.evidence.get("imported_action_frames") == [1, 25, 49]
         and ctx.evidence.get("pose_moved", 0) > 0.05, ""),
    ]


# BL-30-07 Material・Textureの扱い -------------------------------------------------

def _bl30_07_solve(ctx):
    folder = ctx.a.make_dirs(ctx.path("export"))
    path = os.path.join(folder, "character.fbx")
    ctx.a.export_fbx(path, path_mode="COPY")
    manifest = _manifest(path)
    ctx.note("textures", manifest.get("textures"))
    copied = os.path.join(folder, "checker.png")
    ctx.note("texture_copied", os.path.exists(copied))
    embedded_path = os.path.join(folder, "character_embedded.fbx")
    ctx.a.export_fbx(embedded_path, path_mode="EMBED")
    embedded = _manifest(embedded_path)
    ctx.note("embedded_textures", embedded.get("textures"))


def _bl30_07_check(ctx):
    textures = ctx.evidence.get("textures") or []
    embedded = ctx.evidence.get("embedded_textures") or []
    return [
        ("Copyでテクスチャが同梱された",
         any("checker.png" in str(t) for t in textures)
         and ctx.evidence.get("texture_copied") is True, f"{textures}"),
        ("埋め込みでもテクスチャ情報が入った",
         len(embedded) > 0, f"{embedded}"),
    ]


# BL-30-08 出力ファイルの確認 -------------------------------------------------------

def _setup_bl30_08(ctx):
    _setup_character(ctx, animated=True, textured=True)
    path = ctx.path("character.fbx")
    ctx.a.export_fbx(path, path_mode="COPY", bake_anim=True)


def _bl30_08_solve(ctx):
    path = ctx.path("character.fbx")
    ctx.note("file_info", (os.path.basename(path), ctx.a.file_size(path)))
    original_dims = tuple(round(float(v), 3)
                           for v in _cyl(ctx).dimensions)
    ctx.a.new_file()
    imported = ctx.a.import_fbx(path)
    ctx.note("imported", sorted(imported))
    cyl = ctx.find_obj("Cylinder")
    arm = ctx.find_obj("Armature")
    ctx.note("model_verts", len(cyl.data.vertices) if cyl else 0)
    ctx.note("dims_ratio",
             round(float(cyl.dimensions[0]) / original_dims[0], 3)
             if cyl else None)
    ctx.note("armature_exists", arm is not None)
    ctx.note("action_frames",
             ctx.a.action(arm).keyframe_frames()
             if arm and ctx.a.action(arm) else [])


def _bl30_08_check(ctx):
    name, size = ctx.evidence.get("file_info") or ("", 0)
    return [
        ("場所・名前・サイズを記録した",
         name == "character.fbx" and size > 0, ""),
        ("読み戻しで形状と骨とアニメーションが確認できた",
         ctx.evidence.get("model_verts", 0) > 0
         and ctx.evidence.get("armature_exists") is True
         and ctx.evidence.get("action_frames") == [1, 25, 49], ""),
        ("スケールが100倍等になっていない",
         ctx.evidence.get("dims_ratio") == 1.0, ""),
    ]


# BL-30-SUMMARY ------------------------------------------------------------------

def _bl30_summary_solve(ctx):
    cyl = _cyl(ctx)
    ctx.a.select_only(cyl)
    ctx.a.apply_transform(rotation=True, scale=True)
    path = ctx.path("character_full.fbx")
    ctx.a.export_fbx(path, path_mode="COPY", bake_anim=True)
    ctx.a.new_file()
    imported = ctx.a.import_fbx(path)
    cyl2 = ctx.find_obj("Cylinder")
    arm2 = ctx.find_obj("Armature")
    has_texture = False
    if cyl2 is not None:
        for mat in cyl2.data.materials:
            if mat is not None and mat.node_tree is not None:
                tex = mat.node_tree.find("TEX_IMAGE")
                if tex is not None and tex.image is not None:
                    has_texture = True
    ctx.note("checks", {
        "model": cyl2 is not None and len(cyl2.data.vertices) > 0,
        "armature": arm2 is not None,
        "animation": bool(arm2 and ctx.a.action(arm2)
                          and ctx.a.action(arm2).keyframe_frames()),
        "texture": has_texture,
    })
    ctx.note("imported", sorted(imported))


def _bl30_summary_check(ctx):
    checks = ctx.evidence.get("checks") or {}
    return [
        ("形状・骨・アニメーション・テクスチャの4点が揃った",
         all(checks.get(k) for k in
             ("model", "armature", "animation", "texture")),
         f"{checks}"),
    ]


SOLUTIONS = {
    "BL-30-01": Solution(_bl30_01_solve,
                         setup=lambda ctx: _setup_character(ctx),
                         check=_bl30_01_check),
    "BL-30-02": Solution(_bl30_02_solve, check=_bl30_02_check),
    "BL-30-03": Solution(_bl30_03_solve, setup=_setup_transformed,
                         check=_bl30_03_check),
    "BL-30-04": Solution(_bl30_04_solve, setup=_setup_transformed,
                         check=_bl30_04_check),
    "BL-30-05": Solution(_bl30_05_solve, setup=_setup_bl30_05,
                         check=_bl30_05_check),
    "BL-30-06": Solution(_bl30_06_solve,
                         setup=lambda ctx: _setup_character(
                             ctx, animated=True),
                         check=_bl30_06_check),
    "BL-30-07": Solution(_bl30_07_solve,
                         setup=lambda ctx: _setup_character(
                             ctx, animated=True, textured=True),
                         check=_bl30_07_check),
    "BL-30-08": Solution(_bl30_08_solve, setup=_setup_bl30_08,
                         check=_bl30_08_check),
    "BL-30-SUMMARY": Solution(_bl30_summary_solve,
                              setup=lambda ctx: _setup_character(
                                  ctx, animated=True, textured=True),
                              check=_bl30_summary_check),
}
