"""選択変更などの監視と、手順完了の自動検知の駆動（bpy 依存の薄い層）。

仕組み:
- bpy.app.timers で短い周期（0.3秒）ポーリングし、シーンの
  スナップショット（core/detection.py が解釈できる plain dict）を取る。
- 現在の手順が変わった時点のスナップショットを baseline として保持し、
  detection.detect_step() が True になったら手順に完了ラッチを付けて
  次の手順を強調する（step_index を進める）。
- 選択中のオブジェクト名はセッションの選択履歴へ蓄積する
  （BL-00-01 の「実際に選択した」判定に使う）。

タイマーを選んだ理由: msgbus / depsgraph ハンドラと違い、選択・
モード・ワークスペース・視点など複数種の変化を1つの経路で拾え、
Blender のバージョン差の影響を受けにくい。スナップショットは学習用
シーン規模では十分軽い。状態が変わったときだけ再描画を要求する。

失敗しても学習を止めない: 例外はすべて握りつぶし、次周期で再試行する。
自動検知は補助であり、検知できない手順は手動ページングで進められる。
"""

import bpy

try:
    import bmesh
except Exception:  # スタブ環境など
    bmesh = None

from . import detection, identity, progress as progress_mod, session as session_mod

_POLL_INTERVAL = 0.3

# baseline の保持状態: {"key": (module_id, step_index), "snapshot": dict}
_state = {"key": None, "snapshot": None}
_registered = False


# ---------------------------------------------------------------------------
# スナップショット構築
# ---------------------------------------------------------------------------

def _vec(value):
    try:
        return [float(v) for v in value]
    except Exception:
        return None


def _count_keyframes(obj):
    """オブジェクトのキーフレーム総数をベストエフォートで数える。"""
    try:
        anim = getattr(obj, "animation_data", None)
        action = getattr(anim, "action", None) if anim else None
        if action is None:
            return 0
        # Blender 4.4+ のレイヤードアクション
        try:
            total = 0
            for layer in action.layers:
                for strip in layer.strips:
                    channelbag = getattr(strip, "channelbag", None)
                    if channelbag is None:
                        continue
                    for fcurve in channelbag.fcurves:
                        total += len(fcurve.keyframe_points)
            if total:
                return total
        except Exception:
            pass
        # 旧形式
        total = 0
        for fcurve in getattr(action, "fcurves", []) or []:
            total += len(fcurve.keyframe_points)
        return total
    except Exception:
        return 0


def _view_state(context):
    """3D Viewport の視点状態（回転・距離・位置・投影・表示フラグ）を返す。"""
    result = {
        "view_rotation": None,
        "view_distance": None,
        "view_location": None,
        "view_perspective": None,
        "overlay": {},
        "show_toolbar": True,
        "show_sidebar": True,
    }
    try:
        screen = getattr(context, "screen", None)
        areas = getattr(screen, "areas", []) if screen else []
        for area in areas:
            if getattr(area, "type", "") != "VIEW_3D":
                continue
            for space in getattr(area, "spaces", []) or []:
                if getattr(space, "type", "") != "VIEW_3D":
                    continue
                result["show_toolbar"] = bool(
                    getattr(space, "show_region_toolbar", True)
                )
                result["show_sidebar"] = bool(
                    getattr(space, "show_region_ui", True)
                )
                overlay = getattr(space, "overlay", None)
                if overlay is not None:
                    result["overlay"] = {
                        "show_floor": bool(getattr(overlay, "show_floor", True)),
                        "show_axis_x": bool(getattr(overlay, "show_axis_x", True)),
                        "show_axis_y": bool(getattr(overlay, "show_axis_y", True)),
                        "show_axis_z": bool(getattr(overlay, "show_axis_z", False)),
                        "show_stats": bool(getattr(overlay, "show_stats", False)),
                        "show_cursor": bool(getattr(overlay, "show_cursor", True)),
                    }
                region_3d = getattr(space, "region_3d", None)
                if region_3d is None:
                    return result
                result["view_rotation"] = _vec(
                    getattr(region_3d, "view_rotation", None)
                )
                distance = getattr(region_3d, "view_distance", None)
                result["view_distance"] = (
                    float(distance) if distance is not None else None
                )
                result["view_location"] = _vec(
                    getattr(region_3d, "view_location", None)
                )
                result["view_perspective"] = getattr(
                    region_3d, "view_perspective", None
                )
                return result
    except Exception:
        pass
    return result


