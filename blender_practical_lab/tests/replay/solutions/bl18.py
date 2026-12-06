"""BL-18（Camera・Rendering）の解答。"""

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


def _camera_frame(ctx, obj):
    """カメラ枠内・クリップ内にあるかを幾何計算で判定する。"""
    cam = ctx.bpy.context.scene.camera
    data = cam.data
    center = obj.geometry_center_world()
    to_obj = ctx.stub._vsub(center, cam.location)
    dist = ctx.stub._vlen(to_obj)
    dims = obj.dimensions
    radius = math.sqrt(sum((float(d) / 2.0) ** 2 for d in dims))
    if not (data.clip_start < dist < data.clip_end):
        return {"in_frame": False, "dist": round(dist, 3),
                "fraction": 0.0}
    if data.type == "ORTHO":
        rot = ctx.stub._mat_from_euler(cam.rotation_euler)
        right = ctx.stub._mat_vec(rot, ctx.stub.Vec([1.0, 0.0, 0.0]))
        up = ctx.stub._mat_vec(rot, ctx.stub.Vec([0.0, 1.0, 0.0]))
        half_w = data.ortho_scale / 2.0
        half_h = half_w * 9.0 / 16.0
        xs = []
        ys = []
        for vert in obj.data.vertices:
            rel = ctx.stub._vsub(obj.local_to_world(vert.co), cam.location)
            xs.append(ctx.stub._vdot(rel, right))
            ys.append(ctx.stub._vdot(rel, up))
        in_frame = (max(abs(v) for v in xs) < half_w
                    and max(abs(v) for v in ys) < half_h)
        fraction = max(abs(v) for v in xs) / half_w if half_w else 0.0
        return {"in_frame": bool(in_frame), "dist": round(dist, 3),
                "fraction": round(fraction, 4)}
    forward = ctx.stub._light_direction(cam)
    cos_angle = ctx.stub._vdot(ctx.stub._vnorm(to_obj), forward)
    angle = math.acos(max(-1.0, min(1.0, cos_angle)))
    fov = 2.0 * math.atan(18.0 / data.lens)
    angular_radius = math.atan(radius / dist) if dist else 0.0
    return {"in_frame": bool(angle + angular_radius < fov / 2.0),
            "dist": round(dist, 3),
            "fraction": round(angular_radius / (fov / 2.0), 4)}


# BL-18-01 カメラビュー ----------------------------------------------------------

def _bl18_01_solve(ctx):
    cube = _cube(ctx)
    ctx.a.camera_view()
    ctx.note("perspective", ctx.a.region_3d().view_perspective)
    ctx.note("frame_center", _camera_frame(ctx, cube))
    ctx.a.set_location(cube, (12.0, 12.0, 0.0))
    ctx.note("frame_outside", _camera_frame(ctx, cube))
    ctx.a.set_location(cube, (0.0, 0.0, 0.0))
    ctx.note("frame_back", _camera_frame(ctx, cube))


def _bl18_01_check(ctx):
    return [
        ("カメラビューに入った",
         ctx.evidence.get("perspective") == "CAMERA", ""),
        ("中央のCubeは枠内",
         (ctx.evidence.get("frame_center") or {}).get("in_frame") is True,
         ""),
        ("枠外へ出すと外れ、戻すと入る",
         (ctx.evidence.get("frame_outside") or {}).get("in_frame") is False
         and (ctx.evidence.get("frame_back") or {}).get("in_frame") is True,
         ""),
    ]


# BL-18-02 カメラをビューに合わせる ----------------------------------------------

def _bl18_02_solve(ctx):
    cube = _cube(ctx)
    cam = ctx.bpy.context.scene.camera
    ctx.note("cam_loc_before", tuple(round(v, 3) for v in cam.location))
    ctx.a.orbit(yaw_degrees=35.0, pitch_degrees=-10.0)
    ctx.a.align_camera_to_view()
    ctx.note("cam_loc_after", tuple(round(v, 3) for v in cam.location))
    ctx.note("frame_aligned", _camera_frame(ctx, cube))
    ctx.a.camera_view()
    ctx.a.set_lock_camera(True)
    ctx.note("lock_camera", ctx.a.view_space().lock_camera)
    ctx.a.move(cube, (0.5, 0.0, 0.0))
    ctx.note("frame_after_move", _camera_frame(ctx, cube))


def _bl18_02_check(ctx):
    return [
        ("カメラがビュー位置へ移動した",
         ctx.evidence.get("cam_loc_before")
         != ctx.evidence.get("cam_loc_after"), ""),
        ("合わせたカメラでCubeが枠内に入る",
         (ctx.evidence.get("frame_aligned") or {}).get("in_frame") is True,
         ""),
        ("カメラロックを有効にして調整した",
         ctx.evidence.get("lock_camera") is True
         and (ctx.evidence.get("frame_after_move") or {}).get("in_frame")
         is True, ""),
    ]


