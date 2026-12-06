"""オブジェクトの名前非依存な識別（bpy 非依存・テスト可能）。

背景（v0.1.2）:
Blender の日本語 UI で「新規データ名の翻訳」が ON の場合、新しく
作られたオブジェクト名は「立方体」「カメラ」のように日本語になる。
名前の一致で判定すると、学習者が正しく操作しても FAIL になる。
そこで判定・自動検知・フォーカス誘導は、名前ではなく次の手がかりで
対象を特定する。

1. 型（type）: MESH / CAMERA / LIGHT / ARMATURE など。
2. メッシュ形状フィンガープリント: 追加直後のプリミティブは
   （頂点数, 面数）が決まっている（Cube=8/6、UV Sphere=482/512 等）。
3. 教材側タグ（カスタムプロパティ ``pl_tag``）: アドオンが作成した
   練習用オブジェクトに付ける。タグ一致は最優先。
4. 名前エイリアス（補助）: 既定名の英語／日本語表記の対応表。
   型・形状で絞れない場合のタイブレークにだけ使う。
5. 候補が1つだけの場合はそれを対象とみなす（例: メッシュが
   Cube しか無い場面では、そのメッシュが Cube）。

オブジェクト記述子（descriptor）は plain dict:
  {"name": str, "type": str, "light_type": str|None,
   "verts": int|None, "faces": int|None, "primitive": str|None,
   "tag": str|None, "collections": [str], "in_practice": bool}

識別仕様（spec）は plain dict:
  {"object_type": "MESH", "primitive": "cube", "light_type": None,
   "tag": None, "ordinal": None, "name": "Cube"（表示・互換用）}
旧形式 {"name": "Cube"} も normalize_spec() で仕様へ変換できる。
"""

import re

# ---------------------------------------------------------------------------
# プリミティブの形状フィンガープリント（追加直後の頂点数, 面数）
# ---------------------------------------------------------------------------

PRIMITIVE_FINGERPRINTS = {
    "cube": (8, 6),
    "plane": (4, 1),
    "circle": (32, 0),
    "uv_sphere": (482, 512),
    "ico_sphere": (42, 80),
    "cylinder": (64, 34),
    "cone": (33, 33),
    "torus": (576, 576),
    "grid": (121, 100),
    "monkey": (507, 500),
}

_FINGERPRINT_TO_PRIMITIVE = {
    fp: name for name, fp in PRIMITIVE_FINGERPRINTS.items()
}

# ---------------------------------------------------------------------------
# 既定名のエイリアス（英語の既定名 -> 日本語 UI での表示名）
# ---------------------------------------------------------------------------

DEFAULT_NAME_ALIASES = {
    "Cube": ("立方体",),
    "Camera": ("カメラ",),
    "Light": ("ライト",),
    "Sphere": ("球", "UV球"),
    "Cylinder": ("円柱",),
    "Cone": ("円錐",),
    "Plane": ("平面",),
    "Torus": ("トーラス",),
    "Monkey": ("モンキー",),
    "Suzanne": ("モンキー",),
    "Grid": ("グリッド",),
    "Circle": ("円",),
    "Armature": ("アーマチュア",),
    "Empty": ("空",),
    "Curve": ("カーブ",),
    "Text": ("テキスト",),
    "Point": ("ポイント",),
    "Sun": ("太陽",),
    "Spot": ("スポット",),
    "Area": ("エリア",),
    "Collection": ("コレクション",),
    "Material": ("マテリアル",),
    "Scene": ("シーン",),
}

# 既定名 -> 識別仕様（型・プリミティブ・ライト種別）
NAME_TO_SPEC = {
    "Cube": {"object_type": "MESH", "primitive": "cube"},
    "Sphere": {"object_type": "MESH", "primitive": "uv_sphere"},
    "Cylinder": {"object_type": "MESH", "primitive": "cylinder"},
    "Cone": {"object_type": "MESH", "primitive": "cone"},
    "Plane": {"object_type": "MESH", "primitive": "plane"},
    "Torus": {"object_type": "MESH", "primitive": "torus"},
    "Monkey": {"object_type": "MESH", "primitive": "monkey"},
    "Suzanne": {"object_type": "MESH", "primitive": "monkey"},
    "Grid": {"object_type": "MESH", "primitive": "grid"},
    "Circle": {"object_type": "MESH", "primitive": "circle"},
    "Camera": {"object_type": "CAMERA"},
    "Light": {"object_type": "LIGHT"},
    "Point": {"object_type": "LIGHT", "light_type": "POINT"},
    "Sun": {"object_type": "LIGHT", "light_type": "SUN"},
    "Spot": {"object_type": "LIGHT", "light_type": "SPOT"},
    "Area": {"object_type": "LIGHT", "light_type": "AREA"},
    "Armature": {"object_type": "ARMATURE"},
    "Empty": {"object_type": "EMPTY"},
    "Curve": {"object_type": "CURVE"},
    "Text": {"object_type": "FONT"},
}

