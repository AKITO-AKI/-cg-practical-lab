"""BL-32（アセット制作・管理）の解答。BL-32-02 / BL-32-05 は Tier1。

BL-32-08 と BL-32-SUMMARY は Unity 側の最終確認が達成条件のため、
findings.py の UNCOVERED（EXTERNAL_APP）に登録する。
"""

import json
import math
import os
import re

from ..harness import Solution


def _make_part(ctx, name, dims, location):
    """原点を底面中心に置いた部品を作る。"""
    part = ctx.a.add_primitive("cube", location=(location[0], location[1],
                                                 dims[2] / 2.0))
    ctx.a.rename(part, name)
    ctx.a.set_dimensions(part, dims)
    ctx.a.set_cursor((location[0], location[1], 0.0))
    ctx.a.select_only(part)
    ctx.a.set_origin("ORIGIN_CURSOR")
    ctx.a.set_location(part, (location[0], location[1], 0.0))
    return part


def _build_parts(ctx):
    collection = ctx.a.practice_collection("BL-32")
    floor = _make_part(ctx, "MOD_Floor", (2.0, 2.0, 0.2), (0.0, 0.0, 0.0))
    wall = _make_part(ctx, "MOD_Wall", (2.0, 0.2, 2.0), (0.0, 1.0, 0.0))
    pillar = _make_part(ctx, "MOD_Pillar", (0.4, 0.4, 2.0), (1.0, 0.0, 0.0))
    for part in (floor, wall, pillar):
        ctx.a.move_to_collection(part, collection)
    return collection, floor, wall, pillar


def _setup_parts(ctx):
    _build_parts(ctx)


def _setup_parts_materials(ctx):
    _collection, floor, wall, pillar = _build_parts(ctx)
    wood = ctx.a.new_material(floor, "MAT_Wood")
    ctx.a.assign_material(wall, 0, wood)
    ctx.a.new_material(pillar, "MAT_Stone")


def _bbox(obj):
    result_min = [float("inf")] * 3
    result_max = [float("-inf")] * 3
    for vert in obj.data.vertices:
        world = obj.local_to_world(vert.co)
        for k in range(3):
            result_min[k] = min(result_min[k], float(world[k]))
            result_max[k] = max(result_max[k], float(world[k]))
    return tuple(result_min), tuple(result_max)


def _origin_bottom_center(obj):
    bbox_min, bbox_max = _bbox(obj)
    center_x = (bbox_min[0] + bbox_max[0]) / 2.0
    center_y = (bbox_min[1] + bbox_max[1]) / 2.0
    return (abs(float(obj.location[0]) - center_x) < 0.01
            and abs(float(obj.location[1]) - center_y) < 0.01
            and abs(float(obj.location[2]) - bbox_min[2]) < 0.01)


# BL-32-01 アセット設計 -----------------------------------------------------------

def _bl32_01_solve(ctx):
    text = ctx.a.new_text("AssetList")
    ctx.a.write_text(text, "\n".join([
        "部屋の一角",
        "MOD_Floor 繰り返し",
        "MOD_Wall 繰り返し",
        "MOD_Pillar 繰り返し",
        "MOD_Crate 単独",
    ]))
    ctx.note("text", text.as_string())


def _bl32_01_check(ctx):
    text = ctx.evidence.get("text") or ""
    return [
        ("MOD_命名の部品リストを作った",
         all(name in text for name in
             ("MOD_Floor", "MOD_Wall", "MOD_Pillar", "MOD_Crate")), ""),
        ("繰り返し／単独に分類した",
         text.count("繰り返し") == 3 and "単独" in text, ""),
    ]


# BL-32-02 モジュラーアセット（Tier1） ---------------------------------------------

