"""アドオンのバージョン定義（単一の正本）。

bl_info（__init__.py）の version と一致させること。
パネル表示は VERSION_TEXT を使う。
"""

VERSION_TUPLE = (0, 1, 2)
VERSION_TEXT = "v0.1.2"

# 対象 Blender バージョン（この版以降で動作確認する）
BLENDER_MIN = (5, 3, 0)
BLENDER_MIN_TEXT = "5.3"
