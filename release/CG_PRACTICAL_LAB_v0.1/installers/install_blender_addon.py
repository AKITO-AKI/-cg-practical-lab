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
"""

import os
import sys

MODULE_NAME = "blender_practical_lab"


def _zip_path_from_args():
    argv = sys.argv
    if "--" in argv:
        rest = argv[argv.index("--") + 1:]
        if rest:
            return rest[0]
    return os.environ.get("CPL_BLENDER_ZIP", "")


def main():
    import bpy  # Blender の中でのみ import できる

    zip_path = _zip_path_from_args()
    if not zip_path or not os.path.isfile(zip_path):
        print("CPL_INSTALL_ERROR: ZIP が見つかりません: %r" % zip_path)
        return 1

    # 1) インストール（Blender 4.x は preferences.addon_install、
    #    古い系統では wm.addon_install。両方に備える）
    installed = False
    errors = []
    for ops_owner in ("preferences", "wm"):
        try:
            ops = getattr(bpy.ops, ops_owner)
            ops.addon_install(filepath=zip_path, overwrite=True)
            installed = True
            break
        except Exception as exc:  # noqa: BLE001 - 両系統を試すため広く受ける
            errors.append("%s.addon_install: %s" % (ops_owner, exc))
    if not installed:
        print("CPL_INSTALL_ERROR: インストールに失敗しました: %s" % "; ".join(errors))
        return 1

    # 2) 有効化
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
        print("CPL_INSTALL_ERROR: 有効化に失敗しました: %s" % "; ".join(errors))
        return 1

    # 3) 設定を保存して、次回起動時も有効なままにする
    try:
        bpy.ops.wm.save_userpref()
    except Exception as exc:  # noqa: BLE001
        print("CPL_INSTALL_ERROR: 設定の保存に失敗しました: %s" % exc)
        return 1

    # 念のため、本当に有効化されているか確認する
    addon = bpy.context.preferences.addons.get(MODULE_NAME)
    if addon is None:
        print("CPL_INSTALL_ERROR: 有効化の確認ができませんでした")
        return 1

    print("CPL_INSTALL_OK: %s をインストールして有効化しました" % MODULE_NAME)
    return 0


if __name__ == "__main__":
    sys.exit(main())
