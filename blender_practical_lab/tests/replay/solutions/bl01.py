"""BL-01（インターフェースと画面構成）の解答。"""

from ..harness import Solution


def _four_areas_ok(ctx):
    types_ = ctx.a.area_types()
    timeline = any(
        area.type == "DOPESHEET_EDITOR" and area.space.mode == "TIMELINE"
        for area in ctx.a.areas())
    return (
        "VIEW_3D" in types_ and "OUTLINER" in types_
        and "PROPERTIES" in types_ and timeline
    ), types_


# BL-01-01 メイン画面の構成 ----------------------------------------------

def _bl01_01_solve(ctx):
    ctx.a.workspace("Layout")
    ok, types_ = _four_areas_ok(ctx)
    ctx.note("four_areas", ok)
    ctx.note("area_types", types_)


def _bl01_01_check(ctx):
    return [
        ("Viewport/Outliner/Properties/Timeline の4エリアがある",
         ctx.evidence.get("four_areas") is True,
         f"{ctx.evidence.get('area_types')}"),
    ]


# BL-01-02 3D Viewport ---------------------------------------------------

def _bl01_02_solve(ctx):
    ctx.a.select_only(ctx.obj("Cube"))
    ctx.note("rotation_before", tuple(ctx.a.region_3d().view_rotation))
    ctx.a.orbit(yaw_degrees=30, pitch_degrees=10)
    # Cube は選択されたまま


def _bl01_02_check(ctx):
    cube = ctx.obj("Cube")
    rotation = tuple(ctx.a.region_3d().view_rotation)
    return [
        ("Cube が選択されアクティブ",
         cube.select_get() and ctx.active() is cube, ""),
        ("視点が回転した",
         rotation != ctx.evidence.get("rotation_before"), f"{rotation}"),
    ]


# BL-01-03 Timeline --------------------------------------------------------

def _bl01_03_solve(ctx):
    ctx.a.set_frame(42)
    ctx.note("frame_start", ctx.a.scene.frame_start)
    ctx.note("frame_end", ctx.a.scene.frame_end)


def _bl01_03_check(ctx):
    return [
        ("現在フレームが移動した", ctx.a.scene.frame_current == 42,
         f"{ctx.a.scene.frame_current}"),
        ("開始・終了フレーム欄がある（既定 1 / 250）",
         ctx.evidence.get("frame_start") == 1
         and ctx.evidence.get("frame_end") == 250,
         f"{ctx.evidence.get('frame_start')}..{ctx.evidence.get('frame_end')}"),
        ("Timeline エリアがある",
         any(a.type == "DOPESHEET_EDITOR" for a in ctx.a.areas()), ""),
    ]


# BL-01-04 Outliner --------------------------------------------------------

def _bl01_04_solve(ctx):
    # Outliner で Camera を選択してから Cube を選択し直す
    ctx.a.select_only(ctx.obj("Camera"))
    ctx.poll()  # アクティブの切り替えを観測させる
    ctx.a.select_only(ctx.obj("Cube"))
    ctx.poll()


def _bl01_04_check(ctx):
    return [
        ("アクティブオブジェクトが Cube",
         ctx.active() is not None and ctx.active().name == "Cube", ""),
    ]


# BL-01-05 Properties Editor ----------------------------------------------

def _bl01_05_solve(ctx):
    ctx.note("object_ctx", ctx.a.properties_context("OBJECT"))
    ctx.note("render_ctx", ctx.a.properties_context("RENDER"))
    ctx.a.properties_context("OBJECT")


def _bl01_05_check(ctx):
    return [
        ("Render Properties へ切り替わった",
         ctx.evidence.get("render_ctx") == "RENDER", ""),
        ("Object Properties へ戻っている",
         ctx.a.properties_context() == "OBJECT", ""),
    ]


# BL-01-06 Toolbar と Sidebar ---------------------------------------------

def _bl01_06_solve(ctx):
    space = ctx.a.view_space()
    ctx.a.toggle_toolbar()
    ctx.note("toolbar_hidden", space.show_region_toolbar)
    ctx.a.toggle_toolbar()
    ctx.a.toggle_sidebar()
    ctx.note("sidebar_hidden", space.show_region_ui)
    ctx.a.toggle_sidebar()


