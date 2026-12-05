"""Blender 本体がない環境で Validator 群を検証するための bpy スタブ。

実機 Blender の代わりにはならない。ここで確認できるのは
「判定ロジックが想定どおりの状態遷移をするか」までであり、
パネル描画や Operator 登録の最終確認は実機で行う必要がある。

使い方:
    import bpy_stub
    bpy_stub.install()   # sys.modules["bpy"] にスタブを差し込む
    ... テスト対象モジュールを import する ...
    bpy_stub.reset()     # シーン状態を初期状態（Cube/Camera/Light）に戻す
"""

import os
import sys
import tempfile
import types


class FakeMaterial:
    def __init__(self, name):
        self.name = name


class FakeSlot:
    def __init__(self, material=None):
        self.material = material


class FakeModifier:
    def __init__(self, type_, name=""):
        self.type = type_
        self.name = name or type_


class FakeObject:
    def __init__(self, name, type_="MESH", parent=None):
        self.name = name
        self.type = type_
        self.parent = parent
        self.modifiers = []
        self.material_slots = []
        self._selected = False

    def select_get(self):
        return self._selected

    def select_set(self, value):
        self._selected = bool(value)


class LinkList(list):
    """Collection.objects / Collection.children の代用（link/unlink 付き）。"""

    def link(self, item):
        if item not in self:
            self.append(item)

    def unlink(self, item):
        if item in self:
            self.remove(item)


class DataList(list):
    """bpy.data.objects / bpy.data.collections の代用。

    本物の remove は do_unlink キーワードを受けるため、それに合わせる。
    """

    def remove(self, item, do_unlink=False):
        if item in self:
            super().remove(item)


class FakeCollection:
    def __init__(self, name):
        self.name = name
        self.objects = LinkList()
        self.children = LinkList()
        self._props = {}

    # dict 風アクセス（カスタムプロパティの代用）
    def __setitem__(self, key, value):
        self._props[key] = value

    def __getitem__(self, key):
        return self._props[key]

    def get(self, key, default=None):
        return self._props.get(key, default)


class _ListWithActive(list):
    """objects リスト + active 属性（view_layer.objects の代用）。"""

    active = None


class FakeData:
    def __init__(self):
        self.objects = DataList()
        self.collections = DataList()
        self.filepath = ""
        self.is_saved = True


class FakeScreen:
    def __init__(self):
        self.areas = []


class FakeArea:
    def __init__(self, type_):
        self.type = type_


_state = {}


def _build():
    data = FakeData()
    cube = FakeObject("Cube", "MESH")
    camera = FakeObject("Camera", "CAMERA")
    light = FakeObject("Light", "LIGHT")
    data.objects = DataList([cube, camera, light])

    scene_collection = FakeCollection("Scene Collection")
    scene_collection.objects = LinkList(data.objects)
    data.collections = DataList([scene_collection])

    scene = types.SimpleNamespace(
        name="Scene",
        frame_current=1,
        frame_start=1,
        frame_end=250,
        collection=scene_collection,
    )
    preferences = types.SimpleNamespace(
        view=types.SimpleNamespace(show_tooltips=True),
    )
    workspace = types.SimpleNamespace(name="Layout")
    view_layer_objects = _ListWithActive()
    view_layer_objects.extend(data.objects)
    view_layer_objects.active = cube
    view_layer = types.SimpleNamespace(objects=view_layer_objects)
    screen = FakeScreen()
    screen.areas = [
        FakeArea("VIEW_3D"),
        FakeArea("OUTLINER"),
        FakeArea("PROPERTIES"),
        FakeArea("DOPESHEET"),
    ]
    context = types.SimpleNamespace(
        scene=scene,
        preferences=preferences,
        workspace=workspace,
        view_layer=view_layer,
        active_object=cube,
        selected_objects=[cube],
        screen=screen,
        window_manager=types.SimpleNamespace(),
    )

    bpy = types.ModuleType("bpy")
    bpy.data = data
    bpy.context = context
    bpy.app = types.SimpleNamespace(version=(4, 5, 0))
    bpy.utils = types.SimpleNamespace(
        user_resource=lambda kind: _state["config_dir"],
    )

    def _collections_new(name):
        col = FakeCollection(name)
        data.collections.append(col)
        return col

    data.collections.new = _collections_new
    bpy.ops = types.SimpleNamespace()
    _state.update(bpy=bpy, data=data, context=context, scene=scene)
    return bpy


def install():
    """スタブを構築して sys.modules に登録する。bpy モジュールを返す。"""
    _state["config_dir"] = tempfile.mkdtemp(prefix="pl_stub_config_")
    bpy = _build()
    sys.modules["bpy"] = bpy
    # bpy.props / bpy.types を参照するモジュール向けの最小限の属性
    # （Operator / PropertyGroup のダミークラスと、プロパティ定義の代用）
    def _prop(**kwargs):
        return None

    props_mod = types.ModuleType("bpy.props")
    for _name in (
        "StringProperty", "BoolProperty", "IntProperty",
        "FloatProperty", "PointerProperty", "EnumProperty",
        "CollectionProperty",
    ):
        setattr(props_mod, _name, _prop)
    types_mod = types.ModuleType("bpy.types")
    types_mod.Operator = type("StubOperator", (), {})
    types_mod.PropertyGroup = type("StubPropertyGroup", (), {})
    types_mod.Panel = type("StubPanel", (), {})
    types_mod.AddonPreferences = type("StubAddonPreferences", (), {})
    bpy.props = props_mod
    bpy.types = types_mod
    # `from bpy.props import ...` が効くよう sys.modules にも登録する
    sys.modules["bpy.props"] = props_mod
    sys.modules["bpy.types"] = types_mod
    bpy.utils = types.SimpleNamespace(
        user_resource=bpy.utils.user_resource,
        register_class=lambda cls: None,
        unregister_class=lambda cls: None,
    )
    return bpy


def reset():
    """シーン状態を初期状態に戻す。

    検証対象モジュールは `import bpy` でモジュールオブジェクト自体を
    保持しているため、sys.modules の差し替えではなく、同じモジュール
    オブジェクトの属性を差し替える（参照を壊さないため）。
    """
    fresh = _build()
    bpy = sys.modules["bpy"]
    bpy.data = fresh.data
    bpy.context = fresh.context
    bpy.app = fresh.app
    bpy.utils = fresh.utils
    _state["bpy"] = bpy
    _state["data"] = fresh.data
    _state["context"] = fresh.context
    _state["scene"] = fresh.context.scene
    return bpy


def state():
    return _state


def config_dir():
    return _state["config_dir"]
