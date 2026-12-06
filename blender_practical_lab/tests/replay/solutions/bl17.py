"""BL-17（Lighting）の解答。"""

import math
import os

from ..harness import Solution


def _cube(ctx):
    return ctx.obj("Cube")


def _stats(ctx):
    stats = ctx.a.render_stats()
    return {key: round(float(value), 5) for key, value in stats.items()}


def _setup_cube(ctx):
    cube = _cube(ctx)
    ctx.a.new_material(cube, "Material")
    ctx.a.set_shading("RENDERED")


def _delete_default_light(ctx):
    light = ctx.find_obj("Light")
    if light is not None:
        ctx.a.delete(light)


def _lights(ctx):
    return [obj for obj in ctx.objects() if obj.type == "LIGHT"]


# BL-17-01 ライトの基本 ----------------------------------------------------------

def _bl17_01_solve(ctx):
    light = ctx.obj("Light")
    ctx.note("shading", ctx.a.view_space().shading.type)
    ctx.note("bright_before", ctx.a.brightness((0, 0, 1)))
    ctx.a.set_location(light, (2.0, 0.0, 3.0))
    ctx.note("bright_near", ctx.a.brightness((0, 0, 1)))
    ctx.a.set_light(light, energy=300.0)
    ctx.note("bright_low_power", ctx.a.brightness((0, 0, 1)))
    ctx.a.set_light(light, energy=1000.0)
    ctx.note("bright_high_power", ctx.a.brightness((0, 0, 1)))
    ctx.note("location", tuple(round(v, 3) for v in light.location))


def _bl17_01_check(ctx):
    return [
        ("レンダー表示でライトを動かした",
         ctx.evidence.get("shading") == "RENDERED"
         and ctx.evidence.get("location") == (2.0, 0.0, 3.0), ""),
        ("近づけると明るくなった",
         ctx.evidence.get("bright_near", 0)
         > ctx.evidence.get("bright_before", 0), ""),
        ("パワーで明るさが変わった",
         ctx.evidence.get("bright_high_power", 0)
         > ctx.evidence.get("bright_low_power", 0), ""),
    ]


# BL-17-02 Point Light -----------------------------------------------------------

def _setup_point(ctx):
    _setup_cube(ctx)
    _delete_default_light(ctx)
    ctx.a.add_light("POINT", "Point", (0.0, 0.0, 3.0))


def _bl17_02_solve(ctx):
    light = ctx.obj("Point")
    ctx.a.set_light(light, energy=1000.0, shadow_soft_size=0.0)
    ctx.note("bright_near", ctx.a.brightness((0, 0, 1)))
    ctx.note("bright_far", ctx.a.brightness((3, 0, 1)))
    ctx.note("soft_hard", ctx.a.shadow_softness(light))
    ctx.a.set_light(light, shadow_soft_size=1.0)
    ctx.note("soft_soft", ctx.a.shadow_softness(light))
    ctx.a.set_light(light, shadow_soft_size=0.5)
    ctx.note("type", light.data.type)
    ctx.note("final_soft", light.data.shadow_soft_size)


def _bl17_02_check(ctx):
    return [
        ("ポイントライトを使った",
         ctx.evidence.get("type") == "POINT", ""),
        ("距離で減衰した",
         ctx.evidence.get("bright_near", 0)
         > ctx.evidence.get("bright_far", 0), ""),
        ("半径で影が柔らかくなった",
         ctx.evidence.get("soft_soft", 0)
         > ctx.evidence.get("soft_hard", 0)
         and ctx.evidence.get("final_soft") == 0.5, ""),
    ]


# BL-17-03 Sun Light -------------------------------------------------------------

def _setup_sun(ctx):
    _setup_cube(ctx)
    _delete_default_light(ctx)
    sun = ctx.a.add_light("SUN", "Sun", (0.0, 0.0, 5.0))
    ctx.a.set_light(sun, energy=3.0)


