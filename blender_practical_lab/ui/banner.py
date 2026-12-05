"""3Dビューポート隅のバナー（操作補助マーカー）。

現在の Module・手順番号・操作場所・短い指示を、3D Viewport の
左上に常時表示するオーバーレイ。学習者がプロパティエディターなど
別エリアを見ている間も「今どこを触るか」が分かるようにする。

実装上の注意:
- SpaceView3D.draw_handler_add(..., 'POST_PIXEL') で描画する。
- 登録・解除・描画はすべて例外ガードし、描画系 API が使えない
  環境（スタブテスト等）では何もしない。
- ON/OFF はセッション状態（session.banner_enabled）で切り替え、
  アドオン無効化時は unregister でハンドラを確実に解除する。
- 他エディターの UI 要素そのものを光らせることは Blender API では
  できないため、誘導はこのバナーとパネルの【場所】表示で行う。
"""

import textwrap

import bpy

try:
    import blf
    import gpu
    from gpu_extras.batch import batch_for_shader

    _HAS_DRAW_API = True
except Exception:
    # スタブ環境など描画 API が無い場合
    blf = None
    gpu = None
    batch_for_shader = None
    _HAS_DRAW_API = False

from ..core import focus as focus_mod
from ..core import session as session_mod

_handle = None

_FONT_ID = 0
_LINE_HEIGHT = 18
_PADDING = 10
_MAX_LINE_CHARS = 44


def _banner_info():
    """現在の表示対象（バナー行情報）を返す。表示不要なら None。"""
    try:
        context = bpy.context
        session = session_mod.get_session(context)
        if not getattr(session, "banner_enabled", True):
            return None
        module = session_mod.current_module(context)
        if not module:
            return None
        return focus_mod.banner_lines(module, session.step_index)
    except Exception:
        return None


def _wrap(text, width=_MAX_LINE_CHARS):
    lines = []
    for paragraph in str(text).split("\n"):
        lines.extend(textwrap.wrap(paragraph, width=width) or [""])
    return lines


def _draw_background(x, y, width, height):
    """半透明の背景矩形を描く（失敗しても文字描画は続ける）。"""
    if gpu is None or batch_for_shader is None:
        return
    try:
        shader = None
        for name in ("UNIFORM_COLOR", "2D_UNIFORM_COLOR"):
            try:
                shader = gpu.shader.from_builtin(name)
                break
            except Exception:
                continue
        if shader is None:
            return
        vertices = (
            (x, y),
            (x + width, y),
            (x, y + height),
            (x + width, y + height),
        )
        batch = batch_for_shader(shader, "TRI_STRIP", {"pos": vertices})
        shader.bind()
        shader.uniform_float("color", (0.08, 0.08, 0.1, 0.78))
        batch.draw(shader)
    except Exception:
        pass


def _set_font_size(size):
    try:
        blf.size(_FONT_ID, size)
    except TypeError:
        # 旧 API（size, dpi）形式へのフォールバック
        try:
            blf.size(_FONT_ID, size, 72)
        except Exception:
            pass
    except Exception:
        pass


def _draw_callback():
    if not _HAS_DRAW_API:
        return
    info = _banner_info()
    if info is None:
        return
    region = getattr(bpy.context, "region", None)
    if region is None:
        return

    lines = [info["header"]]
    if info["location"]:
        lines.append("場所: " + info["location"])
    lines.extend(_wrap(info["instruction"])[:3])

    _set_font_size(13)
    text_width = 0.0
    for line in lines:
        try:
            width, _height = blf.dimensions(_FONT_ID, line)
            text_width = max(text_width, width)
        except Exception:
            text_width = max(text_width, len(line) * 8)
    box_w = text_width + _PADDING * 2
    box_h = _LINE_HEIGHT * len(lines) + _PADDING * 2
    x0 = 12
    y_top = region.height - 12
    _draw_background(x0, y_top - box_h, box_w, box_h)

    try:
        blf.enable(_FONT_ID, blf.SHADOW)
        blf.shadow(_FONT_ID, 3, 0.0, 0.0, 0.0, 0.9)
        blf.shadow_offset(_FONT_ID, 1, -1)
    except Exception:
        pass
    y = y_top - _PADDING - 14
    for i, line in enumerate(lines):
        if i == 0:
            blf.color(_FONT_ID, 1.0, 0.85, 0.4, 1.0)
        elif line.startswith("場所:"):
            blf.color(_FONT_ID, 0.55, 0.9, 1.0, 1.0)
        else:
            blf.color(_FONT_ID, 1.0, 1.0, 1.0, 1.0)
        blf.position(_FONT_ID, x0 + _PADDING, y, 0)
        try:
            blf.draw(_FONT_ID, line)
        except Exception:
            return
        y -= _LINE_HEIGHT
    try:
        blf.disable(_FONT_ID, blf.SHADOW)
    except Exception:
        pass


def register():
    """描画ハンドラを登録する（失敗してもアドオン全体は止めない）。"""
    global _handle
    if not _HAS_DRAW_API or _handle is not None:
        return
    try:
        _handle = bpy.types.SpaceView3D.draw_handler_add(
            _draw_callback, (), "WINDOW", "POST_PIXEL"
        )
    except Exception:
        _handle = None


def unregister():
    """描画ハンドラを確実に解除する。"""
    global _handle
    if _handle is not None:
        try:
            bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        except Exception:
            pass
        _handle = None