# BL-18-03 焦点距離 --------------------------------------------------------------

def _bl18_03_solve(ctx):
    cube = _cube(ctx)
    ctx.a.camera_view()
    ctx.a.set_camera(lens=24.0)
    ctx.note("frame_24", _camera_frame(ctx, cube))
    ctx.a.set_camera(lens=85.0)
    ctx.note("frame_85", _camera_frame(ctx, cube))
    ctx.a.set_camera(lens=50.0)
    ctx.note("frame_50", _camera_frame(ctx, cube))
    ctx.note("lens", ctx.bpy.context.scene.camera.data.lens)


def _bl18_03_check(ctx):
    f24 = (ctx.evidence.get("frame_24") or {}).get("fraction", 0)
    f50 = (ctx.evidence.get("frame_50") or {}).get("fraction", 0)
    f85 = (ctx.evidence.get("frame_85") or {}).get("fraction", 0)
    return [
        ("24mmでは小さく、85mmでは大きく写る",
         f24 < f50 < f85, f"24={f24} 50={f50} 85={f85}"),
        ("最終焦点距離を50mmにした",
         ctx.evidence.get("lens") == 50.0, ""),
    ]


# BL-18-04 透視・平行投影 --------------------------------------------------------

def _bl18_04_solve(ctx):
    cube = _cube(ctx)
    ctx.a.camera_view()
    ctx.a.set_camera(type="PERSP", lens=50.0)
    ctx.note("frame_persp", _camera_frame(ctx, cube))
    ctx.a.set_camera(type="ORTHO", ortho_scale=10.0)
    ctx.note("frame_ortho_wide", _camera_frame(ctx, cube))
    ctx.a.set_camera(ortho_scale=6.0)
    ctx.note("frame_ortho_close", _camera_frame(ctx, cube))
    data = ctx.bpy.context.scene.camera.data
    ctx.note("type", data.type)
    ctx.note("ortho_scale", data.ortho_scale)


def _bl18_04_check(ctx):
    wide = (ctx.evidence.get("frame_ortho_wide") or {}).get("fraction", 0)
    close = (ctx.evidence.get("frame_ortho_close") or {}).get("fraction", 0)
    return [
        ("平行投影へ切り替えた",
         ctx.evidence.get("type") == "ORTHO", ""),
        ("Ortho Scaleを小さくすると大きく写る",
         close > wide and ctx.evidence.get("ortho_scale") == 6.0,
         f"wide={wide} close={close}"),
        ("透視でも平行でも枠内に収まる",
         (ctx.evidence.get("frame_persp") or {}).get("in_frame") is True
         and (ctx.evidence.get("frame_ortho_close") or {}).get("in_frame")
         is True, ""),
    ]


# BL-18-05 Clip ------------------------------------------------------------------

def _bl18_05_solve(ctx):
    cube = _cube(ctx)
    ctx.a.camera_view()
    ctx.a.set_camera(clip_start=0.1, clip_end=5.0)
    ctx.note("frame_end5", _camera_frame(ctx, cube))
    ctx.a.set_camera(clip_end=100.0)
    ctx.note("frame_end100", _camera_frame(ctx, cube))
    ctx.a.set_camera(clip_start=2.0)
    ctx.note("clip_start_2", ctx.bpy.context.scene.camera.data.clip_start)
    ctx.a.set_camera(clip_start=0.1)
    data = ctx.bpy.context.scene.camera.data
    ctx.note("clip_start", data.clip_start)
    ctx.note("clip_end", data.clip_end)
    ctx.note("frame_final", _camera_frame(ctx, cube))


def _bl18_05_check(ctx):
    end5 = ctx.evidence.get("frame_end5") or {}
    end100 = ctx.evidence.get("frame_end100") or {}
    return [
        ("Clip終了5では距離外で写らない",
         end5.get("in_frame") is False and end5.get("dist", 0) > 5.0,
         f"{end5}"),
        ("Clip終了100で写るようになった",
         end100.get("in_frame") is True, ""),
        ("最終Clipは開始0.1・終了100",
         ctx.evidence.get("clip_start") == 0.1
         and ctx.evidence.get("clip_end") == 100.0
         and (ctx.evidence.get("frame_final") or {}).get("in_frame")
         is True, ""),
    ]


# BL-18-06 被写界深度 ------------------------------------------------------------

def _setup_dof(ctx):
    _setup_cube(ctx)
    ctx.a.add_primitive("uv_sphere", location=(3.0, -3.0, 2.0))
    ctx.a.add_primitive("cone", location=(-3.0, 3.0, 2.0))