def _bl17_03_solve(ctx):
    sun = ctx.obj("Sun")
    ctx.note("bright_before", ctx.a.brightness((0, 0, 1)))
    ctx.a.set_location(sun, (10.0, 5.0, 1.0))
    ctx.note("bright_moved", ctx.a.brightness((0, 0, 1)))
    ctx.a.set_rotation(sun, (60.0, 0.0, 0.0))
    ctx.note("bright_rotated", ctx.a.brightness((0, 0, 1)))
    ctx.note("type", sun.data.type)
    ctx.note("rotation_x", round(float(sun.rotation_euler[0]), 4))


def _bl17_03_check(ctx):
    return [
        ("サンライトを使った", ctx.evidence.get("type") == "SUN", ""),
        ("移動では明るさが変わらなかった",
         abs(ctx.evidence.get("bright_before", 0)
             - ctx.evidence.get("bright_moved", 0)) < 1e-6, ""),
        ("回転で向きが変わり明るさが変わった",
         abs(ctx.evidence.get("bright_rotated", 0)
             - ctx.evidence.get("bright_moved", 0)) > 0.01
         and abs(ctx.evidence.get("rotation_x", 0)
                 - math.radians(60.0)) < 0.01, ""),
    ]


# BL-17-04 Spot Light ------------------------------------------------------------

def _setup_spot(ctx):
    _setup_cube(ctx)
    _delete_default_light(ctx)
    spot = ctx.a.add_light("SPOT", "Spot", (0.0, 0.0, 5.0))
    ctx.a.set_light(spot, energy=1000.0, spot_size=0.5, spot_blend=0.0)


def _bl17_04_solve(ctx):
    spot = ctx.obj("Spot")
    ctx.note("center", ctx.a.brightness((0, 0, 1)))
    ctx.note("edge_narrow", ctx.a.brightness((1.5, 0, 1)))
    ctx.a.set_light(spot, spot_size=1.2)
    ctx.note("edge_wide", ctx.a.brightness((1.5, 0, 1)))
    ctx.a.set_light(spot, spot_blend=1.0)
    ctx.note("edge_blend", ctx.a.brightness((1.5, 0, 1)))
    ctx.note("type", spot.data.type)
    ctx.note("size", spot.data.spot_size)
    ctx.note("blend", spot.data.spot_blend)


def _bl17_04_check(ctx):
    return [
        ("スポットライトを使った", ctx.evidence.get("type") == "SPOT", ""),
        ("中心が明るく、広げると端も明るくなった",
         ctx.evidence.get("center", 0) > ctx.evidence.get("edge_narrow", 0)
         and ctx.evidence.get("edge_wide", 0)
         > ctx.evidence.get("edge_narrow", 0), ""),
        ("ブレンドで境界が柔らかくなった",
         ctx.evidence.get("edge_blend", 0)
         >= ctx.evidence.get("edge_wide", 0)
         and ctx.evidence.get("size") == 1.2
         and ctx.evidence.get("blend") == 1.0, ""),
    ]


# BL-17-05 Area Light ------------------------------------------------------------

def _setup_area(ctx):
    _setup_cube(ctx)
    _delete_default_light(ctx)
    area = ctx.a.add_light("AREA", "Area", (0.0, 0.0, 4.0))
    ctx.a.set_light(area, energy=800.0, size=0.2)


def _bl17_05_solve(ctx):
    area = ctx.obj("Area")
    ctx.note("soft_small", ctx.a.shadow_softness(area))
    ctx.note("bright_small", ctx.a.brightness((0, 0, 1)))
    ctx.a.set_light(area, size=3.0, shape="RECTANGLE", size_y=1.5)
    ctx.note("soft_large", ctx.a.shadow_softness(area))
    ctx.note("bright_large", ctx.a.brightness((0, 0, 1)))
    ctx.note("type", area.data.type)
    ctx.note("shape", area.data.shape)
    ctx.note("size", area.data.size)
    ctx.note("size_y", area.data.size_y)


