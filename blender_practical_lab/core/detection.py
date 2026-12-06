"""expected_action による手順完了の自動検知（bpy 非依存・テスト可能）。

Lesson データの各 Step が持つ ``expected_action``（例: SELECT_CUBE）を
解釈し、「その手順ができたかどうか」をシーンのスナップショット同士の
比較で判定する。ここでは bpy を一切触らない。スナップショットの構築は
core/watcher.py が担い、ここは純粋関数だけを持つ。

判定の約束:
- detect_step() は True（できた）/ False（まだ）/ None（自動検知できない
  手順）を返す。None の手順は従来通り「次の手順へ」の手動ページングで
  進められる（自動検知は補助であり、学習者を詰まらせない）。
- 最終判定（Module の Clear）は従来通り「確認する」のバリデータで取る。
  ここで付ける✓は手順単位の補助表示にすぎない。

スナップショット（watcher.build_snapshot が作る dict）の形:
  selected: [選択中オブジェクト名...]
  active: アクティブオブジェクト名 or None
  objects: {名前: {"type": str, "location": [x,y,z], "rotation": [x,y,z],
                   "scale": [x,y,z], "modifiers": [タイプ...],
                   "hidden": bool, "verts": int, "faces": int,
                   "light_type": str, "tag": str, "in_practice": bool}}
  オブジェクトの特定は名前ではなく型・形状・タグで行う
  （core/identity.py）。名前はスナップショット内のキーとしてのみ使う。
  collections: [Collection名...]
  mode: context.mode（"OBJECT" / "EDIT_MESH" / "POSE" など）
  workspace: ワークスペース名
  frame: 現在フレーム
  filepath: bpy.data.filepath / is_saved: 保存済みか
  cursor: 3Dカーソル位置 [x,y,z]
  view_rotation: [w,x,y,z] or None / view_distance / view_location /
  view_perspective: "PERSP" / "ORTHO" / None
  area_types: 画面内のエリア種別リスト
  properties_contexts: プロパティエディターの表示中タブ一覧
  is_playing: アニメーション再生中か
  keyframe_total: キーフレーム総数（取得できない環境では 0）
  materials_count: マテリアル総数
  selection_history: この Module 中に一度でも選択したオブジェクトの
    記述子（identity.py の descriptor。旧形式の名前文字列も可）
  check_pressed: この Module で「確認する」を押したか
  mesh_stats: アクティブメッシュの {verts, edges, faces, sel_verts,
    sel_edges, sel_faces, checksum} or None（Edit Mode の検知用）
  overlay: Viewport オーバーレイ表示フラグ dict
  show_toolbar / show_sidebar: ツールバー・サイドバーの表示状態
"""

from . import focus as focus_mod
from . import identity

_EPS = 1e-4

# SELECT_<対象> の対象解決（expected_action 内のキーワード → 既定名。
# 既定名は identity.NAME_TO_SPEC で型・形状の仕様へ変換する）
_SELECT_TARGETS = (
    ("CUBE", "Cube"),
    ("CAMERA", "Camera"),
    ("LIGHT", "Light"),
    ("SPHERE", "Sphere"),
    ("CYLINDER", "Cylinder"),
    ("CONE", "Cone"),
    ("PLANE", "Plane"),
    ("ARMATURE", "Armature"),
    ("TORUS", "Torus"),
    ("MONKEY", "Suzanne"),
    ("SUZANNE", "Suzanne"),
    ("EMPTY", "Empty"),
    ("CURVE", "Curve"),
    ("TEXT", "Text"),
)

# ADD_<対象> のオブジェクト種別（新規オブジェクトの type）
_ADD_OBJECT_TYPES = (
    ("CAMERA", "CAMERA"),
    ("LIGHT", "LIGHT"),
    ("POINT", "LIGHT"),
    ("SUN", "LIGHT"),
    ("SPOT", "LIGHT"),
    ("AREA", "LIGHT"),
    ("ARMATURE", "ARMATURE"),
    ("EMPTY", "EMPTY"),
    ("CURVE", "CURVE"),
    ("TEXT", "FONT"),
    ("SURFACE", "SURFACE"),
    ("META", "META"),
    ("LATTICE", "LATTICE"),
    ("SPEAKER", "SPEAKER"),
    ("CUBE", "MESH"),
    ("SPHERE", "MESH"),
    ("CYLINDER", "MESH"),
    ("CONE", "MESH"),
    ("PLANE", "MESH"),
    ("TORUS", "MESH"),
    ("MONKEY", "MESH"),
    ("GRID", "MESH"),
    ("CIRCLE", "MESH"),
)

# ADD_<モディファイア> のキーワード → Modifier タイプ
_ADD_MODIFIERS = (
    ("SUBSURF", "SUBSURF"),
    ("SUBDIVISION", "SUBSURF"),
    ("MIRROR", "MIRROR"),
    ("BEVEL", "BEVEL"),
    ("ARRAY", "ARRAY"),
    ("SOLIDIFY", "SOLIDIFY"),
    ("WIREFRAME", "WIREFRAME"),
    ("DECIMATE", "DECIMATE"),
    ("BOOLEAN", "BOOLEAN"),
    ("REMESH", "REMESH"),
    ("SKIN", "SKIN"),
    ("SCREW", "SCREW"),
    ("LATTICE", "LATTICE"),
    ("ARMATURE", "ARMATURE"),
    ("CAST", "CAST"),
    ("CURVE", "CURVE"),
    ("DISPLACE", "DISPLACE"),
    ("HOOK", "HOOK"),
    ("SHRINKWRAP", "SHRINKWRAP"),
    ("SIMPLE_DEFORM", "SIMPLE_DEFORM"),
    ("SMOOTH", "SMOOTH"),
    ("TRIANGULATE", "TRIANGULATE"),
    ("WEIGHTED_NORMAL", "WEIGHTED_NORMAL"),
    ("NODES", "NODES"),
)