def _bl18_06_solve(ctx):
    cube = _cube(ctx)
    ctx.a.camera_view()
    ctx.a.set_camera(use_dof=True, focus_object=cube,
                     aperture_fstop=1.4)
    ctx.note("stats_f14", _stats(ctx))
    ctx.a.set_camera(aperture_fstop=5.6)
    ctx.note("stats_f56", _stats(ctx))
    dof = ctx.bpy.context.scene.camera.data.dof
    ctx.note("use_dof", dof.use_dof)
    ctx.note("focus_name", dof.focus_object.name if dof.focus_object else None)
    ctx.note("fstop", dof.aperture_fstop)


def _bl18_06_check(ctx):
    f14 = ctx.evidence.get("stats_f14") or {}
    f56 = ctx.evidence.get("stats_f56") or {}
    return [
        ("DOFを有効にしてCubeへ焦点を合わせた",
         ctx.evidence.get("use_dof") is True
         and ctx.evidence.get("focus_name") == "Cube", ""),
        ("F1.4ではぼけが強く、F5.6で弱くなった",
         f14.get("variance", 0) < f56.get("variance", 0)
         and ctx.evidence.get("fstop") == 5.6,
         f"f14={f14} f56={f56}"),
    ]


# BL-18-07 レンダーエンジン ------------------------------------------------------

def _bl18_07_solve(ctx):
    ctx.a.set_render_settings(engine="BLENDER_EEVEE_NEXT")
    ctx.note("stats_eevee", _stats(ctx))
    ctx.a.set_render_settings(engine="CYCLES", cycles_samples=32,
                              denoise=False)
    ctx.note("stats_cycles", _stats(ctx))
    ctx.a.set_render_settings(engine="BLENDER_WORKBENCH")
    ctx.note("stats_workbench", _stats(ctx))
    ctx.a.set_render_settings(engine="BLENDER_EEVEE_NEXT")
    ctx.note("engine", ctx.bpy.context.scene.render.engine)


def _bl18_07_check(ctx):
    eevee = ctx.evidence.get("stats_eevee") or {}
    cycles = ctx.evidence.get("stats_cycles") or {}
    work = ctx.evidence.get("stats_workbench") or {}
    return [
        ("Cyclesではノイズが出た",
         cycles.get("variance", 0) > eevee.get("variance", 0),
         f"eevee={eevee} cycles={cycles}"),
        ("Workbenchでは色味が単色化した",
         abs(work.get("mean_r", 0) - work.get("mean_g", 0)) < 0.01
         and abs(work.get("mean_g", 0) - work.get("mean_b", 0)) < 0.01,
         f"{work}"),
        ("最終エンジンをEEVEEへ戻した",
         ctx.evidence.get("engine") == "BLENDER_EEVEE_NEXT", ""),
    ]


# BL-18-08 Cyclesサンプル ---------------------------------------------------------

def _bl18_08_solve(ctx):
    ctx.a.set_render_settings(engine="CYCLES", cycles_samples=16,
                              denoise=True)
    ctx.note("stats_16", _stats(ctx))
    ctx.a.set_render_settings(cycles_samples=128)
    ctx.note("stats_128", _stats(ctx))
    ctx.a.set_render_settings(denoise=False)
    ctx.note("stats_128_no_denoise", _stats(ctx))
    ctx.a.set_render_settings(denoise=True)
    ctx.note("samples", ctx.bpy.context.scene.cycles.samples)
    ctx.note("denoise", ctx.bpy.context.scene.cycles.use_denoising)


def _bl18_08_check(ctx):
    s16 = ctx.evidence.get("stats_16") or {}
    s128 = ctx.evidence.get("stats_128") or {}
    raw = ctx.evidence.get("stats_128_no_denoise") or {}
    return [
        ("サンプル128でノイズが減った",
         s128.get("variance", 0) < s16.get("variance", 0),
         f"16={s16} 128={s128}"),
        ("デノイズでさらに滑らかになった",
         s128.get("variance", 0) < raw.get("variance", 0), ""),
        ("最終設定は128サンプル＋デノイズ有効",
         ctx.evidence.get("samples") == 128
         and ctx.evidence.get("denoise") is True, ""),
    ]


# BL-18-09 解像度と出力 ----------------------------------------------------------

def _bl18_09_solve(ctx):
    path = ctx.path("render.png")
    ctx.a.set_render_settings(resolution=(1920, 1080),
                              file_format="PNG", filepath=path)
    ctx.a.render_still(write_still=True)
    render = ctx.bpy.context.scene.render
    ctx.note("resolution", (render.resolution_x, render.resolution_y))
    ctx.note("format", render.image_settings.file_format)
    ctx.note("filepath", render.filepath)
    ctx.note("file_exists", os.path.exists(path))
    ctx.note("file_size", os.path.getsize(path) if os.path.exists(path) else 0)