def _bl01_06_check(ctx):
    space = ctx.a.view_space()
    return [
        ("Toolbar を非表示にできた",
         ctx.evidence.get("toolbar_hidden") is False, ""),
        ("Sidebar を非表示にできた",
         ctx.evidence.get("sidebar_hidden") is False, ""),
        ("両方とも表示に戻っている",
         space.show_region_toolbar and space.show_region_ui, ""),
    ]


# BL-01-07 エリアの分割・統合 ---------------------------------------------

def _bl01_07_solve(ctx):
    ctx.note("areas_before", ctx.a.area_types())
    view_area = next(a for a in ctx.a.areas() if a.type == "VIEW_3D")
    ctx.a.split_area(view_area)
    ctx.note("areas_split", ctx.a.area_types())
    ctx.a.workspace("Layout")  # Layout タブで既定配置に戻す


def _bl01_07_check(ctx):
    return [
        ("エリアが分割された",
         len(ctx.evidence.get("areas_split", []))
         == len(ctx.evidence.get("areas_before", [])) + 1,
         f"{ctx.evidence.get('areas_split')}"),
        ("元の Layout 構成に戻っている",
         ctx.a.area_types() == ctx.evidence.get("areas_before"),
         f"{ctx.a.area_types()}"),
    ]


# BL-01-08 Editor Type の切り替え ------------------------------------------

def _bl01_08_solve(ctx):
    view_area = next(a for a in ctx.a.areas() if a.type == "VIEW_3D")
    ctx.a.set_area_type(view_area, "IMAGE_EDITOR")
    ctx.poll()  # 切り替えを観測させる
    ctx.note("view3d_absent", "VIEW_3D" not in ctx.a.area_types())
    ctx.a.set_area_type(view_area, "VIEW_3D")
    ctx.poll()


def _bl01_08_check(ctx):
    return [
        ("別な Editor Type へ切り替わった（VIEW_3D が消えた）",
         ctx.evidence.get("view3d_absent") is True, ""),
        ("3D Viewport に戻っている",
         "VIEW_3D" in ctx.a.area_types(), f"{ctx.a.area_types()}"),
    ]


# BL-01-SUMMARY ------------------------------------------------------------

def _bl01_summary_solve(ctx):
    ok, _types = _four_areas_ok(ctx)
    ctx.note("four_areas", ok)
    space = ctx.a.view_space()
    ctx.a.toggle_toolbar()
    ctx.a.toggle_toolbar()
    ctx.a.toggle_sidebar()
    ctx.a.toggle_sidebar()
    ctx.note("bars_shown", space.show_region_toolbar and space.show_region_ui)
    view_area = next(a for a in ctx.a.areas() if a.type == "VIEW_3D")
    ctx.a.set_area_type(view_area, "IMAGE_EDITOR")
    ctx.poll()  # 切り替えを観測させる
    ctx.a.set_area_type(view_area, "VIEW_3D")
    ctx.poll()


def _bl01_summary_check(ctx):
    ok, types_ = _four_areas_ok(ctx)
    return [
        ("4エリアを確認できた", ctx.evidence.get("four_areas") is True, ""),
        ("Toolbar/Sidebar が表示に戻っている",
         ctx.evidence.get("bars_shown") is True, ""),
        ("元の Layout 構成に戻っている", ok, f"{types_}"),
    ]


SOLUTIONS = {
    "BL-01-01": Solution(_bl01_01_solve, check=_bl01_01_check),
    "BL-01-02": Solution(_bl01_02_solve, check=_bl01_02_check),
    "BL-01-03": Solution(_bl01_03_solve, check=_bl01_03_check),
    "BL-01-04": Solution(_bl01_04_solve, check=_bl01_04_check),
    "BL-01-05": Solution(_bl01_05_solve, check=_bl01_05_check),
    "BL-01-06": Solution(_bl01_06_solve, check=_bl01_06_check),
    "BL-01-07": Solution(_bl01_07_solve, check=_bl01_07_check),
    "BL-01-08": Solution(_bl01_08_solve, check=_bl01_08_check),
    "BL-01-SUMMARY": Solution(_bl01_summary_solve, check=_bl01_summary_check),
}
