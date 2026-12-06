"""BL-00（Blender導入・初期設定）の解答。"""

import os

from ..harness import Solution


def _projects(ctx):
    path = ctx.path("CG_PRACTICAL_LAB", "Blender", "Projects")
    os.makedirs(path, exist_ok=True)
    return path


# BL-00-01 教材の使い方と3DCGの基本 -------------------------------------

def _bl00_01_solve(ctx):
    ctx.a.select_only(ctx.obj("Cube"))
    ctx.a.select_only(ctx.obj("Camera"))
    ctx.a.select_only(ctx.obj("Light"))
    # 「確認する」はハーネスの適用後判定で押される


def _bl00_01_check(ctx):
    from ..harness import session_mod
    history = session_mod.get_selection_history(ctx.session, ctx.module_id)
    names = {entry["name"] for entry in history}
    return [
        ("選択履歴に Cube/Camera/Light が入っている",
         {"Cube", "Camera", "Light"} <= names, f"history={sorted(names)}"),
    ]


# BL-00-02 Blenderのインストールと起動 -----------------------------------

def _bl00_02_solve(ctx):
    # 起動・バージョン確認・Splash を閉じる（いずれも観察）
    ctx.note("version", tuple(ctx.bpy.app.version))
    ctx.note("initial_objects", sorted(o.name for o in ctx.objects()))


def _bl00_02_check(ctx):
    version = ctx.evidence.get("version", (0, 0, 0))
    return [
        ("バージョンが 5.3 以上", version >= (5, 3, 0), f"version={version}"),
        ("初期シーンが表示されている",
         ctx.evidence.get("initial_objects") == ["Camera", "Cube", "Light"],
         f"{ctx.evidence.get('initial_objects')}"),
    ]


# BL-00-03 初回起動とスタートアップ画面 ----------------------------------

def _bl00_03_solve(ctx):
    ctx.note("outliner", sorted(o.name for o in ctx.objects()))
    # Outliner で Cube / Camera / Light を順にクリックして選択する
    for name in ("Cube", "Camera", "Light"):
        ctx.a.select_only(ctx.obj(name))
        ctx.poll()


def _bl00_03_check(ctx):
    names = ctx.evidence.get("outliner", [])
    return [
        ("Outliner に Cube/Camera/Light がある",
         names == ["Camera", "Cube", "Light"], f"{names}"),
    ]


# BL-00-04 ワークスペースの基本 ------------------------------------------

def _bl00_04_solve(ctx):
    ctx.note("layout_areas", ctx.a.area_types())
    ctx.a.workspace("Modeling")
    ctx.poll()  # 切り替えを観測させる
    ctx.note("modeling_areas", ctx.a.area_types())
    ctx.a.workspace("Layout")
    ctx.poll()


def _bl00_04_check(ctx):
    return [
        ("Layout に戻っている",
         ctx.bpy.context.workspace.name == "Layout",
         ctx.bpy.context.workspace.name),
        ("Modeling へ切り替わった（エリア構成が変わった）",
         ctx.evidence.get("modeling_areas") != ctx.evidence.get("layout_areas"),
         f"layout={ctx.evidence.get('layout_areas')} "
         f"modeling={ctx.evidence.get('modeling_areas')}"),
    ]


# BL-00-05 Preferencesの基本設定 -----------------------------------------

def _bl00_05_solve(ctx):
    prefs = ctx.a.prefs()
    ctx.note("keymap_preset", prefs.keymap_preset)
    # Tooltips を一度 OFF にしてから ON に戻す（設定の場所を覚える）
    ctx.a.set_tooltips(False)
    ctx.poll()  # OFF を観測させる
    ctx.a.set_tooltips(True)
    ctx.poll()


def _bl00_05_check(ctx):
    return [
        ("Tooltips が有効", ctx.a.prefs().view.show_tooltips is True, ""),
        ("Keymap プリセットが既定の Blender",
         ctx.evidence.get("keymap_preset") == "Blender",
         f"{ctx.evidence.get('keymap_preset')}"),
    ]


# BL-00-06 プロジェクトファイルと.blend形式 ------------------------------

def _bl00_06_solve(ctx):
    projects = _projects(ctx)
    ctx.a.save_as(os.path.join(projects, "BL00_practice.blend"))


def _bl00_06_check(ctx):
    filepath = ctx.bpy.data.filepath
    return [
        ("BL00_practice.blend が保存されている",
         os.path.basename(filepath) == "BL00_practice.blend"
         and os.path.exists(filepath), filepath),
        ("保存済み状態", ctx.bpy.data.is_saved is True, ""),
    ]


# BL-00-07 保存・別名保存・バックアップ ----------------------------------

def _bl00_07_setup(ctx):
    _bl00_06_solve(ctx)


def _bl00_07_solve(ctx):
    ctx.a.save()  # 上書き保存
    projects = _projects(ctx)
    ctx.a.save_as(os.path.join(projects, "BL00_practice_v02.blend"))


def _bl00_07_check(ctx):
    projects = _projects(ctx)
    original = os.path.join(projects, "BL00_practice.blend")
    v02 = os.path.join(projects, "BL00_practice_v02.blend")
    return [
        ("元ファイルと別名ファイルの両方が存在する",
         os.path.exists(original) and os.path.exists(v02),
         f"original={os.path.exists(original)} v02={os.path.exists(v02)}"),
        ("作業ファイルが v02 に切り替わっている",
         os.path.basename(ctx.bpy.data.filepath) == "BL00_practice_v02.blend",
         ctx.bpy.data.filepath),
    ]


# BL-00-SUMMARY ----------------------------------------------------------

def _bl00_summary_setup(ctx):
    _bl00_07_setup(ctx)
    _bl00_07_solve(ctx)


def _bl00_summary_solve(ctx):
    # ワークスペースを切り替えて Layout へ戻す
    ctx.a.workspace("Modeling")
    ctx.poll()
    ctx.a.workspace("Layout")
    ctx.poll()
    ctx.note("workspace", ctx.bpy.context.workspace.name)
    ctx.note("tooltips", ctx.a.prefs().view.show_tooltips)
    projects = _projects(ctx)
    summary_path = os.path.join(projects, "BL00_summary.blend")
    ctx.a.save_as(summary_path)
    ctx.a.open_file(summary_path)


def _bl00_summary_check(ctx):
    names = sorted(o.name for o in ctx.objects())
    return [
        ("開き直したファイルに Cube/Camera/Light が揃っている",
         names == ["Camera", "Cube", "Light"], f"{names}"),
        ("作業ファイルが BL00_summary.blend",
         os.path.basename(ctx.bpy.data.filepath) == "BL00_summary.blend",
         ctx.bpy.data.filepath),
    ]


SOLUTIONS = {
    "BL-00-01": Solution(_bl00_01_solve, check=_bl00_01_check),
    "BL-00-02": Solution(_bl00_02_solve, check=_bl00_02_check),
    "BL-00-03": Solution(_bl00_03_solve, check=_bl00_03_check),
    "BL-00-04": Solution(_bl00_04_solve, check=_bl00_04_check),
    "BL-00-05": Solution(_bl00_05_solve, check=_bl00_05_check),
    "BL-00-06": Solution(_bl00_06_solve, check=_bl00_06_check),
    "BL-00-07": Solution(_bl00_07_solve, setup=_bl00_07_setup,
                         check=_bl00_07_check),
    "BL-00-SUMMARY": Solution(_bl00_summary_solve,
                              setup=_bl00_summary_setup,
                              check=_bl00_summary_check),
}