# SWITCH_TO_<ワークスペース> の表示名
_WORKSPACE_NAMES = {
    "LAYOUT": "Layout",
    "MODELING": "Modeling",
    "SCULPTING": "Sculpting",
    "UV_EDITING": "UV Editing",
    "UV": "UV Editing",
    "TEXTURE_PAINT": "Texture Paint",
    "SHADING": "Shading",
    "ANIMATION": "Animation",
    "RENDERING": "Rendering",
    "COMPOSITING": "Compositing",
    "GEOMETRY_NODES": "Geometry Nodes",
    "SCRIPTING": "Scripting",
}

# OPEN_<エディター> のエリア種別
_EDITOR_AREAS = (
    ("DOPESHEET", "DOPESHEET_EDITOR"),
    ("GRAPH", "GRAPH_EDITOR"),
    ("NLA", "NLA_EDITOR"),
    ("IMAGE", "IMAGE_EDITOR"),
    ("UV", "IMAGE_EDITOR"),
    ("NODE", "NODE_EDITOR"),
    ("SHADER", "NODE_EDITOR"),
    ("SEQUENCER", "SEQUENCE_EDITOR"),
    ("CLIP", "CLIP_EDITOR"),
    ("TEXT", "TEXT_EDITOR"),
    ("CONSOLE", "CONSOLE"),
    ("OUTLINER", "OUTLINER"),
)

# OPEN_<タブ>_PROPERTIES 等のプロパティタブ
_PROPERTIES_TABS = (
    ("MODIFIER", "MODIFIER"),
    ("MATERIAL", "MATERIAL"),
    ("RENDER", "RENDER"),
    ("OUTPUT", "OUTPUT"),
    ("WORLD", "WORLD"),
    ("OBJECT", "OBJECT"),
    ("CONSTRAINT", "CONSTRAINT"),
    ("PHYSICS", "PHYSICS"),
    ("PARTICLE", "PARTICLES"),
    ("TEXTURE", "TEXTURE"),
    ("SCENE", "SCENE"),
    ("VIEW_LAYER", "VIEW_LAYER"),
    ("DATA", "DATA"),
    ("TOOL", "TOOL"),
)

# 自動検知できない（観察・確認系）手順の接頭辞
_MANUAL_PREFIXES = (
    "OBSERVE",
    "VERIFY",
    "SEE",
    "LIST",
    "COUNT",
    "IDENTIFY",
    "COMPARE",
    "READ",
    "FIND",
    "CHECK",
)


def _expected_action(step):
    if not isinstance(step, dict):
        return ""
    return str(step.get("expected_action") or "").strip().upper()


def _focus_spec(step):
    """Step の focus から識別仕様（identity spec）を返す。無ければ None。"""
    spec = focus_mod.resolve_focus(step)
    if spec and spec.get("kind") == "object":
        return spec.get("spec")
    return None


def _focus_properties_context(step):
    spec = focus_mod.resolve_focus(step)
    if spec and spec.get("kind") == "properties":
        return spec.get("context", "")
    return ""


def classify_step(step):
    """手順を自動検知の種類へ分類する。検知不能なら None。

    返り値: {"kind": str, ...}（kind ごとの追加キーは detect 側が使う）
    Summary 手順（SUMMARY_*）は接頭辞を外して同じ規則で分類する
    （例: SUMMARY_SAVE → SAVE、SUMMARY_ADD → ADD）。
    """
    ea = _expected_action(step)
    if not ea:
        return None
    if ea.startswith("SUMMARY_"):
        return _classify_action(ea[len("SUMMARY_"):], step)
    return _classify_action(ea, step)