# 学習者向け表示ラベル（日英併記）
DISPLAY_LABELS = {
    "Cube": "Cube（立方体）",
    "Camera": "Camera（カメラ）",
    "Light": "Light（ライト）",
    "Sphere": "Sphere（球）",
    "Cylinder": "Cylinder（円柱）",
    "Cone": "Cone（円錐）",
    "Plane": "Plane（平面）",
    "Torus": "Torus（トーラス）",
    "Monkey": "Monkey（モンキー）",
    "Suzanne": "Monkey（モンキー）",
    "Grid": "Grid（グリッド）",
    "Circle": "Circle（円）",
    "Armature": "Armature（アーマチュア）",
    "Empty": "Empty（空）",
    "Curve": "Curve（カーブ）",
    "Text": "Text（テキスト）",
    "Point": "Point（ポイント）",
    "Sun": "Sun（太陽）",
    "Spot": "Spot（スポット）",
    "Area": "Area（エリア）",
}

_SUFFIX_RE = re.compile(r"^(.*)\.(\d{3})$")


# ---------------------------------------------------------------------------
# 名前の補助
# ---------------------------------------------------------------------------

def base_name(name):
    """「Cube.001」->「Cube」のように連番サフィックスを外す。"""
    text = str(name or "")
    match = _SUFFIX_RE.match(text)
    return match.group(1) if match else text


def name_suffix_number(name):
    """連番の序数（無印=1、.001=2、.002=3）を返す。"""
    match = _SUFFIX_RE.match(str(name or ""))
    if not match:
        return 1
    return int(match.group(2)) + 1


def name_alias_match(name, base):
    """name が既定名 base の英語／日本語表記のいずれかと一致するか。"""
    if not name or not base:
        return False
    candidate = base_name(name)
    if candidate == base:
        return True
    return candidate in DEFAULT_NAME_ALIASES.get(base, ())


def display_label(name_or_spec):
    """学習者向けの日英併記ラベルを返す。"""
    if isinstance(name_or_spec, dict):
        name = name_or_spec.get("name") or ""
    else:
        name = str(name_or_spec or "")
    base = base_name(name)
    return DISPLAY_LABELS.get(base, name or "対象オブジェクト")


# ---------------------------------------------------------------------------
# 仕様（spec）の正規化
# ---------------------------------------------------------------------------

def spec_from_name(name):
    """既定名（「Cube」「Cube.001」等）から識別仕様を作る。"""
    base = base_name(name)
    spec = dict(NAME_TO_SPEC.get(base, {}))
    spec["name"] = base
    ordinal = name_suffix_number(name)
    if ordinal > 1:
        spec["ordinal"] = ordinal
    return normalize_spec(spec)


def normalize_spec(raw):
    """仕様 dict を正規形へ変換する（旧 {"name": ...} 形式も可）。

    返り値: {"object_type": str|None, "primitive": str|None,
             "light_type": str|None, "tag": str|None,
             "ordinal": int|None, "name": str}
    """
    raw = raw if isinstance(raw, dict) else {}
    name = str(raw.get("name") or "")
    base = base_name(name)
    from_name = NAME_TO_SPEC.get(base, {}) if base else {}

    def _pick(key):
        value = raw.get(key)
        if value:
            return str(value)
        value = from_name.get(key)
        return str(value) if value else None

    ordinal = raw.get("ordinal")
    try:
        ordinal = int(ordinal) if ordinal else None
    except (TypeError, ValueError):
        ordinal = None
    if ordinal is None and name:
        suffix = name_suffix_number(name)
        ordinal = suffix if suffix > 1 else None

    return {
        "object_type": _pick("object_type"),
        "primitive": _pick("primitive"),
        "light_type": _pick("light_type"),
        "tag": str(raw["tag"]) if raw.get("tag") else None,
        "ordinal": ordinal,
        "name": base,
    }


def specs_from_params(params):
    """Validator の params から仕様リストを作る。

    対応形式:
      {"objects": [spec, ...]}        … 新形式
      {"object_types": ["MESH", ...]} … 型だけの指定
      {"names": ["Cube", ...]}        … 旧形式（既定名から変換）
      {"object_type": "MESH", ...}    … 単体指定
    """
    params = params if isinstance(params, dict) else {}
    specs = []
    for entry in params.get("objects") or []:
        if isinstance(entry, dict):
            specs.append(normalize_spec(entry))
        elif entry:
            specs.append(spec_from_name(str(entry)))
    for obj_type in params.get("object_types") or []:
        if obj_type:
            specs.append(normalize_spec({"object_type": str(obj_type)}))
    for name in params.get("names") or []:
        if name:
            specs.append(spec_from_name(str(name)))
    if not specs and (params.get("object_type") or params.get("name")):
        specs.append(normalize_spec(params))
    return specs


