"""Module の「初期状態に戻す」対象特定（bpy 非依存・テスト可能）。

方針:
- 触ってよいのは練習コレクション（PL_Practice_<Lesson ID>）の中身だけ。
- 練習コレクション内にのみ属するオブジェクトは削除対象。
- 他のコレクションと共有されているオブジェクトは削除せず、
  練習コレクションからのリンク解除だけを行う。
- 練習コレクション外のオブジェクトには一切触らない。
- Module の前提になる初期オブジェクト（立方体・カメラ・ライト）が
  シーンから消えている場合は、練習コレクション内へ作り直す
  （教材タグ付き。既にある場合は作らない）。

入力は identity.py の記述子リスト。各記述子は "collections"
（所属コレクション名）と "in_practice" を持つこと。
"""

from . import identity

# 作り直しの対象（種類キー -> 識別仕様）
_RECREATE_SPECS = {
    "cube": {"object_type": "MESH", "primitive": "cube", "name": "Cube"},
    "camera": {"object_type": "CAMERA", "name": "Camera"},
    "light": {"object_type": "LIGHT", "name": "Light"},
}

RECREATE_LABELS = {
    "cube": "Cube（立方体）",
    "camera": "Camera（カメラ）",
    "light": "Light（ライト）",
}


def build_reset_plan(descriptors, practice_collection_name=""):
    """リセット計画を作る。

    返り値:
      {"remove": [名前...], "unlink": [名前...],
       "recreate": ["cube"/"camera"/"light"...],
       "outside_count": 練習コレクション外のオブジェクト数,
       "practice_exists": bool}
    """
    descriptors = [d for d in descriptors or () if isinstance(d, dict)]
    remove = []
    unlink = []
    outside_count = 0
    practice_exists = False

    for desc in descriptors:
        collections = list(desc.get("collections") or [])
        in_practice = bool(desc.get("in_practice")) or (
            practice_collection_name
            and practice_collection_name in collections
        )
        if in_practice:
            practice_exists = True
            others = [
                c for c in collections if c != practice_collection_name
                and not str(c).startswith("PL_Practice_")
            ]
            # 練習コレクション配下（子コレクション含む）以外に
            # 属していなければ削除、属していればリンク解除のみ
            non_practice = [
                c for c in collections
                if not str(c).startswith("PL_Practice_")
            ]
            if non_practice:
                unlink.append(desc.get("name", ""))
            else:
                remove.append(desc.get("name", ""))
        else:
            outside_count += 1

    # 作り直し判定は「リセット後に残るオブジェクト」で見る
    remaining = [
        d for d in descriptors if d.get("name") not in set(remove)
    ]
    recreate = []
    for kind, spec in _RECREATE_SPECS.items():
        # 作り直しの判定は厳密に（形状・名前エイリアス・タグの一致のみ。
        # 「候補が1つだけ」の緩い規則は使わない: 球しか無い場面では
        # 立方体を作り直す必要があるため）
        found = any(
            identity.spec_matches(spec, d) for d in remaining
        )
        if not found:
            recreate.append(kind)

    return {
        "remove": remove,
        "unlink": unlink,
        "recreate": recreate,
        "outside_count": outside_count,
        "practice_exists": practice_exists,
    }


def plan_summary_lines(plan, practice_collection_name):
    """確認ダイアログ用の説明行を作る。"""
    lines = [
        f"練習エリア「{practice_collection_name}」の中身を初期状態に戻します。",
        f"削除するオブジェクト: {len(plan.get('remove', []))} 件"
        "（練習エリア内だけにあるもの）",
        f"リンク解除のみ: {len(plan.get('unlink', []))} 件"
        "（他と共有されているものは消しません）",
    ]
    recreate = plan.get("recreate", [])
    if recreate:
        labels = "・".join(RECREATE_LABELS.get(k, k) for k in recreate)
        lines.append(f"不足している初期オブジェクトを作り直します: {labels}")
    lines.append("練習エリアの外にあるオブジェクトには触りません。")
    lines.append("進捗（Clear記録・試行回数）は消えません。手順は最初に戻ります。")
    return lines