def _classify_action(ea, step):
    if not ea:
        return None

    # 「確認する」ボタンを押す体験そのもの（BL-00-01）
    if "CHECK_BUTTON" in ea or ea in ("PRESS_CHECK", "PRESS_CONFIRM"):
        return {"kind": "check_button"}

    # --- 選択 ---
    if ea in ("DESELECT_ALL", "SELECT_ALL_NONE", "SELECT_NONE"):
        return {"kind": "deselect_all"}
    if ea == "SELECT_ALL":
        return {"kind": "select_all"}
    if ea.startswith("SHIFT_SELECT") or ea.startswith("SELECT_BOTH"):
        if "THIRD" in ea:
            return {"kind": "select_count", "min": 3}
        return {"kind": "select_count", "min": 2}
    if ea.startswith("SELECT") or ea.startswith("SHIFT_DESELECT"):
        if ea.startswith("SHIFT_DESELECT"):
            return {"kind": "select_count", "min": 1}
        # Edit Mode の要素選択（面・辺・頂点・ループ等）
        if any(
            keyword in ea
            for keyword in (
                "FACE", "EDGE", "VERT", "LOOP", "ISLAND", "HOLE",
                "NON_MANIFOLD", "RING",
            )
        ):
            return {"kind": "mesh_selected"}
        # スナップショットで拾えない選択（ボーン・ハンドル・マテリアル等）
        if any(
            keyword in ea
            for keyword in ("BONE", "HANDLE", "MATERIAL", "PAINT_GROUP", "CHANNEL")
        ):
            return None
        spec = _focus_spec(step)
        if spec is None:
            for keyword, name in _SELECT_TARGETS:
                if keyword in ea:
                    spec = identity.spec_from_name(name)
                    break
        if spec is not None:
            return {
                "kind": "select",
                "spec": spec,
                "target": spec.get("name", ""),
            }
        return {"kind": "select_any"}

    # --- モード切替 ---
    if "EDIT_MODE" in ea or ea in ("TAB_TO_EDIT", "ENTER_EDIT"):
        return {"kind": "mode", "prefix": "EDIT"}
    if "POSE_MODE" in ea or ea == "ENTER_POSE":
        return {"kind": "mode", "prefix": "POSE"}
    if "SCULPT_MODE" in ea or ea == "ENTER_SCULPT":
        return {"kind": "mode", "prefix": "SCULPT"}
    if "WEIGHT_PAINT" in ea and "MODE" in ea:
        return {"kind": "mode", "prefix": "PAINT_WEIGHT"}
    if "VERTEX_PAINT" in ea and "MODE" in ea:
        return {"kind": "mode", "prefix": "PAINT_VERTEX"}
    if "TEXTURE_PAINT" in ea and "MODE" in ea:
        return {"kind": "mode", "prefix": "PAINT_TEXTURE"}
    if (
        "OBJECT_MODE" in ea
        or ea in ("TAB_TO_OBJECT", "BACK_TO_OBJECT", "EXIT_EDIT_MODE")
    ):
        return {"kind": "mode", "prefix": "OBJECT"}

    # --- ワークスペース ---
    if ea.startswith("SWITCH_BACK_TO_"):
        suffix = ea[len("SWITCH_BACK_TO_"):]
        name = _WORKSPACE_NAMES.get(suffix)
        if name:
            return {"kind": "workspace", "name": name}
    if ea.startswith("SWITCH_TO_"):
        suffix = ea[len("SWITCH_TO_"):]
        name = _WORKSPACE_NAMES.get(suffix)
        if name:
            return {"kind": "workspace", "name": name}
    if ea in ("CHECK_LAYOUT", "CHECK_WORKSPACE_LAYOUT"):
        return {"kind": "workspace", "name": "Layout"}

    # --- エディター切替・表示切替 ---
    if ea.startswith("SWITCH_BACK_TO_VIEWPORT") or ea.startswith("SWITCH_BACK_TO_3D"):
        return {"kind": "area_present", "area_type": "VIEW_3D"}
    if ea.startswith("SWITCH_EDITOR") or ea == "SWITCH_EDITOR_TYPE":
        return {"kind": "area_changed"}
    if ea.startswith("RESTORE_BOTH_BARS") or ea.startswith("RESTORE_BARS"):
        return {"kind": "bars_visible"}
    if ea.startswith("TOGGLE_TOOLBAR"):
        return {"kind": "toggle_toolbar"}
    if ea.startswith("TOGGLE_SIDEBAR"):
        return {"kind": "toggle_sidebar"}
    if ea.startswith("TOGGLE_BARS"):
        return {"kind": "toggle_bars"}
    if ea.startswith("TOGGLE_FLOOR_OFF"):
        return {"kind": "overlay_floor", "value": False}
    if ea.startswith("TOGGLE_FLOOR") or ea.startswith("RESTORE_OVERLAYS"):
        return {"kind": "overlay_floor", "value": True}
    if ea.startswith("TOGGLE_AXES"):
        return {"kind": "overlay_axes_changed"}
    if ea.startswith("ENABLE_STATISTICS") or ea.startswith("TOGGLE_STATISTICS"):
        return {"kind": "overlay_stats"}
    if ea.startswith("TOGGLE_OVERLAY") or ea.startswith("OPEN_OVERLAYS"):
        return {"kind": "overlay_changed"}
    if ea == "NEW" or ea.startswith("NEW_FILE"):
        return {"kind": "new_file"}
    if ea in ("PROJECTION",) or ea.endswith("_PROJECTION"):
        return {"kind": "perspective_changed"}
    if ea.startswith("LOSE"):
        return {"kind": "view_rotated"}
    if ea in ("VIEWS", "STD_VIEWS") or ea.endswith("_VIEWS"):
        return {"kind": "view_rotated"}
    if ea == "FRAME":
        return {"kind": "view_rotated"}
    if ea == "CURSOR":
        return {"kind": "cursor_moved"}

    # --- 3Dカーソル・フレーム ---
    if ea.startswith("CURSOR_TO_CENTER") or ea == "CURSOR_CENTER":
        return {"kind": "cursor_center"}
    if "CURSOR" in ea and (
        ea.startswith("MOVE") or ea.startswith("SET") or ea.startswith("PLACE")
    ):
        return {"kind": "cursor_moved"}
    if "CURRENT_FRAME" in ea or ea.startswith("MOVE_FRAME"):
        return {"kind": "frame_changed"}

    # --- 視点操作 ---
    if ea in ("TO_ORTHOGRAPHIC", "VIEW_ORTHOGRAPHIC", "SWITCH_ORTHOGRAPHIC"):
        return {"kind": "perspective", "value": "ORTHO"}
    if ea in ("BACK_TO_PERSPECTIVE", "VIEW_PERSPECTIVE", "SWITCH_PERSPECTIVE"):
        return {"kind": "perspective", "value": "PERSP"}
    if ea.startswith("ORBIT") or ea.startswith("VIEW_") or ea in (
        "FRAME_SELECTED",
        "FRAME_ALL",
        "FRAME_OBJECT",
    ):
        return {"kind": "view_rotated"}
    if ea.startswith("ZOOM"):
        return {"kind": "view_zoomed"}
    if ea.startswith("PAN"):
        return {"kind": "view_panned"}

    # --- 表示・非表示 ---
    if ea.startswith("UNHIDE"):
        return {"kind": "unhide"}
    if ea.startswith("HIDE"):
        return {"kind": "hide"}

    # --- リネーム ---
    if ea.startswith("RENAME_TO_"):
        suffix = ea[len("RENAME_TO_"):]
        return {"kind": "rename_to", "name": suffix.title()}
    if ea.startswith("RENAME"):
        return {"kind": "renamed"}

    # --- 追加・複製・削除 ---
    if ea == "ADD" or ea.startswith("ADD_") or ea.startswith("CREATE_"):
        if "COLLECTION" in ea:
            return {"kind": "collection_added"}
        if "MATERIAL" in ea:
            return {"kind": "material_added"}
        if "KEYFRAME" in ea or ea.startswith("ADD_KEY"):
            return {"kind": "keyframe_added"}
        for keyword, mod_type in _ADD_MODIFIERS:
            if keyword in ea:
                return {"kind": "modifier_added", "modifier_type": mod_type}
        for keyword, obj_type in _ADD_OBJECT_TYPES:
            if keyword in ea:
                return {"kind": "object_added", "object_type": obj_type}
        return {"kind": "object_added", "object_type": ""}
    if ea.startswith("NEW_COLLECTION"):
        return {"kind": "collection_added"}
    if ea.startswith("DUPLICATE") or ea.startswith("DUP"):
        return {"kind": "object_added", "object_type": ""}
    if ea.startswith("SEPARATE"):
        return {"kind": "object_added", "object_type": ""}
    if ea.startswith("JOIN"):
        return {"kind": "object_removed"}
    if ea.startswith("DELETE") or ea.startswith("REMOVE"):
        # Edit Mode の要素削除はメッシュ変化として見る
        if any(k in ea for k in ("FACE", "EDGE", "VERT")):
            return {"kind": "mesh_changed"}
        return {"kind": "object_removed"}

    # --- メッシュ編集ツール（Edit Mode の要素数・形状変化） ---
    if ea.startswith(("MAKE_FACE", "MAKE_EDGE")):
        return {"kind": "mesh_changed"}
    if ea.startswith(
        (
            "EXTRUDE", "INSET", "BEVEL", "LOOP_CUT", "SUBDIVIDE", "SPIN",
            "BRIDGE", "FILL", "KNIFE", "RIP", "POKE",
        )
    ):
        return {"kind": "mesh_grew"}
    if ea.startswith(
        (
            "TRIANGULATE", "MERGE", "DISSOLVE", "SMOOTH_VERTICES",
            "RANDOMIZE", "TO_SPHERE", "DECIMATE",
        )
    ):
        return {"kind": "mesh_changed"}

    # --- 汎用的なシーン変更（準備・変更を加える手順） ---
    if ea.startswith(("MAKE_", "CHANGE_", "PREP_", "BUILD_")) or ea in (
        "MAKE", "CHANGE", "PREP", "COLLECTION",
    ):
        return {"kind": "scene_changed"}
    if ea.startswith("SPREAD"):
        return {"kind": "transform_changed", "channel": "location"}

    # --- Apply（変換の適用） ---
    if ea.startswith("APPLY_SCALE"):
        return {"kind": "reset_scale"}
    if ea.startswith("APPLY_ROTATION"):
        return {"kind": "reset_rotation"}
    if ea.startswith("APPLY_LOCATION"):
        return {"kind": "reset_location"}
    if ea.startswith(("APPLY_ALL", "APPLY_TRANSFORM")):
        return {"kind": "reset_transform"}
    if ea.startswith("APPLY") and "MODIFIER" in ea:
        return {"kind": "modifier_removed"}

    # --- キーフレーム・再生 ---
    if "KEYFRAME" in ea or ea.startswith("KEY_") or ea.startswith("INSERT_KEY"):
        return {"kind": "keyframe_added"}
    if ea.startswith("PLAY"):
        return {"kind": "playing"}
    if ea.startswith("STOP") and ("ANIMATION" in ea or "PLAY" in ea):
        return {"kind": "stopped"}

    # --- 保存 ---
    if ea.startswith("SAVE") or ea == "SUMMARY_SAVE":
        if "OVERWRITE" in ea:
            return None  # 上書き保存は状態差で確実に検知できない
        return {"kind": "saved"}

    # --- Transform ---
    if ea.startswith("RESET_LOCATION") or ea == "RESET_LOCATION":
        return {"kind": "reset_location"}
    if ea.startswith("RESET_ROTATION"):
        return {"kind": "reset_rotation"}
    if ea.startswith("RESET_SCALE"):
        return {"kind": "reset_scale"}
    if ea.startswith("RESET_ALL") or ea.startswith("RESET_TRANSFORM"):
        return {"kind": "reset_transform"}
    if ea.startswith("RESET_POSE"):
        return None  # ボーンのポーズはスナップショットで拾えない
    if ea.startswith("RESET"):
        return {"kind": "reset_transform"}
    if ea.startswith(("GRAB", "MOVE")):
        return {"kind": "transform_changed", "channel": "location"}
    if ea.startswith("ROTATE"):
        return {"kind": "transform_changed", "channel": "rotation"}
    if ea.startswith("SCALE"):
        return {"kind": "transform_changed", "channel": "scale"}

    # --- エディター / プロパティタブを開く ---
    if ea.startswith("OPEN_"):
        if "PROPERTIES" in ea or ea.startswith("OPEN_OBJECT"):
            for keyword, context_name in _PROPERTIES_TABS:
                if keyword in ea:
                    return {
                        "kind": "properties_context",
                        "context": context_name,
                    }
            ctx = _focus_properties_context(step)
            if ctx:
                return {"kind": "properties_context", "context": ctx}
        for keyword, area_type in _EDITOR_AREAS:
            if keyword in ea:
                return {"kind": "area_present", "area_type": area_type}
        ctx = _focus_properties_context(step)
        if ctx:
            return {"kind": "properties_context", "context": ctx}
        return None

    # --- 観察・確認系は手動（検知しない） ---
    if ea.startswith(_MANUAL_PREFIXES):
        return None

    return None


