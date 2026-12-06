bl_info = {
    "name": "CG PRACTICAL LAB",
    "author": "CG PRACTICAL LAB Project",
    "version": (0, 1, 2),
    "blender": (5, 3, 0),
    "location": "3D Viewport > Sidebar > PRACTICAL LAB",
    "description": "実操作で学ぶ初心者向けチュートリアル（Guided形式）",
    "category": "3D View",
}

# CG PRACTICAL LAB アドオンのエントリポイント。
# 構成（元設計書 4.1 の推奨構成に準拠）:
#   lessons/    : カリキュラムデータ（JSON。本文はコードに書かない）
#   core/       : データ読み込み・進捗保存・セッション状態
#   validators/ : Clear条件の判定（STATE/PROPERTY/STRUCTURE/VISUAL/MANUAL）
#   operators/  : 確認・やり直す・次のModule・手動完了
#   ui/         : Nパネル（ヘッダー / Lesson・Module一覧 / Moduleガイド）
#   preferences.py : アドオン設定（進捗パスの表示・リセット）

from . import preferences
from .core import session as _session
from .core import watcher as _watcher
from .operators import actions as _actions
from .operators import scene_factory as _scene_factory
from .ui import banner as _banner
from .ui import guide_panel as _guide_panel
from .ui import lesson_panel as _lesson_panel
from .ui import sidebar as _sidebar

_MODULES = (
    _session,
    preferences,
    _actions,
    _scene_factory,
    _sidebar,
    _lesson_panel,
    _guide_panel,
    _banner,
    _watcher,
)


def register():
    for module in _MODULES:
        module.register()


def unregister():
    for module in reversed(_MODULES):
        module.unregister()


if __name__ == "__main__":
    register()
