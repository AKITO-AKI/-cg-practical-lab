"""UI 状態まわりの Lesson 専用 Validator。

設計方針（元設計書 3.5 / v0.1.2 名前非依存化）:
- 選択状態やアクティブオブジェクトは Context 依存が強い。
  可能な限りデータブロックを直接検査し、UI 依存の判定は補助にする。
- 対象オブジェクトの特定は名前ではなく型・形状・タグで行う
  （core/identity.py）。日本語 UI で名前が「立方体」になっても通る。
- ここで扱うのは「アクティブオブジェクト」「エリア種別」
  「ワークスペース」「バージョン」のような、JSON の単純な
  プロパティ比較では安全に書けないものだけに限る。
"""

import bpy

from ...core import identity


def _all_descriptors():
    return identity.descriptors_from_objects(
        list(getattr(bpy.data, "objects", []) or []),
        list(getattr(bpy.data, "collections", []) or []),
    )


def _active_object():
    view_layer = getattr(bpy.context, "view_layer", None)
    active = None
    if view_layer is not None:
        active = getattr(view_layer.objects, "active", None)
    if active is None:
        active = getattr(bpy.context, "active_object", None)
    return active


def _is_selected(obj):
    select_get = getattr(obj, "select_get", None)
    if callable(select_get):
        try:
            return bool(select_get())
        except Exception:
            pass
    selected_objects = getattr(bpy.context, "selected_objects", []) or []
    return obj in list(selected_objects)


def active_object_is(condition):
    """アクティブオブジェクトが仕様（型・形状・タグ）に合うか判定する。

    params:
      object_type      : 期待する型（例: "MESH"）
      primitive        : プリミティブ種別（例: "cube"。任意）
      light_type       : ライト種別（任意）
      tag              : 教材タグ（任意）
      name             : 表示・旧形式互換用の既定名（例: "Cube"）
      require_selected : true なら「選択されていること」も要求する

    BL-01-02（Cube が選択されアクティブ）/ BL-01-04（Outliner から
    Cube を選択してアクティブにする）で使用。名前が「立方体」でも
    型と形状で判定するため通る。
    """
    params = condition.get("params", {}) or {}
    spec = identity.normalize_spec(params)
    require_selected = bool(params.get("require_selected", False))
    description = condition.get("description", "")
    label = identity.display_label(spec)

    active = _active_object()
    if active is None:
        return (
            False,
            "未達成: アクティブなオブジェクトがありません。"
            "対象のオブジェクトをクリックして選択してください。"
            + (f"（条件: {description}）" if description else ""),
            None,
        )
    descriptors = _all_descriptors()
    active_desc = identity.find_descriptor(
        descriptors, str(getattr(active, "name", "") or "")
    )
    current = active_desc.get("name", "")
    if not identity.spec_matches(spec, active_desc, candidates=descriptors):
        return (
            False,
            f"未達成: アクティブオブジェクトが「{current}」です。"
            f"「{label}」を選択してください。",
            current,
        )
    if require_selected and not _is_selected(active):
        return (
            False,
            f"未達成: 「{label}」がアクティブですが選択されていません。",
            current,
        )
    return (
        True,
        description or f"アクティブオブジェクトは「{label}」です。",
        current,
    )


def active_object_named(condition):
    """旧形式（名前指定）の互換 Validator。型・形状の判定へ委譲する。"""
    return active_object_is(condition)


def _session_state():
    """WindowManager 上のセッション状態を返す。無ければ None。"""
    try:
        window_manager = getattr(bpy.context, "window_manager", None)
        return getattr(window_manager, "pl_session", None)
    except Exception:
        return None


def _currently_selected_descriptors():
    """現在選択中のオブジェクト記述子（select_get を正とする）。"""
    descriptors = _all_descriptors()
    by_name = {d.get("name"): d for d in descriptors}
    selected = []
    saw_select_get = False
    try:
        for obj in list(bpy.data.objects):
            select_get = getattr(obj, "select_get", None)
            if callable(select_get):
                saw_select_get = True
                try:
                    if select_get():
                        desc = by_name.get(str(getattr(obj, "name", "")))
                        if desc is not None:
                            selected.append(desc)
                except Exception:
                    continue
    except Exception:
        pass
    if not saw_select_get:
        try:
            for obj in list(getattr(bpy.context, "selected_objects", []) or []):
                desc = by_name.get(str(getattr(obj, "name", "")))
                if desc is not None:
                    selected.append(desc)
        except Exception:
            pass
    return selected


