"""練習環境（Practice）の生成・リセット・保存とファイル保護。

設計方針（元設計書 4.3 / 3.4）:
- 練習開始時に専用の Practice Collection を用意し、練習対象は
  その Collection 内に限定する。
- 既存 Scene / Object / Collection を全削除する操作は禁止。
  リセットは Practice Collection の中身だけを初期状態へ戻す。
- 練習で作った Object でも、他の Collection と共有されているものは
  削除せず、Practice 側からのリンク解除だけを行う（データを壊さない）。
- 保存は、保存先とファイル名を操作前にダイアログで明示する。
  既定の提案名は、既存ファイルと同名にならないよう連番を付ける
  （上書きせず別名保存を初期動作とする）。

Collection の命名: PL_Practice_<Lesson ID>（例: PL_Practice_BL-00）
"""

import os

import bpy
from bpy.props import StringProperty
from bpy.types import Operator

from ..core import identity, reset_plan, session as session_mod

PRACTICE_PREFIX = "PL_Practice_"
_MARKER_KEY = "pl_practice_lesson"
_TAG_KEY = "pl_tag"
_MANAGED_KEY = "pl_managed"


# ---------------------------------------------------------------------------
# Practice Collection の管理
# ---------------------------------------------------------------------------

def practice_collection_name(lesson_id):
    return f"{PRACTICE_PREFIX}{lesson_id}"


def get_practice_collection(lesson_id):
    """Lesson 用の Practice Collection を返す。無ければ None。

    名前（アドオンが付けた PL_Practice_<Lesson ID>）に加え、
    マーカー（カスタムプロパティ）でも特定する。
    """
    name = practice_collection_name(lesson_id)
    for col in bpy.data.collections:
        if col.name == name:
            return col
    for col in bpy.data.collections:
        getter = getattr(col, "get", None)
        if callable(getter):
            try:
                if getter(_MARKER_KEY) == lesson_id:
                    return col
            except Exception:
                pass
    return None


def _collection_tree(root):
    """root とその子 Collection をすべて集める（重複なし）。"""
    result = []
    seen = set()
    stack = [root]
    while stack:
        col = stack.pop()
        if id(col) in seen:
            continue
        seen.add(id(col))
        result.append(col)
        for child in getattr(col, "children", []):
            stack.append(child)
    return result


def _is_linked_in_scene(collection, scene):
    master = getattr(scene, "collection", None)
    if master is None:
        return False
    return any(c is collection for c in _collection_tree(master))


def ensure_practice_collection(lesson_id):
    """Practice Collection を用意し、現在の Scene へリンクして返す。

    既存の Scene / Object / Collection は一切変更しない
    （追加されるのは Practice Collection とそのリンクだけ）。
    """
    col = get_practice_collection(lesson_id)
    if col is None:
        col = bpy.data.collections.new(practice_collection_name(lesson_id))
    try:
        col[_MARKER_KEY] = lesson_id
    except Exception:
        pass
    scene = bpy.context.scene
    if scene is not None and not _is_linked_in_scene(col, scene):
        scene.collection.children.link(col)
    return col


def _object_collections(obj):
    """Object が属する Collection の一覧（可能な限り実データから取得）。"""
    cols = getattr(obj, "users_collection", None)
    if cols is not None:
        return list(cols)
    # users_collection が無い環境（テスト用スタブ等）では走査で代替する
    result = []
    for col in bpy.data.collections:
        if obj in list(getattr(col, "objects", [])):
            result.append(col)
    return result