def _bl17_05_check(ctx):
    return [
        ("エリアライトを使った", ctx.evidence.get("type") == "AREA", ""),
        ("サイズを大きくすると影が柔らかくなった",
         ctx.evidence.get("soft_large", 0)
         > ctx.evidence.get("soft_small", 0)
         and ctx.evidence.get("size") == 3.0, ""),
        ("形状を長方形にした",
         ctx.evidence.get("shape") == "RECTANGLE"
         and ctx.evidence.get("size_y") == 1.5
         and ctx.evidence.get("bright_large", 0) > 0, ""),
    ]


# BL-17-06 色とパワー ------------------------------------------------------------

def _bl17_06_solve(ctx):
    light = ctx.obj("Light")
    ctx.a.set_location(light, (2.0, -2.0, 3.0))
    ctx.a.set_light(light, energy=500.0, color=(1.0, 1.0, 1.0))
    ctx.note("stats_white_low", _stats(ctx))
    ctx.a.set_light(light, color=(1.0, 0.2, 0.2))
    ctx.note("stats_red", _stats(ctx))
    ctx.a.set_light(light, energy=1500.0)
    ctx.note("stats_red_high", _stats(ctx))
    ctx.note("color", tuple(light.data.color))
    ctx.note("energy", light.data.energy)


def _bl17_06_check(ctx):
    white = ctx.evidence.get("stats_white_low") or {}
    red = ctx.evidence.get("stats_red") or {}
    high = ctx.evidence.get("stats_red_high") or {}
    return [
        ("色を変えると光の色が変わった",
         red.get("mean_r", 0) > red.get("mean_b", 0)
         and ctx.evidence.get("color") == (1.0, 0.2, 0.2), f"{red}"),
        ("パワーを上げると明るくなった",
         high.get("mean", 0) > red.get("mean", 0)
         and ctx.evidence.get("energy") == 1500.0, ""),
        ("白い光では色の偏りが小さい",
         abs(white.get("mean_r", 0) - white.get("mean_b", 0))
         < abs(red.get("mean_r", 0) - red.get("mean_b", 0)), ""),
    ]


# BL-17-07 影の調整 --------------------------------------------------------------

def _setup_shadow(ctx):
    _setup_cube(ctx)
    _delete_default_light(ctx)
    light = ctx.a.add_light("POINT", "Point", (3.0, 0.0, 3.0))
    ctx.a.set_light(light, energy=1000.0, shadow_soft_size=0.0,
                    use_shadow=True)


def _bl17_07_solve(ctx):
    light = ctx.obj("Point")
    ctx.note("dir_from_right", ctx.a.shadow_direction(light, (0, 0, 0)))
    ctx.a.set_location(light, (-3.0, 0.0, 3.0))
    ctx.note("dir_from_left", ctx.a.shadow_direction(light, (0, 0, 0)))
    ctx.note("soft_hard", ctx.a.shadow_softness(light))
    ctx.a.set_light(light, shadow_soft_size=1.0)
    ctx.note("soft_soft", ctx.a.shadow_softness(light))
    ctx.note("bright_shadow_on", ctx.a.brightness((0, 0, 1)))
    ctx.a.set_light(light, use_shadow=False)
    ctx.note("bright_shadow_off", ctx.a.brightness((0, 0, 1)))
    ctx.a.set_light(light, use_shadow=True)
    ctx.note("use_shadow", light.data.use_shadow)


def _bl17_07_check(ctx):
    right = ctx.evidence.get("dir_from_right") or (0, 0, 0)
    left = ctx.evidence.get("dir_from_left") or (0, 0, 0)
    return [
        ("ライトを移すと影の向きが反転した",
         right[0] < 0 < left[0], f"right={right} left={left}"),
        ("影の柔らかさが変わった",
         ctx.evidence.get("soft_soft", 0)
         > ctx.evidence.get("soft_hard", 0), ""),
        ("影を切ると暗部が持ち上がり、最後は有効に戻した",
         ctx.evidence.get("bright_shadow_off", 0)
         >= ctx.evidence.get("bright_shadow_on", 0)
         and ctx.evidence.get("use_shadow") is True, ""),
    ]