def selection_history_includes(condition):
    """対象オブジェクトを「実際に選択した」かどうかを判定する。

    params:
      objects      : 識別仕様のリスト（新形式）
      object_types : 型のリスト
      names        : 既定名のリスト（旧形式。型・形状へ変換する）

    BL-00-01（教材の使い方）で使用。セッションの選択履歴
    （core/watcher.py が選択変更を記録する）と現在の選択状態の
    合併で判定するため、確認ボタンを押す直前に選んだ場合も通る。
    照合は名前ではなく型・形状・タグで行う。
    """
    params = condition.get("params", {}) or {}
    specs = identity.specs_from_params(params)
    description = condition.get("description", "")
    if not specs:
        return (None, "判定対象のオブジェクトが指定されていません。", None)

    descriptors = _all_descriptors()
    known = []
    session = _session_state()
    if session is not None:
        try:
            from ...core import session as session_mod

            module_id = getattr(session, "module_id", "") or None
            known.extend(session_mod.get_selection_history(session, module_id))
        except Exception:
            pass
    known.extend(_currently_selected_descriptors())
    pool = known + descriptors

    missing = []
    for spec in specs:
        if not any(
            identity.spec_matches(spec, entry, candidates=pool)
            for entry in known
        ):
            missing.append(identity.display_label(spec))
    current = sorted({str(d.get("name") or "") for d in known if d.get("name")})
    if missing:
        return (
            False,
            "未達成: 「"
            + "」「".join(missing)
            + "」をまだ選択していません。"
            "3D Viewport（3Dビューポート）かOutliner（アウトライナー）で"
            "クリックして選択してください。",
            current,
        )
    return (
        True,
        description or "対象オブジェクトを選択しました。",
        current,
    )


def check_button_pressed(condition):
    """「確認する」ボタンを押したかどうかを判定する。

    BL-00-01 の「確認するを押して結果を見る」体験の判定に使う。
    Operator が判定前にセッションへ記録するため、最初の押下で合格になる。
    """
    description = condition.get("description", "")
    session = _session_state()
    if session is None:
        return (None, "セッション情報を取得できないため判定できません。", None)
    module_id = getattr(session, "module_id", "") or ""
    pressed_for = getattr(session, "check_pressed_for", "") or ""
    if module_id and pressed_for == module_id:
        return (True, description or "「確認する」を押しました。", pressed_for)
    return (
        False,
        "未達成: まだ「確認する」を押していません。"
        "「いまやること」カードの大きなボタンを押してください。",
        pressed_for,
    )


def area_type_present(condition):
    """現在の画面（Screen）に指定種別のエリアが存在するかを判定する。

    params:
      area_type : エリア種別（例: "VIEW_3D", "OUTLINER"）

    BL-01-08（Editor Type を切り替えて 3D Viewport へ戻す）で使用。
    対象エリアそのものの特定はできないため、「戻す先の種別が画面内に
    存在すること」をもって確認する補助的な判定である。
    """
    params = condition.get("params", {}) or {}
    area_type = params.get("area_type", "")
    description = condition.get("description", "")

    screen = getattr(bpy.context, "screen", None)
    if screen is None:
        return (None, "画面情報を取得できないため判定できません。", None)
    types = [getattr(a, "type", "") for a in getattr(screen, "areas", [])]
    if area_type in types:
        return (
            True,
            description or f"{area_type} のエリアが画面にあります。",
            types,
        )
    return (
        False,
        f"未達成: {area_type} のエリアが画面にありません"
        f"（現在のエリア: {', '.join(t for t in types if t)}）。"
        "Editor Type（エディタータイプ）を切り替えて戻してください。",
        types,
    )


def workspace_is(condition):
    """現在のワークスペースが指定のものかどうかを判定する。

    params:
      workspace : ワークスペース名（英語名。日本語名も一致扱い）

    ワークスペース名は表示言語で変わり得るため、英語名と日本語名の
    両方を受け付ける（core/identity.py の WORKSPACE_ALIASES）。
    """
    params = condition.get("params", {}) or {}
    expected = str(params.get("workspace") or "")
    description = condition.get("description", "")
    workspace = getattr(bpy.context, "workspace", None)
    actual = str(getattr(workspace, "name", "") or "") if workspace else ""
    if not expected:
        return (None, "判定対象のワークスペースが指定されていません。", actual)
    label = expected
    aliases = identity.WORKSPACE_ALIASES.get(expected, ())
    if aliases:
        label = f"{expected}（{aliases[0]}）"
    if identity.workspace_matches(actual, expected):
        return (
            True,
            description or f"ワークスペースは「{label}」です。",
            actual,
        )
    return (
        False,
        f"未達成: 現在のワークスペースが「{actual or '不明'}」です。"
        f"画面上部のタブで「{label}」に切り替えてください。",
        actual,
    )