def is_detectable(step):
    """手順が自動検知の対象かどうか。"""
    return classify_step(step) is not None


# ---------------------------------------------------------------------------
# スナップショット比較の補助
# ---------------------------------------------------------------------------

def _names(snapshot):
    return set((snapshot or {}).get("objects", {}).keys())


def _selected(snapshot):
    return list((snapshot or {}).get("selected", []) or [])


def _name_matches(actual, target):
    """「Cube」と「Cube.001」のような連番名も同じ対象として扱う。

    学習者が自分で付けた名前（リネーム手順の「Ball」等）の照合に使う。
    既定オブジェクトの特定には使わない（型・形状で見る）。
    """
    if not actual or not target:
        return False
    return actual == target or actual.startswith(target + ".")


def _descriptors(snapshot):
    """スナップショットの objects を記述子リストへ変換する。"""
    result = []
    for name, info in ((snapshot or {}).get("objects", {}) or {}).items():
        desc = dict(info or {})
        desc.setdefault("name", name)
        result.append(desc)
    return result


def _history_descriptors(snapshot):
    """選択履歴を記述子リストへ正規化する（旧形式の名前文字列も可）。"""
    result = []
    objects = (snapshot or {}).get("objects", {}) or {}
    for entry in (snapshot or {}).get("selection_history", []) or []:
        if isinstance(entry, dict):
            result.append(entry)
        elif entry:
            info = objects.get(str(entry))
            if info:
                desc = dict(info)
                desc.setdefault("name", str(entry))
                result.append(desc)
            else:
                result.append({"name": str(entry), "type": ""})
    return result


