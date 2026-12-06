"""BL-03（プロジェクト・ファイル管理）の解答。"""

import json
import os

from ..harness import Solution


def _make_bl00_file(ctx):
    """BL-00 で保存した BL00_practice.blend を前提ファイルとして用意する。"""
    path = ctx.path("BL00_practice.blend")
    ctx.a.save_as(path)
    return path


def _read_manifest(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# BL-03-01 .blendファイルとデータブロック ---------------------------------

def _bl03_01_solve(ctx):
    ctx.a.outliner_display_mode("BLENDER_FILE")
    ctx.note("objects", sorted(o.name for o in ctx.objects()))
    ctx.note("meshes", sorted({
        o.data.name for o in ctx.objects()
        if o.type == "MESH" and o.data is not None}))
    ctx.a.outliner_display_mode("VIEW_LAYER")


def _bl03_01_check(ctx):
    return [
        ("Objects フォルダに3つある",
         ctx.evidence.get("objects") == ["Camera", "Cube", "Light"],
         f"{ctx.evidence.get('objects')}"),
        ("Meshes フォルダに Cube メッシュが1つある",
         ctx.evidence.get("meshes") == ["Cube"],
         f"{ctx.evidence.get('meshes')}"),
        ("View Layer 表示に戻っている",
         ctx.a.outliner_display_mode() == "VIEW_LAYER", ""),
    ]


# BL-03-02 Save と Save As -------------------------------------------------

def _bl03_02_solve(ctx):
    ctx.a.move_axis(ctx.obj("Cube"), "X", 1.0)
    ctx.a.save_as(ctx.path("BL03_practice.blend"))
    ctx.note("saved_name", os.path.basename(ctx.bpy.data.filepath))
    ctx.a.save_as(ctx.path("BL03_practice_work.blend"))


def _bl03_02_check(ctx):
    return [
        ("Ctrl+S 相当で BL03_practice.blend に保存できた",
         ctx.evidence.get("saved_name") == "BL03_practice.blend"
         and os.path.exists(ctx.path("BL03_practice.blend")), ""),
        ("Save As 後、作業ファイルが work 側に切り替わっている",
         os.path.basename(ctx.bpy.data.filepath)
         == "BL03_practice_work.blend"
         and os.path.exists(ctx.path("BL03_practice_work.blend")),
         ctx.bpy.data.filepath),
        ("Cube の移動が保存内容に含まれている",
         float(ctx.obj("Cube").location[0]) == 1.0, ""),
    ]


# BL-03-03 バージョン付き保存 ----------------------------------------------

def _bl03_03_solve(ctx):
    ctx.a.save_as(ctx.path("BL03_asset_v01.blend"))
    ctx.a.scale(ctx.obj("Cube"), 1.5)
    ctx.a.save_as(ctx.path("BL03_asset_v02.blend"))
    ctx.a.open_file(ctx.path("BL03_asset_v01.blend"))
    ctx.note("v01_scale",
             tuple(float(v) for v in ctx.obj("Cube").scale))
    ctx.a.open_file(ctx.path("BL03_asset_v02.blend"))


def _bl03_03_check(ctx):
    scale = tuple(float(v) for v in ctx.obj("Cube").scale)
    return [
        ("v01 と v02 の両ファイルが存在する",
         os.path.exists(ctx.path("BL03_asset_v01.blend"))
         and os.path.exists(ctx.path("BL03_asset_v02.blend")), ""),
        ("v01 を開くと拡大前の状態が再現される",
         ctx.evidence.get("v01_scale") == (1.0, 1.0, 1.0),
         f"{ctx.evidence.get('v01_scale')}"),
        ("v02 を開くと拡大後の状態が再現される",
         scale == (1.5, 1.5, 1.5), f"{scale}"),
    ]


# BL-03-04 Auto Save と Recovery -------------------------------------------

def _bl03_04_solve(ctx):
    ctx.a.set_autosave(2, enabled=True)
    ctx.note("save_versions", ctx.a.prefs().filepaths.save_versions)


def _bl03_04_check(ctx):
    filepaths = ctx.a.prefs().filepaths
    return [
        ("自動保存が有効でタイマーが2分",
         filepaths.use_auto_save_temporary_files
         and filepaths.auto_save_time == 2,
         f"{filepaths.auto_save_time}"),
        ("Save Versions が1以上",
         ctx.evidence.get("save_versions", 0) >= 1,
         f"{ctx.evidence.get('save_versions')}"),
    ]


# BL-03-05 外部アセットの読み込み ------------------------------------------

def _bl03_05_setup(ctx):
    _make_bl00_file(ctx)


def _bl03_05_solve(ctx):
    ctx.a.new_file()
    appended = ctx.a.append(ctx.path("BL00_practice.blend"), "Cube")
    ctx.note("appended_name", appended.name if appended else None)
    ctx.a.move(appended, (1.0, 0.0, 0.0))
    result = ctx.a.set_mode("EDIT")
    ctx.note("edit_result", sorted(result))
    ctx.a.set_mode("OBJECT")


def _bl03_05_check(ctx):
    appended = ctx.find_obj("Cube.001")
    return [
        ("アペンドで Cube.001 が追加された",
         appended is not None
         and ctx.evidence.get("appended_name") == "Cube.001",
         f"{ctx.evidence.get('appended_name')}"),
        ("取り込んだオブジェクトを動かせた",
         appended is not None
         and float(appended.location[0]) == 1.0,
         f"{tuple(appended.location) if appended else None}"),
        ("Edit Mode に入れた（コピーとして編集可能）",
         ctx.evidence.get("edit_result") == ["FINISHED"],
         f"{ctx.evidence.get('edit_result')}"),
    ]


# BL-03-06 Append と Link --------------------------------------------------

def _bl03_06_setup(ctx):
    _bl03_05_setup(ctx)
    _bl03_05_solve(ctx)


def _bl03_06_solve(ctx):
    linked = ctx.a.link(ctx.path("BL00_practice.blend"), "Cube")
    ctx.note("linked_name", linked.name if linked else None)
    ctx.note("linked_library", linked.library if linked else None)
    ctx.a.select_only(linked)
    result = ctx.a.set_mode("EDIT")
    ctx.note("linked_edit_result", sorted(result))
    ctx.note("mode_after_linked_edit", ctx.bpy.context.mode)
    appended = ctx.obj("Cube.001")
    ctx.a.select_only(appended)
    result = ctx.a.set_mode("EDIT")
    ctx.note("appended_edit_result", sorted(result))
    ctx.a.set_mode("OBJECT")


def _bl03_06_check(ctx):
    linked = ctx.find_obj(ctx.evidence.get("linked_name") or "")
    return [
        ("リンクで取り込まれた（ライブラリ参照を持つ）",
         linked is not None and linked.library is not None,
         f"{ctx.evidence.get('linked_name')} "
         f"library={ctx.evidence.get('linked_library')}"),
        ("リンク側は Edit Mode に入れなかった",
         ctx.evidence.get("linked_edit_result") == ["CANCELLED"]
         and ctx.evidence.get("mode_after_linked_edit") == "OBJECT",
         f"{ctx.evidence.get('linked_edit_result')}"),
        ("Append 側は Edit Mode に入れた",
         ctx.evidence.get("appended_edit_result") == ["FINISHED"],
         f"{ctx.evidence.get('appended_edit_result')}"),
    ]


# BL-03-07 外部データのPack ------------------------------------------------

def _bl03_07_setup(ctx):
    image = ctx.bpy.data.images.new("reference.png")
    image.save(ctx.path("reference.png"))
    ctx.a.save_as(ctx.path("BL03_pack.blend"))


def _bl03_07_solve(ctx):
    ref = ctx.a.add_reference_image(ctx.path("reference.png"))
    ctx.note("ref_name", ref.name)
    ctx.a.pack_all()
    ctx.note("packed_count", sum(
        1 for image in ctx.bpy.data.images if image.packed_file is not None))
    ctx.a.save()


def _bl03_07_check(ctx):
    manifest = _read_manifest(ctx.bpy.data.filepath)
    packed_in_file = any(
        image.get("packed") for image in manifest.get("images", []))
    ref = ctx.find_obj(ctx.evidence.get("ref_name") or "")
    return [
        ("参照画像が取り込まれている",
         ref is not None and ref.empty_display_type == "IMAGE",
         f"{ctx.evidence.get('ref_name')}"),
        ("リソースがパックされた",
         ctx.evidence.get("packed_count", 0) >= 1,
         f"{ctx.evidence.get('packed_count')}"),
        ("保存ファイル内にパック済み画像が埋め込まれている",
         packed_in_file and ctx.bpy.data.is_saved, ""),
    ]


# BL-03-SUMMARY ------------------------------------------------------------

def _bl03_summary_setup(ctx):
    _make_bl00_file(ctx)


def _bl03_summary_solve(ctx):
    ctx.a.new_file()
    ctx.a.save_as(ctx.path("BL03_final_v01.blend"))
    ctx.a.append(ctx.path("BL00_practice.blend"), "Cube")
    ctx.a.scale(ctx.obj("Cube"), 1.3)
    ctx.a.save_as(ctx.path("BL03_final_v02.blend"))


def _bl03_summary_check(ctx):
    v01 = _read_manifest(ctx.path("BL03_final_v01.blend"))
    v02 = _read_manifest(ctx.path("BL03_final_v02.blend"))
    v01_names = {o["name"] for o in v01.get("objects", [])}
    v02_names = {o["name"] for o in v02.get("objects", [])}
    v02_cube = next(
        (o for o in v02.get("objects", []) if o["name"] == "Cube"), {})
    return [
        ("v01 と v02 の2ファイルが作られた",
         os.path.exists(ctx.path("BL03_final_v01.blend"))
         and os.path.exists(ctx.path("BL03_final_v02.blend")), ""),
        ("v01 には取り込んだ Cube が含まれていない",
         "Cube.001" not in v01_names, f"{sorted(v01_names)}"),
        ("v02 には取り込んだ Cube.001 と拡大が含まれている",
         "Cube.001" in v02_names
         and v02_cube.get("scale") == [1.3, 1.3, 1.3],
         f"{sorted(v02_names)} scale={v02_cube.get('scale')}"),
        ("タイトル表示が v02 になっている",
         os.path.basename(ctx.bpy.data.filepath) == "BL03_final_v02.blend",
         ctx.bpy.data.filepath),
    ]


SOLUTIONS = {
    "BL-03-01": Solution(_bl03_01_solve, check=_bl03_01_check),
    "BL-03-02": Solution(_bl03_02_solve, check=_bl03_02_check),
    "BL-03-03": Solution(_bl03_03_solve, check=_bl03_03_check),
    "BL-03-04": Solution(_bl03_04_solve, check=_bl03_04_check),
    "BL-03-05": Solution(_bl03_05_solve, setup=_bl03_05_setup,
                         check=_bl03_05_check),
    "BL-03-06": Solution(_bl03_06_solve, setup=_bl03_06_setup,
                         check=_bl03_06_check),
    "BL-03-07": Solution(_bl03_07_solve, setup=_bl03_07_setup,
                         check=_bl03_07_check),
    "BL-03-SUMMARY": Solution(_bl03_summary_solve,
                              setup=_bl03_summary_setup,
                              check=_bl03_summary_check),
}