def _bl18_09_check(ctx):
    return [
        ("解像度を1920×1080にした",
         ctx.evidence.get("resolution") == (1920, 1080), ""),
        ("PNGで出力先を指定した",
         ctx.evidence.get("format") == "PNG"
         and str(ctx.evidence.get("filepath", "")).endswith("render.png"),
         ""),
        ("ファイルが書き出された",
         ctx.evidence.get("file_exists") is True
         and ctx.evidence.get("file_size", 0) > 0, ""),
    ]


# BL-18-10 レンダーと保存 ---------------------------------------------------------

def _bl18_10_solve(ctx):
    ctx.a.set_render_settings(resolution=(1920, 1080),
                              file_format="PNG")
    ctx.a.render_still(write_still=False)
    image = ctx.bpy.context.scene.render_result
    ctx.note("result_size", tuple(image.size) if image else None)
    path = ctx.path("final.png")
    ctx.a.save_render_image(path)
    ctx.note("file_exists", os.path.exists(path))
    ctx.note("file_size", os.path.getsize(path) if os.path.exists(path) else 0)
    ctx.note("stats", _stats(ctx))


def _bl18_10_check(ctx):
    stats = ctx.evidence.get("stats") or {}
    return [
        ("F12相当のレンダーが完了した",
         ctx.evidence.get("result_size") == (1920, 1080)
         and stats.get("mean", 0) > 0, ""),
        ("レンダー画像を保存した",
         ctx.evidence.get("file_exists") is True
         and ctx.evidence.get("file_size", 0) > 0, ""),
    ]


# BL-18-SUMMARY ------------------------------------------------------------------

def _bl18_summary_solve(ctx):
    cube = _cube(ctx)
    default = ctx.find_obj("Light")
    if default is not None:
        ctx.a.delete(default)
    key = ctx.a.add_light("POINT", "Key", (3.0, -3.0, 4.0))
    ctx.a.set_light(key, energy=1200.0)
    fill = ctx.a.add_light("POINT", "Fill", (-3.0, -2.0, 2.0))
    ctx.a.set_light(fill, energy=400.0)
    rim = ctx.a.add_light("SPOT", "Rim", (0.0, 4.0, 3.0))
    ctx.a.set_light(rim, energy=800.0, spot_size=1.0, spot_blend=0.5)
    ctx.a.set_rotation(rim, (-60.0, 0.0, 0.0))
    ctx.a.camera_view()
    ctx.a.set_camera(lens=50.0, clip_start=0.1, clip_end=100.0)
    ctx.note("frame", _camera_frame(ctx, cube))
    path = ctx.path("bl18_summary.png")
    ctx.a.set_render_settings(resolution=(1920, 1080),
                              file_format="PNG", filepath=path)
    ctx.a.render_still(write_still=True)
    blend = ctx.path("bl18_summary.blend")
    ctx.a.save_as(blend)
    ctx.note("png_exists", os.path.exists(path))
    ctx.note("blend_exists", os.path.exists(blend))
    ctx.note("light_count",
             len([o for o in ctx.objects() if o.type == "LIGHT"]))


def _bl18_summary_check(ctx):
    return [
        ("三点照明と構図を整えた",
         ctx.evidence.get("light_count") == 3
         and (ctx.evidence.get("frame") or {}).get("in_frame") is True, ""),
        ("レンダー画像と.blendを保存した",
         ctx.evidence.get("png_exists") is True
         and ctx.evidence.get("blend_exists") is True, ""),
    ]


SOLUTIONS = {
    "BL-18-01": Solution(_bl18_01_solve, setup=_setup_cube,
                         check=_bl18_01_check),
    "BL-18-02": Solution(_bl18_02_solve, setup=_setup_cube,
                         check=_bl18_02_check),
    "BL-18-03": Solution(_bl18_03_solve, setup=_setup_cube,
                         check=_bl18_03_check),
    "BL-18-04": Solution(_bl18_04_solve, setup=_setup_cube,
                         check=_bl18_04_check),
    "BL-18-05": Solution(_bl18_05_solve, setup=_setup_cube,
                         check=_bl18_05_check),
    "BL-18-06": Solution(_bl18_06_solve, setup=_setup_dof,
                         check=_bl18_06_check),
    "BL-18-07": Solution(_bl18_07_solve, setup=_setup_cube,
                         check=_bl18_07_check),
    "BL-18-08": Solution(_bl18_08_solve, setup=_setup_cube,
                         check=_bl18_08_check),
    "BL-18-09": Solution(_bl18_09_solve, setup=_setup_cube,
                         check=_bl18_09_check),
    "BL-18-10": Solution(_bl18_10_solve, setup=_setup_cube,
                         check=_bl18_10_check),
    "BL-18-SUMMARY": Solution(_bl18_summary_solve, setup=_setup_cube,
                              check=_bl18_summary_check),
}