def _bl32_02_solve(ctx):
    collection, floor, wall, pillar = _build_parts(ctx)
    ctx.note("collection_name", collection.name)
    ctx.note("dims", {part.name: tuple(round(float(v), 3)
                                        for v in part.dimensions)
                       for part in (floor, wall, pillar)})
    ctx.note("origins_ok",
             {part.name: _origin_bottom_center(part)
              for part in (floor, wall, pillar)})
    duplicate = ctx.a.duplicate(floor, linked=False, offset=(2.0, 0.0, 0.0))
    ctx.a.move_to_collection(duplicate, collection)
    floor_max_x = _bbox(floor)[1][0]
    dup_min_x = _bbox(duplicate)[0][0]
    ctx.note("gap", round(dup_min_x - floor_max_x, 4))
    members = [obj.name for obj in collection.objects]
    ctx.note("members", sorted(members))


def _bl32_02_check(ctx):
    dims = ctx.evidence.get("dims") or {}
    return [
        ("練習エリアへMOD_部品3点を置いた",
         ctx.evidence.get("collection_name") == "PL_Practice_BL-32"
         and {"MOD_Floor", "MOD_Wall", "MOD_Pillar"}
         <= set(ctx.evidence.get("members") or []), ""),
        ("幅2m基準で寸法を揃えた",
         dims.get("MOD_Floor", (0,))[0] == 2.0
         and dims.get("MOD_Wall", (0,))[0] == 2.0, ""),
        ("原点が底面中心にある",
         all((ctx.evidence.get("origins_ok") or {}).values()), ""),
        ("複製して隙間なく並んだ",
         abs(ctx.evidence.get("gap", 9)) < 0.01, ""),
    ]


# BL-32-03 再利用可能なモデル -----------------------------------------------------

def _bl32_03_solve(ctx):
    pillar = ctx.obj("MOD_Pillar")
    dup1 = ctx.a.duplicate(pillar, linked=True, offset=(1.0, 0.0, 0.0))
    dup2 = ctx.a.duplicate(pillar, linked=True, offset=(2.0, 0.0, 0.0))
    ctx.note("linked", [dup1.data is pillar.data, dup2.data is pillar.data])
    centers_before = [round(float(o.geometry_center_world()[2]), 4)
                      for o in (pillar, dup1, dup2)]
    ctx.a.enter_edit(pillar)
    ctx.a.select_all_elements(pillar)
    ctx.a.translate_verts(pillar, (0.0, 0.0, 0.2))
    ctx.a.exit_edit()
    centers_after = [round(float(o.geometry_center_world()[2]), 4)
                     for o in (pillar, dup1, dup2)]
    ctx.note("centers_before", centers_before)
    ctx.note("centers_after", centers_after)
    names = [pillar.name, dup1.name, dup2.name]
    ctx.a.undo()
    restored = [ctx.obj(name) for name in names]
    ctx.note("centers_restored",
             [round(float(o.geometry_center_world()[2]), 4)
              for o in restored])


def _bl32_03_check(ctx):
    before = ctx.evidence.get("centers_before") or []
    after = ctx.evidence.get("centers_after") or []
    return [
        ("リンク複製を2つ作った",
         ctx.evidence.get("linked") == [True, True], ""),
        ("1つの編集が全複製へ反映された",
         len(before) == 3 and len(after) == 3
         and all(abs((a - b) - 0.2) < 0.01 for a, b in zip(after, before)),
         f"{before} -> {after}"),
        ("Undoで変形が戻った",
         ctx.evidence.get("centers_restored") == before, ""),
    ]


# BL-32-04 ポリゴン数管理 ---------------------------------------------------------

def _setup_bl32_04(ctx):
    _build_parts(ctx)
    heavy = ctx.a.add_primitive("uv_sphere", location=(-2.0, 0.0, 1.0))
    ctx.a.rename(heavy, "MOD_Heavy")
    mod = ctx.a.add_modifier(heavy, "SUBSURF")
    ctx.a.set_modifier(heavy, mod.name, levels=3)