def _history_key(desc):
    return (
        str(desc.get("name") or ""),
        str(desc.get("type") or ""),
        str(desc.get("tag") or ""),
    )


def _is_selected_now(snapshot, spec):
    descriptors = _descriptors(snapshot)
    for name in _selected(snapshot):
        desc = identity.find_descriptor(descriptors, name)
        if identity.spec_matches(spec, desc, candidates=descriptors):
            return True
    active = (snapshot or {}).get("active")
    if active and _selected(snapshot):
        desc = identity.find_descriptor(descriptors, active)
        return identity.spec_matches(spec, desc, candidates=descriptors)
    return False


def _vec_changed(a, b):
    if a is None or b is None:
        return False
    try:
        return any(abs(float(x) - float(y)) > _EPS for x, y in zip(a, b))
    except (TypeError, ValueError):
        return False


def _vec_near(vec, expected):
    if vec is None:
        return False
    try:
        return all(abs(float(x) - float(y)) <= 1e-3 for x, y in zip(vec, expected))
    except (TypeError, ValueError):
        return False


def _target_object(snapshot, step):
    """Transform 系判定の対象オブジェクト（focus仕様 → active → 選択先頭）。"""
    objects = (snapshot or {}).get("objects", {})
    spec = _focus_spec(step)
    if spec is not None:
        descriptors = _descriptors(snapshot)
        found = identity.resolve_object(
            spec,
            descriptors,
            active_name=(snapshot or {}).get("active"),
            selected_names=_selected(snapshot),
        )
        if found is not None:
            return found.get("name")
    active = (snapshot or {}).get("active")
    if active in objects:
        return active
    selected = _selected(snapshot)
    if selected and selected[0] in objects:
        return selected[0]
    return None


def _any_transform_changed(baseline, current, channel):
    base_objects = (baseline or {}).get("objects", {})
    cur_objects = (current or {}).get("objects", {})
    for name, cur in cur_objects.items():
        base = base_objects.get(name)
        if base is None:
            continue
        if _vec_changed(cur.get(channel), base.get(channel)):
            return True
    return False


def _objects_differ(baseline, current):
    """オブジェクト集合・変換・モディファイア等に差があるかどうか。"""
    base_objects = (baseline or {}).get("objects", {})
    cur_objects = (current or {}).get("objects", {})
    if set(base_objects) != set(cur_objects):
        return True
    for name, cur in cur_objects.items():
        base = base_objects.get(name, {})
        if cur.get("type") != base.get("type"):
            return True
        if list(cur.get("modifiers") or []) != list(base.get("modifiers") or []):
            return True
        if bool(cur.get("hidden")) != bool(base.get("hidden")):
            return True
        for channel in ("location", "rotation", "scale"):
            if _vec_changed(cur.get(channel), base.get(channel)):
                return True
    base_cols = set((baseline or {}).get("collections", []) or [])
    cur_cols = set((current or {}).get("collections", []) or [])
    return base_cols != cur_cols