# BL-17-08 World照明 -------------------------------------------------------------

def _setup_world(ctx):
    _setup_cube(ctx)
    _delete_default_light(ctx)


def _bl17_08_solve(ctx):
    ctx.a.set_world(strength=0.0, color=(1.0, 1.0, 1.0))
    ctx.note("bright_zero", ctx.a.brightness((0, 0, 1)))
    ctx.a.set_world(strength=1.0)
    ctx.note("bright_one", ctx.a.brightness((0, 0, 1)))
    ctx.a.set_world(strength=0.3, color=(0.2, 0.4, 1.0))
    ctx.note("bright_final", ctx.a.brightness((0, 0, 1)))
    ctx.note("stats_blue", _stats(ctx))
    ctx.note("strength", ctx.bpy.context.scene.world.strength)
    ctx.note("color", tuple(round(v, 3) for v in
                             ctx.bpy.context.scene.world.color))


def _bl17_08_check(ctx):
    stats = ctx.evidence.get("stats_blue") or {}
    return [
        ("ワールド強さで全体の明るさが変わった",
         ctx.evidence.get("bright_one", 0)
         > ctx.evidence.get("bright_final", 0)
         > ctx.evidence.get("bright_zero", 0), ""),
        ("最終強さを0.3にした",
         ctx.evidence.get("strength") == 0.3, ""),
        ("ワールド色が青寄りになった",
         stats.get("mean_b", 0) > stats.get("mean_r", 0)
         and ctx.evidence.get("color") == (0.2, 0.4, 1.0), f"{stats}"),
    ]


# BL-17-09 三点照明 --------------------------------------------------------------

def _setup_three_point(ctx):
    _setup_cube(ctx)
    _delete_default_light(ctx)


def _build_three_point(ctx):
    key = ctx.a.add_light("POINT", "Key", (3.0, -3.0, 4.0))
    ctx.a.set_light(key, energy=1200.0)
    ctx.note("bright_key_only", ctx.a.brightness((0, 0, 1)))
    fill = ctx.a.add_light("POINT", "Fill", (-3.0, -2.0, 2.0))
    ctx.a.set_light(fill, energy=400.0)
    rim = ctx.a.add_light("SPOT", "Rim", (0.0, 4.0, 3.0))
    ctx.a.set_light(rim, energy=800.0, spot_size=1.0, spot_blend=0.5)
    ctx.a.set_rotation(rim, (-60.0, 0.0, 0.0))
    return key, fill, rim


def _bl17_09_solve(ctx):
    key, fill, rim = _build_three_point(ctx)
    ctx.note("bright_full", ctx.a.brightness((0, 0, 1)))
    ctx.note("names", sorted(obj.name for obj in _lights(ctx)))
    ctx.note("energies", [key.data.energy, fill.data.energy,
                           rim.data.energy])
    ctx.note("rim_type", rim.data.type)
    ctx.note("stats", _stats(ctx))


def _bl17_09_check(ctx):
    stats = ctx.evidence.get("stats") or {}
    return [
        ("キー・フィル・リムの3灯を置いた",
         ctx.evidence.get("names") == ["Fill", "Key", "Rim"]
         and ctx.evidence.get("rim_type") == "SPOT", ""),
        ("キーが最も強く、フィルが弱い",
         ctx.evidence.get("energies") == [1200.0, 400.0, 800.0], ""),
        ("3灯で全体が明るくなった",
         ctx.evidence.get("bright_full", 0)
         > ctx.evidence.get("bright_key_only", 0)
         and stats.get("mean", 0) > 0, ""),
    ]


# BL-17-10 Material PreviewとRender ----------------------------------------------

def _setup_preview(ctx):
    cube = _cube(ctx)
    mat = ctx.a.new_material(cube, "Material")
    ctx.a.set_base_color(mat, (0.2, 0.4, 1.0, 1.0))
    light = ctx.obj("Light")
    ctx.a.set_location(light, (2.0, -2.0, 3.0))
    ctx.a.set_light(light, energy=200.0)


