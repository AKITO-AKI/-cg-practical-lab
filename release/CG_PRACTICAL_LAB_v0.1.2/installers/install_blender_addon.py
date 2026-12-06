# -*- coding: utf-8 -*-
"""CG PRACTICAL LAB: Blender アドオンをコマンドラインから導入するスクリプト。

使い方（インストーラースクリプトから呼ばれます。手で実行する必要はありません）:

    blender --background --python install_blender_addon.py -- <zipのパス>

やること:
  1. blender_practical_lab.zip を Blender にインストール
  2. アドオン「blender_practical_lab」を有効化
  3. 設定を保存（次回起動時も有効なままにする）

成功すると標準出力に CPL_INSTALL_OK、失敗すると CPL_INSTALL_ERROR を
表示します（呼び出し側スクリプトがこの目印で判定します）。

注意: このスクリプトが標準出力に出す行は、Windows コンソール等での
文字化けを避けるため、すべて ASCII（英語）にしています。人間向けの
日本語の説明は、呼び出し側（windows_setup.ps1 / macos_setup.command）が
担当します。例外メッセージに日本語や日本語パスが含まれる場合があるため、
出力直前に ASCII へ安全化しています。
"""

import os
import sys

MODULE_NAME = "blender_practical_lab"


def _say(message):
    """Print one line, forced to plain ASCII so no console can garble it."""
    safe = message.encode("ascii", "backslashreplace").decode("ascii")
    print(safe)


def _zip_path_from_args():
    argv = sys.argv
    if "--" in argv:
        rest = argv[argv.index("--") + 1:]
        if rest:
            return rest[0]
    return os.environ.get("CPL_BLENDER_ZIP", "")


def main():
    import bpy  # Importable only inside Blender.

    zip_path = _zip_path_from_args()
    if not zip_path or not os.path.isfile(zip_path):
        _say("CPL_INSTALL_ERROR: addon zip not found: '%s'" % zip_path)
        return 1

    # 1) Install. bpy.ops.preferences.addon_install is the current API
    #    (Blender 4.x / 5.x, legacy add-ons); wm.addon_install is the
    #    pre-2.80 fallback. Try both. Do NOT use the extensions system.
    installed = False
    errors = []
    for ops_owner in ("preferences", "wm"):
        try:
            ops = getattr(bpy.ops, ops_owner)
            ops.addon_install(filepath=zip_path, overwrite=True)
            installed = True
            break
        except Exception as exc:  # noqa: BLE001 - try both API owners
            errors.append("%s.addon_install: %s" % (ops_owner, exc))
    if not installed:
        _say("CPL_INSTALL_ERROR: addon_install failed: %s" % "; ".join(errors))
        return 1

    # 2) Enable the add-on.
    enabled = False
    errors = []
    for ops_owner in ("preferences", "wm"):
        try:
            ops = getattr(bpy.ops, ops_owner)
            ops.addon_enable(module=MODULE_NAME)
            enabled = True
            break
        except Exception as exc:  # noqa: BLE001
            errors.append("%s.addon_enable: %s" % (ops_owner, exc))
    if not enabled:
        _say("CPL_INSTALL_ERROR: addon_enable failed: %s" % "; ".join(errors))
        return 1

    # 3) Save preferences so the add-on stays enabled on next launch.
    try:
        bpy.ops.wm.save_userpref()
    except Exception as exc:  # noqa: BLE001
        _say("CPL_INSTALL_ERROR: save_userpref failed: %s" % exc)
        return 1

    # Double-check the add-on is really registered as enabled.
    addon = bpy.context.preferences.addons.get(MODULE_NAME)
    if addon is None:
        _say("CPL_INSTALL_ERROR: add-on not present in preferences after enable")
        return 1

    _say("CPL_INSTALL_OK: %s installed and enabled" % MODULE_NAME)
    return 0


if __name__ == "__main__":
    sys.exit(main())