def _bl32_04_solve(ctx):
    ctx.a.set_overlay(show_stats=True)
    space = ctx.a.view_space()
    ctx.note("show_stats", getattr(space.overlay, "show_stats", None))
    counts = {}
    for name in ("MOD_Floor", "MOD_Wall", "MOD_Pillar", "MOD_Heavy"):
        obj = ctx.obj(name)
        counts[name] = ctx.a.evaluated(obj)["tris"]
    ctx.note("tris_before", counts)
    heavy = ctx.obj("MOD_Heavy")
    mod = heavy.modifiers[-1]
    ctx.a.set_modifier(heavy, mod.name, levels=1)
    ctx.note("tris_after", ctx.a.evaluated(heavy)["tris"])


def _bl32_04_check(ctx):
    before = ctx.evidence.get("tris_before") or {}
    return [
        ("Statistics表示を有効にした",
         ctx.evidence.get("show_stats") is True, ""),
        ("部品ごとの三角形数を記録した",
         set(before.keys())
         == {"MOD_Floor", "MOD_Wall", "MOD_Pillar", "MOD_Heavy"}
         and before.get("MOD_Heavy", 0) > before.get("MOD_Floor", 0),
         f"{before}"),
        ("削減で三角形数が減った",
         ctx.evidence.get("tris_after", 10 ** 9)
         < before.get("MOD_Heavy", 0), ""),
    ]


# BL-32-05 UV・Materialの整理（Tier1） ---------------------------------------------

def _bl32_05_solve(ctx):
    floor = ctx.obj("MOD_Floor")
    wall = ctx.obj("MOD_Wall")
    pillar = ctx.obj("MOD_Pillar")
    ctx.note("uv_counts",
             {part.name: len(part.data.uv_layers)
              for part in (floor, wall, pillar)})
    wood = ctx.a.new_material(floor, "MAT_Wood")
    ctx.a.assign_material(wall, 0, wood)
    stone = ctx.a.new_material(pillar, "MAT_Stone")
    ctx.note("slot_materials",
             {part.name: [m.name if m else None
                          for m in part.data.materials]
              for part in (floor, wall, pillar)})
    # 判定エンジンと同じ数え方（割り当て済みスロットのみ）でも3以上
    ctx.note("assigned_slot_total",
             sum(1 for part in (floor, wall, pillar)
                 for slot in part.material_slots
                 if slot.material is not None))
    ctx.note("shared_wood", wall.data.materials[0] is wood)
    ctx.note("material_names",
             sorted(m.name for m in ctx.bpy.data.materials))
    ctx.note("stone_name", stone.name)


def _bl32_05_check(ctx):
    slots = ctx.evidence.get("slot_materials") or {}
    return [
        ("各部品にUVマップがある",
         all(v >= 1 for v in (ctx.evidence.get("uv_counts") or {}).values()),
         ""),
        ("MAT_命名でマテリアルを割り当てた",
         slots.get("MOD_Floor") == ["MAT_Wood"]
         and slots.get("MOD_Wall") == ["MAT_Wood"]
         and slots.get("MOD_Pillar") == ["MAT_Stone"], ""),
        ("割り当て済みスロット合計が3以上（空スロットでは合格しない）",
         (ctx.evidence.get("assigned_slot_total") or 0) >= 3,
         f"{ctx.evidence.get('assigned_slot_total')}"),
        ("共有でマテリアル総数を整理した",
         ctx.evidence.get("shared_wood") is True
         and ctx.evidence.get("material_names") == ["MAT_Stone", "MAT_Wood"],
         ""),
    ]


# BL-32-06 FBX運用 ----------------------------------------------------------------

def _bl32_06_solve(ctx):
    folder = ctx.a.make_dirs(ctx.path("fbx"))
    paths = {}
    for name in ("MOD_Floor", "MOD_Wall", "MOD_Pillar"):
        part = ctx.obj(name)
        ctx.a.select_only(part)
        path = os.path.join(folder, f"{name}.fbx")
        ctx.a.export_fbx(path, use_selection=True)
        paths[name] = path
    ctx.note("exported", {name: os.path.exists(path)
                           for name, path in paths.items()})
    floor = ctx.obj("MOD_Floor")
    ctx.a.set_dimensions(floor, (2.2, 2.0, 0.2))
    ctx.a.save_as(ctx.path("modular.blend"))
    size_before = ctx.a.file_size(paths["MOD_Floor"])
    ctx.a.select_only(floor)
    ctx.a.export_fbx(paths["MOD_Floor"], use_selection=True)
    ctx.note("size_before", size_before)
    ctx.note("size_after", ctx.a.file_size(paths["MOD_Floor"]))
    ctx.a.new_file()
    ctx.a.import_fbx(paths["MOD_Floor"])
    imported = ctx.find_obj("MOD_Floor")
    ctx.note("imported_dims",
             tuple(round(float(v), 3) for v in imported.dimensions)
             if imported else None)