def _current_observed_value(key):
    """遷移条件のキーに対する現在値を bpy から取得する（取れなければ None）。"""
    try:
        if key == "workspace":
            workspace = getattr(bpy.context, "workspace", None)
            return str(getattr(workspace, "name", "") or "") if workspace else None
        if key == "active_object":
            active = _active_object()
            if active is None:
                return None
            descriptors = _all_descriptors()
            return identity.find_descriptor(
                descriptors, str(getattr(active, "name", "") or "")
            )
        if key == "area_signature":
            screen = getattr(bpy.context, "screen", None)
            types = [
                str(getattr(area, "type", ""))
                for area in (getattr(screen, "areas", []) or [])
            ]
            return ",".join(sorted(types)) if types else None
        if key == "pref_show_tooltips":
            prefs = getattr(bpy.context, "preferences", None)
            view = getattr(prefs, "view", None) if prefs else None
            if view is not None and hasattr(view, "show_tooltips"):
                return bool(view.show_tooltips)
            return None
        if key == "filepath":
            return str(getattr(bpy.data, "filepath", "") or "")
    except Exception:
        return None
    return None


_TRANSITION_GUIDANCE = {
    "workspace": "画面上部のタブで一度ほかのワークスペースへ切り替えてから、目標のワークスペースへ戻してください。",
    "active_object": "一度ほかのオブジェクトを選択してから、対象のオブジェクトを選択し直してください。",
    "area_signature": "エリアのEditor Type（エディタータイプ）を一度切り替えてから、3D Viewport（3Dビューポート）へ戻してください。",
    "pref_show_tooltips": "「Tooltips（ツールチップ）」を一度OFFにしてから、ONに戻してください。",
    "filepath": "「名前を付けて保存」で指定のファイル名に保存してください。",
}


def observed_transition(condition):
    """「切り替えて戻す」遷移を実際に経たかどうかを判定する。

    開始時点で既に満たされている条件（初期ワークスペースが Layout、
    起動直後のアクティブが Cube 等）は、操作したかどうかを区別
    できない。そこで Module 実施中の観測履歴（core/watcher.py が
    記録）を使い、「目標状態にある」かつ「途中で目標でない状態を
    経た」場合にだけ合格とする。

    params:
      key       : workspace / active_object / area_signature /
                  pref_show_tooltips / filepath
      workspace : key=workspace の目標（英語名）
      area_type : key=area_signature の目標エリア種別
      suffix    : key=filepath の目標ファイル名（末尾一致）
      object_type / primitive / name : key=active_object の対象仕様
    """
    params = condition.get("params", {}) or {}
    key = str(params.get("key") or "")
    description = condition.get("description", "")
    if key not in _TRANSITION_GUIDANCE:
        return (None, "遷移条件のキーが指定されていません。", None)

    current = _current_observed_value(key)
    if current is None:
        return (None, "現在の状態を取得できませんでした。", None)

    values = []
    session = _session_state()
    if session is not None:
        try:
            from ...core import session as session_mod

            module_id = getattr(session, "module_id", "") or None
            values = session_mod.get_observed(session, module_id, key)
        except Exception:
            values = []
    if not values or values[-1] != current:
        values = list(values) + [current]

    passed, reason = identity.transition_satisfied(key, values, params)
    if passed:
        return (True, description or "切り替え操作を確認しました。", current)
    if reason == "no_transition":
        return (
            False,
            "未達成: 目標の状態にはなっていますが、切り替え操作が"
            "まだ確認できていません。" + _TRANSITION_GUIDANCE[key],
            current,
        )
    return (
        False,
        "未達成: 目標の状態になっていません。" + _TRANSITION_GUIDANCE[key],
        current,
    )


def blender_version_at_least(condition):
    """Blender のバージョンが指定以上かどうかを判定する。

    params:
      major / minor / patch : 必要な最小バージョン（patch は任意）

    BL-00-02 で使用。対象は Blender 5.3 以降。
    """
    params = condition.get("params", {}) or {}
    try:
        required = (
            int(params.get("major", 0)),
            int(params.get("minor", 0)),
            int(params.get("patch", 0)),
        )
    except (TypeError, ValueError):
        return (None, "必要なバージョンが指定されていません。", None)
    description = condition.get("description", "")
    try:
        version = tuple(int(v) for v in bpy.app.version[:3])
    except Exception:
        return (None, "バージョンを取得できないため判定できません。", None)
    current = ".".join(str(v) for v in version)
    required_text = ".".join(str(v) for v in required)
    if version >= required:
        return (
            True,
            description or f"Blender {current}（{required_text} 以上）です。",
            current,
        )
    return (
        False,
        f"未達成: Blender のバージョンが {current} です。"
        f"この教材は {required_text} 以上を対象にしています。"
        "Blender を更新してから、もう一度「確認する」を押してください。",
        current,
    )