def _mesh_stats(context):
    """アクティブメッシュの要素数・選択数・形状チェックサムを返す。

    Edit Mode の手順（押し出し・面選択など）の検知に使う。
    学習用シーン規模のメッシュを想定し、取得失敗時は None。
    """
    try:
        view_layer = getattr(context, "view_layer", None)
        obj = getattr(view_layer.objects, "active", None) if view_layer else None
        if obj is None:
            obj = getattr(context, "active_object", None)
        if obj is None or getattr(obj, "type", "") != "MESH":
            return None
        data = obj.data
        mode = str(getattr(context, "mode", "") or "")
        if mode == "EDIT_MESH" and bmesh is not None:
            bm = bmesh.from_edit_mesh(data)
            checksum = 0.0
            for vert in bm.verts:
                checksum += vert.co.x + vert.co.y + vert.co.z
            return {
                "verts": len(bm.verts),
                "edges": len(bm.edges),
                "faces": len(bm.faces),
                "sel_verts": sum(1 for v in bm.verts if v.select),
                "sel_edges": sum(1 for e in bm.edges if e.select),
                "sel_faces": sum(1 for f in bm.faces if f.select),
                "checksum": round(checksum, 4),
            }
        checksum = 0.0
        for vert in data.vertices:
            checksum += vert.co.x + vert.co.y + vert.co.z
        return {
            "verts": len(data.vertices),
            "edges": len(data.edges),
            "faces": len(data.polygons),
            "sel_verts": 0,
            "sel_edges": 0,
            "sel_faces": 0,
            "checksum": round(checksum, 4),
        }
    except Exception:
        return None


def build_snapshot(context, session=None, module_id=""):
    """現在のシーン状態を detection 用スナップショットへ変換する。"""
    objects = {}
    keyframe_total = 0
    collections = list(getattr(bpy.data, "collections", []) or [])
    for obj in list(getattr(bpy.data, "objects", []) or []):
        try:
            hidden = False
            hide_get = getattr(obj, "hide_get", None)
            if callable(hide_get):
                hidden = bool(hide_get())
            descriptor = identity.descriptor_from_object(obj, collections)
            objects[str(obj.name)] = {
                "type": str(getattr(obj, "type", "")),
                "location": _vec(getattr(obj, "location", None)),
                "rotation": _vec(getattr(obj, "rotation_euler", None)),
                "scale": _vec(getattr(obj, "scale", None)),
                "modifiers": [
                    str(getattr(m, "type", ""))
                    for m in (getattr(obj, "modifiers", []) or [])
                ],
                "hidden": hidden,
                # 名前非依存な特定のための記述子情報
                "verts": descriptor.get("verts"),
                "faces": descriptor.get("faces"),
                "light_type": descriptor.get("light_type"),
                "tag": descriptor.get("tag"),
                "in_practice": descriptor.get("in_practice"),
            }
            keyframe_total += _count_keyframes(obj)
        except Exception:
            continue

    selected = []
    try:
        selected = [
            str(o.name)
            for o in list(getattr(context, "selected_objects", []) or [])
        ]
    except Exception:
        selected = []
    active_name = None
    try:
        view_layer = getattr(context, "view_layer", None)
        active = getattr(view_layer.objects, "active", None) if view_layer else None
        if active is None:
            active = getattr(context, "active_object", None)
        if active is not None:
            active_name = str(active.name)
    except Exception:
        active_name = None

    scene = getattr(context, "scene", None)
    cursor = None
    frame = None
    try:
        cursor = _vec(scene.cursor.location)
    except Exception:
        cursor = None
    try:
        frame = int(scene.frame_current)
    except Exception:
        frame = None

    area_types = []
    properties_contexts = []
    try:
        screen = getattr(context, "screen", None)
        for area in getattr(screen, "areas", []) or []:
            area_types.append(str(getattr(area, "type", "")))
            if getattr(area, "type", "") == "PROPERTIES":
                for space in getattr(area, "spaces", []) or []:
                    if getattr(space, "type", "") == "PROPERTIES":
                        properties_contexts.append(
                            str(getattr(space, "context", ""))
                        )
    except Exception:
        pass

    is_playing = False
    try:
        is_playing = bool(context.screen.is_animation_playing)
    except Exception:
        is_playing = False

    snapshot = {
        "selected": selected,
        "active": active_name,
        "objects": objects,
        "collections": [
            str(c.name)
            for c in list(getattr(bpy.data, "collections", []) or [])
        ],
        "mode": str(getattr(context, "mode", "") or ""),
        "workspace": str(getattr(context.workspace, "name", "") or "")
        if getattr(context, "workspace", None)
        else "",
        "frame": frame,
        "filepath": str(getattr(bpy.data, "filepath", "") or ""),
        "is_saved": bool(getattr(bpy.data, "is_saved", False)),
        "cursor": cursor,
        "area_types": area_types,
        "properties_contexts": properties_contexts,
        "is_playing": is_playing,
        "keyframe_total": keyframe_total,
        "materials_count": len(list(getattr(bpy.data, "materials", []) or [])),
        "selection_history": [],
        "check_pressed": False,
        "mesh_stats": _mesh_stats(context),
    }
    snapshot.update(_view_state(context))
    if session is not None:
        snapshot["selection_history"] = session_mod.get_selection_history(
            session, module_id or None
        )
        snapshot["check_pressed"] = bool(module_id) and (
            getattr(session, "check_pressed_for", "") == module_id
        )
    return snapshot