# ---------------------------------------------------------------------------
# 記述子（descriptor）の構築
# ---------------------------------------------------------------------------

def primitive_of(descriptor):
    """記述子の形状フィンガープリントからプリミティブ名を返す。"""
    if not isinstance(descriptor, dict):
        return None
    primitive = descriptor.get("primitive")
    if primitive:
        return str(primitive)
    verts = descriptor.get("verts")
    faces = descriptor.get("faces")
    if verts is None or faces is None:
        return None
    try:
        return _FINGERPRINT_TO_PRIMITIVE.get((int(verts), int(faces)))
    except (TypeError, ValueError):
        return None


def descriptor_from_object(obj, collections=()):
    """bpy オブジェクト（または互換スタブ）から記述子を作る。

    bpy には依存しない（getattr のみ）。collections には
    bpy.data.collections 相当を渡すと所属判定に使う。
    """
    name = str(getattr(obj, "name", "") or "")
    obj_type = str(getattr(obj, "type", "") or "")
    data = getattr(obj, "data", None)

    light_type = None
    if obj_type == "LIGHT" and data is not None:
        light_type = str(getattr(data, "type", "") or "") or None

    verts = faces = None
    if obj_type == "MESH" and data is not None:
        try:
            verts = len(getattr(data, "vertices", []) or [])
            faces = len(getattr(data, "polygons", []) or [])
        except Exception:
            verts = faces = None

    tag = None
    getter = getattr(obj, "get", None)
    if callable(getter):
        try:
            tag = getter("pl_tag")
        except Exception:
            tag = None
    tag = str(tag) if tag else None

    collection_names = []
    in_practice = False
    users = getattr(obj, "users_collection", None)
    if users is not None:
        member_cols = list(users)
    else:
        member_cols = []
        for col in collections or ():
            try:
                if obj in list(getattr(col, "objects", []) or []):
                    member_cols.append(col)
            except Exception:
                continue
    for col in member_cols:
        col_name = str(getattr(col, "name", "") or "")
        if col_name:
            collection_names.append(col_name)
        marker = None
        col_getter = getattr(col, "get", None)
        if callable(col_getter):
            try:
                marker = col_getter("pl_practice_lesson")
            except Exception:
                marker = None
        if marker or col_name.startswith("PL_Practice_"):
            in_practice = True

    descriptor = {
        "name": name,
        "type": obj_type,
        "light_type": light_type,
        "verts": verts,
        "faces": faces,
        "tag": tag,
        "collections": collection_names,
        "in_practice": in_practice,
    }
    descriptor["primitive"] = primitive_of(descriptor)
    return descriptor


def descriptors_from_objects(objects, collections=()):
    return [descriptor_from_object(o, collections) for o in objects or ()]


# ---------------------------------------------------------------------------
# 照合
# ---------------------------------------------------------------------------

def spec_matches(spec, descriptor, candidates=None):
    """記述子が仕様に一致するか。

    candidates（全候補の記述子リスト）を渡すと「型の候補が1つだけ」
    の場合も一致とみなす。タグ一致は最優先で True。
    """
    if not isinstance(descriptor, dict):
        return False
    spec = normalize_spec(spec) if not _is_normalized(spec) else spec

    tag = spec.get("tag")
    if tag and descriptor.get("tag") == tag:
        return True

    obj_type = spec.get("object_type")
    desc_type = str(descriptor.get("type") or "")
    if obj_type and desc_type and desc_type != obj_type:
        return False

    light_type = spec.get("light_type")
    if light_type:
        desc_light = descriptor.get("light_type")
        if desc_light and str(desc_light) != light_type:
            return False
        if not desc_light and not name_alias_match(
            descriptor.get("name"), spec.get("name")
        ):
            # ライト種別が分からず名前も合わない場合は決められない
            return False

    primitive = spec.get("primitive")
    if primitive:
        if primitive_of(descriptor) == primitive:
            return True
        if name_alias_match(descriptor.get("name"), spec.get("name")):
            # 型が不明な記述子（旧履歴など）でも名前が合えば一致
            return True
        if candidates:
            same_type = [
                d for d in candidates
                if isinstance(d, dict)
                and (not obj_type or str(d.get("type") or "") == obj_type)
            ]
            if len(same_type) == 1 and same_type[0] is descriptor:
                return True
            if len(same_type) == 1 and same_type[0].get("name") == descriptor.get("name"):
                return True
        return False

    if obj_type and desc_type:
        return True
    # 型情報が無い記述子は名前エイリアスで決める
    return name_alias_match(descriptor.get("name"), spec.get("name"))


def _is_normalized(spec):
    return isinstance(spec, dict) and "object_type" in spec and "name" in spec


