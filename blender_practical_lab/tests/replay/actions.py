"""学習者操作ヘルパ（解答スクリプト用）。

Blender の UI 操作（クリック選択、G/R/S、メニュー実行、視点操作など）を
bpy スタブの操作として再現する。判定を直接ごまかす内部状態の書き換えは
行わない。選択履歴は実選択状態からのポーリング記録（Ctx.poll）で蓄積
される。

Undo はシーン状態のスナップショット方式。データ変更を伴う操作は
実行前にスナップショットを積む（視点操作・ワークスペース切替・
モード切替は Blender でも Undo 対象外なので積まない）。
"""

import math
import os
import shutil


class Actions:
    def __init__(self, ctx):
        self.ctx = ctx
        self.bpy = ctx.bpy
        self.stub = ctx.stub
        self._undo_stack = []

    # ------------------------------------------------------------------
    # 基盤
    # ------------------------------------------------------------------
    @property
    def context(self):
        return self.bpy.context

    @property
    def scene(self):
        return self.bpy.context.scene

    def dirty(self):
        """未保存状態にする（数値入力等の直接変更用）。"""
        self.bpy.data.is_saved = False

    def poll(self):
        self.ctx.poll()

    def push_undo(self):
        snapshot = self.stub.serialize_scene()
        if self._undo_stack and self._undo_stack[-1] == snapshot:
            return
        self._undo_stack.append(snapshot)
        if len(self._undo_stack) > 200:
            self._undo_stack.pop(0)

    def undo(self):
        """Ctrl+Z。復元した場合は True。"""
        if not self._undo_stack:
            return False
        snapshot = self._undo_stack.pop()
        self.stub.deserialize_scene(snapshot)
        self.poll()
        return True

    def undo_until(self, predicate, max_steps=50):
        """predicate(ctx) が True になるまで Undo する。"""
        for _ in range(max_steps):
            if predicate(self.ctx):
                return True
            if not self.undo():
                break
        return predicate(self.ctx)

    # ------------------------------------------------------------------
    # 選択
    # ------------------------------------------------------------------
    def _set_active(self, obj):
        self.context.view_layer.objects.active = obj
        self.context.active_object = obj

    def select_only(self, obj):
        """クリック選択（他を外して1つだけ選ぶ）。"""
        self.push_undo()
        for other in self.bpy.data.objects:
            other.select_set(other is obj)
        self._set_active(obj)
        self.poll()
        return obj

    def select_add(self, obj):
        """Shift+クリック（追加選択し、アクティブにする）。"""
        self.push_undo()
        obj.select_set(True)
        self._set_active(obj)
        self.poll()
        return obj

    def select_toggle(self, obj):
        """Shift+クリックで選択済みを外す／未選択を足す。"""
        self.push_undo()
        obj.select_set(not obj.select_get())
        if obj.select_get():
            self._set_active(obj)
        self.poll()
        return obj

    def deselect_all(self):
        self.push_undo()
        self.bpy.ops.object.select_all(action="DESELECT")
        self.poll()

    def select_all(self):
        self.push_undo()
        self.bpy.ops.object.select_all(action="SELECT")
        self.poll()

    def set_active(self, obj):
        self._set_active(obj)
        self.poll()

    # ------------------------------------------------------------------
    # オブジェクト操作
    # ------------------------------------------------------------------
    def add_primitive(self, kind, location=None, **kwargs):
        """Shift+A > Mesh > ... でプリミティブを追加する。"""
        self.push_undo()
        op = getattr(self.bpy.ops.mesh, f"primitive_{kind}_add")
        if location is not None:
            kwargs["location"] = tuple(location)
        op(**kwargs)
        obj = self.context.view_layer.objects.active
        self.poll()
        return obj

    def add_empty(self, name="Empty", location=(0, 0, 0), display="PLAIN_AXES"):
        self.push_undo()
        obj = self.bpy.data.objects.new(name, None)
        obj.empty_display_type = display
        obj.location = self.stub.Vec(list(location))
        self.stub._add_object(obj)
        self.select_only(obj)
        return obj

    def add_reference_image(self, filepath):
        """Shift+A > Image > Reference。画像ファイルを開いて板として置く。"""
        self.push_undo()
        image = self.bpy.data.images.load(filepath)
        obj = self.bpy.data.objects.new(
            os.path.splitext(os.path.basename(filepath))[0], None)
        obj.type = "EMPTY"
        obj.data = image
        obj.empty_display_type = "IMAGE"
        self.stub._add_object(obj)
        self.select_only(obj)
        return obj

    def delete(self, obj):
        self.select_only(obj)
        self.push_undo()
        self.bpy.ops.object.delete()
        self.poll()

    def delete_selected(self):
        self.push_undo()
        self.bpy.ops.object.delete()
        self.poll()

    def duplicate(self, obj, linked=False, offset=(0, 0, 0)):
        """Shift+D / Alt+D。複製して offset だけ動かして確定する。"""
        self.select_only(obj)
        self.push_undo()
        self.bpy.ops.object.duplicate(linked=linked)
        new_obj = self.context.view_layer.objects.active
        if any(offset):
            self.bpy.ops.transform.translate(value=tuple(offset))
        self.poll()
        return new_obj

    def rename(self, obj, name):
        self.push_undo()
        obj.name = name
        if obj.data is not None and hasattr(obj.data, "name"):
            pass  # オブジェクト名の変更はデータ名に影響しない
        self.dirty()
        self.poll()
        return obj

    def hide(self, obj):
        self.push_undo()
        obj.hide_set(True)
        self.dirty()
        self.poll()

    def unhide_all(self):
        self.push_undo()
        for obj in self.bpy.data.objects:
            obj.hide_set(False)
        self.dirty()
        self.poll()

    def set_visible(self, obj, visible):
        self.push_undo()
        obj.hide_set(not visible)
        self.dirty()
        self.poll()

    def join_selected(self):
        self.push_undo()
        self.bpy.ops.object.join()
        self.poll()
        return self.context.view_layer.objects.active

    # ------------------------------------------------------------------
    # トランスフォーム
    # ------------------------------------------------------------------
    def move(self, obj, delta):
        """G で移動して確定する。"""
        self.select_only(obj)
        self.push_undo()
        self.bpy.ops.transform.translate(value=tuple(delta))
        self.poll()
        return obj

    def move_selected(self, delta):
        self.push_undo()
        self.bpy.ops.transform.translate(value=tuple(delta))
        self.poll()

    def move_axis(self, obj, axis, distance):
        delta = [0.0, 0.0, 0.0]
        delta["XYZ".index(axis)] = float(distance)
        return self.move(obj, tuple(delta))

    def move_local(self, obj, axis, distance):
        """Local 軸方向へ移動する（軸キー2回押し）。"""
        self.select_only(obj)
        self.push_undo()
        rot = self.stub._mat_from_euler(obj.rotation_euler)
        unit = [0.0, 0.0, 0.0]
        unit["XYZ".index(axis)] = 1.0
        direction = self.stub._mat_vec(rot, self.stub.Vec(unit))
        delta = self.stub._vmul(direction, float(distance))
        self.bpy.ops.transform.translate(value=tuple(delta))
        self.poll()
        return obj

    def set_location(self, obj, location):
        """Sidebar の数値入力で位置を設定する。"""
        self.push_undo()
        obj.location = self.stub.Vec(list(location))
        self.dirty()
        self.poll()
        return obj

    def rotate(self, obj, axis, degrees):
        self.select_only(obj)
        self.push_undo()
        self.bpy.ops.transform.rotate(
            value=math.radians(degrees), orient_axis=axis)
        self.poll()
        return obj

    def set_rotation(self, obj, euler_degrees):
        self.push_undo()
        obj.rotation_euler = self.stub.Vec(
            [math.radians(float(v)) for v in euler_degrees])
        self.dirty()
        self.poll()
        return obj

    def scale(self, obj, factor):
        """S で拡大縮小する（factor は倍率タプルまたはスカラー）。"""
        self.select_only(obj)
        self.push_undo()
        if isinstance(factor, (int, float)):
            factor = (factor, factor, factor)
        self.bpy.ops.transform.resize(value=tuple(factor))
        self.poll()
        return obj

    def scale_axis(self, obj, axis, factor):
        self.select_only(obj)
        self.push_undo()
        value = [1.0, 1.0, 1.0]
        value["XYZ".index(axis)] = float(factor)
        self.bpy.ops.transform.resize(value=tuple(value))
        self.poll()
        return obj

    def set_scale(self, obj, scale):
        self.push_undo()
        obj.scale = self.stub.Vec(list(scale))
        self.dirty()
        self.poll()
        return obj

    def set_transform(self, obj, location=None, rotation_degrees=None,
                      scale=None):
        self.push_undo()
        if location is not None:
            obj.location = self.stub.Vec(list(location))
        if rotation_degrees is not None:
            obj.rotation_euler = self.stub.Vec(
                [math.radians(float(v)) for v in rotation_degrees])
        if scale is not None:
            obj.scale = self.stub.Vec(list(scale))
        self.dirty()
        self.poll()
        return obj

    def rotate_selected(self, degrees, axis="Z"):
        """選択中の複数オブジェクトをピボット設定に従って回転する。"""
        self.push_undo()
        pivot = self.context.tool_settings.transform_pivot_point
        angle = math.radians(degrees)
        selected = [o for o in self.bpy.data.objects if o.select_get()]
        if pivot == "MEDIAN_POINT" and len(selected) > 1:
            centers = [o.geometry_center_world() for o in selected]
            mid = self.stub.Vec([0.0, 0.0, 0.0])
            for c in centers:
                mid = self.stub._vadd(mid, c)
            mid = self.stub._vmul(mid, 1.0 / len(centers))
            euler = [0.0, 0.0, 0.0]
            euler["XYZ".index(axis)] = angle
            rot = self.stub._mat_from_euler(self.stub.Vec(euler))
            for obj in selected:
                offset = self.stub._vsub(obj.location, mid)
                obj.location = self.stub._vadd(
                    mid, self.stub._mat_vec(rot, offset))
                obj.rotation_euler["XYZ".index(axis)] += angle
            self.dirty()
        else:
            self.bpy.ops.transform.rotate(value=angle, orient_axis=axis)
        self.poll()

    def set_pivot(self, pivot):
        self.context.tool_settings.transform_pivot_point = pivot

    def apply_transform(self, location=False, rotation=False, scale=False):
        self.push_undo()
        result = self.bpy.ops.object.transform_apply(
            location=location, rotation=rotation, scale=scale)
        self.poll()
        return result

    def set_origin(self, mode):
        self.push_undo()
        result = self.bpy.ops.object.origin_set(type=mode)
        self.poll()
        return result

    def grab_cancel(self, obj, delta):
        """G で動かして右クリックで取り消す（状態は変わらない）。"""
        self.select_only(obj)
        before = self.stub.serialize_scene()
        self.bpy.ops.transform.translate(value=tuple(delta))
        self.stub.deserialize_scene(before)
        self.poll()

    def rotate_cancel(self, obj, axis, degrees):
        self.select_only(obj)
        before = self.stub.serialize_scene()
        self.bpy.ops.transform.rotate(
            value=math.radians(degrees), orient_axis=axis)
        self.stub.deserialize_scene(before)
        self.poll()

    # -- スナップ ------------------------------------------------------
    def set_snap(self, enabled, elements=None):
        self.context.tool_settings.use_snap = bool(enabled)
        if elements is not None:
            self.context.tool_settings.snap_elements = set(elements)

    def move_with_snap(self, obj, delta):
        """スナップ有効時の G 移動（Increment はグリッドへ丸める）。"""
        self.select_only(obj)
        self.push_undo()
        settings = self.context.tool_settings
        target = self.stub._vadd(obj.location, self.stub.Vec(list(delta)))
        if settings.use_snap and "INCREMENT" in settings.snap_elements:
            target = self.stub.Vec(
                [round(float(v)) for v in target])
        elif settings.use_snap and "VERTEX" in settings.snap_elements:
            target = self._vertex_snap_target(obj, target)
        obj.location = target
        self.dirty()
        self.poll()
        return obj

    def _vertex_snap_target(self, obj, target_location):
        """頂点スナップ: 移動先で最も近い頂点同士を一致させる。"""
        stub = self.stub
        if obj.type != "MESH" or obj.data is None:
            return target_location
        offset = stub._vsub(target_location, obj.location)
        my_verts = [stub._vadd(v, offset) for v in obj.world_vertices()]
        best = None
        for other in self.bpy.data.objects:
            if other is obj or other.type != "MESH" or other.data is None:
                continue
            for ov in other.world_vertices():
                for mv in my_verts:
                    dist = stub._vlen(stub._vsub(ov, mv))
                    if best is None or dist < best[0]:
                        best = (dist, stub._vsub(ov, mv))
        if best is None:
            return target_location
        return stub._vadd(target_location, best[1])

    # ------------------------------------------------------------------
    # モード・モディファイア・親子・コレクション
    # ------------------------------------------------------------------
    def set_mode(self, mode):
        result = self.bpy.ops.object.mode_set(mode=mode)
        self.poll()
        return result

    def tab(self):
        """Tab キー（Object/Edit のトグル）。"""
        if self.context.mode == "OBJECT":
            return self.set_mode("EDIT")
        return self.set_mode("OBJECT")

    def add_modifier(self, obj, mod_type):
        self.select_only(obj)
        self.push_undo()
        self.bpy.ops.object.modifier_add(type=mod_type)
        self.poll()
        return obj.modifiers[-1]

    def remove_modifier(self, obj, name):
        self.select_only(obj)
        self.push_undo()
        self.bpy.ops.object.modifier_remove(modifier=name)
        self.poll()

    def apply_modifier(self, obj, name):
        self.select_only(obj)
        self.push_undo()
        result = self.bpy.ops.object.modifier_apply(modifier=name)
        self.poll()
        return result

    def set_parent(self, child, parent, type_="OBJECT"):
        self.select_only(child)
        self.select_add(parent)
        self.push_undo()
        self.bpy.ops.object.parent_set(type=type_)
        self.poll()

    def clear_parent(self, obj):
        self.select_only(obj)
        self.push_undo()
        self.bpy.ops.object.parent_clear()
        self.poll()

    def new_collection(self, name):
        self.push_undo()
        col = self.bpy.data.collections.new(name)
        self.scene.collection.children.link(col)
        self.dirty()
        self.poll()
        return col

    def move_to_collection(self, obj, collection):
        """M キー / Outliner ドラッグでコレクションへ移動する。"""
        self.push_undo()
        for col in self.bpy.data.collections:
            if obj in list(col.objects):
                col.objects.unlink(obj)
        if obj in list(self.scene.collection.objects):
            self.scene.collection.objects.unlink(obj)
        collection.objects.link(obj)
        self.dirty()
        self.poll()

    def link_to_collection(self, obj, collection):
        self.push_undo()
        collection.objects.link(obj)
        self.dirty()
        self.poll()

    def set_collection_visible(self, collection, visible):
        collection.hide_viewport = not visible
        self.poll()

    def is_visible(self, obj):
        if obj.hide_get():
            return False
        for col in self.bpy.data.collections:
            if col.hide_viewport and obj in list(col.objects):
                return False
        return True

    def collection_of(self, obj):
        result = []
        for col in self.bpy.data.collections:
            if obj in list(col.objects):
                result.append(col)
        if obj in list(self.scene.collection.objects):
            result.append(self.scene.collection)
        return result

    def practice_collection(self, lesson_id):
        """アドオンの「練習エリアを作成」ボタン相当。"""
        from .harness import scene_factory
        self.push_undo()
        col = scene_factory.ensure_practice_collection(lesson_id)
        self.poll()
        return col

    # ------------------------------------------------------------------
    # 視点・画面
    # ------------------------------------------------------------------
    def workspace(self, name):
        self.bpy.ops.screen.workspace_switch(name)
        self.poll()

    def view_space(self):
        for area in self.context.screen.areas:
            if area.type == "VIEW_3D":
                return area.space
        return None

    def region_3d(self):
        space = self.view_space()
        return space.region_3d if space else None

    def orbit(self, yaw_degrees=0.0, pitch_degrees=0.0):
        """中ボタンドラッグ（視点回転）。

        軸ビュー（平行投影）から回すと Auto Perspective により
        透視投影へ戻る（Blender 既定）。
        """
        region = self.region_3d()
        was_axis_ortho = (
            region.view_perspective == "ORTHO"
            and self._is_axis_aligned(region.view_rotation))
        yaw = self.stub._euler_to_quat(
            (0.0, 0.0, math.radians(yaw_degrees)))
        pitch = self.stub._euler_to_quat(
            (math.radians(pitch_degrees), 0.0, 0.0))
        region.view_rotation = self.stub._quat_mul(
            yaw, self.stub._quat_mul(pitch, region.view_rotation))
        if region.view_perspective == "CAMERA" or was_axis_ortho:
            region.view_perspective = "PERSP"
        self.poll()

    def _is_axis_aligned(self, quat):
        euler = self.stub._quat_to_euler(quat)
        for component in euler:
            steps = component / (math.pi / 2.0)
            if abs(steps - round(steps)) > 1e-3:
                return False
        return True

    def pan(self, dx=0.0, dy=0.0):
        """Shift+中ボタンドラッグ（視点中心の移動）。"""
        region = self.region_3d()
        euler = self.stub._quat_to_euler(region.view_rotation)
        rot = self.stub._mat_from_euler(euler)
        right = self.stub._mat_vec(rot, self.stub.Vec([1.0, 0.0, 0.0]))
        up = self.stub._mat_vec(rot, self.stub.Vec([0.0, 1.0, 0.0]))
        region.view_location = self.stub._vadd(
            region.view_location,
            self.stub._vadd(self.stub._vmul(right, dx),
                            self.stub._vmul(up, dy)))
        self.poll()

    def zoom(self, factor):
        """ホイールズーム（factor<1 で近づく、>1 で離れる）。"""
        region = self.region_3d()
        region.view_distance = max(
            0.05, region.view_distance * float(factor))
        self.poll()

    def view_axis(self, axis):
        self.bpy.ops.view3d.view_axis(type=axis)
        self.poll()

    def toggle_persp_ortho(self):
        self.bpy.ops.view3d.view_persp_ortho()
        self.poll()

    def frame_selected(self):
        self.bpy.ops.view3d.view_selected()
        self.poll()

    def frame_all(self):
        self.bpy.ops.view3d.view_all()
        self.poll()

    def camera_view(self):
        self.bpy.ops.view3d.view_camera()
        self.poll()

    def align_camera_to_view(self):
        self.push_undo()
        self.bpy.ops.view3d.camera_to_view()
        self.poll()

    def set_cursor(self, location):
        self.scene.cursor.location = self.stub.Vec(list(location))
        self.poll()

    def cursor_to_center(self):
        """Shift+C（カーソルを原点へ＋視点リセット）。"""
        self.scene.cursor.location = self.stub.Vec([0.0, 0.0, 0.0])
        region = self.region_3d()
        region.view_location = self.stub.Vec([0.0, 0.0, 0.0])
        region.view_distance = 10.0
        region.view_rotation = self.stub.Vec([1.0, 0.0, 0.0, 0.0])
        region.view_perspective = "PERSP"
        self.poll()

    def toggle_toolbar(self):
        space = self.view_space()
        space.show_region_toolbar = not space.show_region_toolbar
        self.poll()

    def toggle_sidebar(self):
        space = self.view_space()
        space.show_region_ui = not space.show_region_ui
        self.poll()

    def set_overlay(self, **flags):
        overlay = self.view_space().overlay
        for key, value in flags.items():
            setattr(overlay, key, bool(value))
        self.poll()

    def areas(self):
        return list(self.context.screen.areas)

    def area_types(self):
        return [a.type for a in self.context.screen.areas]

    def set_area_type(self, area, type_):
        area.type = type_
        area.spaces = [self.stub.FakeSpace(type_)]
        if type_ == "VIEW_3D":
            fresh = self.stub.FakeArea("VIEW_3D")
            area.spaces = fresh.spaces
        self.poll()

    def split_area(self, area):
        """エリア分割（同じ種類のエリアを1つ増やす）。"""
        new_area = self.stub.FakeArea(area.type)
        self.context.screen.areas.append(new_area)
        self.poll()
        return new_area

    def properties_context(self, name=None):
        for area in self.context.screen.areas:
            if area.type == "PROPERTIES":
                if name is not None:
                    area.space.context = name
                self.poll()
                return area.space.context
        return None

    def outliner_display_mode(self, name=None):
        for area in self.context.screen.areas:
            if area.type == "OUTLINER":
                if name is not None:
                    area.space.display_mode = name
                self.poll()
                return area.space.display_mode
        return None

    # ------------------------------------------------------------------
    # ファイル操作
    # ------------------------------------------------------------------
    def save_as(self, filepath):
        directory = os.path.dirname(os.path.abspath(filepath))
        os.makedirs(directory, exist_ok=True)
        result = self.bpy.ops.wm.save_as_mainfile(filepath)
        self.poll()
        return result

    def save(self):
        result = self.bpy.ops.wm.save_mainfile()
        self.poll()
        return result

    def open_file(self, filepath):
        result = self.bpy.ops.wm.open_mainfile(filepath)
        # 開き直しでセッションは維持される（アドオン側の状態）
        self.poll()
        return result

    def new_file(self):
        # アドオンのセッション（WindowManager 上の状態）は新規ファイルでも
        # 維持される
        session = getattr(
            self.bpy.context.window_manager, "pl_session", None)
        self.bpy.ops.wm.read_factory_settings()
        if session is not None:
            self.bpy.context.window_manager.pl_session = session
        self._undo_stack.clear()
        self.poll()

    def append(self, filepath, object_name):
        self.push_undo()
        before = {o.name for o in self.bpy.data.objects}
        self.bpy.ops.wm.append(filepath, object_name, link=False)
        self.poll()
        added = [o for o in self.bpy.data.objects if o.name not in before]
        return added[0] if added else None

    def link(self, filepath, object_name):
        self.push_undo()
        before = {o.name for o in self.bpy.data.objects}
        self.bpy.ops.wm.append(filepath, object_name, link=True)
        self.poll()
        added = [o for o in self.bpy.data.objects if o.name not in before]
        return added[0] if added else None

    def pack_all(self):
        self.push_undo()
        self.bpy.ops.file.pack_all()
        self.poll()

    # ------------------------------------------------------------------
    # 設定・アニメーション・その他
    # ------------------------------------------------------------------
    def prefs(self):
        return self.context.preferences

    def set_tooltips(self, enabled):
        self.prefs().view.show_tooltips = bool(enabled)
        self.poll()

    def set_autosave(self, minutes, enabled=True):
        self.prefs().filepaths.use_auto_save_temporary_files = bool(enabled)
        self.prefs().filepaths.auto_save_time = int(minutes)
        self.poll()

    def set_frame(self, frame):
        self.scene.frame_set(int(frame))
        self.poll()

    def set_frame_range(self, start, end):
        self.push_undo()
        self.scene.frame_start = int(start)
        self.scene.frame_end = int(end)
        self.dirty()
        self.poll()

    def keyframe(self, obj, data_path, frame=None):
        self.push_undo()
        ok = obj.keyframe_insert(data_path, frame=frame)
        self.dirty()
        self.poll()
        return ok

    def play_animation(self, frames=10):
        """再生ボタン相当（フレームを進める）。"""
        start = self.scene.frame_current
        for i in range(frames):
            self.scene.frame_set(start + i + 1)
        self.poll()

    def render_still(self, write_still=True):
        result = self.bpy.ops.render.render(write_still=write_still)
        self.poll()
        return result

    def render_animation(self):
        result = self.bpy.ops.render.render(animation=True)
        self.poll()
        return result

    # ------------------------------------------------------------------
    # メッシュ編集（Edit Mode）
    # ------------------------------------------------------------------
    def enter_edit(self, obj):
        self.select_only(obj)
        return self.set_mode("EDIT")

    def exit_edit(self):
        return self.set_mode("OBJECT")

    def select_mode(self, type_):
        self.bpy.ops.mesh.select_mode(type=type_)
        self.poll()

    def deselect_elements(self, obj):
        self.stub._deselect_all_elements(obj.data)
        self.poll()

    def select_verts(self, obj, indices):
        self.deselect_elements(obj)
        for i in indices:
            obj.data.vertices[i].select = True
        self.stub._sync_element_selection(obj.data)
        self.poll()

    def select_faces(self, obj, indices):
        self.deselect_elements(obj)
        for i in indices:
            obj.data.polygons[i].select = True
        self.stub._sync_element_selection(obj.data)
        self.poll()

    def select_edges(self, obj, indices):
        self.deselect_elements(obj)
        for i in indices:
            obj.data.edges[i].select = True
        self.stub._sync_element_selection(obj.data)
        self.poll()

    def select_all_elements(self, obj):
        self.bpy.ops.object.select_all(action="SELECT")
        self.poll()

    def select_loop(self, obj, edge_index):
        """Alt+クリックの辺ループ選択。選択した辺indexのリストを返す。"""
        self.deselect_elements(obj)
        mesh = obj.data
        pairs = self.stub.mesh_edge_loop(mesh, mesh.edges[edge_index])
        pair_set = {tuple(sorted(p)) for p in pairs}
        indices = []
        for i, e in enumerate(mesh.edges):
            if tuple(sorted(e.vertices)) in pair_set:
                e.select = True
                indices.append(i)
        self.stub._sync_element_selection(mesh)
        self.poll()
        return indices

    def select_verts_add(self, obj, indices):
        """Shift+クリックで頂点を追加選択する（選択順を保持）。"""
        for i in indices:
            obj.data.vertices[i].select = True
        self.stub._sync_element_selection(obj.data)
        self.poll()

    def select_verts_toggle(self, obj, indices):
        """Shift+クリックで頂点選択を反転する。"""
        for i in indices:
            vert = obj.data.vertices[i]
            vert.select = not vert.select
        self.stub._sync_element_selection(obj.data)
        self.poll()

    def invert_element_selection(self, obj):
        """Ctrl+I（選択の反転）。"""
        for v in obj.data.vertices:
            v.select = not v.select
        self.stub._sync_element_selection(obj.data)
        self.poll()

    def selected_verts(self, obj):
        return [i for i, v in enumerate(obj.data.vertices) if v.select]

    def selected_edges(self, obj):
        return [i for i, e in enumerate(obj.data.edges) if e.select]

    def selected_faces(self, obj):
        return [i for i, p in enumerate(obj.data.polygons) if p.select]

    def edge_slide(self, obj, factor=0.3):
        self.push_undo()
        result = self.stub.mesh_edge_slide(obj.data, factor)
        self.dirty()
        self.poll()
        return result

    def rotate_verts(self, obj, axis, degrees, pivot=None):
        self.push_undo()
        result = self.stub.mesh_rotate_verts(
            obj.data, axis, degrees, pivot)
        self.dirty()
        self.poll()
        return result

    def duplicate_verts(self, obj):
        """Edit Mode の Shift+D その場確定。"""
        self.push_undo()
        result = self.stub.mesh_duplicate_verts(obj.data)
        self.dirty()
        self.poll()
        return result

    def translate_verts_clipped(self, obj, delta, mirror_axis=0):
        """Mirror クリッピング付きの頂点移動（中心面で止める）。"""
        self.push_undo()
        mesh = obj.data
        for vert in mesh.vertices:
            if not vert.select:
                continue
            new_co = [vert.co[k] + delta[k] for k in range(3)]
            if vert.co[mirror_axis] >= 0 and new_co[mirror_axis] < 0:
                new_co[mirror_axis] = 0.0
            elif vert.co[mirror_axis] <= 0 and new_co[mirror_axis] > 0:
                new_co[mirror_axis] = 0.0
            vert.co = self.stub.Vec(new_co)
        self.dirty()
        self.poll()

    def loopcut_at(self, obj, axis, position, loop_id=None):
        """任意位置のループカット。"""
        self.push_undo()
        self.stub._split_mesh_by_plane(obj.data, axis, position, loop_id)
        self.dirty()
        self.poll()

    def evaluated(self, obj):
        """モディファイア適用後の評価結果。"""
        return self.stub.evaluated_mesh(obj)

    def translate_verts(self, obj, delta, proportional_radius=None):
        self.push_undo()
        result = self.stub.mesh_translate_verts(
            obj.data, tuple(delta), proportional_radius)
        self.dirty()
        self.poll()
        return result

    def mesh_op(self, name, **kwargs):
        """bpy.ops.mesh.<name> を呼ぶ汎用ラッパ。"""
        self.push_undo()
        result = getattr(self.bpy.ops.mesh, name)(**kwargs)
        self.dirty()
        self.poll()
        return result

    def uv_op(self, name, **kwargs):
        self.push_undo()
        result = getattr(self.bpy.ops.uv, name)(**kwargs)
        self.dirty()
        self.poll()
        return result

    # ------------------------------------------------------------------
    # 寸法・モディファイア調整
    # ------------------------------------------------------------------
    def set_dimensions(self, obj, dims):
        """N パネル / オペレーターパネルで寸法を数値入力する。"""
        self.push_undo()
        obj.dimensions = self.stub.Vec([float(d) for d in dims])
        self.dirty()
        self.poll()

    def set_modifier(self, obj, name, **props):
        """モディファイアパネルの数値・チェックを変更する。"""
        self.push_undo()
        for mod in obj.modifiers:
            if mod.name == name:
                for key, value in props.items():
                    setattr(mod, key, value)
        self.dirty()
        self.poll()

    def move_modifier(self, obj, name, direction):
        """モディファイアの順序を1つ上下へ動かす（direction: -1/+1）。"""
        self.push_undo()
        mods = obj.modifiers
        for i, mod in enumerate(mods):
            if mod.name == name:
                j = i + direction
                if 0 <= j < len(mods):
                    mods[i], mods[j] = mods[j], mods[i]
                break
        self.dirty()
        self.poll()

    def shade_smooth(self, obj):
        """右クリック > スムーズシェード。"""
        self.select_only(obj)
        self.push_undo()
        self.bpy.ops.object.shade_smooth()
        self.poll()

    def set_shading(self, type_):
        """Viewport Shading の切替（SOLID / MATERIAL / RENDERED 等）。"""
        space = self.view_space()
        if space is not None:
            space.shading.type = type_
        self.poll()

    # ------------------------------------------------------------------
    # マテリアル
    # ------------------------------------------------------------------
    def _sync_material_slots(self, obj):
        if hasattr(obj, "sync_material_slots"):
            obj.sync_material_slots()

    def select_material_slot(self, obj, slot_index):
        """マテリアルスロット一覧でスロットを選ぶ。"""
        self.select_only(obj)
        obj.active_material_index = int(slot_index)
        self.poll()
        return obj.active_material_index

    def new_material(self, obj, name=None, slot_index=None):
        """マテリアルスロットの「新規」を押す。

        選択中スロットへ新規マテリアルを割り当てる（既存マテリアルは
        データとして残る）。スロットが無ければスロット0を作る。
        """
        self.push_undo()
        self.select_only(obj)
        if slot_index is None:
            slot_index = obj.active_material_index if obj.data.materials else 0
        while len(obj.data.materials) <= slot_index:
            obj.data.materials.append(None)
        mat = self.bpy.data.materials.new(name or "Material")
        obj.data.materials[slot_index] = mat
        obj.active_material_index = slot_index
        self._sync_material_slots(obj)
        self.dirty()
        self.poll()
        return mat

    def add_material_slot(self, obj):
        self.push_undo()
        obj.data.materials.append(None)
        obj.active_material_index = len(obj.data.materials) - 1
        self._sync_material_slots(obj)
        self.dirty()
        self.poll()
        return obj.active_material_index

    def assign_material(self, obj, slot_index, material):
        """「マテリアルを参照」から既存マテリアルを選ぶ。"""
        self.push_undo()
        while len(obj.data.materials) <= slot_index:
            obj.data.materials.append(None)
        obj.data.materials[slot_index] = material
        obj.active_material_index = slot_index
        self._sync_material_slots(obj)
        self.dirty()
        self.poll()

    def set_base_color(self, material, rgba):
        self.push_undo()
        bsdf = material.principled()
        bsdf.inputs["Base Color"].default_value = tuple(rgba)
        self.dirty()
        self.poll()

    def set_bsdf(self, material, **values):
        """Principled BSDF の数値を変更する（roughness/metallic 等）。"""
        self.push_undo()
        bsdf = material.principled()
        name_map = {"roughness": "Roughness", "metallic": "Metallic",
                    "base_color": "Base Color", "alpha": "Alpha"}
        for key, value in values.items():
            sock = name_map.get(key, key)
            bsdf.inputs[sock].default_value = value
        self.dirty()
        self.poll()

    def assign_faces_to_slot(self, obj, slot_index, face_indices):
        """選択面にマテリアルスロットを割り当てる（Assign）。"""
        self.push_undo()
        for fi in face_indices:
            obj.data.polygons[fi].material_index = slot_index
        self.dirty()
        self.poll()

    def set_fake_user(self, material, enabled=True):
        material.use_fake_user = enabled
        self.poll()

    # ------------------------------------------------------------------
    # UV
    # ------------------------------------------------------------------
    def uv_layer(self, obj):
        return obj.data.ensure_uv_layer()

    def uv_islands(self, obj):
        """アイランドID -> 面indexリスト。"""
        layer = self.uv_layer(obj)
        islands = {}
        for fi, iid in enumerate(layer.face_islands):
            islands.setdefault(iid, []).append(fi)
        return islands

    def island_bounds(self, obj, island_id):
        layer = self.uv_layer(obj)
        return self.stub._island_uv_bounds(layer, island_id)

    def add_uv_map(self, obj, name):
        """UVマップ欄の「＋」。新しいマップは現在のUVのコピーになる。"""
        self.push_undo()
        current = self.uv_layer(obj)
        layer = self.stub.FakeUVLayer(name)
        layer.face_uvs = [list(uvs) if uvs else []
                          for uvs in current.face_uvs]
        layer.face_islands = list(current.face_islands)
        layer.active_render = False
        obj.data.uv_layers.append(layer)
        obj.data.active_uv_index = len(obj.data.uv_layers) - 1
        self.dirty()
        self.poll()
        return layer

    def set_active_uv_map(self, obj, index):
        obj.data.active_uv_index = index
        self.poll()

    def set_render_uv_map(self, obj, index):
        """カメラアイコン（レンダー用UV）を切り替える。"""
        for i, layer in enumerate(obj.data.uv_layers):
            layer.active_render = i == index
        self.poll()

    def set_uv_select_mode(self, mode):
        for area in self.areas():
            if area.type == "IMAGE_EDITOR":
                area.space.uv_select_mode = mode
        self.poll()

    def set_stretch(self, enabled, type_="ANGLE"):
        for area in self.areas():
            if area.type == "IMAGE_EDITOR":
                space = area.space
                space.show_stretch = enabled
                space.stretch_type = type_
        self.poll()

    def mark_seams(self, obj, edge_indices, clear=False):
        self.push_undo()
        for i in edge_indices:
            obj.data.edges[i].use_seam = not clear
        self.dirty()
        self.poll()

    def seam_edges(self, obj):
        return [i for i, e in enumerate(obj.data.edges) if e.use_seam]

    def uv_transform_island(self, obj, island_id, delta=(0.0, 0.0),
                            rotate_deg=0.0, scale=1.0):
        self.push_undo()
        self.stub.uv_island_transform(
            obj.data, island_id, delta=delta, rotate_deg=rotate_deg,
            scale=scale)
        self.dirty()
        self.poll()

    def uv_scale_all(self, obj, factor):
        """UV 全体を中心基準で拡縮する（Cube Size 変更相当）。"""
        self.push_undo()
        layer = self.uv_layer(obj)
        for face_uvs in layer.face_uvs:
            for i, (u, v) in enumerate(face_uvs):
                face_uvs[i] = (0.5 + (u - 0.5) * factor,
                               0.5 + (v - 0.5) * factor)
        self.dirty()
        self.poll()

    # ------------------------------------------------------------------
    # スカルプト
    # ------------------------------------------------------------------
    def set_brush(self, brush=None, radius=None, strength=None,
                  spacing=None, symmetry_x=None, falloff=None,
                  stabilize=None):
        sculpt = self.context.tool_settings.sculpt
        if brush is not None:
            sculpt.brush = brush
        if radius is not None:
            sculpt.radius = radius
        if strength is not None:
            sculpt.strength = strength
        if spacing is not None:
            sculpt.spacing = spacing
        if symmetry_x is not None:
            sculpt.use_symmetry_x = symmetry_x
        if falloff is not None:
            sculpt.falloff = falloff
        if stabilize is not None:
            sculpt.use_stabilize_stroke = stabilize
        self.poll()

    def sculpt_stroke(self, obj, center, radius=0.5, strength=None,
                      delta=(0.0, 0.0, 0.0), end=None):
        """現在のブラシ設定でなでる。影響頂点の集合を返す。

        radius はワールド単位（画面上のブラシ径に相当する実効半径）。
        """
        self.push_undo()
        sculpt = self.context.tool_settings.sculpt
        affected = self.stub.sculpt_stroke(
            obj.data, sculpt.brush, tuple(center), radius,
            strength if strength is not None else sculpt.strength,
            tuple(delta),
            tuple(end) if end is not None else None,
            sculpt.spacing, sculpt.use_symmetry_x, sculpt.falloff)
        self.dirty()
        self.poll()
        return affected

    def clear_mask(self, obj):
        self.push_undo()
        for vert in obj.data.vertices:
            vert.mask = 0.0
        self.dirty()
        self.poll()

    def dyntopo_stroke(self, obj, center, radius=0.5):
        self.push_undo()
        sculpt = self.context.tool_settings.sculpt
        result = self.stub.sculpt_dyntopo_stroke(
            obj.data, tuple(center), radius)
        self.dirty()
        self.poll()
        return result

    def voxel_remesh(self, obj, voxel_size=0.1):
        self.push_undo()
        result = self.stub.voxel_remesh(obj.data, voxel_size)
        self.dirty()
        self.poll()
        return result

    # ------------------------------------------------------------------
    # ノード・マテリアル・画像（BL-16 / BL-19 / BL-28 / BL-29）
    # ------------------------------------------------------------------
    def shader_tree(self, material):
        return material.node_tree

    def add_node(self, tree, node_type, name=None, location=None):
        self.push_undo()
        node = tree.add_node(node_type, name or node_type)
        if location is not None:
            node.location = self.stub.Vec(location)
        self.dirty()
        self.poll()
        return node

    def link_nodes(self, tree, from_node, from_socket, to_node, to_socket):
        self.push_undo()
        link = tree.link(from_node, from_socket, to_node, to_socket)
        self.dirty()
        self.poll()
        return link

    def unlink_input(self, tree, to_node, to_socket):
        self.push_undo()
        tree.unlink(to_node, to_socket)
        self.dirty()
        self.poll()

    def set_node_input(self, node, socket, value):
        self.push_undo()
        node.inputs[socket].default_value = value
        self.dirty()
        self.poll()

    def set_node_prop(self, node, **props):
        self.push_undo()
        for key, value in props.items():
            setattr(node, key, value)
        self.dirty()
        self.poll()

    def rename_node(self, node, name):
        self.push_undo()
        node.name = name
        self.dirty()
        self.poll()

    def set_node_parent(self, node, parent):
        self.push_undo()
        node.parent = parent
        self.dirty()
        self.poll()

    def load_image(self, filepath):
        self.push_undo()
        image = self.bpy.data.images.load(filepath)
        self.dirty()
        self.poll()
        return image

    def create_image(self, name, width=64, height=64):
        self.push_undo()
        image = self.bpy.data.images.new(name, width, height)
        self.dirty()
        self.poll()
        return image

    def set_texture_image(self, node, image, colorspace=None):
        self.push_undo()
        node.image = image
        if colorspace is not None and image is not None:
            image.colorspace = colorspace
        self.dirty()
        self.poll()

    def pack_image(self, image):
        self.push_undo()
        image.pack()
        self.dirty()
        self.poll()

    def set_uv_background_image(self, image):
        for area in self.context.screen.areas:
            if area.type == "IMAGE_EDITOR":
                area.space.uv_image = image
        self.poll()

    # ------------------------------------------------------------------
    # ライト・カメラ・ワールド・レンダー（BL-17 / BL-18 / BL-19）
    # ------------------------------------------------------------------
    def add_light(self, type_, name=None, location=None):
        self.push_undo()
        data = self.bpy.data.lights.new(name or "Light", type=type_)
        obj = self.bpy.data.objects.new(name or "Light", data)
        self.stub._add_object(obj)
        if location is not None:
            obj.location = self.stub.Vec(location)
        self.select_only(obj)
        self.dirty()
        self.poll()
        return obj

    def set_light(self, obj, **props):
        self.push_undo()
        for key, value in props.items():
            setattr(obj.data, key, value)
        self.dirty()
        self.poll()

    def brightness(self, point=(0.0, 0.0, 1.0), normal=(0.0, 0.0, 1.0)):
        return self.stub.brightness_at(
            self.stub.Vec(point), self.stub.Vec(normal))

    def shadow_softness(self, obj):
        return self.stub.shadow_softness(obj)

    def shadow_direction(self, obj, target=(0.0, 0.0, 0.0)):
        return tuple(self.stub.shadow_direction(
            obj, self.stub.Vec(target)))

    def set_world(self, strength=None, color=None):
        self.push_undo()
        if strength is not None:
            self.scene.world.strength = float(strength)
        if color is not None:
            self.scene.world.color = tuple(color)
        self.dirty()
        self.poll()

    def camera(self):
        return self.scene.camera

    def set_camera(self, **props):
        self.push_undo()
        data = self.scene.camera.data
        for key, value in props.items():
            if key in ("use_dof", "focus_object", "aperture_fstop",
                       "focus_distance"):
                setattr(data.dof, key, value)
            else:
                setattr(data, key, value)
        self.dirty()
        self.poll()

    def set_lock_camera(self, enabled):
        space = self.view_space()
        if space is not None:
            space.lock_camera = bool(enabled)
        self.poll()

    def set_render_settings(self, engine=None, resolution=None, fps=None,
                            filepath=None, file_format=None,
                            cycles_samples=None, denoise=None):
        self.push_undo()
        render = self.scene.render
        if engine is not None:
            render.engine = engine
        if resolution is not None:
            render.resolution_x, render.resolution_y = resolution
        if fps is not None:
            render.fps = int(fps)
        if filepath is not None:
            render.filepath = filepath
        if file_format is not None:
            render.image_settings.file_format = file_format
        if cycles_samples is not None:
            self.scene.cycles.samples = int(cycles_samples)
        if denoise is not None:
            self.scene.cycles.use_denoising = bool(denoise)
        self.dirty()
        self.poll()

    def render_stats(self):
        self.render_still(False)
        return self.stub.grid_stats(self.scene.render_result.pixels)

    def save_render_image(self, filepath):
        if self.scene.render_result is None:
            self.render_still(False)
        self.scene.render_result.save(filepath)
        self.poll()
        return filepath

    def set_compositor_enabled(self, enabled=True):
        self.push_undo()
        if enabled:
            self.scene.ensure_compositor()
        else:
            self.scene.use_nodes = False
        self.dirty()
        self.poll()

    def compositor_tree(self):
        return self.scene.node_tree

    # ------------------------------------------------------------------
    # アーマチュア・ポーズ・ウェイト・コンストレイント（BL-20〜22）
    # ------------------------------------------------------------------
    def add_armature(self, location=None):
        """Shift+A > Armature（単一ボーン、Edit Mode で追加される）。"""
        if location is not None:
            self.set_cursor(tuple(location))
        self.push_undo()
        cursor = self.scene.cursor.location
        data = self.bpy.data.armatures.new("Armature")
        obj = self.bpy.data.objects.new("Armature", data)
        self.stub._add_object(obj)
        data.add_edit_bone(
            "Bone", tuple(cursor),
            (float(cursor[0]), float(cursor[1]), float(cursor[2]) + 1.0))
        self.select_only(obj)
        self.set_mode("EDIT")
        self.dirty()
        self.poll()
        return obj

    def set_armature_display(self, obj, display_type=None,
                             show_in_front=None, show_names=None):
        self.push_undo()
        if display_type is not None:
            obj.data.display_type = display_type
        if show_in_front is not None:
            obj.data.show_in_front = bool(show_in_front)
        if show_names is not None:
            obj.data.show_names = bool(show_names)
        self.dirty()
        self.poll()

    def select_bone(self, obj, name, add=False):
        if not add:
            obj.data.selected_bones = [name]
        elif name not in obj.data.selected_bones:
            obj.data.selected_bones.append(name)
        obj.data.active_bone = name
        self.poll()
        return name

    def bone(self, obj, name):
        return obj.data.get_bone(name)

    def pose_bone(self, obj, name):
        return obj.data.pose_bones[name]

    def extrude_bone(self, obj, offset=(0.0, 0.0, 1.0)):
        self.select_only(obj)
        self.set_mode("EDIT")
        self.push_undo()
        self.bpy.ops.armature.extrude(offset=tuple(offset))
        self.dirty()
        self.poll()
        return obj.data.edit_bones[-1]

    def add_bone(self, obj, name, head, tail, parent=None,
                 use_connect=False):
        self.push_undo()
        bone = obj.data.add_edit_bone(
            name, tuple(head), tuple(tail), parent, use_connect)
        self.dirty()
        self.poll()
        return bone

    def rename_bone(self, obj, old, new):
        self.push_undo()
        result = obj.data.rename_bone(old, new)
        self.dirty()
        self.poll()
        return result

    def set_bone_head_tail(self, obj, name, head=None, tail=None):
        self.push_undo()
        bone = obj.data.get_bone(name)
        if head is not None:
            bone.head = self.stub.Vec(head)
        if tail is not None:
            bone.tail = self.stub.Vec(tail)
        self.dirty()
        self.poll()

    def move_bone(self, obj, name, delta, move_head=True, move_tail=True):
        self.push_undo()
        bone = obj.data.get_bone(name)
        if move_head:
            bone.head = self.stub.Vec(
                [bone.head[k] + delta[k] for k in range(3)])
        if move_tail:
            bone.tail = self.stub.Vec(
                [bone.tail[k] + delta[k] for k in range(3)])
        self.dirty()
        self.poll()

    def set_bone_parent(self, obj, name, parent, use_connect=False):
        self.push_undo()
        bone = obj.data.get_bone(name)
        bone.parent = parent
        bone.use_connect = bool(use_connect)
        self.dirty()
        self.poll()

    def disconnect_bone(self, obj, name):
        """Alt+P Disconnect Bone（親子関係は残し、接続だけ外す）。"""
        self.push_undo()
        bone = obj.data.get_bone(name)
        bone.use_connect = False
        self.dirty()
        self.poll()

    def clear_bone_parent(self, obj, name):
        """Alt+P Clear Parent（親子関係そのものを外す）。"""
        self.push_undo()
        bone = obj.data.get_bone(name)
        bone.parent = None
        bone.use_connect = False
        self.dirty()
        self.poll()

    def set_pose_rotation(self, obj, name, axis, degrees):
        self.select_only(obj)
        self.set_mode("POSE")
        self.push_undo()
        pose = obj.data.pose_bones[name]
        rotation = list(pose.rotation_euler)
        rotation[axis] = math.radians(degrees)
        pose.rotation_euler = self.stub.Vec(rotation)
        self.dirty()
        self.poll()

    def set_pose_location(self, obj, name, location):
        self.select_only(obj)
        self.set_mode("POSE")
        self.push_undo()
        obj.data.pose_bones[name].location = self.stub.Vec(location)
        self.dirty()
        self.poll()

    def clear_pose(self, obj):
        self.select_only(obj)
        self.set_mode("POSE")
        self.push_undo()
        self.bpy.ops.pose.transforms_clear()
        self.dirty()
        self.poll()

    def evaluate_pose(self, obj):
        return self.stub.evaluate_pose(obj)

    def add_bone_constraint(self, obj, bone_name, type_):
        self.select_only(obj)
        self.set_mode("POSE")
        self.push_undo()
        con = obj.data.pose_bones[bone_name].constraints.new(type_)
        self.dirty()
        self.poll()
        return con

    def add_object_constraint(self, obj, type_):
        self.push_undo()
        con = obj.constraints.new(type_)
        self.dirty()
        self.poll()
        return con

    def set_constraint(self, con, **props):
        self.push_undo()
        for key, value in props.items():
            setattr(con, key, value)
        self.dirty()
        self.poll()

    def parent_armature_auto(self, mesh, armature):
        self.set_parent(mesh, armature, type_="ARMATURE_AUTO")

    def vertex_group_names(self, obj):
        return [group.name for group in obj.vertex_groups]

    def select_vertex_group(self, obj, name):
        self.enter_edit(obj)
        indices = []
        for i, vert in enumerate(obj.data.vertices):
            vert.select = vert.weights.get(name, 0.0) > 0.0
            if vert.select:
                indices.append(i)
        self.stub._sync_element_selection(obj.data)
        self.poll()
        return indices

    def set_weight(self, obj, group, vert_indices, value):
        self.push_undo()
        if group not in self.vertex_group_names(obj):
            obj.vertex_groups.new(name=group)
        for i in vert_indices:
            vert = obj.data.vertices[i]
            if value <= 0.0:
                vert.weights.pop(group, None)
            else:
                vert.weights[group] = float(value)
        self.dirty()
        self.poll()

    def paint_weight(self, obj, group, center, radius, value):
        self.select_only(obj)
        self.set_mode("WEIGHT_PAINT")
        affected = [i for i, vert in enumerate(obj.data.vertices)
                    if math.dist(tuple(vert.co), tuple(center)) <= radius]
        self.set_weight(obj, group, affected, value)
        return affected

    def blur_weights(self, obj, group, center, radius):
        self.push_undo()
        mesh = obj.data
        adjacency = {i: set() for i in range(len(mesh.vertices))}
        for edge in mesh.edges:
            a, b = edge.vertices
            adjacency[a].add(b)
            adjacency[b].add(a)
        affected = [i for i, vert in enumerate(mesh.vertices)
                    if math.dist(tuple(vert.co), tuple(center)) <= radius]
        old = [vert.weights.get(group, 0.0) for vert in mesh.vertices]
        for i in affected:
            neighbors = [old[j] for j in adjacency[i]] or [old[i]]
            new_value = (old[i] + sum(neighbors) / len(neighbors)) / 2.0
            if new_value <= 0.001:
                mesh.vertices[i].weights.pop(group, None)
            else:
                mesh.vertices[i].weights[group] = new_value
        self.dirty()
        self.poll()
        return affected

    def weight_stats(self, obj, group):
        weights = [vert.weights.get(group, 0.0)
                   for vert in obj.data.vertices]
        return {"max": max(weights) if weights else 0.0,
                "mean": sum(weights) / len(weights) if weights else 0.0,
                "count": sum(1 for w in weights if w > 0.01)}

    def evaluated_location(self, obj):
        location, _rotation = self.stub.child_of_transform(obj)
        return location

    # ------------------------------------------------------------------
    # アニメーション・アクション編集（BL-23〜27）
    # ------------------------------------------------------------------
    def action(self, obj):
        if obj.animation_data is None:
            return None
        return obj.animation_data.action

    def new_action(self, obj, name, duplicate=False):
        self.push_undo()
        old = self.action(obj)
        new = self.bpy.data.actions.new(name)
        if duplicate and old is not None:
            for fc in old.fcurves:
                copied = new.fcurve(fc.data_path, fc.array_index)
                for kp in fc.keyframe_points:
                    copied.add_key(kp.co[0], kp.co[1])
                for src, dst in zip(fc.keyframe_points,
                                    copied.keyframe_points):
                    dst.interpolation = src.interpolation
                    dst.handle_left = self.stub.Vec(src.handle_left)
                    dst.handle_right = self.stub.Vec(src.handle_right)
                copied.modifiers = [dict(m) for m in fc.modifiers]
        if obj.animation_data is None:
            obj.animation_data_create()
        obj.animation_data.action = new
        self.dirty()
        self.poll()
        return new

    def set_action(self, obj, action_or_name):
        self.push_undo()
        if isinstance(action_or_name, str):
            action = next((a for a in self.bpy.data.actions
                           if a.name == action_or_name), None)
        else:
            action = action_or_name
        if obj.animation_data is None:
            obj.animation_data_create()
        obj.animation_data.action = action
        self.dirty()
        self.poll()
        return action

    def rename_action(self, action, name):
        self.push_undo()
        action.name = name
        self.dirty()
        self.poll()

    def set_action_fake_user(self, action, enabled=True):
        self.push_undo()
        action.use_fake_user = bool(enabled)
        self.dirty()
        self.poll()

    def unlink_action(self, obj, action):
        """X ボタン相当。フェイクユーザー無しならデータも消える。"""
        self.push_undo()
        if self.action(obj) is action:
            obj.animation_data.action = None
        removed = False
        if not action.use_fake_user and action in self.bpy.data.actions:
            self.bpy.data.actions.remove(action)
            removed = True
        self.dirty()
        self.poll()
        return removed

    def keyframe_object(self, obj, frame=None, location=True,
                        rotation=True, scale=False):
        if location:
            self.keyframe(obj, "location", frame=frame)
        if rotation:
            self.keyframe(obj, "rotation_euler", frame=frame)
        if scale:
            self.keyframe(obj, "scale", frame=frame)

    def keyframe_pose(self, obj, bone_names=None, frame=None,
                      location=True, rotation=True):
        names = bone_names or obj.data.bone_names()
        for name in names:
            if location:
                self.keyframe(
                    obj, f'pose.bones["{name}"].location', frame=frame)
            if rotation:
                self.keyframe(
                    obj, f'pose.bones["{name}"].rotation_euler',
                    frame=frame)

    def fcurve(self, obj, data_path, index=0):
        action = self.action(obj)
        if action is None:
            return None
        return action.fcurve(data_path, index)

    def set_interpolation(self, obj, data_path, index, mode):
        self.push_undo()
        fc = self.fcurve(obj, data_path, index)
        if fc is not None:
            for kp in fc.keyframe_points:
                kp.interpolation = mode
        self.dirty()
        self.poll()

    def set_keyframe_handle(self, obj, data_path, index, frame, side,
                            dx, dy):
        self.push_undo()
        fc = self.fcurve(obj, data_path, index)
        if fc is not None:
            for kp in fc.keyframe_points:
                if int(kp.co[0]) == int(frame):
                    handle = self.stub.Vec([dx, dy, 0.0])
                    if side == "LEFT":
                        kp.handle_left = handle
                    else:
                        kp.handle_right = handle
        self.dirty()
        self.poll()

    def _shift_keyframe(self, kp, delta):
        # ハンドルは相対座標のため移動量は加えない
        kp.co = self.stub.Vec([kp.co[0] + delta, kp.co[1]])

    def move_keyframes(self, obj, delta, frames=None):
        self.push_undo()
        action = self.action(obj)
        if action is not None:
            for fc in action.fcurves:
                for kp in fc.keyframe_points:
                    if frames is None or int(kp.co[0]) in frames:
                        self._shift_keyframe(kp, delta)
                fc.keyframe_points.sort(key=lambda k: k.co[0])
        self.dirty()
        self.poll()

    def scale_keyframes(self, obj, factor, pivot=1.0, frames=None):
        self.push_undo()
        action = self.action(obj)
        if action is not None:
            for fc in action.fcurves:
                for kp in fc.keyframe_points:
                    if frames is None or int(kp.co[0]) in frames:
                        old = kp.co[0]
                        new = pivot + (old - pivot) * factor
                        self._shift_keyframe(kp, new - old)
                fc.keyframe_points.sort(key=lambda k: k.co[0])
        self.dirty()
        self.poll()

    def duplicate_keyframes(self, obj, source_frames, delta):
        self.push_undo()
        action = self.action(obj)
        if action is not None:
            for fc in action.fcurves:
                copies = []
                sources = [kp for kp in list(fc.keyframe_points)
                           if int(kp.co[0]) in source_frames]
                for kp in sources:
                    copies.append(fc.add_key(kp.co[0] + delta, kp.co[1]))
                for src, dst in zip(sources, copies):
                    dst.interpolation = src.interpolation
                    dst.handle_left = self.stub.Vec(src.handle_left)
                    dst.handle_right = self.stub.Vec(src.handle_right)
                fc.keyframe_points.sort(key=lambda k: k.co[0])
        self.dirty()
        self.poll()

    def delete_keyframes(self, obj, frames):
        self.push_undo()
        action = self.action(obj)
        removed = 0
        if action is not None:
            for fc in action.fcurves:
                for kp in list(fc.keyframe_points):
                    if int(kp.co[0]) in frames:
                        fc.keyframe_points.remove(kp)
                        removed += 1
        self.dirty()
        self.poll()
        return removed

    def clean_keyframes(self, obj, threshold=0.001):
        self.push_undo()
        action = self.action(obj)
        removed = 0
        if action is not None:
            for fc in action.fcurves:
                points = sorted(fc.keyframe_points, key=lambda k: k.co[0])
                keep = []
                for i, kp in enumerate(points):
                    if 0 < i < len(points) - 1:
                        prev_kp, next_kp = points[i - 1], points[i + 1]
                        span = next_kp.co[0] - prev_kp.co[0]
                        if span > 0:
                            ratio = (kp.co[0] - prev_kp.co[0]) / span
                            expected = prev_kp.co[1] + (
                                next_kp.co[1] - prev_kp.co[1]) * ratio
                            if abs(kp.co[1] - expected) < threshold:
                                removed += 1
                                continue
                    keep.append(kp)
                fc.keyframe_points = keep
        self.dirty()
        self.poll()
        return removed

    def delete_static_channels(self, obj):
        self.push_undo()
        action = self.action(obj)
        removed = []
        if action is not None:
            kept = []
            for fc in action.fcurves:
                values = [kp.co[1] for kp in fc.keyframe_points]
                if values and max(values) - min(values) < 1e-9:
                    removed.append((fc.data_path, fc.array_index))
                else:
                    kept.append(fc)
            action.fcurves = kept
        self.dirty()
        self.poll()
        return removed

    def add_fcurve_modifier(self, obj, data_path, index,
                            type_="CYCLES"):
        self.push_undo()
        fc = self.fcurve(obj, data_path, index)
        if fc is not None:
            fc.modifiers.append({"type": type_})
        self.dirty()
        self.poll()

    def set_timeline_marker(self, frame, name):
        self.push_undo()
        for marker in self.scene.timeline_markers:
            if int(marker.frame) == int(frame):
                marker.name = name
                self.dirty()
                self.poll()
                return marker
        marker = type("Marker", (), {"frame": int(frame), "name": name})()
        self.scene.timeline_markers.append(marker)
        self.dirty()
        self.poll()
        return marker

    def play_loop(self, frames=10):
        start = self.scene.frame_start
        end = self.scene.frame_end
        visited = []
        for i in range(frames):
            frame = start + (i % max(1, end - start + 1))
            self.scene.frame_set(frame)
            visited.append(frame)
        self.poll()
        return visited

    def frame_jump(self, frame):
        self.set_frame(frame)

    # ------------------------------------------------------------------
    # Geometry Nodes（BL-28 / BL-29）
    # ------------------------------------------------------------------
    def add_gn_modifier(self, obj, name="Geometry Nodes"):
        mod = self.add_modifier(obj, "NODES")
        self.push_undo()
        tree = self.bpy.data.node_groups.new(name)
        mod.node_group = tree
        self.dirty()
        self.poll()
        return mod, tree

    def gn_tree(self, obj):
        for mod in obj.modifiers:
            if mod.type == "NODES" and mod.node_group is not None:
                return mod.node_group
        return None

    def set_gn_value(self, obj, name, value):
        self.push_undo()
        for mod in obj.modifiers:
            if mod.type == "NODES" and mod.node_group is not None:
                mod.gn_values[name] = value
                break
        self.dirty()
        self.poll()

    def expose_gn_input(self, tree, node, socket, name=None,
                        default=None, value_range=None):
        self.push_undo()
        entry = tree.expose_input(node, socket, name or socket, default)
        if value_range is not None:
            entry["min"], entry["max"] = value_range
        self.dirty()
        self.poll()
        return entry

    def rename_gn_input(self, tree, old, new):
        self.push_undo()
        for entry in tree.group_inputs:
            if entry["name"] == old:
                entry["name"] = new
        group_input = tree.find("GROUP_INPUT")
        if group_input is not None and old in group_input.outputs:
            group_input.outputs = {
                (new if key == old else key): value
                for key, value in group_input.outputs.items()}
        for link in tree.links:
            if link.from_node is group_input and link.from_socket == old:
                link.from_socket = new
        self.dirty()
        self.poll()

    def set_gn_input_range(self, tree, name, min_value, max_value):
        self.push_undo()
        for entry in tree.group_inputs:
            if entry["name"] == name:
                entry["min"] = min_value
                entry["max"] = max_value
        self.dirty()
        self.poll()

    # ------------------------------------------------------------------
    # FBX・テキスト・ファイル運用（BL-30 / BL-32）
    # ------------------------------------------------------------------
    def export_fbx(self, filepath, use_selection=False,
                   path_mode="AUTO", bake_anim=True):
        result = self.bpy.ops.export_scene.fbx(
            filepath=filepath, use_selection=use_selection,
            path_mode=path_mode, bake_anim=bake_anim)
        self.poll()
        return result

    def import_fbx(self, filepath):
        self.push_undo()
        before = {obj.name for obj in self.bpy.data.objects}
        self.bpy.ops.import_scene.fbx(filepath=filepath)
        imported = [obj.name for obj in self.bpy.data.objects
                    if obj.name not in before]
        self.dirty()
        self.poll()
        return imported

    def new_text(self, name):
        self.push_undo()
        text = self.bpy.data.texts.new(name)
        self.dirty()
        self.poll()
        return text

    def write_text(self, text, content):
        self.push_undo()
        text.write(content)
        self.dirty()
        self.poll()

    def make_dirs(self, path):
        os.makedirs(path, exist_ok=True)
        self.poll()
        return path

    def move_file(self, src, dst):
        shutil.move(src, dst)
        self.poll()
        return dst

    def copy_file(self, src, dst):
        shutil.copyfile(src, dst)
        self.poll()
        return dst

    def file_size(self, path):
        return os.path.getsize(path) if os.path.exists(path) else 0