def _bl32_06_check(ctx):
    return [
        ("部品別にFBX書き出しした",
         all((ctx.evidence.get("exported") or {}).values()), ""),
        ("同名上書きで再書き出しした",
         ctx.evidence.get("size_after", 0) > 0, ""),
        ("読み戻しで修正が反映された",
         (ctx.evidence.get("imported_dims") or (0,))[0] == 2.2,
         f"{ctx.evidence.get('imported_dims')}"),
    ]


# BL-32-07 ファイル・フォルダ構成 ---------------------------------------------------

def _bl32_07_solve(ctx):
    root = ctx.path("project")
    folders = {}
    for name in ("blend", "fbx", "textures"):
        folders[name] = ctx.a.make_dirs(os.path.join(root, name))
    blend_path = os.path.join(folders["blend"], "modular.blend")
    ctx.a.save_as(blend_path)
    fbx_path = os.path.join(folders["fbx"], "modular.fbx")
    ctx.a.export_fbx(fbx_path)
    texture_src = ctx.path("checker.png")
    with open(texture_src, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\nfake")
    texture_dst = os.path.join(folders["textures"], "checker.png")
    ctx.a.copy_file(texture_src, texture_dst)
    bad_path = os.path.join(folders["fbx"], "MOD floor.fbx")
    ctx.a.copy_file(fbx_path, bad_path)
    fixed_path = os.path.join(folders["fbx"], "MOD_Floor.fbx")
    ctx.a.move_file(bad_path, fixed_path)
    files = []
    for folder in folders.values():
        files.extend(os.path.join(folder, name)
                     for name in os.listdir(folder))
    ctx.note("folders_exist",
             {name: os.path.isdir(path) for name, path in folders.items()})
    ctx.note("files_exist", {path: os.path.exists(path) for path in
                              (blend_path, fbx_path, texture_dst,
                               fixed_path)})
    ctx.note("bad_name_gone", not os.path.exists(bad_path))
    pattern = re.compile(r"^[A-Za-z0-9_.-]+$")
    ctx.note("names_ok",
             all(pattern.match(os.path.basename(path)) for path in files))


def _bl32_07_check(ctx):
    return [
        ("blend/fbx/texturesの構成を作った",
         all((ctx.evidence.get("folders_exist") or {}).values())
         and all((ctx.evidence.get("files_exist") or {}).values()), ""),
        ("命名規則外の名前を直した",
         ctx.evidence.get("bad_name_gone") is True
         and ctx.evidence.get("names_ok") is True, ""),
    ]


SOLUTIONS = {
    "BL-32-01": Solution(_bl32_01_solve, check=_bl32_01_check),
    "BL-32-02": Solution(_bl32_02_solve, check=_bl32_02_check),
    "BL-32-03": Solution(_bl32_03_solve, setup=_setup_parts,
                         check=_bl32_03_check),
    "BL-32-04": Solution(_bl32_04_solve, setup=_setup_bl32_04,
                         check=_bl32_04_check),
    "BL-32-05": Solution(_bl32_05_solve, setup=_setup_parts,
                         check=_bl32_05_check),
    "BL-32-06": Solution(_bl32_06_solve, setup=_setup_parts_materials,
                         check=_bl32_06_check),
    "BL-32-07": Solution(_bl32_07_solve, setup=_setup_parts_materials,
                         check=_bl32_07_check),
}