def _mesh_stats(snapshot):
    stats = (snapshot or {}).get("mesh_stats")
    return stats if isinstance(stats, dict) else None


def _mesh_checksum_changed(baseline, current):
    base = _mesh_stats(baseline)
    cur = _mesh_stats(current)
    if base is None or cur is None:
        return False
    try:
        return abs(float(cur.get("checksum", 0)) - float(base.get("checksum", 0))) > 1e-3
    except (TypeError, ValueError):
        return False


# ---------------------------------------------------------------------------
# 判定本体
# ---------------------------------------------------------------------------

def detect_step(step, baseline, current):
    """手順ができたかどうかを判定する。

    返り値: True（できた）/ False（まだ）/ None（自動検知できない手順）
    baseline は手順が現在手順になった時点のスナップショット。
    """
    spec = classify_step(step)
    if spec is None:
        return None
    if baseline is None or current is None:
        return None
    kind = spec["kind"]

    if kind == "check_button":
        return bool(current.get("check_pressed"))

    if kind == "select":
        target_spec = spec["spec"]
        if _is_selected_now(current, target_spec):
            return True
        # 手順の開始後に一度でも選択していれば完了とする
        # （開始前から履歴にあるだけの場合は、もう一度選んでもらう）
        base_keys = {
            _history_key(d) for d in _history_descriptors(baseline)
        }
        descriptors = _descriptors(current)
        for desc in _history_descriptors(current):
            if _history_key(desc) in base_keys:
                continue
            if identity.spec_matches(
                target_spec, desc, candidates=descriptors
            ):
                return True
        return False

    if kind == "select_any":
        cur = _selected(current)
        if not cur:
            return False
        base = _selected(baseline)
        return set(cur) != set(base) or (
            current.get("active") != baseline.get("active")
        )

    if kind == "select_all":
        total = len(_names(current))
        return total > 0 and len(_selected(current)) >= total

    if kind == "deselect_all":
        return len(_selected(current)) == 0

    if kind == "select_count":
        return len(_selected(current)) >= int(spec.get("min", 1))

    if kind == "mode":
        mode = str(current.get("mode") or "")
        prefix = spec["prefix"]
        if prefix == "OBJECT":
            return mode == "OBJECT"
        return mode.startswith(prefix)

    if kind == "workspace":
        return identity.workspace_matches(
            current.get("workspace"), spec["name"]
        )

    if kind == "cursor_center":
        return _vec_near(current.get("cursor"), (0.0, 0.0, 0.0))

    if kind == "cursor_moved":
        return _vec_changed(current.get("cursor"), baseline.get("cursor"))

    if kind == "frame_changed":
        return current.get("frame") != baseline.get("frame")

    if kind == "perspective":
        return current.get("view_perspective") == spec["value"]

    if kind == "view_rotated":
        return _vec_changed(
            current.get("view_rotation"), baseline.get("view_rotation")
        ) or _vec_changed(
            current.get("view_location"), baseline.get("view_location")
        )

    if kind == "view_zoomed":
        cur = current.get("view_distance")
        base = baseline.get("view_distance")
        if cur is None or base is None:
            return False
        try:
            return abs(float(cur) - float(base)) > _EPS
        except (TypeError, ValueError):
            return False

    if kind == "view_panned":
        return _vec_changed(
            current.get("view_location"), baseline.get("view_location")
        )

    if kind == "hide":
        base_hidden = {
            n for n, o in baseline.get("objects", {}).items() if o.get("hidden")
        }
        cur_hidden = {
            n for n, o in current.get("objects", {}).items() if o.get("hidden")
        }
        return bool(cur_hidden - base_hidden)

    if kind == "unhide":
        cur_hidden = [
            n for n, o in current.get("objects", {}).items() if o.get("hidden")
        ]
        return len(cur_hidden) == 0

    if kind == "rename_to":
        return any(
            _name_matches(name, spec["name"]) for name in _names(current)
        )

    if kind == "renamed":
        return _names(current) != _names(baseline)

    if kind == "object_added":
        new_names = _names(current) - _names(baseline)
        if not new_names:
            return False
        obj_type = spec.get("object_type", "")
        if not obj_type:
            return True
        objects = current.get("objects", {})
        return any(
            objects.get(name, {}).get("type") == obj_type for name in new_names
        )

    if kind == "object_removed":
        return len(_names(current)) < len(_names(baseline))

    if kind == "collection_added":
        return len(current.get("collections", []) or []) > len(
            baseline.get("collections", []) or []
        )

    if kind == "material_added":
        return int(current.get("materials_count", 0) or 0) > int(
            baseline.get("materials_count", 0) or 0
        )

    if kind == "modifier_added":
        mod_type = spec["modifier_type"]
        base_mods = set()
        for obj in baseline.get("objects", {}).values():
            for mod in obj.get("modifiers", []) or []:
                base_mods.add(mod)
        if mod_type in base_mods:
            # 開始前から付いている場合は、対象オブジェクトへの新規追加を見る
            target = _target_object(current, step)
            if target is None:
                return False
            base_target = baseline.get("objects", {}).get(target, {})
            return (
                mod_type in (current.get("objects", {}).get(target, {}).get("modifiers") or [])
                and mod_type not in (base_target.get("modifiers") or [])
            )
        for obj in current.get("objects", {}).values():
            if mod_type in (obj.get("modifiers") or []):
                return True
        return False

    if kind == "keyframe_added":
        return int(current.get("keyframe_total", 0) or 0) > int(
            baseline.get("keyframe_total", 0) or 0
        )

    if kind == "playing":
        return bool(current.get("is_playing"))

    if kind == "stopped":
        return bool(baseline.get("is_playing")) and not current.get("is_playing")

    if kind == "saved":
        if not current.get("is_saved"):
            return False
        filepath = str(current.get("filepath") or "")
        if not filepath:
            return False
        base_filepath = str(baseline.get("filepath") or "")
        return filepath != base_filepath or not baseline.get("is_saved")

    if kind == "transform_changed":
        # Edit Mode の頂点移動はメッシュのチェックサム変化で拾う
        return _any_transform_changed(
            baseline, current, spec["channel"]
        ) or _mesh_checksum_changed(baseline, current)

    if kind in ("reset_location", "reset_rotation", "reset_scale", "reset_transform"):
        target = _target_object(current, step)
        if target is None:
            return False
        obj = current.get("objects", {}).get(target, {})
        if kind in ("reset_location", "reset_transform"):
            if not _vec_near(obj.get("location"), (0.0, 0.0, 0.0)):
                return False
        if kind in ("reset_rotation", "reset_transform"):
            if not _vec_near(obj.get("rotation"), (0.0, 0.0, 0.0)):
                return False
        if kind in ("reset_scale", "reset_transform"):
            if not _vec_near(obj.get("scale"), (1.0, 1.0, 1.0)):
                return False
        return True

    if kind == "properties_context":
        contexts = current.get("properties_contexts", []) or []
        return spec["context"] in contexts

    if kind == "area_present":
        areas = current.get("area_types", []) or []
        return spec["area_type"] in areas

    if kind == "area_changed":
        return sorted(current.get("area_types", []) or []) != sorted(
            baseline.get("area_types", []) or []
        )

    if kind == "toggle_toolbar":
        return bool(current.get("show_toolbar")) != bool(
            baseline.get("show_toolbar")
        )

    if kind == "toggle_sidebar":
        return bool(current.get("show_sidebar")) != bool(
            baseline.get("show_sidebar")
        )

    if kind == "toggle_bars":
        return (
            bool(current.get("show_toolbar")) != bool(baseline.get("show_toolbar"))
            or bool(current.get("show_sidebar")) != bool(baseline.get("show_sidebar"))
        )

    if kind == "bars_visible":
        return bool(current.get("show_toolbar")) and bool(
            current.get("show_sidebar")
        )

    if kind == "overlay_floor":
        overlay = current.get("overlay", {}) or {}
        return bool(overlay.get("show_floor")) == bool(spec["value"])

    if kind == "overlay_axes_changed":
        base_overlay = baseline.get("overlay", {}) or {}
        cur_overlay = current.get("overlay", {}) or {}
        return any(
            bool(cur_overlay.get(axis)) != bool(base_overlay.get(axis))
            for axis in ("show_axis_x", "show_axis_y", "show_axis_z")
        )

    if kind == "overlay_stats":
        overlay = current.get("overlay", {}) or {}
        return bool(overlay.get("show_stats"))

    if kind == "overlay_changed":
        return (current.get("overlay", {}) or {}) != (
            baseline.get("overlay", {}) or {}
        )

    if kind == "perspective_changed":
        return current.get("view_perspective") != baseline.get(
            "view_perspective"
        ) and current.get("view_perspective") is not None

    if kind == "new_file":
        if str(current.get("filepath") or ""):
            return False

        def _is_initial_trio(snapshot):
            # 初期シーンは「メッシュ1・カメラ1・ライト1」の型構成で見る
            # （名前は表示言語で変わるため使わない）
            types = sorted(
                str(d.get("type") or "") for d in _descriptors(snapshot)
            )
            return types == ["CAMERA", "LIGHT", "MESH"]

        if not _is_initial_trio(current):
            return False
        return bool(str(baseline.get("filepath") or "")) or not _is_initial_trio(
            baseline
        )

    if kind == "scene_changed":
        return _objects_differ(baseline, current)

    if kind == "modifier_removed":
        def _mod_count(snapshot):
            return sum(
                len(obj.get("modifiers") or [])
                for obj in (snapshot.get("objects", {}) or {}).values()
            )

        return _mod_count(current) < _mod_count(baseline)

    if kind == "mesh_selected":
        stats = _mesh_stats(current)
        if stats is None:
            return False
        selected = (
            int(stats.get("sel_verts", 0) or 0)
            + int(stats.get("sel_edges", 0) or 0)
            + int(stats.get("sel_faces", 0) or 0)
        )
        return selected > 0

    if kind == "mesh_grew":
        base = _mesh_stats(baseline)
        cur = _mesh_stats(current)
        if base is None or cur is None:
            return False
        return (
            int(cur.get("verts", 0) or 0) > int(base.get("verts", 0) or 0)
            or int(cur.get("faces", 0) or 0) > int(base.get("faces", 0) or 0)
        )

    if kind == "mesh_changed":
        base = _mesh_stats(baseline)
        cur = _mesh_stats(current)
        if base is None or cur is None:
            return False
        counts_differ = any(
            int(cur.get(key, 0) or 0) != int(base.get(key, 0) or 0)
            for key in ("verts", "edges", "faces")
        )
        return counts_differ or _mesh_checksum_changed(baseline, current)

    return None