def _bl17_10_solve(ctx):
    mat = _cube(ctx).data.materials[0]
    ctx.a.set_shading("MATERIAL")
    ctx.note("shading_material", ctx.a.view_space().shading.type)
    ctx.note("bright_dim", ctx.a.brightness((0, 0, 1)))
    ctx.a.set_shading("RENDERED")
    ctx.note("shading_rendered", ctx.a.view_space().shading.type)
    light = ctx.obj("Light")
    ctx.a.set_light(light, energy=1500.0)
    ctx.note("bright_bright", ctx.a.brightness((0, 0, 1)))
    ctx.note("stats", _stats(ctx))
    ctx.note("base_color",
             tuple(mat.principled().inputs["Base Color"].default_value))


def _bl17_10_check(ctx):
    stats = ctx.evidence.get("stats") or {}
    return [
        ("マテリアルプレビューとレンダー表示を切り替えた",
         ctx.evidence.get("shading_material") == "MATERIAL"
         and ctx.evidence.get("shading_rendered") == "RENDERED", ""),
        ("レンダーではライトの強さが効いた",
         ctx.evidence.get("bright_bright", 0)
         > ctx.evidence.get("bright_dim", 0), ""),
        ("マテリアル自体の色は変わっていない",
         ctx.evidence.get("base_color") == (0.2, 0.4, 1.0, 1.0)
         and stats.get("mean_b", 0) > stats.get("mean_r", 0), ""),
    ]


# BL-17-SUMMARY ------------------------------------------------------------------

def _bl17_summary_solve(ctx):
    _build_three_point(ctx)
    ctx.a.set_world(strength=0.3, color=(1.0, 1.0, 1.0))
    ctx.a.set_shading("RENDERED")
    ctx.note("stats", _stats(ctx))
    path = ctx.path("bl17_summary.blend")
    ctx.a.save_as(path)
    ctx.note("file_exists", os.path.exists(path))
    ctx.note("light_count", len(_lights(ctx)))
    ctx.note("world_strength", ctx.bpy.context.scene.world.strength)


def _bl17_summary_check(ctx):
    stats = ctx.evidence.get("stats") or {}
    return [
        ("三点照明を構築した", ctx.evidence.get("light_count") == 3, ""),
        ("ワールドで下支えした",
         ctx.evidence.get("world_strength") == 0.3, ""),
        ("レンダー結果が出て保存できた",
         stats.get("mean", 0) > 0
         and ctx.evidence.get("file_exists") is True, f"{stats}"),
    ]


SOLUTIONS = {
    "BL-17-01": Solution(_bl17_01_solve, setup=_setup_cube,
                         check=_bl17_01_check),
    "BL-17-02": Solution(_bl17_02_solve, setup=_setup_point,
                         check=_bl17_02_check),
    "BL-17-03": Solution(_bl17_03_solve, setup=_setup_sun,
                         check=_bl17_03_check),
    "BL-17-04": Solution(_bl17_04_solve, setup=_setup_spot,
                         check=_bl17_04_check),
    "BL-17-05": Solution(_bl17_05_solve, setup=_setup_area,
                         check=_bl17_05_check),
    "BL-17-06": Solution(_bl17_06_solve, setup=_setup_cube,
                         check=_bl17_06_check),
    "BL-17-07": Solution(_bl17_07_solve, setup=_setup_shadow,
                         check=_bl17_07_check),
    "BL-17-08": Solution(_bl17_08_solve, setup=_setup_world,
                         check=_bl17_08_check),
    "BL-17-09": Solution(_bl17_09_solve, setup=_setup_three_point,
                         check=_bl17_09_check),
    "BL-17-10": Solution(_bl17_10_solve, setup=_setup_preview,
                         check=_bl17_10_check),
    "BL-17-SUMMARY": Solution(_bl17_summary_solve,
                              setup=_setup_three_point,
                              check=_bl17_summary_check),
}