def reset_practice_collection(lesson_id):
    """Practice Collection の中身だけを初期状態へ戻す。

    - Practice 内にのみ属する Object は削除する。
    - 他の Collection と共有されている Object は削除せず、
      Practice 側からのリンクだけを解除する。
    - Practice の子 Collection は（中身を処理したあとで）削除する。
    - Practice Collection 自体と、それ以外のデータには触れない。

    戻り値: {"removed_objects": n, "unlinked_objects": n,
            "removed_collections": n, "found": bool}
    """
    col = get_practice_collection(lesson_id)
    if col is None:
        return {
            "removed_objects": 0,
            "unlinked_objects": 0,
            "removed_collections": 0,
            "found": False,
        }
    practice_cols = _collection_tree(col)
    practice_ids = {id(c) for c in practice_cols}

    # Practice 配下の Object を重複なく集める
    objects = []
    seen_obj = set()
    for c in practice_cols:
        for obj in getattr(c, "objects", []):
            if id(obj) not in seen_obj:
                seen_obj.add(id(obj))
                objects.append(obj)

    removed = 0
    unlinked = 0
    for obj in objects:
        others = [
            c for c in _object_collections(obj) if id(c) not in practice_ids
        ]
        if others:
            # 共有されている Object は消さない。Practice 側のリンクだけ外す
            for c in practice_cols:
                if obj in list(getattr(c, "objects", [])):
                    try:
                        c.objects.unlink(obj)
                    except Exception:
                        pass
            unlinked += 1
        else:
            bpy.data.objects.remove(obj, do_unlink=True)
            removed += 1

    removed_cols = 0
    # 子 Collection を深い順に削除する（Practice 本体は残す）
    for c in sorted(practice_cols, key=lambda x: -len(_collection_tree(x))):
        if c is col:
            continue
        try:
            bpy.data.collections.remove(c)
            removed_cols += 1
        except Exception:
            pass

    return {
        "removed_objects": removed,
        "unlinked_objects": unlinked,
        "removed_collections": removed_cols,
        "found": True,
    }


# ---------------------------------------------------------------------------
# Module の初期状態への再構築（練習コレクション内だけに触る）
# ---------------------------------------------------------------------------

def _tag_object(obj, tag):
    try:
        obj[_TAG_KEY] = tag
        obj[_MANAGED_KEY] = True
    except Exception:
        pass


