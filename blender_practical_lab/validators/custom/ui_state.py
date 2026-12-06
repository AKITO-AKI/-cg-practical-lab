"""UI 状態まわりの Lesson 専用 Validator。

設計方針（元設計書 3.5）:
- 選択状態やアクティブオブジェクトは Context 依存が強い。
  可能な限りデータブロックを直接検査し、UI 依存の判定は補助にする。
- ここで扱うのは「アクティブオブジェクト」「エリア種別」のような、
  JSON の単純なプロパティ比較では安全に書けないものだけに限る。
"""

import bpy


def active_object_named(condition):
    """アクティブオブジェクトが指定名かどうかを判定する。

    params:
      name             : 期待するオブジェクト名（必須）
      require_selected : true なら「選択されていること」も要求する

    BL-01-02（Cube が選択されアクティブ）/ BL-01-04（Outliner から
    Cube を選択してアクティブにする）で使用。
    """
    params = condition.get("params", {}) or {}
    expected = params.get("name", "")
    require_selected = bool(params.get("require_selected", False))
    description = condition.get("description", "")

    view_layer = getattr(bpy.context, "view_layer", None)
    active = None
    if view_layer is not None:
        active = getattr(view_layer.objects, "active", None)
    if active is None:
        active = getattr(bpy.context, "active_object", None)

    if active is None:
        return (
            False,
            "未達成: アクティブなオブジェクトがありません。"
            "対象のオブジェクトをクリックして選択してください。"
            + (f"（条件: {description}）" if description else ""),
            None,
        )
    current = getattr(active, "name", "")
    if current != expected:
        return (
            False,
            f"未達成: アクティブオブジェクトが「{current}」です。"
            f"「{expected}」を選択してください。",
            current,
        )
    if require_selected:
        selected = getattr(active, "select_get", None)
        is_selected = None
        if callable(selected):
            try:
                is_selected = bool(selected())
            except Exception:
                is_selected = None
        if is_selected is None:
            # select_get が使えない環境では選択集合で代替する
            selected_objects = getattr(bpy.context, "selected_objects", []) or []
            is_selected = active in list(selected_objects)
        if not is_selected:
            return (
                False,
                f"未達成: 「{expected}」がアクティブですが選択されていません。",
                current,
            )
    return (
        True,
        description or f"アクティブオブジェクトは「{expected}」です。",
        current,
    )


def _session_state():
    """WindowManager 上のセッション状態を返す。無ければ None。"""
    try:
        window_manager = getattr(bpy.context, "window_manager", None)
        return getattr(window_manager, "pl_session", None)
    except Exception:
        return None


def _currently_selected_names():
    """現在選択中のオブジェクト名集合（select_get を正とする）。"""
    names = set()
    saw_select_get = False
    try:
        for obj in list(bpy.data.objects):
            select_get = getattr(obj, "select_get", None)
            if callable(select_get):
                saw_select_get = True
                try:
                    if select_get():
                        names.add(str(getattr(obj, "name", "")))
                except Exception:
                    continue
    except Exception:
        pass
    if not saw_select_get:
        # select_get が使えない環境向けのフォールバック
        try:
            for obj in list(getattr(bpy.context, "selected_objects", []) or []):
                names.add(str(getattr(obj, "name", "")))
        except Exception:
            pass
    names.discard("")
    return names


def _name_in(names, required):
    return any(
        name == required or name.startswith(required + ".") for name in names
    )


def selection_history_includes(condition):
    """対象オブジェクトを「実際に選択した」かどうかを判定する。

    params:
      names : 選択したことが必要なオブジェクト名リスト（必須）

    BL-00-01（教材の使い方）で使用。セッションの選択履歴
    （core/watcher.py が選択変更を記録する）と現在の選択状態の
    合併で判定するため、確認ボタンを押す直前に選んだ場合も通る。
    """
    params = condition.get("params", {}) or {}
    required = [str(n) for n in (params.get("names") or []) if str(n)]
    description = condition.get("description", "")
    if not required:
        return (None, "判定対象のオブジェクト名が指定されていません。", None)

    history = []
    session = _session_state()
    if session is not None:
        try:
            from ...core import session as session_mod

            module_id = getattr(session, "module_id", "") or None
            history = session_mod.get_selection_history(session, module_id)
        except Exception:
            history = []
    known = set(history) | _currently_selected_names()

    missing = [name for name in required if not _name_in(known, name)]
    if missing:
        return (
            False,
            "未達成: 「"
            + "」「".join(missing)
            + "」をまだ選択していません。"
            "3DビューポートかOutlinerでクリックして選択してください。",
            sorted(known),
        )
    return (
        True,
        description or "対象オブジェクトを選択しました。",
        sorted(known),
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
        "Editor Type を切り替えて戻してください。",
        types,
    )