# ---------------------------------------------------------------------------
# 学習者向けテキスト（「できたかどうかの見分け方」）
# ---------------------------------------------------------------------------

def detection_hint(step):
    """自動検知できる手順の「見分け方」テキスト。検知不能なら空文字列。"""
    spec = classify_step(step)
    if spec is None:
        return ""
    kind = spec["kind"]
    if kind == "check_button":
        return "「確認する」を押して、確認結果が表示されればOKです。"
    if kind == "select":
        label = identity.display_label(spec.get("spec") or spec.get("target"))
        return (
            f"「{label}」がオレンジ色の輪郭で選ばれればOKです。"
            "選ぶと自動で✓が付きます。"
        )
    if kind == "select_any":
        return "対象を選ぶと自動で✓が付きます。"
    if kind == "select_all":
        return "すべてのオブジェクトが選ばれると自動で✓が付きます。"
    if kind == "deselect_all":
        return "何も選ばれていない状態になると自動で✓が付きます。"
    if kind == "select_count":
        return f"{spec.get('min', 2)}つ以上選ばれると自動で✓が付きます。"
    if kind == "mode":
        labels = {
            "EDIT": "Edit Mode",
            "POSE": "Pose Mode",
            "SCULPT": "Sculpt Mode",
            "OBJECT": "Object Mode",
            "PAINT_WEIGHT": "Weight Paint",
            "PAINT_VERTEX": "Vertex Paint",
            "PAINT_TEXTURE": "Texture Paint",
        }
        label = labels.get(spec["prefix"], spec["prefix"])
        return f"画面左上のモード表示が「{label}」になればOKです。"
    if kind == "workspace":
        aliases = identity.WORKSPACE_ALIASES.get(spec["name"], ())
        label = spec["name"] + (f"（{aliases[0]}）" if aliases else "")
        return f"画面上部のタブが「{label}」になればOKです。"
    if kind == "object_added":
        return "オブジェクトが追加されると自動で✓が付きます。"
    if kind == "object_removed":
        return "オブジェクトが削除されると自動で✓が付きます。"
    if kind == "modifier_added":
        return "モディファイアが追加されると自動で✓が付きます。"
    if kind == "collection_added":
        return "Collectionが追加されると自動で✓が付きます。"
    if kind == "material_added":
        return "マテリアルが追加されると自動で✓が付きます。"
    if kind == "saved":
        return "保存が完了すると自動で✓が付きます。"
    if kind == "transform_changed":
        channel = {
            "location": "位置",
            "rotation": "回転",
            "scale": "大きさ",
        }.get(spec["channel"], "値")
        return f"オブジェクトの{channel}が変わると自動で✓が付きます。"
    if kind in ("view_rotated", "view_zoomed", "view_panned"):
        return "視点が変わると自動で✓が付きます。"
    if kind == "perspective":
        label = "平行投影（Orthographic）" if spec["value"] == "ORTHO" else "透視投影（Perspective）"
        return f"表示が{label}になればOKです。"
    if kind == "cursor_moved":
        return "3Dカーソルが動くと自動で✓が付きます。"
    if kind == "cursor_center":
        return "3Dカーソルが原点（中心）に戻ればOKです。"
    if kind == "frame_changed":
        return "現在のフレームが変わると自動で✓が付きます。"
    if kind == "hide":
        return "オブジェクトが隠れると自動で✓が付きます。"
    if kind == "unhide":
        return "隠れたオブジェクトがすべて表示されると自動で✓が付きます。"
    if kind in ("rename_to", "renamed"):
        return "名前が変わると自動で✓が付きます。"
    if kind == "keyframe_added":
        return "キーフレームが打たれると自動で✓が付きます。"
    if kind == "playing":
        return "アニメーションが再生されると自動で✓が付きます。"
    if kind == "properties_context":
        return "プロパティエディターのタブが切り替わると自動で✓が付きます。"
    if kind == "area_present":
        return "エディターが開くと自動で✓が付きます。"
    if kind == "area_changed":
        return "エディターが切り替わると自動で✓が付きます。"
    if kind in ("toggle_toolbar", "toggle_sidebar", "toggle_bars", "bars_visible"):
        return "バーの表示が切り替わると自動で✓が付きます。"
    if kind in ("overlay_floor", "overlay_axes_changed", "overlay_stats", "overlay_changed"):
        return "表示設定が切り替わると自動で✓が付きます。"
    if kind == "perspective_changed":
        return "投影方法が切り替わると自動で✓が付きます。"
    if kind == "new_file":
        return "新規ファイルが開くと自動で✓が付きます。"
    if kind == "scene_changed":
        return "シーンに変更が加わると自動で✓が付きます。"
    if kind == "modifier_removed":
        return "モディファイアが適用されると自動で✓が付きます。"
    if kind == "mesh_selected":
        return "面・辺・頂点などが選ばれると自動で✓が付きます。"
    if kind in ("mesh_grew", "mesh_changed"):
        return "メッシュの形が変わると自動で✓が付きます。"
    if kind.startswith("reset_"):
        return "値が初期値に戻ると自動で✓が付きます。"
    return "できると自動で✓が付きます。"


def step_expected_result(step):
    """「できたかどうかの見分け方」として表示するテキスト。

    優先順位: 手順データの expected_result → 自動検知の見分け方 →
    ヒント → 汎用文。
    """
    if isinstance(step, dict):
        explicit = str(step.get("expected_result") or "").strip()
        if explicit:
            return explicit
    hint = detection_hint(step)
    if hint:
        return hint
    if isinstance(step, dict):
        step_hint = str(step.get("hint") or "").strip()
        if step_hint:
            return step_hint
    return "手順のとおりに操作したら「次の手順へ」を押してください。"