def _create_cube(name):
    mesh = bpy.data.meshes.new(name)
    verts = [
        (-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
        (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1),
    ]
    faces = [
        (0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1),
        (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0),
    ]
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    return bpy.data.objects.new(name, mesh)


def _create_camera(name):
    data = bpy.data.cameras.new(name)
    obj = bpy.data.objects.new(name, data)
    obj.location = (7.35889, -6.92579, 4.95831)
    obj.rotation_euler = (1.10932, 0.0, 0.814928)
    return obj


def _create_light(name):
    data = bpy.data.lights.new(name, type="POINT")
    obj = bpy.data.objects.new(name, data)
    obj.location = (4.07625, 1.00545, 5.90386)
    return obj


_CREATORS = {
    "cube": (_create_cube, "Cube", "initial_cube"),
    "camera": (_create_camera, "Camera", "initial_camera"),
    "light": (_create_light, "Light", "initial_light"),
}


def _descriptors_with_collections():
    collections = list(bpy.data.collections)
    return identity.descriptors_from_objects(
        list(bpy.data.objects), collections
    )


def plan_module_reset(lesson_id):
    """Module リセットの計画（確認ダイアログ表示用）を返す。"""
    return reset_plan.build_reset_plan(
        _descriptors_with_collections(),
        practice_collection_name(lesson_id),
    )


def rebuild_module_practice(lesson_id):
    """練習コレクションを Module の初期状態へ再構築する。

    - 練習コレクション内だけにある Object は削除する。
    - 共有されている Object はリンク解除のみ（削除しない）。
    - 初期オブジェクト（立方体・カメラ・ライト）が不足していれば
      練習コレクション内へタグ付きで作り直す。
    - 練習コレクション外の Object には触らない。進捗にも触らない。

    戻り値: {"removed_objects": n, "unlinked_objects": n,
            "recreated": [kind...], "collection": 名前}
    """
    col = ensure_practice_collection(lesson_id)
    plan = plan_module_reset(lesson_id)

    result = reset_practice_collection(lesson_id)

    recreated = []
    for kind in plan.get("recreate", []):
        creator, base_name, tag = _CREATORS[kind]
        obj = creator(base_name)
        _tag_object(obj, tag)
        col.objects.link(obj)
        recreated.append(kind)

    return {
        "removed_objects": result["removed_objects"],
        "unlinked_objects": result["unlinked_objects"],
        "recreated": recreated,
        "collection": col.name,
    }


# ---------------------------------------------------------------------------
# 保存先の提案（ファイル保護）
# ---------------------------------------------------------------------------

def practice_dir():
    """練習ファイルの保存先フォルダ。現在のファイルと同じ場所を優先する。"""
    filepath = getattr(bpy.data, "filepath", "") or ""
    if filepath:
        return os.path.dirname(os.path.abspath(filepath))
    from ..core import progress as progress_mod

    directory = os.path.join(progress_mod.progress_dir(), "practice")
    os.makedirs(directory, exist_ok=True)
    return directory


def suggest_save_filepath(lesson_id):
    """上書きにならない保存先パスを提案する。

    既定名: <Lesson ID>_practice.blend
    同名ファイルがある場合は _v02, _v03 ... と連番を付ける。
    """
    directory = practice_dir()
    stem = f"{lesson_id}_practice"
    candidate = os.path.join(directory, f"{stem}.blend")
    number = 2
    while os.path.exists(candidate):
        candidate = os.path.join(directory, f"{stem}_v{number:02d}.blend")
        number += 1
    return candidate


# ---------------------------------------------------------------------------
# Operators
# ---------------------------------------------------------------------------

def _current_lesson_id(context, given):
    if given:
        return given
    lesson_data = session_mod.current_lesson_data(context)
    if lesson_data:
        return lesson_data.get("lesson_id", "")
    return ""


def _tag_redraw(context):
    for window in context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


class PL_OT_StartPractice(Operator):
    """練習エリア（Practice Collection）を用意する。"""

    bl_idname = "practical_lab.start_practice"
    bl_label = "練習エリアを作成"
    bl_options = {"REGISTER"}

    lesson_id: StringProperty()

    def execute(self, context):
        lesson_id = _current_lesson_id(context, self.lesson_id)
        if not lesson_id:
            self.report({"ERROR"}, "Lessonが選択されていません。")
            return {"CANCELLED"}
        col = ensure_practice_collection(lesson_id)
        self.report(
            {"INFO"},
            f"練習エリア「{col.name}」を用意しました。"
            "この中だけで練習してください。",
        )
        _tag_redraw(context)
        return {"FINISHED"}


class PL_OT_ResetPractice(Operator):
    """Practice Collection の中身だけをリセットする（確認付き）。"""

    bl_idname = "practical_lab.reset_practice"
    bl_label = "練習エリアをリセット"
    bl_options = {"REGISTER"}

    lesson_id: StringProperty()

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        lesson_id = _current_lesson_id(context, self.lesson_id)
        if not lesson_id:
            self.report({"ERROR"}, "Lessonが選択されていません。")
            return {"CANCELLED"}
        result = reset_practice_collection(lesson_id)
        if not result["found"]:
            self.report(
                {"WARNING"},
                "練習エリアがまだ作成されていません。"
                "先に「練習エリアを作成」を押してください。",
            )
            return {"CANCELLED"}
        self.report(
            {"INFO"},
            "練習エリアをリセットしました"
            f"（削除したオブジェクト: {result['removed_objects']}、"
            f"リンク解除: {result['unlinked_objects']}、"
            f"削除した子Collection: {result['removed_collections']}）。"
            "練習エリアの外には影響ありません。",
        )
        _tag_redraw(context)
        return {"FINISHED"}


class PL_OT_ResetModuleScene(Operator):
    """「初期状態に戻す」: 現在の Module の練習環境を再構築する。

    練習コレクションの中身だけを初期状態へ戻し、不足している
    初期オブジェクトを作り直す。進捗（Clear記録）は消さない。
    実行前に確認ダイアログで内容を明示する。
    """

    bl_idname = "practical_lab.reset_module_scene"
    bl_label = "初期状態に戻す"
    bl_options = {"REGISTER"}

    lesson_id: StringProperty()
    module_id: StringProperty()

    def invoke(self, context, event):
        lesson_id = _current_lesson_id(context, self.lesson_id)
        if not lesson_id:
            self.report({"ERROR"}, "Lessonが選択されていません。")
            return {"CANCELLED"}
        self.lesson_id = lesson_id
        module = session_mod.current_module(context)
        self.module_id = module.get("id", "") if module else ""
        self._plan = plan_module_reset(lesson_id)
        return context.window_manager.invoke_props_dialog(self)

    def draw(self, context):
        layout = self.layout
        if self.module_id:
            layout.label(
                text=f"Module {self.module_id} を初期状態に戻します。",
                icon="FILE_REFRESH",
            )
        plan = getattr(self, "_plan", None) or plan_module_reset(self.lesson_id)
        for line in reset_plan.plan_summary_lines(
            plan, practice_collection_name(self.lesson_id)
        ):
            layout.label(text=line)

    def execute(self, context):
        lesson_id = _current_lesson_id(context, self.lesson_id)
        if not lesson_id:
            self.report({"ERROR"}, "Lessonが選択されていません。")
            return {"CANCELLED"}
        result = rebuild_module_practice(lesson_id)
        # 手順表示だけを最初へ戻す（進捗ファイルには触らない）
        session = session_mod.get_session(context)
        session.step_index = 0
        session.hint_level = 0
        session_mod.reset_result(session)
        session_mod.reset_module_state(session)
        recreated = result["recreated"]
        recreated_text = (
            "・".join(reset_plan.RECREATE_LABELS.get(k, k) for k in recreated)
            if recreated
            else "なし"
        )
        self.report(
            {"INFO"},
            "初期状態に戻しました"
            f"（削除: {result['removed_objects']}、"
            f"リンク解除: {result['unlinked_objects']}、"
            f"作り直し: {recreated_text}）。"
            "進捗はそのままです。",
        )
        _tag_redraw(context)
        return {"FINISHED"}


class PL_OT_SavePractice(Operator):
    """練習用に別名保存する。保存先は実行前にダイアログで明示する。"""

    bl_idname = "practical_lab.save_practice"
    bl_label = "練習用に保存"
    bl_options = {"REGISTER"}

    lesson_id: StringProperty()
    filepath: StringProperty(
        name="保存先",
        description="保存先のファイルパス（既存ファイルとは別名が提案されます）",
        subtype="FILE_PATH",
    )

    def invoke(self, context, event):
        lesson_id = _current_lesson_id(context, self.lesson_id)
        if not lesson_id:
            self.report({"ERROR"}, "Lessonが選択されていません。")
            return {"CANCELLED"}
        self.lesson_id = lesson_id
        self.filepath = suggest_save_filepath(lesson_id)
        # 保存先とファイル名を操作前に明示する（設計書 4.3）
        return context.window_manager.invoke_props_dialog(self)

    def draw(self, context):
        layout = self.layout
        layout.label(text="次の場所へ別名保存します:")
        layout.prop(self, "filepath", text="")
        if self.filepath and os.path.exists(self.filepath):
            layout.label(
                text="注意: 同名のファイルがあります。OKを押すと上書きされます。",
                icon="ERROR",
            )
        else:
            layout.label(text="既存ファイルは上書きされません。")

    def execute(self, context):
        if not self.filepath:
            self.report({"ERROR"}, "保存先が指定されていません。")
            return {"CANCELLED"}
        directory = os.path.dirname(os.path.abspath(self.filepath))
        os.makedirs(directory, exist_ok=True)
        try:
            bpy.ops.wm.save_as_mainfile(filepath=self.filepath)
        except Exception as exc:
            self.report({"ERROR"}, f"保存に失敗しました: {exc}")
            return {"CANCELLED"}
        self.report({"INFO"}, f"保存しました: {self.filepath}")
        _tag_redraw(context)
        return {"FINISHED"}


classes = (
    PL_OT_StartPractice,
    PL_OT_ResetPractice,
    PL_OT_ResetModuleScene,
    PL_OT_SavePractice,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