def _match_score(spec, descriptor):
    """resolve_object 用の優先度スコア（大きいほど優先）。"""
    score = 0
    if spec.get("tag") and descriptor.get("tag") == spec["tag"]:
        score += 100
    if name_alias_match(descriptor.get("name"), spec.get("name")):
        score += 40
    if spec.get("primitive") and primitive_of(descriptor) == spec["primitive"]:
        score += 30
    if descriptor.get("in_practice"):
        score += 10
    return score


def resolve_object(spec, descriptors, active_name=None, selected_names=()):
    """仕様に最も合う記述子を1つ返す。無ければ None。

    ordinal（「Cube.001」=2番目）がある場合は、一致候補を連番順に
    並べてその位置を選ぶ（連番は言語に依存しない数字サフィックス）。
    """
    spec = normalize_spec(spec)
    descriptors = [d for d in descriptors or () if isinstance(d, dict)]
    matches = [
        d for d in descriptors if spec_matches(spec, d, candidates=descriptors)
    ]
    if not matches:
        return None
    ordinal = spec.get("ordinal")
    if ordinal:
        ordered = sorted(
            matches,
            key=lambda d: (name_suffix_number(d.get("name")), str(d.get("name"))),
        )
        index = min(max(int(ordinal) - 1, 0), len(ordered) - 1)
        return ordered[index]
    selected = set(selected_names or ())

    def _key(d):
        score = _match_score(spec, d)
        if active_name and d.get("name") == active_name:
            score += 5
        if d.get("name") in selected:
            score += 3
        return score

    return max(matches, key=_key)


def find_descriptor(descriptors, name):
    """名前（キー）から記述子を引く。無ければ名前だけの記述子を返す。"""
    for d in descriptors or ():
        if isinstance(d, dict) and d.get("name") == name:
            return d
    return {"name": str(name or ""), "type": ""}


# ---------------------------------------------------------------------------
# ワークスペース名のエイリアス（表示言語で変わり得るため）
# ---------------------------------------------------------------------------

WORKSPACE_ALIASES = {
    "Layout": ("レイアウト",),
    "Modeling": ("モデリング",),
    "Sculpting": ("スカルプト",),
    "UV Editing": ("UV編集",),
    "Texture Paint": ("テクスチャペイント",),
    "Shading": ("シェーディング",),
    "Animation": ("アニメーション",),
    "Rendering": ("レンダリング",),
    "Compositing": ("コンポジティング",),
    "Geometry Nodes": ("ジオメトリノード",),
    "Scripting": ("スクリプティング",),
}


def workspace_matches(actual, expected):
    """ワークスペース名が期待値（英語名）と一致するか（日本語名も可）。"""
    actual = str(actual or "")
    expected = str(expected or "")
    if not actual or not expected:
        return False
    if actual == expected:
        return True
    return actual in WORKSPACE_ALIASES.get(expected, ())


# ---------------------------------------------------------------------------
# 遷移（切り替えて戻す）判定
# ---------------------------------------------------------------------------
#
# 「開始時点で既に満たされている」条件は、操作したかどうかを区別
# できない。そこで、Module 実施中に観測した値の列（古い順、末尾が
# 現在値）から「目標状態にあり、かつ途中で目標でない状態を経た」
# ことを判定する。観測の記録は core/watcher.py、保存は
# core/session.py の観測状態履歴が担う。


def _value_matches_target(key, value, params):
    """観測値1件が目標状態かどうか（キーごとの意味づけ）。"""
    if key == "workspace":
        return workspace_matches(value, params.get("workspace") or "")
    if key == "active_object":
        if not isinstance(value, dict):
            return False
        return spec_matches(normalize_spec(params), value)
    if key == "area_signature":
        target = str(params.get("area_type") or "")
        return bool(target) and target in str(value or "").split(",")
    if key == "pref_show_tooltips":
        return value is True
    if key == "filepath":
        suffix = str(params.get("suffix") or "")
        return bool(suffix) and str(value or "").endswith(suffix)
    return False


def transition_satisfied(key, values, params):
    """観測値の列から遷移条件が満たされたか判定する（純粋関数）。

    戻り値: (passed, reason)
      reason: "ok" / "not_at_target"（現在値が目標でない）/
              "no_transition"（目標にはいるが切り替えが観測されていない）
    """
    params = params or {}
    vals = [v for v in (values or []) if v is not None]
    if not vals:
        return (False, "not_at_target")
    current = vals[-1]
    if not _value_matches_target(key, current, params):
        return (False, "not_at_target")
    if key == "area_signature":
        # 署名が一度でも現在と違えば「切り替えた」ことになる
        if any(str(v) != str(current) for v in vals):
            return (True, "ok")
        return (False, "no_transition")
    if any(not _value_matches_target(key, v, params) for v in vals):
        return (True, "ok")
    return (False, "no_transition")