def record_observed_from_snapshot(session, module_id, snapshot, context=None):
    """遷移条件（observed_transition）用の観測値を履歴へ記録する。

    記録するキー: workspace / active_object / area_signature /
    filepath / pref_show_tooltips。値が取れないキーは記録しない。
    変化があった場合に True。
    """
    if session is None or not module_id:
        return False
    changed = False
    workspace = str(snapshot.get("workspace") or "")
    if workspace:
        changed |= session_mod.record_observed(
            session, module_id, "workspace", workspace
        )
    active = snapshot.get("active")
    if active:
        info = (snapshot.get("objects") or {}).get(active, {})
        descriptor = {
            "name": str(active),
            "type": info.get("type", ""),
            "light_type": info.get("light_type"),
            "verts": info.get("verts"),
            "faces": info.get("faces"),
            "tag": info.get("tag"),
        }
        changed |= session_mod.record_observed(
            session, module_id, "active_object", descriptor
        )
    area_types = snapshot.get("area_types") or []
    if area_types:
        signature = ",".join(sorted(str(t) for t in area_types))
        changed |= session_mod.record_observed(
            session, module_id, "area_signature", signature
        )
    changed |= session_mod.record_observed(
        session, module_id, "filepath", str(snapshot.get("filepath") or "")
    )
    try:
        prefs = getattr(context, "preferences", None) if context else None
        view = getattr(prefs, "view", None) if prefs else None
        if view is not None and hasattr(view, "show_tooltips"):
            changed |= session_mod.record_observed(
                session,
                module_id,
                "pref_show_tooltips",
                bool(view.show_tooltips),
            )
    except Exception:
        pass
    return changed


# ---------------------------------------------------------------------------
# ポーリング本体
# ---------------------------------------------------------------------------

def _tag_redraw(context):
    try:
        for window in context.window_manager.windows:
            for area in window.screen.areas:
                if area.type == "VIEW_3D":
                    area.tag_redraw()
    except Exception:
        pass


def _poll_inner():
    context = bpy.context
    session = session_mod.get_session(context)
    progress_data = progress_mod.load_progress()
    if session_mod.is_first_run(progress_data):
        return  # スタート画面の間は検知しない
    lesson_data = session_mod.current_lesson_data(context)
    module = session_mod.current_module(context)
    if not lesson_data or not module:
        return
    module_id = module.get("id", "")
    if not module_id:
        return
    status = progress_mod.get_module_status(
        progress_data, lesson_data.get("lesson_id"), module_id
    )
    if status == progress_mod.CLEARED:
        return
    steps = module.get("steps", []) or []
    if not steps:
        return
    step_index = max(0, min(int(session.step_index or 0), len(steps) - 1))
    step = steps[step_index]

    snapshot = build_snapshot(context, session, module_id)

    # 選択履歴の蓄積（選択中＋アクティブ。記述子で保持し、
    # 名前ではなく型・形状・タグで照合できるようにする）
    history_names = list(snapshot["selected"])
    if snapshot["active"] and snapshot["active"] not in history_names:
        history_names.append(snapshot["active"])
    history_entries = []
    for name in history_names:
        info = snapshot["objects"].get(name, {})
        history_entries.append(
            {
                "name": name,
                "type": info.get("type", ""),
                "light_type": info.get("light_type"),
                "verts": info.get("verts"),
                "faces": info.get("faces"),
                "tag": info.get("tag"),
            }
        )
    history_changed = session_mod.add_selection_history(
        session, module_id, history_entries
    )
    if history_changed:
        snapshot["selection_history"] = session_mod.get_selection_history(
            session, module_id
        )

    # 遷移条件（切り替えて戻す）用の観測履歴
    observed_changed = record_observed_from_snapshot(
        session, module_id, snapshot, context
    )

    key = (module_id, step_index)
    if _state["key"] != key:
        _state["key"] = key
        _state["snapshot"] = snapshot
    baseline = _state["snapshot"]

    done = session_mod.get_done_steps(session, module_id)
    changed = history_changed or observed_changed
    if step_index not in done:
        result = detection.detect_step(step, baseline, snapshot)
        if result is True:
            if session_mod.mark_step_done(session, module_id, step_index):
                changed = True
            if step_index < len(steps) - 1:
                session.step_index = step_index + 1
                session.hint_level = 0
                changed = True
    if changed:
        _tag_redraw(context)


def _poll():
    try:
        _poll_inner()
    except Exception:
        pass
    return _POLL_INTERVAL


def register():
    global _registered
    if _registered:
        return
    try:
        bpy.app.timers.register(_poll, first_interval=1.0, persistent=True)
        _registered = True
    except Exception:
        _registered = False


def unregister():
    global _registered
    if not _registered:
        return
    try:
        if bpy.app.timers.is_registered(_poll):
            bpy.app.timers.unregister(_poll)
    except Exception:
        pass
    _registered = False
    _state["key"] = None
    _state["snapshot"] = None
