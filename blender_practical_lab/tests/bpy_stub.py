"""Blender 本体がない環境で Validator 群と解答リプレイを検証するための bpy スタブ。

実機 Blender の代わりにはならない。ここで確認できるのは
「判定ロジックが想定どおりの状態遷移をするか」と
「手順どおりの操作列で到達状態が作れるか」までであり、
パネル描画や Operator 登録の最終確認は実機で行う必要がある。

使い方:
    import bpy_stub
    bpy_stub.install()   # sys.modules["bpy"] にスタブを差し込む
    ... テスト対象モジュールを import する ...
    bpy_stub.reset()     # シーン状態を初期状態（Cube/Camera/Light）に戻す

再現範囲（v0.1.2 解答リプレイ用に拡張）:
- オブジェクト／コレクション／マテリアル／ライト／カメラ／ワールド
- メッシュ要素（頂点・辺・面）と基本編集操作（押し出し・インセット・
  ループカット・ベベル・統合・溶解・分離・結合・法線・UV 等）
- モディファイア（Mirror / Subdiv / Bevel / Solidify / Array /
  Boolean / Armature / Geometry Nodes）の評価サマリ
- アーマチュア（Edit/Pose ボーン、FK・コンストレイント・IK）と
  スキニング（頂点グループ／ウェイト／自動ウェイト）
- アニメーション（アクション／Fカーブ／キーフレーム編集／マーカー）
- シェーダー／コンポジター／ジオメトリノードのノードツリーと簡易評価
- 保存・開く・アペンド・リンク・FBX 書き出し／読み戻し（JSON マニフェスト）
- レンダー結果の簡易ピクセルモデルとライティングの簡易評価

近似である箇所は各関数の docstring に明記する。判定エンジン本体は
このスタブの近似に依存しない（エンジンが読むのはオブジェクトの
型・形状フィンガープリント・コレクション所属・モディファイア種別・
マテリアルスロット等のデータブロック情報のみ）。
"""

import copy
import json
import math
import os
import random
import sys
import tempfile
import types


# ---------------------------------------------------------------------------
# ベクトル・行列の最小ユーティリティ
# ---------------------------------------------------------------------------

class Vec(list):
    """[x, y, z] のリスト互換ベクトル（.x/.y/.z でも読める）。"""

    @property
    def x(self):
        return self[0]

    @property
    def y(self):
        return self[1]

    @property
    def z(self):
        return self[2]


def _v(seq):
    return Vec([float(seq[0]), float(seq[1]), float(seq[2])])


def _vadd(a, b):
    return Vec([a[0] + b[0], a[1] + b[1], a[2] + b[2]])


def _vsub(a, b):
    return Vec([a[0] - b[0], a[1] - b[1], a[2] - b[2]])


def _vmul(a, s):
    return Vec([a[0] * s, a[1] * s, a[2] * s])


def _vdot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _vcross(a, b):
    return Vec([
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ])


def _vlen(a):
    return math.sqrt(_vdot(a, a))


def _vnorm(a):
    n = _vlen(a)
    if n < 1e-12:
        return Vec([0.0, 0.0, 0.0])
    return _vmul(a, 1.0 / n)


def _mat_from_euler(euler):
    """XYZ オイラー角（ラジアン）から回転行列（3x3、行優先）を作る。"""
    rx, ry, rz = float(euler[0]), float(euler[1]), float(euler[2])
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    # R = Rz * Ry * Rx（Blender の XYZ 順に合わせた合成）
    return [
        [cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
        [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx],
        [-sy, cy * sx, cy * cx],
    ]


def _mat_vec(m, v):
    return Vec([
        m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
        m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
        m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
    ])


def _mat_mul(a, b):
    return [
        [sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)]
        for i in range(3)
    ]


def _mat_transpose(m):
    return [[m[j][i] for j in range(3)] for i in range(3)]


_IDENTITY_MAT = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]


def _quat_to_euler(q):
    """クォータニオン (w,x,y,z) -> XYZ オイラー角（ラジアン）。"""
    w, x, y, z = [float(v) for v in q]
    sinr = 2.0 * (w * x + y * z)
    cosr = 1.0 - 2.0 * (x * x + y * y)
    rx = math.atan2(sinr, cosr)
    sinp = 2.0 * (w * y - z * x)
    ry = math.asin(max(-1.0, min(1.0, sinp)))
    siny = 2.0 * (w * z + x * y)
    cosy = 1.0 - 2.0 * (y * y + z * z)
    rz = math.atan2(siny, cosy)
    return Vec([rx, ry, rz])


def _euler_to_quat(euler):
    rx, ry, rz = [float(v) / 2.0 for v in euler]
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    return Vec([
        cz * cy * cx + sz * sy * sx,
        cz * cy * sx - sz * sy * cx,
        cz * sy * cx + sz * cy * sx,
        sz * cy * cx - cz * sy * sx,
    ])


def _quat_mul(a, b):
    """クォータニオン積 a*b（b の回転の後に a を適用）。"""
    aw, ax, ay, az = [float(v) for v in a]
    bw, bx, by, bz = [float(v) for v in b]
    return Vec([
        aw * bw - ax * bx - ay * by - az * bz,
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
    ])


# ---------------------------------------------------------------------------
# メッシュ要素
# ---------------------------------------------------------------------------

class FakeVert:
    def __init__(self, co):
        self.co = _v(co)
        self.select = False
        self.mask = 0.0
        self.weights = {}  # グループ名 -> ウェイト


class FakeEdge:
    def __init__(self, v1, v2):
        self.vertices = (int(v1), int(v2))
        self.select = False
        self.use_seam = False
        self.loop_id = None


class FakePoly:
    def __init__(self, vertices):
        self.vertices = tuple(int(v) for v in vertices)
        self.select = False
        self.material_index = 0
        self.use_smooth = False
        self.face_set = 0


class FakeUVLayer:
    """UV レイヤー。面ごとに頂点対応の UV 座標とアイランド ID を持つ。"""

    def __init__(self, name="UVMap"):
        self.name = name
        self.face_uvs = []      # 面index -> [(u, v), ...]（面の頂点順）
        self.face_islands = []  # 面index -> island id
        self.active_render = False  # カメラアイコン（レンダー用 UV）


class FakeMeshData:
    """メッシュデータの代用（頂点・辺・面の実リストを持つ）。"""

    def __init__(self, verts=8, faces=6, name=""):
        self.name = name
        self.vertices = []
        self.edges = []
        self.polygons = []
        self.uv_layers = []
        self.active_uv_index = 0
        self.materials = []  # マテリアルスロットに対応する割当（None=空）
        self.selection_order = []  # 頂点選択順（Merge LAST の再現用）
        if verts == 8 and faces == 6:
            _fill_cube(self, 2.0)
        elif verts or faces:
            # 旧スタブ互換: 数だけのダミー（from_pydata で置換される前提）
            self.vertices = [FakeVert([0, 0, 0]) for _ in range(verts)]
            self.polygons = [
                FakePoly((0, 1, 2, 3)) for _ in range(faces)
            ]
            self._rebuild_edges()

    # -- 基本 ---------------------------------------------------------
    def from_pydata(self, verts, edges, faces):
        self.vertices = [FakeVert(v) for v in verts]
        self.polygons = [FakePoly(f) for f in faces]
        self._rebuild_edges()
        if faces:
            self.ensure_uv_layer()
        if edges:
            # 明示された辺（面の無い辺）も保持する
            known = {e.vertices for e in self.edges}
            for e in edges:
                key = (min(e), max(e))
                if key not in known and len(e) == 2:
                    self.edges.append(FakeEdge(key[0], key[1]))

    def update(self):
        pass

    def _rebuild_edges(self):
        old = {}
        for e in self.edges:
            old[e.vertices] = e
        seen = {}
        for poly in self.polygons:
            vs = poly.vertices
            for i in range(len(vs)):
                a, b = vs[i], vs[(i + 1) % len(vs)]
                key = (min(a, b), max(a, b))
                if key not in seen:
                    prev = old.get(key)
                    edge = FakeEdge(key[0], key[1])
                    if prev is not None:
                        edge.select = prev.select
                        edge.use_seam = prev.use_seam
                        edge.loop_id = prev.loop_id
                    seen[key] = edge
        self.edges = list(seen.values())

    def stats(self):
        return (len(self.vertices), len(self.edges), len(self.polygons))

    def triangle_count(self):
        return sum(max(0, len(p.vertices) - 2) for p in self.polygons)

    def bbox(self):
        if not self.vertices:
            return (Vec([0, 0, 0]), Vec([0, 0, 0]))
        xs = [v.co[0] for v in self.vertices]
        ys = [v.co[1] for v in self.vertices]
        zs = [v.co[2] for v in self.vertices]
        return (Vec([min(xs), min(ys), min(zs)]),
                Vec([max(xs), max(ys), max(zs)]))

    def bbox_size(self):
        lo, hi = self.bbox()
        return _vsub(hi, lo)

    def center(self):
        lo, hi = self.bbox()
        return _vmul(_vadd(lo, hi), 0.5)

    def face_center(self, poly):
        pts = [self.vertices[i].co for i in poly.vertices]
        c = Vec([0.0, 0.0, 0.0])
        for p in pts:
            c = _vadd(c, p)
        return _vmul(c, 1.0 / max(1, len(pts)))

    def face_normal(self, poly):
        """Newell 法による面法線（単位ベクトル）。"""
        n = Vec([0.0, 0.0, 0.0])
        vs = poly.vertices
        for i in range(len(vs)):
            a = self.vertices[vs[i]].co
            b = self.vertices[vs[(i + 1) % len(vs)]].co
            n[0] += (a[1] - b[1]) * (a[2] + b[2])
            n[1] += (a[2] - b[2]) * (a[0] + b[0])
            n[2] += (a[0] - b[0]) * (a[1] + b[1])
        return _vnorm(n)

    def face_area(self, poly):
        """Newell 法による面積。"""
        n = Vec([0.0, 0.0, 0.0])
        vs = poly.vertices
        for i in range(len(vs)):
            a = self.vertices[vs[i]].co
            b = self.vertices[vs[(i + 1) % len(vs)]].co
            n[0] += (a[1] - b[1]) * (a[2] + b[2])
            n[1] += (a[2] - b[2]) * (a[0] + b[0])
            n[2] += (a[0] - b[0]) * (a[1] + b[1])
        return _vlen(n) / 2.0

    def edge_face_counts(self):
        counts = {}
        for poly in self.polygons:
            vs = poly.vertices
            for i in range(len(vs)):
                a, b = vs[i], vs[(i + 1) % len(vs)]
                key = (min(a, b), max(a, b))
                counts[key] = counts.get(key, 0) + 1
        return counts

    def boundary_edges(self):
        counts = self.edge_face_counts()
        return [e for e in self.edges if counts.get(e.vertices, 0) == 1]

    def is_manifold(self):
        counts = self.edge_face_counts()
        return all(c == 2 for c in counts.values()) and bool(counts)

    def vertex_degree(self, index):
        return sum(1 for e in self.edges if index in e.vertices)

    def edge_length_stats(self):
        if not self.edges:
            return (0.0, 0.0)
        lengths = []
        for e in self.edges:
            a = self.vertices[e.vertices[0]].co
            b = self.vertices[e.vertices[1]].co
            lengths.append(_vlen(_vsub(b, a)))
        mean = sum(lengths) / len(lengths)
        var = sum((x - mean) ** 2 for x in lengths) / len(lengths)
        return (mean, math.sqrt(var))

    def ensure_uv_layer(self, name="UVMap"):
        if not self.uv_layers:
            layer = FakeUVLayer(name)
            layer.active_render = True
            self._default_uv(layer)
            self.uv_layers.append(layer)
        return self.uv_layers[self.active_uv_index]

    def _default_uv(self, layer):
        """既定 UV（Blender のプリミティブ既定展開を簡略化したもの）。

        面ごとに独立アイランドとして格子状に配置する（重なりなし）。
        """
        layer.face_uvs = []
        layer.face_islands = []
        count = max(1, len(self.polygons))
        cols = int(math.ceil(math.sqrt(count)))
        cell = 1.0 / cols
        for i, poly in enumerate(self.polygons):
            k = len(poly.vertices)
            cx = (i % cols) * cell + cell * 0.5
            cy = (i // cols) * cell + cell * 0.5
            uvs = []
            for j in range(k):
                ang = 2.0 * math.pi * j / max(1, k)
                uvs.append((cx + cell * 0.4 * math.cos(ang),
                            cy + cell * 0.4 * math.sin(ang)))
            layer.face_uvs.append(uvs)
            layer.face_islands.append(i)


# ---------------------------------------------------------------------------
# プリミティブ形状の生成
# ---------------------------------------------------------------------------

def _fill_cube(mesh, size=2.0):
    h = size / 2.0
    verts = [
        (-h, -h, -h), (h, -h, -h), (h, h, -h), (-h, h, -h),
        (-h, -h, h), (h, -h, h), (h, h, h), (-h, h, h),
    ]
    faces = [
        (0, 3, 2, 1),  # 底面 (-Z)
        (4, 5, 6, 7),  # 上面 (+Z)
        (0, 1, 5, 4),  # 前面 (-Y)
        (2, 3, 7, 6),  # 背面 (+Y)
        (0, 4, 7, 3),  # 左面 (-X)
        (1, 2, 6, 5),  # 右面 (+X)
    ]
    mesh.from_pydata(verts, [], faces)


def make_cube_mesh(name="", size=2.0):
    mesh = FakeMeshData(0, 0, name)
    _fill_cube(mesh, size)
    return mesh


def make_plane_mesh(name="", size=2.0):
    h = size / 2.0
    mesh = FakeMeshData(0, 0, name)
    mesh.from_pydata(
        [(-h, -h, 0), (h, -h, 0), (h, h, 0), (-h, h, 0)],
        [], [(0, 1, 2, 3)],
    )
    return mesh


def make_uv_sphere_mesh(name="", segments=32, ring_count=16, radius=1.0):
    verts = [(0.0, 0.0, radius)]
    for r in range(1, ring_count):
        phi = math.pi * r / ring_count
        z = radius * math.cos(phi)
        rad = radius * math.sin(phi)
        for s in range(segments):
            theta = 2.0 * math.pi * s / segments
            verts.append((rad * math.cos(theta), rad * math.sin(theta), z))
    verts.append((0.0, 0.0, -radius))
    bottom = len(verts) - 1
    faces = []
    for s in range(segments):
        a = 1 + s
        b = 1 + (s + 1) % segments
        faces.append((0, a, b))
    for r in range(ring_count - 2):
        base0 = 1 + r * segments
        base1 = base0 + segments
        for s in range(segments):
            a = base0 + s
            b = base0 + (s + 1) % segments
            c = base1 + (s + 1) % segments
            d = base1 + s
            faces.append((a, d, c, b))
    last_ring = 1 + (ring_count - 2) * segments
    for s in range(segments):
        a = last_ring + s
        b = last_ring + (s + 1) % segments
        faces.append((bottom, b, a))
    mesh = FakeMeshData(0, 0, name)
    mesh.from_pydata(verts, [], faces)
    return mesh


def make_ico_sphere_mesh(name="", subdivisions=1, radius=1.0):
    t = (1.0 + math.sqrt(5.0)) / 2.0
    verts = [
        (-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0),
        (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
        (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1),
    ]
    faces = [
        (0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
        (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
        (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
        (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1),
    ]
    verts = [tuple(_vmul(_vnorm(_v(v)), radius)) for v in verts]
    for _ in range(max(0, subdivisions)):
        cache = {}

        def mid(a, b):
            key = (min(a, b), max(a, b))
            if key not in cache:
                m = _vmul(_vadd(_v(verts[a]), _v(verts[b])), 0.5)
                cache[key] = len(verts)
                verts.append(tuple(_vmul(_vnorm(m), radius)))
            return cache[key]

        new_faces = []
        for a, b, c in faces:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            new_faces += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        faces = new_faces
    mesh = FakeMeshData(0, 0, name)
    mesh.from_pydata(verts, [], faces)
    return mesh


def make_cylinder_mesh(name="", vertices=32, radius=1.0, depth=2.0):
    verts = []
    for z in (-depth / 2.0, depth / 2.0):
        for i in range(vertices):
            ang = 2.0 * math.pi * i / vertices
            verts.append((radius * math.cos(ang), radius * math.sin(ang), z))
    faces = []
    for i in range(vertices):
        a = i
        b = (i + 1) % vertices
        c = vertices + (i + 1) % vertices
        d = vertices + i
        faces.append((a, b, c, d))
    faces.append(tuple(reversed(range(vertices))))
    faces.append(tuple(range(vertices, 2 * vertices)))
    mesh = FakeMeshData(0, 0, name)
    mesh.from_pydata(verts, [], faces)
    return mesh


def make_cone_mesh(name="", vertices=32, radius1=1.0, radius2=0.0, depth=2.0):
    verts = []
    for i in range(vertices):
        ang = 2.0 * math.pi * i / vertices
        verts.append((radius1 * math.cos(ang), radius1 * math.sin(ang),
                      -depth / 2.0))
    if radius2 > 0:
        for i in range(vertices):
            ang = 2.0 * math.pi * i / vertices
            verts.append((radius2 * math.cos(ang), radius2 * math.sin(ang),
                          depth / 2.0))
        faces = []
        for i in range(vertices):
            a = i
            b = (i + 1) % vertices
            c = vertices + (i + 1) % vertices
            d = vertices + i
            faces.append((a, b, c, d))
        faces.append(tuple(reversed(range(vertices))))
        faces.append(tuple(range(vertices, 2 * vertices)))
    else:
        apex = len(verts)
        verts.append((0.0, 0.0, depth / 2.0))
        faces = []
        for i in range(vertices):
            faces.append((i, (i + 1) % vertices, apex))
        faces.append(tuple(reversed(range(vertices))))
    mesh = FakeMeshData(0, 0, name)
    mesh.from_pydata(verts, [], faces)
    return mesh


def make_torus_mesh(name="", major_segments=48, minor_segments=12,
                    major_radius=1.0, minor_radius=0.25):
    verts = []
    for i in range(major_segments):
        u = 2.0 * math.pi * i / major_segments
        for j in range(minor_segments):
            v = 2.0 * math.pi * j / minor_segments
            x = (major_radius + minor_radius * math.cos(v)) * math.cos(u)
            y = (major_radius + minor_radius * math.cos(v)) * math.sin(u)
            z = minor_radius * math.sin(v)
            verts.append((x, y, z))
    faces = []
    for i in range(major_segments):
        for j in range(minor_segments):
            a = i * minor_segments + j
            b = ((i + 1) % major_segments) * minor_segments + j
            c = ((i + 1) % major_segments) * minor_segments + (j + 1) % minor_segments
            d = i * minor_segments + (j + 1) % minor_segments
            faces.append((a, b, c, d))
    mesh = FakeMeshData(0, 0, name)
    mesh.from_pydata(verts, [], faces)
    return mesh


def make_grid_mesh(name="", x_subdivisions=10, y_subdivisions=10, size=2.0):
    verts = []
    for j in range(y_subdivisions + 1):
        for i in range(x_subdivisions + 1):
            verts.append((-size / 2.0 + size * i / x_subdivisions,
                          -size / 2.0 + size * j / y_subdivisions, 0.0))
    faces = []
    w = x_subdivisions + 1
    for j in range(y_subdivisions):
        for i in range(x_subdivisions):
            a = j * w + i
            faces.append((a, a + 1, a + 1 + w, a + w))
    mesh = FakeMeshData(0, 0, name)
    mesh.from_pydata(verts, [], faces)
    return mesh


def make_circle_mesh(name="", vertices=32, radius=1.0):
    verts = []
    for i in range(vertices):
        ang = 2.0 * math.pi * i / vertices
        verts.append((radius * math.cos(ang), radius * math.sin(ang), 0.0))
    edges = [(i, (i + 1) % vertices) for i in range(vertices)]
    mesh = FakeMeshData(0, 0, name)
    mesh.from_pydata(verts, edges, [])
    return mesh


def make_monkey_mesh(name=""):
    """Suzanne は形状フィンガープリント（507頂点/500面）だけ再現する。"""
    rng = random.Random(42)
    verts = []
    for _ in range(507):
        theta = rng.uniform(0, 2 * math.pi)
        phi = math.acos(rng.uniform(-1, 1))
        verts.append((math.sin(phi) * math.cos(theta),
                      math.sin(phi) * math.sin(theta), math.cos(phi)))
    faces = []
    for i in range(500):
        faces.append((i % 507, (i + 1) % 507, (i + 7) % 507))
    mesh = FakeMeshData(0, 0, name)
    mesh.from_pydata(verts, [], faces)
    return mesh


PRIMITIVE_BUILDERS = {
    "cube": lambda name, **kw: make_cube_mesh(name, kw.get("size", 2.0)),
    "plane": lambda name, **kw: make_plane_mesh(name, kw.get("size", 2.0)),
    "uv_sphere": lambda name, **kw: make_uv_sphere_mesh(
        name, kw.get("segments", 32), kw.get("ring_count", 16),
        kw.get("radius", 1.0)),
    "ico_sphere": lambda name, **kw: make_ico_sphere_mesh(
        name, kw.get("subdivisions", 1), kw.get("radius", 1.0)),
    "cylinder": lambda name, **kw: make_cylinder_mesh(
        name, kw.get("vertices", 32), kw.get("radius", 1.0),
        kw.get("depth", 2.0)),
    "cone": lambda name, **kw: make_cone_mesh(
        name, kw.get("vertices", 32), kw.get("radius1", 1.0),
        kw.get("radius2", 0.0), kw.get("depth", 2.0)),
    "torus": lambda name, **kw: make_torus_mesh(
        name, kw.get("major_segments", 48), kw.get("minor_segments", 12),
        kw.get("major_radius", 1.0), kw.get("minor_radius", 0.25)),
    "grid": lambda name, **kw: make_grid_mesh(
        name, kw.get("x_subdivisions", 10), kw.get("y_subdivisions", 10),
        kw.get("size", 2.0)),
    "circle": lambda name, **kw: make_circle_mesh(
        name, kw.get("vertices", 32), kw.get("radius", 1.0)),
    "monkey": lambda name, **kw: make_monkey_mesh(name),
}

PRIMITIVE_OBJECT_NAMES = {
    "cube": "Cube", "plane": "Plane", "uv_sphere": "Sphere",
    "ico_sphere": "Icosphere", "cylinder": "Cylinder", "cone": "Cone",
    "torus": "Torus", "grid": "Grid", "circle": "Circle",
    "monkey": "Suzanne",
}


# ---------------------------------------------------------------------------
# ノード（シェーダー／コンポジター／ジオメトリノード共通の最小モデル）
# ---------------------------------------------------------------------------

# ソケット型: GEOMETRY / VECTOR / FLOAT / INT / BOOLEAN / COLOR / SHADER / VALUE
NODE_DEFS = {
    # シェーダー
    "BSDF_PRINCIPLED": {
        "inputs": {"Base Color": "COLOR", "Metallic": "VALUE",
                   "Roughness": "VALUE", "Normal": "VECTOR"},
        "outputs": {"BSDF": "SHADER"},
        "defaults": {"Base Color": (1.0, 1.0, 1.0, 1.0),
                     "Metallic": 0.0, "Roughness": 0.5, "Normal": None},
    },
    "OUTPUT_MATERIAL": {
        "inputs": {"Surface": "SHADER"}, "outputs": {}, "defaults": {},
    },
    "TEX_IMAGE": {
        "inputs": {"Vector": "VECTOR"},
        "outputs": {"Color": "COLOR", "Alpha": "VALUE"},
        "defaults": {"Vector": None},
    },
    "TEX_COORD": {
        "inputs": {},
        "outputs": {"Generated": "VECTOR", "Normal": "VECTOR",
                    "UV": "VECTOR", "Object": "VECTOR", "Camera": "VECTOR"},
        "defaults": {},
    },
    "MAPPING": {
        "inputs": {"Vector": "VECTOR", "Location": "VECTOR",
                   "Rotation": "VECTOR", "Scale": "VECTOR"},
        "outputs": {"Vector": "VECTOR"},
        "defaults": {"Location": (0.0, 0.0, 0.0),
                     "Rotation": (0.0, 0.0, 0.0),
                     "Scale": (1.0, 1.0, 1.0)},
    },
    "NORMAL_MAP": {
        "inputs": {"Strength": "VALUE", "Color": "COLOR"},
        "outputs": {"Normal": "VECTOR"},
        "defaults": {"Strength": 1.0},
    },
    "FRAME": {"inputs": {}, "outputs": {}, "defaults": {}},
    # コンポジター
    "R_LAYERS": {
        "inputs": {}, "outputs": {"Image": "COLOR", "Alpha": "VALUE"},
        "defaults": {},
    },
    "COMPOSITE": {
        "inputs": {"Image": "COLOR"}, "outputs": {}, "defaults": {},
    },
    "VIEWER": {
        "inputs": {"Image": "COLOR", "Value": "VALUE"}, "outputs": {},
        "defaults": {},
    },
    "GLARE": {
        "inputs": {"Image": "COLOR"}, "outputs": {"Image": "COLOR"},
        "defaults": {},
    },
    "BLUR": {
        "inputs": {"Image": "COLOR"}, "outputs": {"Image": "COLOR"},
        "defaults": {},
    },
    "COLOR_BALANCE": {
        "inputs": {"Image": "COLOR"}, "outputs": {"Image": "COLOR"},
        "defaults": {},
    },
    # ジオメトリノード
    "GROUP_INPUT": {"inputs": {}, "outputs": {"Geometry": "GEOMETRY"},
                    "defaults": {}},
    "GROUP_OUTPUT": {"inputs": {"Geometry": "GEOMETRY"}, "outputs": {},
                     "defaults": {}},
    "TRANSFORM_GEOMETRY": {
        "inputs": {"Geometry": "GEOMETRY", "Translation": "VECTOR",
                   "Rotation": "VECTOR", "Scale": "VECTOR"},
        "outputs": {"Geometry": "GEOMETRY"},
        "defaults": {"Translation": (0.0, 0.0, 0.0),
                     "Rotation": (0.0, 0.0, 0.0),
                     "Scale": (1.0, 1.0, 1.0)},
    },
    "JOIN_GEOMETRY": {
        "inputs": {"Geometry": "GEOMETRY"},
        "outputs": {"Geometry": "GEOMETRY"}, "defaults": {},
    },
    "SEPARATE_GEOMETRY": {
        "inputs": {"Geometry": "GEOMETRY", "Selection": "BOOLEAN"},
        "outputs": {"Selection": "GEOMETRY", "Inverted": "GEOMETRY"},
        "defaults": {"Selection": True},
    },
    "GN_VIEWER": {
        "inputs": {"Geometry": "GEOMETRY", "Value": "FLOAT"},
        "outputs": {}, "defaults": {},
    },
    "MESH_GRID": {
        "inputs": {"Size X": "FLOAT", "Size Y": "FLOAT",
                   "Vertices X": "INT", "Vertices Y": "INT"},
        "outputs": {"Mesh": "GEOMETRY"},
        "defaults": {"Size X": 2.0, "Size Y": 2.0,
                     "Vertices X": 11, "Vertices Y": 11},
    },
    "MESH_UV_SPHERE": {
        "inputs": {"Segments": "INT", "Rings": "INT", "Radius": "FLOAT"},
        "outputs": {"Mesh": "GEOMETRY"},
        "defaults": {"Segments": 32, "Rings": 16, "Radius": 1.0},
    },
    "MESH_CUBE": {
        "inputs": {"Size": "VECTOR"},
        "outputs": {"Mesh": "GEOMETRY"},
        "defaults": {"Size": (2.0, 2.0, 2.0)},
    },
    "MESH_ICO_SPHERE": {
        "inputs": {"Subdivisions": "INT", "Radius": "FLOAT"},
        "outputs": {"Mesh": "GEOMETRY"},
        "defaults": {"Subdivisions": 1, "Radius": 1.0},
    },
    "MESH_LINE": {
        "inputs": {"Count": "INT", "Offset": "VECTOR"},
        "outputs": {"Mesh": "GEOMETRY"},
        "defaults": {"Count": 10, "Offset": (0.0, 0.0, 1.0)},
    },
    "CURVE_BEZIER_SEGMENT": {
        "inputs": {"Start": "VECTOR", "Start Handle": "VECTOR",
                   "End Handle": "VECTOR", "End": "VECTOR"},
        "outputs": {"Curve": "GEOMETRY"},
        "defaults": {"Start": (-1.0, 0.0, 0.0),
                     "Start Handle": (-0.5, 0.5, 0.0),
                     "End Handle": (0.5, 0.5, 0.0),
                     "End": (1.0, 0.0, 0.0)},
    },
    "CURVE_CIRCLE": {
        "inputs": {"Radius": "FLOAT"},
        "outputs": {"Curve": "GEOMETRY"},
        "defaults": {"Radius": 1.0},
    },
    "CURVE_TO_MESH": {
        "inputs": {"Curve": "GEOMETRY", "Profile Curve": "GEOMETRY"},
        "outputs": {"Mesh": "GEOMETRY"}, "defaults": {},
    },
    "DISTRIBUTE_POINTS_ON_FACES": {
        "inputs": {"Mesh": "GEOMETRY", "Density": "FLOAT", "Seed": "INT"},
        "outputs": {"Points": "GEOMETRY", "Normal": "VECTOR",
                    "Rotation": "VECTOR"},
        "defaults": {"Density": 1.0, "Seed": 0},
    },
    "INSTANCE_ON_POINTS": {
        "inputs": {"Points": "GEOMETRY", "Instance": "GEOMETRY",
                   "Selection": "BOOLEAN", "Scale": "VECTOR",
                   "Rotation": "VECTOR"},
        "outputs": {"Instances": "GEOMETRY"},
        "defaults": {"Selection": True, "Scale": (1.0, 1.0, 1.0)},
    },
    "RANDOM_VALUE": {
        "inputs": {"Min": "FLOAT", "Max": "FLOAT", "Seed": "INT",
                   "ID": "INT", "Probability": "FLOAT"},
        "outputs": {"Value": "FLOAT"},
        "defaults": {"Min": 0.0, "Max": 1.0, "Seed": 0, "ID": 0,
                     "Probability": 0.5},
    },
    "REALIZE_INSTANCES": {
        "inputs": {"Geometry": "GEOMETRY"},
        "outputs": {"Geometry": "GEOMETRY"}, "defaults": {},
    },
    "POSITION": {"inputs": {}, "outputs": {"Position": "VECTOR"},
                 "defaults": {}},
    "SEPARATE_XYZ": {
        "inputs": {"Vector": "VECTOR"},
        "outputs": {"X": "FLOAT", "Y": "FLOAT", "Z": "FLOAT"},
        "defaults": {},
    },
    "COMPARE": {
        "inputs": {"A": "FLOAT", "B": "FLOAT"},
        "outputs": {"Result": "BOOLEAN"},
        "defaults": {"A": 0.0, "B": 0.0},
    },
}

# 暗黙変換を許す接続（Blender のソケット変換に合わせた最小限）
_LINK_CONVERSIONS = {
    ("INT", "FLOAT"), ("FLOAT", "VECTOR"), ("BOOLEAN", "FLOAT"),
    ("BOOLEAN", "INT"), ("INT", "VECTOR"), ("COLOR", "VALUE"),
    ("VALUE", "FLOAT"), ("FLOAT", "VALUE"),
}


def _link_compatible(from_type, to_type):
    if from_type == to_type:
        return True
    return (from_type, to_type) in _LINK_CONVERSIONS


class FakeNode:
    def __init__(self, node_type, name=""):
        self.type = node_type
        self.name = name or node_type
        self.label = ""
        self.location = Vec([0.0, 0.0, 0.0])
        self.mute = False
        self.parent = None  # FRAME ノード
        definition = NODE_DEFS.get(node_type, {"inputs": {}, "outputs": {},
                                               "defaults": {}})
        self.inputs = {}
        for sock, stype in definition.get("inputs", {}).items():
            self.inputs[sock] = types.SimpleNamespace(
                name=sock, type=stype,
                default_value=definition.get("defaults", {}).get(sock),
            )
        self.outputs = {}
        for sock, stype in definition.get("outputs", {}).items():
            self.outputs[sock] = types.SimpleNamespace(name=sock, type=stype)
        # ノード固有のプロパティ
        self.image = None               # TEX_IMAGE
        self.extension = "REPEAT"       # TEX_IMAGE
        self.glare_type = "FOG_GLOW"    # GLARE
        self.threshold = 1.0            # GLARE
        self.size = 8                   # GLARE
        self.size_x = 5                 # BLUR
        self.size_y = 5                 # BLUR
        self.use_relative = False       # BLUR
        self.lift = (1.0, 1.0, 1.0)     # COLOR_BALANCE
        self.gamma = (1.0, 1.0, 1.0)
        self.gain = (1.0, 1.0, 1.0)
        self.data_type = "FLOAT"        # RANDOM_VALUE
        self.operation = "GREATER_THAN"  # COMPARE
        self.viewed = None              # VIEWER / GN_VIEWER の記録


class FakeLink:
    def __init__(self, from_node, from_socket, to_node, to_socket):
        self.from_node = from_node
        self.from_socket = from_socket
        self.to_node = to_node
        self.to_socket = to_socket


class FakeNodeTree:
    def __init__(self, name="", tree_type="Shader"):
        self.name = name
        self.type = tree_type
        self.nodes = []
        self.links = []
        # GROUP_INPUT の公開ソケット（ジオメトリノード用）
        self.group_inputs = []  # [{"name":..., "type":..., "default":...}]

    def add_node(self, node_type, name=""):
        node = FakeNode(node_type, name or node_type)
        base = node.name
        existing = {n.name for n in self.nodes}
        i = 1
        while node.name in existing:
            node.name = f"{base}.{i:03d}"
            i += 1
        self.nodes.append(node)
        return node

    def remove_node(self, node):
        self.links = [l for l in self.links
                      if l.from_node is not node and l.to_node is not node]
        if node in self.nodes:
            self.nodes.remove(node)

    def link(self, from_node, from_socket, to_node, to_socket):
        """接続する。型が合わない場合は ValueError（接続拒否）。"""
        fdef = from_node.outputs.get(from_socket)
        tdef = to_node.inputs.get(to_socket)
        if fdef is None:
            raise ValueError(f"出力ソケットがありません: {from_socket}")
        if tdef is None:
            raise ValueError(f"入力ソケットがありません: {to_socket}")
        from_type = fdef.type
        if from_node.type == "RANDOM_VALUE" and from_socket == "Value":
            from_type = {"FLOAT": "FLOAT", "INT": "INT",
                         "VECTOR": "VECTOR",
                         "BOOLEAN": "BOOLEAN"}.get(
                             getattr(from_node, "data_type", "FLOAT"),
                             from_type)
        if not _link_compatible(from_type, tdef.type):
            raise ValueError(
                f"型の違う接続はできません: {from_type} -> {tdef.type}")
        # 同じ入力への既存リンクは置き換える（JOIN は複数可）
        if to_node.type != "JOIN_GEOMETRY":
            self.links = [l for l in self.links
                          if not (l.to_node is to_node
                                  and l.to_socket == to_socket)]
        link = FakeLink(from_node, from_socket, to_node, to_socket)
        self.links.append(link)
        return link

    def unlink(self, to_node, to_socket):
        self.links = [l for l in self.links
                      if not (l.to_node is to_node
                              and l.to_socket == to_socket)]

    def link_from(self, to_node, to_socket):
        for l in self.links:
            if l.to_node is to_node and l.to_socket == to_socket:
                return l
        return None

    def links_into(self, to_node, to_socket):
        return [l for l in self.links
                if l.to_node is to_node and l.to_socket == to_socket]

    def find(self, node_type):
        for n in self.nodes:
            if n.type == node_type:
                return n
        return None

    def expose_input(self, node, socket_name, exposed_name=None,
                     default=None, value_range=None):
        """ノード入力をグループ入力へ公開する（GN のソケット公開）。"""
        sock = node.inputs.get(socket_name)
        if sock is None:
            raise ValueError(f"入力ソケットがありません: {socket_name}")
        name = exposed_name or socket_name
        group_input = self.find("GROUP_INPUT")
        if group_input is None:
            raise ValueError("グループ入力ノードがありません")
        entry = {
            "name": name, "type": sock.type,
            "default": default if default is not None else sock.default_value,
            "min": None, "max": None,
        }
        if value_range:
            entry["min"], entry["max"] = value_range
        self.group_inputs.append(entry)
        group_input.outputs[name] = types.SimpleNamespace(
            name=name, type=sock.type)
        self.link(group_input, name, node, socket_name)
        return entry


def _make_shader_tree():
    tree = FakeNodeTree("Shader", "Shader")
    bsdf = tree.add_node("BSDF_PRINCIPLED", "Principled BSDF")
    bsdf.location = Vec([0.0, 0.0, 0.0])
    out = tree.add_node("OUTPUT_MATERIAL", "Material Output")
    out.location = Vec([300.0, 0.0, 0.0])
    tree.link(bsdf, "BSDF", out, "Surface")
    return tree


def _make_compositor_tree():
    tree = FakeNodeTree("Compositing", "Compositor")
    rl = tree.add_node("R_LAYERS", "Render Layers")
    comp = tree.add_node("COMPOSITE", "Composite")
    comp.location = Vec([300.0, 0.0, 0.0])
    tree.link(rl, "Image", comp, "Image")
    return tree


def _make_gn_tree(name="Geometry Nodes"):
    tree = FakeNodeTree(name, "Geometry")
    gi = tree.add_node("GROUP_INPUT", "Group Input")
    go = tree.add_node("GROUP_OUTPUT", "Group Output")
    go.location = Vec([300.0, 0.0, 0.0])
    tree.link(gi, "Geometry", go, "Geometry")
    return tree


class FakeMaterial:
    def __init__(self, name):
        self.name = name
        self.use_nodes = True
        self.node_tree = _make_shader_tree()
        self.use_fake_user = False
        self._props = {}

    def principled(self):
        return self.node_tree.find("BSDF_PRINCIPLED")

    def base_color(self):
        bsdf = self.principled()
        if bsdf is None:
            return (1.0, 1.0, 1.0, 1.0)
        return bsdf.inputs["Base Color"].default_value

    def set_base_color(self, rgba):
        bsdf = self.principled()
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = tuple(rgba)

    def __setitem__(self, key, value):
        self._props[key] = value

    def __getitem__(self, key):
        return self._props[key]

    def get(self, key, default=None):
        return self._props.get(key, default)


class FakeSlot:
    def __init__(self, material=None):
        self.material = material


class FakeImage:
    """画像データ。ピクセルは市松模様の関数モデルで保持する。"""

    def __init__(self, name, filepath=""):
        self.name = name
        self.filepath = filepath
        self.size = (64, 64)
        self.packed_file = None
        self.colorspace = "sRGB"
        self.pixels = None  # レンダー結果用グリッド（行優先 RGB）

    def sample(self, u, v):
        """UV 座標での色（市松模様モデル）。"""
        if self.pixels:
            h = len(self.pixels)
            w = len(self.pixels[0]) if h else 0
            if w and h:
                x = int(min(0.999, max(0.0, u)) * w)
                y = int(min(0.999, max(0.0, v)) * h)
                return self.pixels[y][x]
        cell = (int(u * 8) + int(v * 8)) % 2
        return (0.9, 0.2, 0.2) if cell == 0 else (0.2, 0.2, 0.9)

    def pack(self):
        self.packed_file = b"PACKED"

    def save(self, filepath):
        directory = os.path.dirname(os.path.abspath(filepath))
        os.makedirs(directory, exist_ok=True)
        with open(filepath, "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n")
            f.write(f"stub-image {self.name} {self.size}".encode())
        self.filepath = filepath


class FakeText:
    def __init__(self, name):
        self.name = name
        self._body = ""

    def write(self, text):
        self._body += text

    def clear(self):
        self._body = ""

    def as_string(self):
        return self._body


# ---------------------------------------------------------------------------
# カメラ・ライト・アーマチュアデータ
# ---------------------------------------------------------------------------

class FakeCameraData:
    def __init__(self, name=""):
        self.name = name
        self.type = "PERSP"
        self.lens = 50.0
        self.ortho_scale = 6.0
        self.clip_start = 0.1
        self.clip_end = 1000.0
        self.dof = types.SimpleNamespace(
            use_dof=False, focus_object=None, focus_distance=10.0,
            aperture_fstop=2.8,
        )


class FakeLightData:
    def __init__(self, name="", type_="POINT"):
        self.name = name
        self.type = type_
        self.energy = 1000.0 if type_ == "POINT" else 1000.0
        if type_ == "SUN":
            self.energy = 3.0
        self.color = (1.0, 1.0, 1.0)
        self.use_shadow = True
        self.shadow_soft_size = 0.25  # Point の半径相当
        self.spot_size = math.radians(45.0)
        self.spot_blend = 0.15
        self.shape = "SQUARE"  # Area
        self.size = 1.0
        self.size_y = 1.0


class FakeEditBone:
    def __init__(self, name, head, tail, parent=None, use_connect=False):
        self.name = name
        self.head = _v(head)
        self.tail = _v(tail)
        self.parent = parent
        self.use_connect = use_connect


class FakePoseBone:
    def __init__(self, name):
        self.name = name
        self.rotation_euler = Vec([0.0, 0.0, 0.0])
        self.location = Vec([0.0, 0.0, 0.0])
        self.scale = Vec([1.0, 1.0, 1.0])
        self.constraints = ConstraintList()


class FakeArmatureData:
    def __init__(self, name=""):
        self.name = name
        self.edit_bones = []
        self.pose_bones = {}  # name -> FakePoseBone
        self.display_type = "OCTAHEDRAL"
        self.show_names = False
        self.show_in_front = False
        self.active_bone = None
        self.selected_bones = []

    def add_edit_bone(self, name, head, tail, parent=None, use_connect=False):
        bone = FakeEditBone(name, head, tail, parent, use_connect)
        self.edit_bones.append(bone)
        self.pose_bones[name] = FakePoseBone(name)
        return bone

    def get_bone(self, name):
        for b in self.edit_bones:
            if b.name == name:
                return b
        return None

    def bone_names(self):
        return [b.name for b in self.edit_bones]

    def rename_bone(self, old, new):
        bone = self.get_bone(old)
        if bone is None:
            return False
        bone.name = new
        for b in self.edit_bones:
            if b.parent == old:
                b.parent = new
        pose = self.pose_bones.pop(old, FakePoseBone(new))
        pose.name = new
        self.pose_bones[new] = pose
        if self.active_bone == old:
            self.active_bone = new
        self.selected_bones = [new if n == old else n
                               for n in self.selected_bones]
        return True


# ---------------------------------------------------------------------------
# アニメーション（アクション／Fカーブ）
# ---------------------------------------------------------------------------

class FakeKeyframe:
    def __init__(self, frame, value):
        self.co = Vec([float(frame), float(value), 0.0])
        self.interpolation = "BEZIER"
        self.handle_left = Vec([-2.0, 0.0, 0.0])   # キーからの相対
        self.handle_right = Vec([2.0, 0.0, 0.0])


class FakeFCurve:
    def __init__(self, data_path, array_index=0):
        self.data_path = data_path
        self.array_index = array_index
        self.keyframe_points = []
        self.hide = False
        self.modifiers = []  # [{"type": "CYCLES", ...}]

    def add_key(self, frame, value):
        for kp in self.keyframe_points:
            if abs(kp.co[0] - frame) < 1e-6:
                kp.co[1] = float(value)
                return kp
        kp = FakeKeyframe(frame, value)
        self.keyframe_points.append(kp)
        self.keyframe_points.sort(key=lambda k: k.co[0])
        self._auto_handles()
        return kp

    def _auto_handles(self):
        """自動クランプ相当のハンドル初期化（傾きが隣接区間と滑らかに）。"""
        pts = self.keyframe_points
        for i, kp in enumerate(pts):
            prev_f = pts[i - 1].co[0] if i > 0 else kp.co[0] - 4
            next_f = pts[i + 1].co[0] if i + 1 < len(pts) else kp.co[0] + 4
            span_l = max(0.5, (kp.co[0] - prev_f) / 3.0)
            span_r = max(0.5, (next_f - kp.co[0]) / 3.0)
            kp.handle_left = Vec([-span_l, 0.0, 0.0])
            kp.handle_right = Vec([span_r, 0.0, 0.0])

    def evaluate(self, frame):
        pts = self.keyframe_points
        if not pts:
            return 0.0
        frame = float(frame)
        cycles = [m for m in self.modifiers if m.get("type") == "CYCLES"]
        if cycles and len(pts) >= 2:
            f0, f1 = pts[0].co[0], pts[-1].co[0]
            span = f1 - f0
            if span > 0:
                if frame > f1:
                    frame = f0 + (frame - f0) % span
                elif frame < f0:
                    frame = f1 - (f0 - frame) % span
        if frame <= pts[0].co[0]:
            return pts[0].co[1]
        if frame >= pts[-1].co[0]:
            return pts[-1].co[1]
        for i in range(len(pts) - 1):
            k1, k2 = pts[i], pts[i + 1]
            if k1.co[0] <= frame <= k2.co[0]:
                if k1.interpolation == "CONSTANT":
                    return k1.co[1]
                if k1.interpolation == "LINEAR":
                    t = (frame - k1.co[0]) / max(1e-9, k2.co[0] - k1.co[0])
                    return k1.co[1] + (k2.co[1] - k1.co[1]) * t
                return _bezier_value(k1, k2, frame)
        return pts[-1].co[1]


def _bezier_value(k1, k2, frame):
    p0 = (k1.co[0], k1.co[1])
    p1 = (k1.co[0] + k1.handle_right[0], k1.co[1] + k1.handle_right[1])
    p2 = (k2.co[0] + k2.handle_left[0], k2.co[1] + k2.handle_left[1])
    p3 = (k2.co[0], k2.co[1])

    def bez(t, a, b, c, d):
        u = 1.0 - t
        return (u ** 3 * a + 3 * u * u * t * b
                + 3 * u * t * t * c + t ** 3 * d)

    lo, hi = 0.0, 1.0
    for _ in range(40):
        mid = (lo + hi) / 2.0
        if bez(mid, p0[0], p1[0], p2[0], p3[0]) < frame:
            lo = mid
        else:
            hi = mid
    return bez((lo + hi) / 2.0, p0[1], p1[1], p2[1], p3[1])


class FakeAction:
    def __init__(self, name):
        self.name = name
        self.fcurves = []
        self.use_fake_user = False

    def fcurve(self, data_path, array_index=0, create=True):
        for fc in self.fcurves:
            if fc.data_path == data_path and fc.array_index == array_index:
                return fc
        if not create:
            return None
        fc = FakeFCurve(data_path, array_index)
        self.fcurves.append(fc)
        return fc

    def keyframe_frames(self):
        frames = set()
        for fc in self.fcurves:
            for kp in fc.keyframe_points:
                frames.add(kp.co[0])
        return sorted(frames)

    def total_keyframes(self):
        return sum(len(fc.keyframe_points) for fc in self.fcurves)


# ---------------------------------------------------------------------------
# コンストレイント・モディファイア
# ---------------------------------------------------------------------------

class FakeConstraint:
    def __init__(self, type_, name=""):
        self.type = type_
        self.name = name or type_
        self.target = None       # 対象オブジェクト
        self.subtarget = ""      # 対象ボーン名
        self.influence = 1.0
        self.mute = False
        # LIMIT_ROTATION
        self.use_limit_x = False
        self.use_limit_y = False
        self.use_limit_z = False
        self.min_x = -math.pi
        self.max_x = math.pi
        self.min_y = -math.pi
        self.max_y = math.pi
        self.min_z = -math.pi
        self.max_z = math.pi
        # IK
        self.chain_count = 0
        self.pole_target = None
        self.pole_subtarget = ""
        self.pole_angle = 0.0
        self.inverse_offset = None  # CHILD_OF の Set Inverse 相当
        # COPY_*
        self.use_x = True
        self.use_y = True
        self.use_z = True


class ConstraintList(list):
    def new(self, type_):
        con = FakeConstraint(type_)
        self.append(con)
        return con

    def remove(self, con):
        if con in self:
            super().remove(con)


_MODIFIER_DEFAULTS = {
    "SUBSURF": {"levels": 1, "render_levels": 2,
                "subdivision_type": "CATMULL_CLARK"},
    "BEVEL": {"width": 0.1, "segments": 1, "limit_method": "ANGLE",
              "angle_limit": math.radians(30.0)},
    "MIRROR": {"use_axis": (True, False, False), "use_clip": False,
               "use_mirror_merge": True, "mirror_object": None},
    "ARRAY": {"count": 2, "use_relative_offset": True,
              "relative_offset_displace": (1.0, 0.0, 0.0),
              "use_constant_offset": False,
              "constant_offset_displace": (0.0, 0.0, 0.0)},
    "BOOLEAN": {"operation": "DIFFERENCE", "object": None,
                "solver": "EXACT"},
    "SOLIDIFY": {"thickness": 0.01, "offset": -1.0},
    "ARMATURE": {"object": None},
    "NODES": {"node_group": None},
}


class FakeModifier:
    def __init__(self, type_, name=""):
        self.type = type_
        self.name = name or type_
        self.show_viewport = True
        self.show_render = True
        for key, value in _MODIFIER_DEFAULTS.get(type_, {}).items():
            setattr(self, key, copy.deepcopy(value))
        # GN の公開パラメータ値（モディファイアパネル相当）
        self.gn_values = {}


class ModifierList(list):
    def new(self, name, type_):
        mod = FakeModifier(type_, name)
        self.append(mod)
        return mod

    def remove(self, mod):
        if mod in self:
            super().remove(mod)

    def move(self, from_index, to_index):
        mod = self.pop(from_index)
        self.insert(to_index, mod)


class FakeVertexGroup:
    def __init__(self, name):
        self.name = name


class VertexGroupList(list):
    def new(self, name="Group"):
        group = FakeVertexGroup(name)
        self.append(group)
        return group

    def get(self, name):
        for g in self:
            if g.name == name:
                return g
        return None


# ---------------------------------------------------------------------------
# オブジェクト
# ---------------------------------------------------------------------------

def _default_data(type_, name):
    if type_ == "MESH":
        return make_cube_mesh(name)
    if type_ == "CAMERA":
        return FakeCameraData(name)
    if type_ == "LIGHT":
        return FakeLightData(name, "POINT")
    if type_ == "ARMATURE":
        return FakeArmatureData(name)
    return None


class FakeObject:
    def __init__(self, name, type_="MESH", parent=None, data=None):
        self.name = name
        self.type = type_
        self.parent = parent
        self.modifiers = ModifierList()
        self.material_slots = []
        self.active_material_index = 0
        self._selected = False
        self._props = {}
        self._hidden = False
        self.hide_render = False
        self.location = Vec([0.0, 0.0, 0.0])
        self.rotation_euler = Vec([0.0, 0.0, 0.0])
        self.scale = Vec([1.0, 1.0, 1.0])
        # ジオメトリ中心の原点からのずれ（ローカル）。原点操作で変化する
        self.origin_offset = Vec([0.0, 0.0, 0.0])
        self.data = data if data is not None else _default_data(type_, name)
        if self.data is not None and hasattr(self.data, "materials"):
            self.material_slots = [FakeSlot(m) for m in self.data.materials]
        self.constraints = ConstraintList()
        self.vertex_groups = VertexGroupList()
        self.animation_data = None
        self.library = None  # リンク元ファイル（Link 取り込み時）
        self.empty_display_type = "PLAIN_AXES"

    # -- 選択・表示 -----------------------------------------------------
    def select_get(self):
        return self._selected

    def select_set(self, value):
        self._selected = bool(value)
        _sync_selection()

    def sync_material_slots(self):
        """mesh.materials（割当）から material_slots を同期する。"""
        if self.data is not None and hasattr(self.data, "materials"):
            self.material_slots = [FakeSlot(m) for m in self.data.materials]
            if self.material_slots:
                self.active_material_index = min(
                    self.active_material_index, len(self.material_slots) - 1)
            else:
                self.active_material_index = 0

    def hide_get(self):
        return self._hidden

    def hide_set(self, value):
        self._hidden = bool(value)

    # -- 寸法・中心 ------------------------------------------------------
    @property
    def dimensions(self):
        if self.type != "MESH" or self.data is None:
            return Vec([0.0, 0.0, 0.0])
        verts = self.world_vertices()
        if not verts:
            return Vec([0.0, 0.0, 0.0])
        return Vec([max(float(v[i]) for v in verts)
                    - min(float(v[i]) for v in verts) for i in range(3)])

    @dimensions.setter
    def dimensions(self, value):
        if self.type != "MESH" or self.data is None:
            return
        current = self.dimensions
        for i in range(3):
            if abs(current[i]) > 1e-9:
                self.scale[i] = float(self.scale[i]) * float(value[i]) \
                    / float(current[i])

    def geometry_center_world(self):
        """ジオメトリ中心のワールド座標（原点ずれを考慮）。"""
        rot = _mat_from_euler(self.rotation_euler)
        local = Vec([self.origin_offset[0] * self.scale[0],
                     self.origin_offset[1] * self.scale[1],
                     self.origin_offset[2] * self.scale[2]])
        if self.type == "MESH" and self.data is not None:
            c = self.data.center()
            local = _vadd(local, Vec([c[0] * self.scale[0],
                                      c[1] * self.scale[1],
                                      c[2] * self.scale[2]]))
        return _vadd(self.location, _mat_vec(rot, local))

    def world_vertices(self):
        """メッシュ頂点のワールド座標リスト（モディファイア未適用）。"""
        if self.type != "MESH" or self.data is None:
            return []
        rot = _mat_from_euler(self.rotation_euler)
        result = []
        for vert in self.data.vertices:
            local = Vec([
                (vert.co[i] + self.origin_offset[i]) * self.scale[i]
                for i in range(3)
            ])
            result.append(_vadd(self.location, _mat_vec(rot, local)))
        return result

    def matrix_world(self):
        """(回転行列, 平行移動) のワールド変換（親チェーン込み）。"""
        rot = _mat_from_euler(self.rotation_euler)
        scaled = [[rot[i][j] * self.scale[j] for j in range(3)]
                  for i in range(3)]
        trans = _vadd(_v(self.location),
                      _mat_vec(scaled, _v(self.origin_offset)))
        if self.parent is not None:
            prot, ptrans = self.parent.matrix_world()
            scaled = _mat_mul(prot, scaled)
            trans = _vadd(ptrans, _mat_vec(prot, trans))
        return scaled, trans

    def local_to_world(self, co):
        rot, trans = self.matrix_world()
        return _vadd(trans, _mat_vec(rot, _v(co)))

    # -- アニメーション ---------------------------------------------------
    def animation_data_create(self):
        if self.animation_data is None:
            self.animation_data = types.SimpleNamespace(action=None)
        return self.animation_data

    def keyframe_insert(self, data_path, frame=None, index=-1):
        ctx = _state.get("context")
        if frame is None:
            frame = ctx.scene.frame_current if ctx else 1
        anim = self.animation_data_create()
        if anim.action is None:
            action = FakeAction(f"{self.name}Action")
            anim.action = action
            data = _state.get("data")
            if data is not None and action not in list(data.actions):
                data.actions.append(action)
        action = anim.action
        values = _read_data_path(self, data_path)
        if values is None:
            return False
        if isinstance(values, (list, Vec)):
            indices = range(len(values)) if index < 0 else [index]
            for i in indices:
                action.fcurve(data_path, i).add_key(frame, values[i])
        else:
            action.fcurve(data_path, 0).add_key(frame, values)
        return True

    # -- ポーズ ------------------------------------------------------------
    @property
    def pose(self):
        if self.type != "ARMATURE" or self.data is None:
            return None
        bones = self.data.pose_bones
        return types.SimpleNamespace(bones=bones)

    # dict 風アクセス（カスタムプロパティの代用）
    def __setitem__(self, key, value):
        self._props[key] = value

    def __getitem__(self, key):
        return self._props[key]

    def get(self, key, default=None):
        return self._props.get(key, default)


def _read_data_path(obj, data_path):
    """keyframe_insert 用に data_path の現在値を読む。"""
    if data_path == "location":
        return obj.location
    if data_path == "rotation_euler":
        return obj.rotation_euler
    if data_path == "scale":
        return obj.scale
    # pose.bones["Name"].rotation_euler / .location / .scale
    prefix = 'pose.bones["'
    if data_path.startswith(prefix):
        rest = data_path[len(prefix):]
        name, _, attr = rest.partition('"].')
        if obj.type == "ARMATURE" and obj.data is not None:
            bone = obj.data.pose_bones.get(name)
            if bone is not None:
                return getattr(bone, attr, None)
    return None


def _apply_data_path(obj, data_path, index, value):
    if data_path == "location":
        obj.location[index] = value
    elif data_path == "rotation_euler":
        obj.rotation_euler[index] = value
    elif data_path == "scale":
        obj.scale[index] = value
    elif data_path.startswith('pose.bones["'):
        rest = data_path[len('pose.bones["'):]
        name, _, attr = rest.partition('"].')
        if obj.type == "ARMATURE" and obj.data is not None:
            bone = obj.data.pose_bones.get(name)
            if bone is not None and hasattr(bone, attr):
                getattr(bone, attr)[index] = value


# ---------------------------------------------------------------------------
# コレクション・データ
# ---------------------------------------------------------------------------

class LinkList(list):
    """Collection.objects / Collection.children の代用（link/unlink 付き）。"""

    def link(self, item):
        if item not in self:
            self.append(item)

    def unlink(self, item):
        if item in self:
            self.remove(item)


class DataList(list):
    """bpy.data.objects 等の代用。remove は do_unlink キーワードを受ける。"""

    def remove(self, item, do_unlink=False):
        if item in self:
            super().remove(item)


class FakeCollection:
    def __init__(self, name):
        self.name = name
        self.objects = LinkList()
        self.children = LinkList()
        self.hide_viewport = False
        self.hide_render = False
        self._props = {}

    def __setitem__(self, key, value):
        self._props[key] = value

    def __getitem__(self, key):
        return self._props[key]

    def get(self, key, default=None):
        return self._props.get(key, default)


class _ListWithActive(list):
    """objects リスト + active 属性（view_layer.objects の代用）。"""

    active = None


def _uniquify(name, existing):
    if name not in existing:
        return name
    i = 1
    while f"{name}.{i:03d}" in existing:
        i += 1
    return f"{name}.{i:03d}"


class FakeData:
    def __init__(self):
        self.objects = DataList()
        self.collections = DataList()
        self.materials = DataList()
        self.images = DataList()
        self.texts = DataList()
        self.actions = DataList()
        self.node_groups = DataList()
        self.worlds = DataList()
        self.filepath = ""
        self.is_saved = True
        self.meshes = _DataFactory("MESH")
        self.cameras = _DataFactory("CAMERA")
        self.lights = _DataFactory("LIGHT")
        self.armatures = _DataFactory("ARMATURE")
        self.materials_new = None  # 下で差し替え

    def _names(self, collection):
        return {getattr(x, "name", "") for x in collection}


class _DataFactory:
    """bpy.data.meshes.new 等の代用。"""

    def __init__(self, kind):
        self._kind = kind

    def new(self, name, type=None):
        if self._kind == "MESH":
            return FakeMeshData(0, 0, name)
        if self._kind == "CAMERA":
            return FakeCameraData(name)
        if self._kind == "ARMATURE":
            return FakeArmatureData(name)
        return FakeLightData(name, type or "POINT")


# ---------------------------------------------------------------------------
# シーン・画面・コンテキスト
# ---------------------------------------------------------------------------

class FakeSpace:
    def __init__(self, type_):
        self.type = type_
        self.region_3d = None
        self.overlay = None
        self.show_region_toolbar = True
        self.show_region_ui = True
        self.shading = types.SimpleNamespace(type="SOLID")
        self.context = "OBJECT"          # PROPERTIES 用
        self.display_mode = "VIEW_LAYER"  # OUTLINER 用
        self.mode = "TIMELINE"           # DOPESHEET_EDITOR 用
        self.tree_type = "ShaderNodeTree"  # NODE_EDITOR 用
        self.lock_camera = False
        self.uv_image = None             # IMAGE_EDITOR(UV) 背景画像
        self.show_stretch = False
        self.stretch_type = "AREA"


class FakeArea:
    def __init__(self, type_):
        self.type = type_
        self.spaces = [FakeSpace(type_)]
        if type_ == "VIEW_3D":
            space = self.spaces[0]
            space.region_3d = types.SimpleNamespace(
                view_rotation=Vec([1.0, 0.0, 0.0, 0.0]),
                view_distance=10.0,
                view_location=Vec([0.0, 0.0, 0.0]),
                view_perspective="PERSP",
            )
            space.overlay = types.SimpleNamespace(
                show_floor=True, show_axis_x=True, show_axis_y=True,
                show_axis_z=False, show_stats=False, show_cursor=True,
                show_face_orientation=False, show_normals=False,
                show_wireframes=False,
            )

    @property
    def space(self):
        return self.spaces[0] if self.spaces else None


class FakeScreen:
    def __init__(self, areas=None):
        self.areas = areas if areas is not None else []
        self.is_animation_playing = False


_WORKSPACE_AREAS = {
    "Layout": ["VIEW_3D", "OUTLINER", "PROPERTIES", "DOPESHEET_EDITOR"],
    "Modeling": ["VIEW_3D", "OUTLINER", "PROPERTIES"],
    "Sculpting": ["VIEW_3D", "OUTLINER", "PROPERTIES"],
    "UV Editing": ["IMAGE_EDITOR", "VIEW_3D", "OUTLINER", "PROPERTIES"],
    "Texture Paint": ["VIEW_3D", "IMAGE_EDITOR", "OUTLINER", "PROPERTIES"],
    "Shading": ["VIEW_3D", "NODE_EDITOR", "OUTLINER", "PROPERTIES"],
    "Animation": ["VIEW_3D", "DOPESHEET_EDITOR", "GRAPH_EDITOR",
                  "OUTLINER", "PROPERTIES"],
    "Rendering": ["IMAGE_EDITOR", "VIEW_3D", "OUTLINER", "PROPERTIES"],
    "Compositing": ["NODE_EDITOR", "VIEW_3D", "OUTLINER", "PROPERTIES"],
    "Geometry Nodes": ["VIEW_3D", "NODE_EDITOR", "OUTLINER", "PROPERTIES"],
    "Scripting": ["TEXT_EDITOR", "VIEW_3D", "OUTLINER", "PROPERTIES"],
}


def _areas_for_workspace(name):
    types_list = _WORKSPACE_AREAS.get(name, _WORKSPACE_AREAS["Layout"])
    areas = []
    for t in types_list:
        area = FakeArea(t)
        if t == "IMAGE_EDITOR" and name == "UV Editing":
            area.space.mode = "UV"
        if t == "NODE_EDITOR":
            if name == "Shading":
                area.space.tree_type = "ShaderNodeTree"
            elif name == "Compositing":
                area.space.tree_type = "CompositorNodeTree"
            elif name == "Geometry Nodes":
                area.space.tree_type = "GeometryNodeTree"
        areas.append(area)
    return areas


class FakeWorld:
    def __init__(self, name="World"):
        self.name = name
        self.use_nodes = True
        self.node_tree = FakeNodeTree("World", "Shader")
        bg = self.node_tree.add_node("BSDF_PRINCIPLED", "Background")
        bg.inputs["Base Color"].default_value = (0.05, 0.05, 0.05, 1.0)
        self._strength = 1.0

    @property
    def color(self):
        bg = self.node_tree.find("BSDF_PRINCIPLED")
        return bg.inputs["Base Color"].default_value[:3]

    @color.setter
    def color(self, rgb):
        bg = self.node_tree.find("BSDF_PRINCIPLED")
        bg.inputs["Base Color"].default_value = (
            float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0)

    @property
    def strength(self):
        return self._strength

    @strength.setter
    def strength(self, value):
        self._strength = float(value)


class FakeScene:
    def __init__(self, name="Scene"):
        self.name = name
        self.frame_current = 1
        self.frame_start = 1
        self.frame_end = 250
        self.collection = None
        self.cursor = types.SimpleNamespace(location=Vec([0.0, 0.0, 0.0]))
        self.camera = None
        self.world = FakeWorld()
        self.timeline_markers = []
        self.render = types.SimpleNamespace(
            engine="BLENDER_EEVEE_NEXT",
            resolution_x=1920, resolution_y=1080, resolution_percentage=100,
            fps=24, filepath="/tmp/",
            image_settings=types.SimpleNamespace(
                file_format="PNG", color_depth="8"),
            film_transparent=False,
        )
        self.cycles = types.SimpleNamespace(
            samples=128, preview_samples=32, use_denoising=True)
        self.eevee = types.SimpleNamespace(taa_render_samples=64)
        self.use_nodes = False
        self.node_tree = None
        self.render_result = None

    def frame_set(self, frame):
        self.frame_current = int(frame)
        _apply_animation(self.frame_current)

    def ensure_compositor(self):
        if self.node_tree is None:
            self.node_tree = _make_compositor_tree()
        self.use_nodes = True
        return self.node_tree


_state = {}


def _touch():
    """シーン変更を記録する（未保存状態にする）。"""
    data = _state.get("data")
    if data is not None:
        data.is_saved = False


def _sync_selection():
    ctx = _state.get("context")
    data = _state.get("data")
    if ctx is None or data is None:
        return
    ctx.selected_objects = [o for o in data.objects if o.select_get()]


def _sync_view_layer():
    ctx = _state.get("context")
    data = _state.get("data")
    if ctx is None or data is None:
        return
    active = ctx.view_layer.objects.active
    ctx.view_layer.objects = _ListWithActive()
    ctx.view_layer.objects.extend(data.objects)
    ctx.view_layer.objects.active = active
    _sync_selection()


def _set_active(obj):
    ctx = _state.get("context")
    if ctx is None:
        return
    ctx.view_layer.objects.active = obj
    ctx.active_object = obj


def _add_object(obj, collection=None):
    data = _state["data"]
    scene = _state["scene"]
    if obj not in list(data.objects):
        data.objects.append(obj)
    col = collection or scene.collection
    if col is not None:
        col.objects.link(obj)
    _sync_view_layer()
    _touch()
    return obj


def _remove_object(obj):
    data = _state["data"]
    for col in list(data.collections):
        col.objects.unlink(obj)
    if obj in list(data.objects):
        data.objects.remove(obj)
    ctx = _state.get("context")
    if ctx is not None and ctx.view_layer.objects.active is obj:
        _set_active(None)
    _sync_view_layer()
    _touch()


def _build():
    data = FakeData()
    cube = FakeObject("Cube", "MESH")
    camera = FakeObject("Camera", "CAMERA")
    camera.location = Vec([7.35889, -6.92579, 4.95831])
    camera.rotation_euler = Vec([math.radians(63.559), 0.0,
                                 math.radians(46.69)])
    light = FakeObject("Light", "LIGHT")
    light.location = Vec([4.07625, 1.00545, 5.90386])
    data.objects = DataList([cube, camera, light])

    scene_collection = FakeCollection("Scene Collection")
    scene_collection.objects = LinkList(data.objects)
    data.collections = DataList([scene_collection])

    scene = FakeScene("Scene")
    scene.collection = scene_collection
    scene.camera = camera
    data.worlds.append(scene.world)

    preferences = types.SimpleNamespace(
        view=types.SimpleNamespace(
            show_tooltips=True,
            language="DEFAULT",
            use_translate_interface=True,
            use_translate_tooltips=True,
            use_translate_new_dataname=True,
        ),
        filepaths=types.SimpleNamespace(
            use_auto_save_temporary_files=True,
            auto_save_time=2,
            save_versions=1,
        ),
        keymap_preset="Blender",
    )
    workspace = types.SimpleNamespace(name="Layout")
    view_layer_objects = _ListWithActive()
    view_layer_objects.extend(data.objects)
    view_layer_objects.active = cube
    view_layer = types.SimpleNamespace(objects=view_layer_objects)
    screen = FakeScreen(_areas_for_workspace("Layout"))
    context = types.SimpleNamespace(
        scene=scene,
        preferences=preferences,
        workspace=workspace,
        view_layer=view_layer,
        active_object=cube,
        selected_objects=[],
        screen=screen,
        window_manager=types.SimpleNamespace(
            windows=[types.SimpleNamespace(screen=screen)]),
        mode="OBJECT",
        tool_settings=types.SimpleNamespace(
            mesh_select_mode=(True, False, False),
            transform_pivot_point="MEDIAN_POINT",
            use_snap=False,
            snap_elements={"INCREMENT"},
            use_proportional_edit=False,
            proportional_size=1.0,
            sculpt=types.SimpleNamespace(
                brush="DRAW", radius=50.0, strength=0.5,
                spacing=0.1, use_stabilize_stroke=False,
                falloff="SMOOTH", use_symmetry_x=False,
                use_dyntopo=False, mask_weight=1.0, mask_strength=1.0,
            ),
        ),
    )

    bpy = types.ModuleType("bpy")
    bpy.data = data
    bpy.context = context
    bpy.app = types.SimpleNamespace(
        version=(5, 3, 0),
        translations=types.SimpleNamespace(locale="ja_JP"),
        timers=types.SimpleNamespace(
            register=lambda *a, **k: None,
            unregister=lambda *a, **k: None,
            is_registered=lambda *a, **k: False,
        ),
    )
    bpy.utils = types.SimpleNamespace(
        user_resource=lambda kind: _state["config_dir"],
    )

    def _collections_new(name):
        col = FakeCollection(_uniquify(name, data._names(data.collections)))
        data.collections.append(col)
        return col

    data.collections.new = _collections_new

    def _objects_new(name, object_data=None):
        type_map = {
            FakeMeshData: "MESH",
            FakeCameraData: "CAMERA",
            FakeLightData: "LIGHT",
            FakeArmatureData: "ARMATURE",
        }
        type_ = type_map.get(type(object_data), "EMPTY")
        obj = FakeObject(
            _uniquify(name, data._names(data.objects)), type_,
            data=object_data)
        data.objects.append(obj)
        _sync_view_layer()
        return obj

    data.objects.new = _objects_new

    def _materials_new(name):
        mat = FakeMaterial(_uniquify(name, data._names(data.materials)))
        data.materials.append(mat)
        return mat

    data.materials.new = _materials_new

    def _images_load(filepath):
        name = os.path.basename(filepath) or "Image"
        img = FakeImage(_uniquify(name, data._names(data.images)), filepath)
        data.images.append(img)
        return img

    def _images_new(name, width=64, height=64):
        img = FakeImage(_uniquify(name, data._names(data.images)))
        img.size = (width, height)
        data.images.append(img)
        return img

    data.images.load = _images_load
    data.images.new = _images_new

    def _texts_new(name):
        text = FakeText(_uniquify(name, data._names(data.texts)))
        data.texts.append(text)
        return text

    data.texts.new = _texts_new

    def _actions_new(name):
        action = FakeAction(_uniquify(name, data._names(data.actions)))
        data.actions.append(action)
        return action

    data.actions.new = _actions_new

    def _node_groups_new(name, type_="GeometryNodeTree"):
        tree = _make_gn_tree(_uniquify(name, data._names(data.node_groups)))
        data.node_groups.append(tree)
        return tree

    data.node_groups.new = _node_groups_new

    bpy.ops = _make_ops()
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
    types_mod.WindowManager = type("StubWindowManager", (), {})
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
    bpy.ops = fresh.ops
    _state["bpy"] = bpy
    _state["data"] = fresh.data
    _state["context"] = fresh.context
    _state["scene"] = fresh.context.scene
    return bpy


def state():
    return _state


def config_dir():
    return _state["config_dir"]


# ---------------------------------------------------------------------------
# アニメーション適用・ポーズ評価・スキニング
# ---------------------------------------------------------------------------

def _apply_animation(frame):
    data = _state.get("data")
    if data is None:
        return
    for obj in list(data.objects):
        anim = getattr(obj, "animation_data", None)
        action = getattr(anim, "action", None) if anim else None
        if action is None:
            continue
        for fc in action.fcurves:
            value = fc.evaluate(frame)
            _apply_data_path(obj, fc.data_path, fc.array_index, value)


def _bone_chain(arm_data, bone):
    chain = []
    current = bone
    seen = set()
    while current is not None and current.name not in seen:
        seen.add(current.name)
        chain.append(current)
        current = arm_data.get_bone(current.parent) if current.parent else None
    return list(reversed(chain))


def _pose_local_rotation(arm_data, bone, evaluated_rotations):
    """ポーズ回転（コンストレイント適用後）を返す。"""
    pose = arm_data.pose_bones.get(bone.name)
    rot = _v(pose.rotation_euler) if pose else Vec([0.0, 0.0, 0.0])
    if pose is None:
        return rot
    for con in pose.constraints:
        if con.mute:
            continue
        if con.type == "LIMIT_ROTATION":
            for axis, use, mn, mx in (
                (0, con.use_limit_x, con.min_x, con.max_x),
                (1, con.use_limit_y, con.min_y, con.max_y),
                (2, con.use_limit_z, con.min_z, con.max_z),
            ):
                if use:
                    rot[axis] = max(mn, min(mx, rot[axis]))
        elif con.type == "COPY_ROTATION" and con.subtarget:
            target_rot = evaluated_rotations.get(con.subtarget)
            if target_rot is None:
                tpose = arm_data.pose_bones.get(con.subtarget)
                target_rot = _v(tpose.rotation_euler) if tpose else rot
            for axis in range(3):
                if (con.use_x, con.use_y, con.use_z)[axis]:
                    rot[axis] = rot[axis] + (
                        target_rot[axis] - rot[axis]) * con.influence \
                        if con.influence < 1.0 else target_rot[axis]
    return rot


def evaluate_pose(arm_obj):
    """アーマチュアのポーズを評価し、ボーンごとのワールド位置を返す。

    返り値: {bone_name: {"head": Vec, "tail": Vec, "rotation": Vec}}
    FK（親チェーンの回転累積）、回転制限、回転コピー、位置コピー、
    子化（オブジェクト側）、IK（2ボーン解析解／多ボーン CCD）を扱う。
    """
    arm_data = arm_obj.data
    if arm_data is None:
        return {}
    obj_rot, obj_trans = arm_obj.matrix_world()
    rotations = {}
    # まず全ボーンの局所回転（制限・コピー適用後）を決める
    for bone in arm_data.edit_bones:
        rotations[bone.name] = _pose_local_rotation(
            arm_data, bone, rotations)

    result = {}

    def compute(bone):
        if bone.name in result:
            return result[bone.name]
        pose = arm_data.pose_bones.get(bone.name)
        local_rot = rotations[bone.name]
        local_loc = _v(pose.location) if pose else Vec([0.0, 0.0, 0.0])
        if bone.parent:
            parent_bone = arm_data.get_bone(bone.parent)
            parent = compute(parent_bone)
            parent_rot = _mat_from_euler(parent["rotation"])
            if bone.use_connect:
                head = _v(parent["tail"])
            else:
                offset = _vsub(bone.head, parent_bone.head)
                head = _vadd(parent["head"], _mat_vec(parent_rot, offset))
                head = _vadd(head, _mat_vec(parent_rot, local_loc))
            world_rot_mat = _mat_mul(parent_rot, _mat_from_euler(local_rot))
            world_rot = _quat_to_euler(_mat_to_quat(world_rot_mat))
            rest_dir = _vsub(bone.tail, bone.head)
            tail = _vadd(head, _mat_vec(world_rot_mat, rest_dir))
        else:
            head = _vadd(_v(bone.head), local_loc)
            world_rot = local_rot
            world_rot_mat = _mat_from_euler(local_rot)
            rest_dir = _vsub(bone.tail, bone.head)
            tail = _vadd(head, _mat_vec(world_rot_mat, rest_dir))
        # 位置コピー: オーナーの head をターゲットの head へ寄せる
        if pose is not None:
            for con in pose.constraints:
                if con.mute or con.type != "COPY_LOCATION":
                    continue
                target = result.get(con.subtarget)
                if target is None and con.subtarget:
                    tbone = arm_data.get_bone(con.subtarget)
                    if tbone is not None:
                        target = compute(tbone)
                if target is not None:
                    new_head = _v(head)
                    for axis in range(3):
                        if (con.use_x, con.use_y, con.use_z)[axis]:
                            new_head[axis] = head[axis] + (
                                target["head"][axis] - head[axis]) \
                                * con.influence
                    head = new_head
                    tail = _vadd(head, _mat_vec(world_rot_mat, rest_dir))
        entry = {"head": head, "tail": tail, "rotation": world_rot}
        result[bone.name] = entry
        return entry

    for bone in arm_data.edit_bones:
        compute(bone)

    # IK の解決（FK 結果を上書きする）
    for bone in arm_data.edit_bones:
        pose = arm_data.pose_bones.get(bone.name)
        if pose is None:
            continue
        for con in pose.constraints:
            if con.mute or con.type != "IK" or not con.subtarget:
                continue
            target_entry = result.get(con.subtarget)
            if target_entry is None:
                continue
            target = _v(target_entry["head"])
            chain = _bone_chain(arm_data, bone)
            if con.chain_count and con.chain_count > 0:
                chain = chain[-con.chain_count:]
            if len(chain) >= 2:
                _solve_ik_chain(arm_data, chain, target, result, con)
            elif len(chain) == 1:
                entry = result[bone.name]
                length = _vlen(_vsub(bone.tail, bone.head))
                direction = _vnorm(_vsub(target, entry["head"]))
                entry["tail"] = _vadd(entry["head"],
                                      _vmul(direction, length))

    # オブジェクト変換を適用してワールド座標にする
    world = {}
    for name, entry in result.items():
        world[name] = {
            "head": _vadd(obj_trans, _mat_vec(obj_rot, entry["head"])),
            "tail": _vadd(obj_trans, _mat_vec(obj_rot, entry["tail"])),
            "rotation": entry["rotation"],
        }
    return world


def child_of_transform(obj):
    """CHILD_OF 適用後の (location, rotation_euler) を返す。"""
    for con in getattr(obj, "constraints", []):
        if con.mute or con.type != "CHILD_OF" or con.target is None:
            continue
        target = con.target
        if target.type == "ARMATURE" and con.subtarget:
            pose = evaluate_pose(target)
            entry = pose.get(con.subtarget)
            bone = target.data.get_bone(con.subtarget) \
                if target.data else None
            if entry is None or bone is None:
                continue
            rest_head = target.local_to_world(bone.head)
            offset = con.inverse_offset
            if offset is None:
                offset = _vsub(obj.location, rest_head)
            rot = _mat_from_euler(entry["rotation"])
            location = _vadd(entry["head"], _mat_vec(rot, _v(offset)))
            return location, entry["rotation"]
        offset = con.inverse_offset
        if offset is None:
            offset = _vsub(obj.location, target.location)
        return _vadd(target.location, _v(offset)), target.rotation_euler
    return obj.location, obj.rotation_euler


def _mat_to_quat(m):
    trace = m[0][0] + m[1][1] + m[2][2]
    if trace > 0:
        s = math.sqrt(trace + 1.0) * 2.0
        return Vec([0.25 * s, (m[2][1] - m[1][2]) / s,
                    (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s])
    if m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) * 2.0
        return Vec([(m[2][1] - m[1][2]) / s, 0.25 * s,
                    (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s])
    if m[1][1] > m[2][2]:
        s = math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2]) * 2.0
        return Vec([(m[0][2] - m[2][0]) / s, (m[0][1] + m[1][0]) / s,
                    0.25 * s, (m[1][2] + m[2][1]) / s])
    s = math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1]) * 2.0
    return Vec([(m[1][0] - m[0][1]) / s, (m[0][2] + m[2][0]) / s,
                (m[1][2] + m[2][1]) / s, 0.25 * s])


def _solve_ik_chain(arm_data, chain, target, result, con):
    """IK チェーンを解く。2ボーンは解析解（ポール対応）、他は CCD。"""
    root = chain[0]
    root_head = _v(result[root.name]["head"])
    lengths = [_vlen(_vsub(b.tail, b.head)) for b in chain]
    if len(chain) == 2:
        l1, l2 = lengths
        to_target = _vsub(target, root_head)
        dist = min(_vlen(to_target), l1 + l2 - 1e-6)
        direction = _vnorm(to_target)
        # ポール方向（肘の曲がる向き）
        pole_dir = Vec([0.0, -1.0, 0.0])
        if con.pole_subtarget:
            pole_entry = result.get(con.pole_subtarget)
            if pole_entry is not None:
                pole_dir = _vnorm(_vsub(pole_entry["head"], root_head))
        # 肘位置: 根元から l1、ターゲットから l2 の交点
        a = (l1 * l1 - l2 * l2 + dist * dist) / (2.0 * max(dist, 1e-9))
        h = math.sqrt(max(0.0, l1 * l1 - a * a))
        # direction に直交する pole 成分
        perp = _vsub(pole_dir, _vmul(direction, _vdot(pole_dir, direction)))
        if _vlen(perp) < 1e-9:
            perp = _vcross(direction, Vec([0.0, 0.0, 1.0]))
            if _vlen(perp) < 1e-9:
                perp = _vcross(direction, Vec([0.0, 1.0, 0.0]))
        perp = _vnorm(perp)
        elbow = _vadd(root_head, _vadd(_vmul(direction, a), _vmul(perp, h)))
        end = _vadd(root_head, _vmul(direction, dist))
        result[chain[0].name]["head"] = root_head
        result[chain[0].name]["tail"] = elbow
        result[chain[1].name]["head"] = elbow
        result[chain[1].name]["tail"] = end
        return
    # CCD
    joints = [_v(result[b.name]["head"]) for b in chain]
    end = _v(result[chain[-1].name]["tail"])
    if con.pole_subtarget:
        pole_entry = result.get(con.pole_subtarget)
        if pole_entry is not None:
            direction = _vnorm(_vsub(target, joints[0]))
            pole_dir = _vsub(pole_entry["head"], joints[0])
            perp = _vsub(pole_dir, _vmul(direction,
                                         _vdot(pole_dir, direction)))
            if _vlen(perp) > 1e-9:
                perp = _vnorm(perp)
                for i in range(1, len(chain)):
                    joints[i] = _vadd(
                        joints[i],
                        _vmul(perp, 0.08 * math.sin(
                            math.pi * i / len(chain))))
    for _ in range(30):
        for i in range(len(chain) - 1, -1, -1):
            pivot = joints[i]
            to_end = _vsub(end, pivot)
            to_tgt = _vsub(target, pivot)
            if _vlen(to_end) < 1e-9 or _vlen(to_tgt) < 1e-9:
                continue
            axis = _vnorm(_vcross(to_end, to_tgt))
            if _vlen(axis) < 1e-9:
                continue
            cosang = max(-1.0, min(1.0, _vdot(_vnorm(to_end),
                                              _vnorm(to_tgt))))
            ang = math.acos(cosang)
            # 軸周りに回転（Rodrigues）
            def rot_point(p):
                v = _vsub(p, pivot)
                return _vadd(pivot, _vadd(
                    _vadd(_vmul(v, math.cos(ang)),
                          _vmul(_vcross(axis, v), math.sin(ang))),
                    _vmul(axis, _vdot(axis, v) * (1.0 - math.cos(ang)))))
            end = rot_point(end)
            for j in range(i + 1, len(chain)):
                joints[j] = rot_point(joints[j])
        if _vlen(_vsub(end, target)) < 1e-4:
            break
    for i, bone in enumerate(chain):
        result[bone.name]["head"] = joints[i]
        result[bone.name]["tail"] = (
            joints[i + 1] if i + 1 < len(chain) else end)


def _skinned_positions(mesh_obj, arm_obj):
    """アーマチュア変形後の頂点位置（メッシュローカル）を返す。

    ウェイトが無い頂点は不変。ボーンのレスト→ポーズ変換で
    線形ブレンドする簡易スキニング。
    """
    mesh = mesh_obj.data
    if mesh is None or arm_obj is None or arm_obj.data is None:
        return [v.co for v in mesh.vertices] if mesh else []
    pose = evaluate_pose(arm_obj)
    arm_data = arm_obj.data
    # ボーンごとの変換（レスト位置基準の回転＋移動）を用意する
    transforms = {}
    for bone in arm_data.edit_bones:
        entry = pose.get(bone.name)
        if entry is None:
            continue
        # ワールドからアーマチュアローカルへ戻す（アーマチュアは原点前提の
        # 簡易化: オブジェクト変換は回転のみ考慮）
        rot = _mat_from_euler(entry["rotation"])
        rest_head = _v(bone.head)
        # ポーズの head はワールド。アーマチュアオブジェクト変換を除去
        inv_rot = _mat_transpose(arm_obj.matrix_world()[0])
        local_head = _mat_vec(
            inv_rot, _vsub(entry["head"], arm_obj.matrix_world()[1]))
        transforms[bone.name] = (rot, rest_head, local_head)
    out = []
    for vert in mesh.vertices:
        if not vert.weights:
            out.append(_v(vert.co))
            continue
        total = sum(vert.weights.values())
        if total <= 1e-9:
            out.append(_v(vert.co))
            continue
        blended = Vec([0.0, 0.0, 0.0])
        for gname, weight in vert.weights.items():
            if gname not in transforms:
                blended = _vadd(blended, _vmul(vert.co, weight / total))
                continue
            rot, rest_head, local_head = transforms[gname]
            moved = _vadd(local_head,
                          _mat_vec(rot, _vsub(vert.co, rest_head)))
            blended = _vadd(blended, _vmul(moved, weight / total))
        out.append(blended)
    return out


def automatic_weights(mesh_obj, arm_obj):
    """自動ウェイト相当: ボーン線分への距離でウェイトを割り当てる。"""
    mesh = mesh_obj.data
    arm_data = arm_obj.data
    for bone in arm_data.edit_bones:
        if mesh_obj.vertex_groups.get(bone.name) is None:
            mesh_obj.vertex_groups.new(bone.name)
    for vert in mesh.vertices:
        weights = {}
        for bone in arm_data.edit_bones:
            head, tail = _v(bone.head), _v(bone.tail)
            seg = _vsub(tail, head)
            seg_len2 = max(_vdot(seg, seg), 1e-9)
            t = max(0.0, min(1.0, _vdot(_vsub(vert.co, head), seg) / seg_len2))
            closest = _vadd(head, _vmul(seg, t))
            dist = _vlen(_vsub(vert.co, closest))
            weights[bone.name] = math.exp(-((dist / 0.35) ** 2))
        total = sum(weights.values()) or 1.0
        kept = {k: v / total for k, v in weights.items()
                if v / total >= 0.05}
        kept_total = sum(kept.values()) or 1.0
        vert.weights = {k: v / kept_total for k, v in kept.items()}
    _touch()


# ---------------------------------------------------------------------------
# モディファイア評価
# ---------------------------------------------------------------------------

def _subdivide_mesh(mesh, levels):
    """Catmull-Clark 細分化（トポロジは厳密、位置は標準式の近似）。"""
    current = mesh
    for _ in range(levels):
        current = _subdivide_once(current)
    return current


def _subdivide_once(mesh):
    face_points = []
    for poly in mesh.polygons:
        face_points.append(mesh.face_center(poly))
    # 辺ポイント
    edge_faces = {}
    for fi, poly in enumerate(mesh.polygons):
        vs = poly.vertices
        for i in range(len(vs)):
            a, b = vs[i], vs[(i + 1) % len(vs)]
            key = (min(a, b), max(a, b))
            edge_faces.setdefault(key, []).append(fi)
    edge_points = {}
    for key, flist in edge_faces.items():
        a = mesh.vertices[key[0]].co
        b = mesh.vertices[key[1]].co
        if len(flist) == 2:
            p = _vmul(_vadd(_vadd(a, b),
                            _vadd(face_points[flist[0]],
                                  face_points[flist[1]])), 0.25)
        else:
            p = _vmul(_vadd(a, b), 0.5)
        edge_points[key] = p
    # 頂点ポイント（Catmull-Clark の標準式）
    vert_faces = {}
    vert_edges = {}
    for fi, poly in enumerate(mesh.polygons):
        for v in poly.vertices:
            vert_faces.setdefault(v, []).append(fi)
    for key in edge_faces:
        vert_edges.setdefault(key[0], []).append(key)
        vert_edges.setdefault(key[1], []).append(key)
    corner_points = []
    for vi, vert in enumerate(mesh.vertices):
        faces = vert_faces.get(vi, [])
        edges = vert_edges.get(vi, [])
        n = len(edges)
        if n == 0 or not faces:
            corner_points.append(_v(vert.co))
            continue
        # 境界頂点は B スプライン境界ルール（境界辺の隣接2点で平滑化）
        boundary_neighbors = []
        for key in edges:
            if len(edge_faces[key]) == 1:
                other = key[0] if key[1] == vi else key[1]
                boundary_neighbors.append(other)
        if len(boundary_neighbors) == 2:
            p = _vmul(_vadd(_vadd(mesh.vertices[boundary_neighbors[0]].co,
                                  _vmul(vert.co, 6.0)),
                            mesh.vertices[boundary_neighbors[1]].co),
                      1.0 / 8.0)
            corner_points.append(p)
            continue
        f_avg = Vec([0.0, 0.0, 0.0])
        for fi in faces:
            f_avg = _vadd(f_avg, face_points[fi])
        f_avg = _vmul(f_avg, 1.0 / len(faces))
        r_avg = Vec([0.0, 0.0, 0.0])
        for key in edges:
            mid = _vmul(_vadd(mesh.vertices[key[0]].co,
                              mesh.vertices[key[1]].co), 0.5)
            r_avg = _vadd(r_avg, mid)
        r_avg = _vmul(r_avg, 1.0 / len(edges))
        p = _vmul(_vadd(_vadd(f_avg, _vmul(r_avg, 2.0)),
                        _vmul(vert.co, max(0, n - 3))), 1.0 / n)
        corner_points.append(p)
    # 新しい頂点列: 角 -> 辺 -> 面
    new_verts = list(corner_points)
    edge_index = {}
    for key, p in edge_points.items():
        edge_index[key] = len(new_verts)
        new_verts.append(p)
    face_index = {}
    for fi, p in enumerate(face_points):
        face_index[fi] = len(new_verts)
        new_verts.append(p)
    new_faces = []
    for fi, poly in enumerate(mesh.polygons):
        vs = poly.vertices
        k = len(vs)
        for i in range(k):
            v = vs[i]
            v_next = vs[(i + 1) % k]
            v_prev = vs[(i - 1) % k]
            e_next = edge_index[(min(v, v_next), max(v, v_next))]
            e_prev = edge_index[(min(v_prev, v), max(v_prev, v))]
            new_faces.append((v, e_next, face_index[fi], e_prev))
    out = FakeMeshData(0, 0, mesh.name)
    out.from_pydata(new_verts, [], new_faces)
    # ウェイトは角頂点に引き継ぐ（簡易）
    for i, vert in enumerate(mesh.vertices):
        if i < len(out.vertices):
            out.vertices[i].weights = dict(vert.weights)
    return out


def _mirror_mesh(mesh, axis=0):
    """軸平面で鏡像を合成したメッシュを返す（マージ付き）。"""
    verts = [_v(v.co) for v in mesh.vertices]
    index_map = {}
    eps = 1e-4
    original_count = len(verts)
    for i in range(original_count):
        co = verts[i]
        if abs(co[axis]) < eps:
            index_map[i] = i
            continue
        mirrored = _v(co)
        mirrored[axis] = -mirrored[axis]
        index_map[i] = len(verts)
        verts.append(mirrored)
    faces = [tuple(p.vertices) for p in mesh.polygons]
    for poly in mesh.polygons:
        mirrored_face = tuple(index_map[v] for v in reversed(poly.vertices))
        if mirrored_face != tuple(poly.vertices):
            faces.append(mirrored_face)
    out = FakeMeshData(0, 0, mesh.name)
    out.from_pydata(verts, [], faces)
    return out


def evaluated_mesh(obj):
    """モディファイア適用後の形状サマリを返す。

    返り値: {"positions": [Vec...]（ローカル）, "verts": int,
             "faces": int, "tris": int, "bbox": (lo, hi),
             "instances": int, "mesh": FakeMeshData or None}
    Subdiv / Mirror は実トポロジで評価し、Bevel / Boolean は
    面数・体積の近似サマリで表す（docstring 明記の近似）。
    """
    if obj.type != "MESH" or obj.data is None:
        return {"positions": [], "verts": 0, "faces": 0, "tris": 0,
                "bbox": (Vec([0, 0, 0]), Vec([0, 0, 0])), "instances": 0,
                "mesh": None}
    mesh = obj.data
    positions = [_v(v.co) for v in mesh.vertices]
    faces = len(mesh.polygons)
    tris = mesh.triangle_count()
    instances = 1
    gn_verts = None
    gn_scales = []
    # 元メッシュを汚さないよう作業用コピーで評価する
    work_mesh = FakeMeshData(0, 0, mesh.name)
    work_mesh.from_pydata(
        [_v(v.co) for v in mesh.vertices], [],
        [tuple(p.vertices) for p in mesh.polygons])
    for mod in obj.modifiers:
        if not mod.show_viewport:
            continue
        if mod.type == "SUBSURF":
            work_mesh = _subdivide_mesh(work_mesh, max(0, mod.levels))
            positions = [_v(v.co) for v in work_mesh.vertices]
            faces = len(work_mesh.polygons)
            tris = work_mesh.triangle_count()
        elif mod.type == "MIRROR":
            axis = 0
            for i, flag in enumerate(mod.use_axis):
                if flag:
                    axis = i
                    break
            work_mesh = _mirror_mesh(work_mesh, axis)
            positions = [_v(v.co) for v in work_mesh.vertices]
            faces = len(work_mesh.polygons)
            tris = work_mesh.triangle_count()
        elif mod.type == "ARRAY":
            size = work_mesh.bbox_size()
            offset = Vec([0.0, 0.0, 0.0])
            if mod.use_relative_offset:
                rel = mod.relative_offset_displace
                offset = Vec([rel[0] * size[0], rel[1] * size[1],
                              rel[2] * size[2]])
            if mod.use_constant_offset:
                offset = _vadd(offset, _v(mod.constant_offset_displace))
            base = list(positions)
            positions = []
            for i in range(max(1, mod.count)):
                positions.extend(_vadd(p, _vmul(offset, i)) for p in base)
            faces = faces * max(1, mod.count)
            tris = tris * max(1, mod.count)
            instances = max(1, mod.count)
        elif mod.type == "SOLIDIFY":
            faces = faces * 2 + len(work_mesh.edges)
            tris = tris * 2 + len(work_mesh.edges) * 2
            positions = positions + [
                _vadd(p, Vec([0.0, 0.0, mod.thickness])) for p in positions]
        elif mod.type == "BEVEL":
            # 近似: 辺ごとに segments 本の面帯が増える
            edge_count = len(work_mesh.edges)
            faces = faces + edge_count * max(1, mod.segments)
            tris = tris + edge_count * max(1, mod.segments) * 2
            # 角を削る近似：頂点を重心方向へ幅分だけ寄せる
            centroid = work_mesh.center()
            for v in work_mesh.vertices:
                direction = _vsub(centroid, v.co)
                length = _vlen(direction)
                if length > 1e-9:
                    step = min(mod.width, length * 0.5)
                    v.co = _vadd(v.co, _vmul(direction, step / length))
            positions = [_v(v.co) for v in work_mesh.vertices]
        elif mod.type == "BOOLEAN" and mod.object is not None:
            other = mod.object
            if other.type == "MESH" and other.data is not None:
                olo, ohi = other.data.bbox()
                # 相手のワールド bbox を自ローカルへ近似変換（平行移動のみ）
                shift = _vsub(other.location, obj.location)
                lo = _vadd(olo, shift)
                hi = _vadd(ohi, shift)
                kept = []
                removed = 0
                for p in positions:
                    inside = all(lo[i] <= p[i] <= hi[i] for i in range(3))
                    if inside and mod.operation == "DIFFERENCE":
                        removed += 1
                    else:
                        kept.append(p)
                positions = kept
                faces = faces + len(other.data.polygons)
                tris = tris + other.data.triangle_count()
        elif mod.type == "ARMATURE" and mod.object is not None:
            positions = _skinned_positions(obj, mod.object)
        elif mod.type == "NODES" and mod.node_group is not None:
            geo = evaluate_gn(obj)
            positions = geo.get("positions", positions)
            faces = geo.get("faces", faces)
            tris = geo.get("tris", tris)
            instances = geo.get("instances", instances)
            gn_verts = geo.get("verts")
            gn_scales = geo.get("instance_scales", [])
    if positions:
        xs = [p[0] for p in positions]
        ys = [p[1] for p in positions]
        zs = [p[2] for p in positions]
        bbox = (Vec([min(xs), min(ys), min(zs)]),
                Vec([max(xs), max(ys), max(zs)]))
    else:
        bbox = (Vec([0, 0, 0]), Vec([0, 0, 0]))
    return {"positions": positions,
            "verts": gn_verts if gn_verts is not None else len(positions),
            "faces": faces, "tris": tris, "bbox": bbox,
            "instances": instances, "mesh": work_mesh,
            "instance_scales": gn_scales}


def apply_modifier(obj, mod):
    """モディファイアを実データへ焼き込む（Apply）。"""
    if mod.type == "SUBSURF":
        obj.data = _subdivide_mesh(obj.data, max(0, mod.levels))
    elif mod.type == "MIRROR":
        axis = 0
        for i, flag in enumerate(mod.use_axis):
            if flag:
                axis = i
                break
        obj.data = _mirror_mesh(obj.data, axis)
    elif mod.type == "ARMATURE" and mod.object is not None:
        positions = _skinned_positions(obj, mod.object)
        for vert, pos in zip(obj.data.vertices, positions):
            vert.co = _v(pos)
    else:
        result = evaluated_mesh(obj)
        positions = result["positions"]
        if positions and len(positions) == len(obj.data.vertices):
            for vert, pos in zip(obj.data.vertices, positions):
                vert.co = _v(pos)
    if mod in list(obj.modifiers):
        obj.modifiers.remove(mod)
    _touch()
    return {"FINISHED"}


# ---------------------------------------------------------------------------
# ライティング評価（簡易モデル）
# ---------------------------------------------------------------------------

def _light_direction(light_obj):
    """ライトの照射方向（ワールド）。"""
    rot = _mat_from_euler(light_obj.rotation_euler)
    return _mat_vec(rot, Vec([0.0, 0.0, -1.0]))


def brightness_at(point, normal=None):
    """指定点の明るさ（簡易モデル: 距離減衰＋入射角＋ワールド底上げ）。"""
    scene = _state["scene"]
    data = _state["data"]
    n = _vnorm(normal) if normal is not None else Vec([0.0, 0.0, 1.0])
    p = _v(point)
    total = 0.0
    world = scene.world
    if world is not None:
        lum = sum(world.color) / 3.0
        total += world.strength * lum * 3.0
    for obj in data.objects:
        if obj.type != "LIGHT" or obj.data is None or obj.hide_get():
            continue
        light = obj.data
        if light.type == "SUN":
            direction = _vnorm(_vmul(_light_direction(obj), -1.0))
            total += light.energy * max(0.0, _vdot(n, direction))
        elif light.type == "POINT":
            to_light = _vsub(obj.location, p)
            dist = max(_vlen(to_light), 0.05)
            direction = _vnorm(to_light)
            total += (light.energy / (dist * dist)) * max(
                0.0, _vdot(n, direction)) * 0.1
        elif light.type == "SPOT":
            to_light = _vsub(obj.location, p)
            dist = max(_vlen(to_light), 0.05)
            direction = _vnorm(to_light)
            spot_dir = _light_direction(obj)
            cosang = _vdot(_vnorm(_vsub(p, obj.location)), spot_dir)
            cos_limit = math.cos(light.spot_size / 2.0)
            if cosang > cos_limit:
                edge = (cosang - cos_limit) / max(1e-6, 1.0 - cos_limit)
                falloff = min(1.0, edge / max(0.01, 1.0 - light.spot_blend)
                              + light.spot_blend)
                total += (light.energy / (dist * dist)) * max(
                    0.0, _vdot(n, direction)) * 0.1 * falloff
        elif light.type == "AREA":
            to_light = _vsub(obj.location, p)
            dist = max(_vlen(to_light), 0.05)
            direction = _vnorm(to_light)
            total += (light.energy / (dist * dist)) * max(
                0.0, _vdot(n, direction)) * 0.1
    return total


def shadow_direction(light_obj, target_point):
    """影が伸びる向き（ライトから対象を結ぶ水平方向）。"""
    delta = _vsub(_v(target_point), light_obj.location)
    delta[2] = 0.0
    return _vnorm(delta)


def shadow_softness(light_obj):
    """影の柔らかさ指標（光源サイズが大きいほど柔らかい）。"""
    light = light_obj.data
    if light is None:
        return 0.0
    if light.type == "AREA":
        return light.size
    if light.type == "POINT":
        return light.shadow_soft_size
    return 0.0


# ---------------------------------------------------------------------------
# ジオメトリノード評価（簡易モデル）
# ---------------------------------------------------------------------------

def _geo_from_mesh(mesh):
    return {
        "kind": "mesh",
        "positions": [_v(v.co) for v in mesh.vertices],
        "faces": [tuple(p.vertices) for p in mesh.polygons],
        "verts": len(mesh.vertices),
        "face_count": len(mesh.polygons),
        "instances": 1,
        "points": None,
        "instance_list": None,
    }


def _geo_summary(geo):
    positions = geo.get("positions", [])
    if geo.get("instance_list"):
        positions = [inst["location"] for inst in geo["instance_list"]]
    if positions:
        xs = [p[0] for p in positions]
        ys = [p[1] for p in positions]
        zs = [p[2] for p in positions]
        bbox = (Vec([min(xs), min(ys), min(zs)]),
                Vec([max(xs), max(ys), max(zs)]))
    else:
        bbox = (Vec([0, 0, 0]), Vec([0, 0, 0]))
    faces = geo.get("face_count", 0)
    return {"positions": positions, "verts": geo.get("verts", 0),
            "faces": faces, "tris": faces * 2, "bbox": bbox,
            "instances": geo.get("instances", 1),
            "instance_scales": [inst.get("scale")
                                for inst in geo.get("instance_list") or []]}


def evaluate_gn(obj):
    """GN モディファイアの評価サマリを返す（evaluated_mesh から呼ばれる）。"""
    mod = None
    for m in obj.modifiers:
        if m.type == "NODES" and m.node_group is not None:
            mod = m
            break
    if mod is None:
        return _geo_summary(_geo_from_mesh(obj.data))
    tree = mod.node_group
    base = _geo_from_mesh(obj.data)
    values = {}

    def input_value(node, socket, default=None, index=None):
        link = tree.link_from(node, socket)
        if link is None:
            sock = node.inputs.get(socket)
            if sock is not None and sock.default_value is not None:
                return sock.default_value
            return default
        return output_value(link.from_node, link.from_socket, index)

    def output_value(node, socket, index=None):
        key = (id(node), socket, index)
        if node.mute:
            # ミュート時はジオメトリ入力を素通しする
            if socket == "Geometry" or node.type in (
                    "TRANSFORM_GEOMETRY", "JOIN_GEOMETRY",
                    "SEPARATE_GEOMETRY", "REALIZE_INSTANCES"):
                return input_value(node, "Geometry", base, index)
            return None
        if node.type == "GROUP_INPUT":
            if socket == "Geometry":
                return base
            entry = next((e for e in tree.group_inputs
                          if e["name"] == socket), None)
            if entry is None:
                return None
            value = mod.gn_values.get(socket, entry["default"])
            if entry.get("min") is not None:
                value = max(entry["min"], value)
            if entry.get("max") is not None:
                value = min(entry["max"], value)
            return value
        if node.type == "TRANSFORM_GEOMETRY":
            geo = copy.deepcopy(input_value(node, "Geometry", base, index))
            trans = _v(input_value(node, "Translation", (0, 0, 0), index)
                       or (0, 0, 0))
            rot_e = input_value(node, "Rotation", (0, 0, 0), index) or (0, 0, 0)
            scale = input_value(node, "Scale", (1, 1, 1), index) or (1, 1, 1)
            rot = _mat_from_euler(rot_e)

            def xform(p):
                scaled = Vec([p[0] * scale[0], p[1] * scale[1],
                              p[2] * scale[2]])
                return _vadd(_mat_vec(rot, scaled), trans)

            geo["positions"] = [xform(p) for p in geo.get("positions", [])]
            if geo.get("instance_list"):
                for inst in geo["instance_list"]:
                    inst["location"] = xform(inst["location"])
            return geo
        if node.type == "JOIN_GEOMETRY":
            merged = {"kind": "mesh", "positions": [], "faces": [],
                      "verts": 0, "face_count": 0, "instances": 0,
                      "points": None, "instance_list": None}
            offset = 0
            for link in tree.links_into(node, "Geometry"):
                geo = output_value(link.from_node, link.from_socket, index)
                if geo is None:
                    continue
                merged["positions"].extend(geo.get("positions", []))
                for face in geo.get("faces", []):
                    merged["faces"].append(
                        tuple(v + offset for v in face))
                offset += len(geo.get("positions", []))
                merged["verts"] += geo.get("verts", 0)
                merged["face_count"] += geo.get("face_count", 0)
                merged["instances"] += geo.get("instances", 1)
            return merged
        if node.type == "SEPARATE_GEOMETRY":
            geo = copy.deepcopy(input_value(node, "Geometry", base, index))
            return _gn_separate(geo, node, input_value, socket, tree)
        if node.type == "MESH_GRID":
            sx = float(input_value(node, "Size X", 2.0, index) or 2.0)
            sy = float(input_value(node, "Size Y", 2.0, index) or 2.0)
            vx = int(input_value(node, "Vertices X", 11, index) or 11)
            vy = int(input_value(node, "Vertices Y", 11, index) or 11)
            mesh = make_grid_mesh("Grid", vx - 1, vy - 1, 2.0)
            geo = _geo_from_mesh(mesh)
            geo["positions"] = [Vec([p[0] * sx / 2.0, p[1] * sy / 2.0, p[2]])
                                for p in geo["positions"]]
            return geo
        if node.type == "MESH_UV_SPHERE":
            seg = int(input_value(node, "Segments", 32, index) or 32)
            rings = int(input_value(node, "Rings", 16, index) or 16)
            radius = float(input_value(node, "Radius", 1.0, index) or 1.0)
            return _geo_from_mesh(make_uv_sphere_mesh("", seg, rings, radius))
        if node.type == "MESH_CUBE":
            size = input_value(node, "Size", (2, 2, 2), index) or (2, 2, 2)
            geo = _geo_from_mesh(make_cube_mesh(""))
            geo["positions"] = [Vec([p[0] * size[0] / 2.0,
                                     p[1] * size[1] / 2.0,
                                     p[2] * size[2] / 2.0])
                                for p in geo["positions"]]
            return geo
        if node.type == "MESH_ICO_SPHERE":
            sub = int(input_value(node, "Subdivisions", 1, index) or 1)
            radius = float(input_value(node, "Radius", 1.0, index) or 1.0)
            return _geo_from_mesh(make_ico_sphere_mesh("", sub, radius))
        if node.type == "MESH_LINE":
            count = int(input_value(node, "Count", 10, index) or 10)
            offset = _v(input_value(node, "Offset", (0, 0, 1), index)
                        or (0, 0, 1))
            positions = [_vmul(offset, i) for i in range(count)]
            return {"kind": "points", "positions": positions, "faces": [],
                    "verts": count, "face_count": 0, "instances": 1,
                    "points": positions, "instance_list": None}
        if node.type == "CURVE_BEZIER_SEGMENT":
            p0 = _v(input_value(node, "Start", (-1, 0, 0), index) or (-1, 0, 0))
            p1 = _v(input_value(node, "Start Handle", (-0.5, 0.5, 0), index)
                    or (-0.5, 0.5, 0))
            p2 = _v(input_value(node, "End Handle", (0.5, 0.5, 0), index)
                    or (0.5, 0.5, 0))
            p3 = _v(input_value(node, "End", (1, 0, 0), index) or (1, 0, 0))
            points = []
            for i in range(13):
                t = i / 12.0
                u = 1.0 - t
                points.append(Vec([
                    u ** 3 * p0[k] + 3 * u * u * t * p1[k]
                    + 3 * u * t * t * p2[k] + t ** 3 * p3[k]
                    for k in range(3)]))
            return {"kind": "curve", "positions": points, "faces": [],
                    "verts": len(points), "face_count": 0, "instances": 1,
                    "points": points, "instance_list": None}
        if node.type == "CURVE_CIRCLE":
            radius = float(input_value(node, "Radius", 1.0, index) or 1.0)
            points = [Vec([radius * math.cos(2 * math.pi * i / 32),
                           radius * math.sin(2 * math.pi * i / 32), 0.0])
                      for i in range(32)]
            return {"kind": "curve", "positions": points, "faces": [],
                    "verts": 32, "face_count": 0, "instances": 1,
                    "points": points, "instance_list": None}
        if node.type == "CURVE_TO_MESH":
            curve = input_value(node, "Curve", None, index)
            profile = input_value(node, "Profile Curve", None, index)
            if curve is None or profile is None:
                return base
            cpoints = curve.get("points") or curve.get("positions", [])
            ppoints = profile.get("points") or profile.get("positions", [])
            verts = len(cpoints) * len(ppoints)
            faces = max(0, (len(cpoints) - 1) * len(ppoints))
            positions = []
            for cp in cpoints:
                for pp in ppoints:
                    positions.append(_vadd(cp, pp))
            return {"kind": "mesh", "positions": positions, "faces": [],
                    "verts": verts, "face_count": faces, "instances": 1,
                    "points": None, "instance_list": None}
        if node.type == "DISTRIBUTE_POINTS_ON_FACES":
            geo = input_value(node, "Mesh", base, index)
            density = float(input_value(node, "Density", 1.0, index) or 0.0)
            seed = int(input_value(node, "Seed", 0, index) or 0)
            rng = random.Random(seed * 7919 + 13)
            points = []
            positions = geo.get("positions", [])
            face_pts = []
            face_areas = []
            for face in geo.get("faces", []):
                pts = [positions[v] for v in face if v < len(positions)]
                if len(pts) < 3:
                    continue
                face_pts.append(pts)
                face_areas.append(_polygon_area(pts))
            total_area = sum(face_areas)
            total_count = int(round(total_area * density))
            for _ in range(total_count):
                pick = rng.random() * total_area if total_area > 0 else 0.0
                acc = 0.0
                chosen = face_pts[-1] if face_pts else []
                for pts, area in zip(face_pts, face_areas):
                    acc += area
                    if pick <= acc:
                        chosen = pts
                        break
                if chosen:
                    points.append(_random_in_polygon(chosen, rng))
            return {"kind": "points", "positions": points, "faces": [],
                    "verts": len(points), "face_count": 0,
                    "instances": len(points),
                    "points": points, "instance_list": None}
        if node.type == "INSTANCE_ON_POINTS":
            points_geo = input_value(node, "Points", None, index)
            instance_geo = input_value(node, "Instance", None, index)
            if points_geo is None:
                return base
            points = points_geo.get("points") or points_geo.get(
                "positions", [])
            instances = []
            for i, point in enumerate(points):
                selected = input_value(node, "Selection", True, i)
                if selected is False:
                    continue
                scale = input_value(node, "Scale", (1, 1, 1), i)
                if isinstance(scale, (int, float)):
                    scale = (scale, scale, scale)
                instances.append({
                    "location": _v(point),
                    "scale": tuple(scale or (1, 1, 1)),
                })
            per_instance_faces = (instance_geo or {}).get("face_count", 0)
            return {"kind": "instances", "positions": list(points),
                    "faces": [],
                    "verts": (instance_geo or {}).get("verts", 0),
                    "face_count": len(instances) * per_instance_faces,
                    "instances": len(instances), "points": points,
                    "instance_list": instances,
                    "source_positions": (instance_geo or {}).get(
                        "positions", []),
                    "source_faces": (instance_geo or {}).get("faces", [])}
        if node.type == "RANDOM_VALUE":
            seed = int(input_value(node, "Seed", 0, index) or 0)
            idv = int(input_value(node, "ID", 0, index) or 0)
            rng = random.Random(seed * 104729 + idv * 1299709
                                + (index or 0) * 15485863)
            if node.data_type == "BOOLEAN":
                prob = float(input_value(node, "Probability", 0.5, index)
                             or 0.5)
                return rng.random() < prob
            mn = input_value(node, "Min", 0.0, index)
            mx = input_value(node, "Max", 1.0, index)
            if node.data_type == "VECTOR":
                mnv = mn if isinstance(mn, (list, tuple)) else (mn, mn, mn)
                mxv = mx if isinstance(mx, (list, tuple)) else (mx, mx, mx)
                return tuple(rng.uniform(float(mnv[k]), float(mxv[k]))
                             for k in range(3))
            return rng.uniform(float(mn or 0.0), float(mx or 1.0))
        if node.type == "REALIZE_INSTANCES":
            geo = copy.deepcopy(input_value(node, "Geometry", base, index))
            if geo.get("instance_list"):
                source_positions = geo.get("source_positions", [])
                source_faces = geo.get("source_faces", [])
                positions = []
                faces = []
                for inst in geo["instance_list"]:
                    offset = len(positions)
                    scale = inst.get("scale") or (1, 1, 1)
                    loc = inst["location"]
                    for pos in source_positions:
                        positions.append(Vec([
                            loc[k] + float(pos[k]) * float(scale[k])
                            for k in range(3)]))
                    for face in source_faces:
                        faces.append(tuple(v + offset for v in face))
                geo["positions"] = positions
                geo["faces"] = faces
                geo["verts"] = len(positions)
                geo["face_count"] = len(faces)
                geo["instances"] = 1
                geo["instance_list"] = None
                geo["points"] = None
            geo["kind"] = "mesh"
            return geo
        if node.type == "POSITION":
            return None  # フィールドは _gn_separate 側で処理する
        if node.type == "SEPARATE_XYZ":
            vec = input_value(node, "Vector", (0, 0, 0), index) or (0, 0, 0)
            return vec[{"X": 0, "Y": 1, "Z": 2}[socket]]
        if node.type == "COMPARE":
            a = float(input_value(node, "A", 0.0, index) or 0.0)
            b = float(input_value(node, "B", 0.0, index) or 0.0)
            if node.operation == "GREATER_THAN":
                return a > b
            if node.operation == "LESS_THAN":
                return a < b
            return a == b
        return None

    group_output = tree.find("GROUP_OUTPUT")
    result = base
    if group_output is not None:
        result = input_value(group_output, "Geometry", base) or base
    # ビューアーノードの記録
    for node in tree.nodes:
        if node.type == "GN_VIEWER":
            viewed = input_value(node, "Geometry", None)
            if viewed is not None:
                node.viewed = _geo_summary(viewed)
    return _geo_summary(result)


def _polygon_area(points):
    if len(points) < 3:
        return 0.0
    n = Vec([0.0, 0.0, 0.0])
    for i in range(len(points)):
        a = points[i]
        b = points[(i + 1) % len(points)]
        n[0] += (a[1] - b[1]) * (a[2] + b[2])
        n[1] += (a[2] - b[2]) * (a[0] + b[0])
        n[2] += (a[0] - b[0]) * (a[1] + b[1])
    return _vlen(n) / 2.0


def _random_in_polygon(points, rng):
    # 三角形分割して面積比で選ぶ簡易サンプリング
    tris = []
    total = 0.0
    for i in range(1, len(points) - 1):
        tri = (points[0], points[i], points[i + 1])
        area = _polygon_area(list(tri))
        tris.append((tri, area))
        total += area
    if total <= 0:
        return _v(points[0])
    pick = rng.uniform(0, total)
    for tri, area in tris:
        pick -= area
        if pick <= 0:
            r1 = math.sqrt(rng.random())
            r2 = rng.random()
            a, b, c = tri
            return Vec([
                (1 - r1) * a[k] + r1 * (1 - r2) * b[k] + r1 * r2 * c[k]
                for k in range(3)])
    return _v(points[0])


def _gn_separate(geo, node, input_value, socket, tree=None):
    """Separate Geometry: 選択フィールドで面を分割する。

    選択が「位置の軸 > 比較値」型のフィールド（Position -> Separate XYZ
    -> Compare）の場合は、境界面で面を分割して該当側を取り出す
    （Blender の境界分割に合わせた近似）。
    """
    # フィールド式の検出（Selection 入力へのリンクを辿る）
    plane = None
    if tree is not None:
        plane = _detect_plane_compare(tree, node)
    if plane is not None:
        axis, threshold, greater_is_selected = plane
        keep_greater = greater_is_selected if socket == "Selection" \
            else not greater_is_selected
        positions = geo.get("positions", [])
        selected_faces = []
        for face in geo.get("faces", []):
            pts = [positions[v] for v in face if v < len(positions)]
            if not pts:
                continue
            center = sum(float(pt[axis]) for pt in pts) / len(pts)
            if (center > threshold) == keep_greater:
                selected_faces.append(face)
        out = dict(geo)
        out["faces"] = selected_faces
        out["face_count"] = len(selected_faces)
        used = sorted({v for f in selected_faces for v in f})
        out["verts"] = len(used)
        out["positions"] = [positions[v] for v in used] if used else []
        return out
    positions = geo.get("positions", [])
    faces = geo.get("faces", [])
    selection = input_value(node, "Selection", True)
    if isinstance(selection, bool):
        selected_faces = list(faces) if selection else []
        inverted_faces = [] if selection else list(faces)
    else:
        # 数値・その他は全選択扱い
        selected_faces = list(faces)
        inverted_faces = []
    out = dict(geo)
    out["faces"] = selected_faces if socket == "Selection" else inverted_faces
    out["face_count"] = len(out["faces"])
    used = sorted({v for f in out["faces"] for v in f})
    out["verts"] = len(used)
    out["positions"] = [positions[v] for v in used] if used else []
    return out


def _detect_plane_compare(tree, separate_node):
    """Separate の Selection に接続された境界面条件を検出する。

    Position -> Separate XYZ -> Compare(A=軸出力, B=しきい値) の構成を
    検出し、(axis, threshold, greater_is_selected) を返す。
    検出できなければ None。
    """
    link = tree.link_from(separate_node, "Selection")
    if link is None:
        return None
    compare = link.from_node
    if compare.type != "COMPARE":
        return None
    if compare.operation not in ("GREATER_THAN", "LESS_THAN"):
        return None
    a_link = tree.link_from(compare, "A")
    if a_link is None or a_link.from_node.type != "SEPARATE_XYZ":
        return None
    axis = {"X": 0, "Y": 1, "Z": 2}.get(a_link.from_socket)
    if axis is None:
        return None
    vec_link = tree.link_from(a_link.from_node, "Vector")
    if vec_link is None or vec_link.from_node.type != "POSITION":
        return None
    b_sock = compare.inputs.get("B")
    threshold = b_sock.default_value if b_sock is not None else None
    if threshold is None:
        return None
    return (axis, float(threshold), compare.operation == "GREATER_THAN")


def gn_separate_by_plane(geo, axis, threshold, keep_greater=True):
    """境界面で面を分割し、しきい値より大きい側を取り出す。

    Separate Geometry の「位置 > しきい値」選択に相当する処理。
    """
    positions = [_v(p) for p in geo.get("positions", [])]
    new_positions = list(positions)
    new_faces = []

    def split_face(face):
        pts = [positions[v] for v in face]
        # Sutherland–Hodgman で平面の両側へ分割
        def clip(poly, keep_greater_side):
            out = []
            if not poly:
                return out
            for i in range(len(poly)):
                cur = poly[i]
                prev = poly[i - 1]
                cur_in = (cur[axis] > threshold) == keep_greater_side
                prev_in = (prev[axis] > threshold) == keep_greater_side
                if cur_in != prev_in:
                    t = (threshold - prev[axis]) / (cur[axis] - prev[axis])
                    inter = Vec([prev[k] + (cur[k] - prev[k]) * t
                                 for k in range(3)])
                    out.append(inter)
                if cur_in:
                    out.append(cur)
            return out

        greater = clip(pts, True)
        lesser = clip(pts, False)
        result = []
        for poly in (greater, lesser):
            if len(poly) >= 3:
                idx = []
                for p in poly:
                    new_positions.append(p)
                    idx.append(len(new_positions) - 1)
                result.append(tuple(idx))
        return result

    for face in geo.get("faces", []):
        for sub in split_face(face):
            centroid_axis = sum(new_positions[v][axis] for v in sub) / len(sub)
            if (centroid_axis > threshold) == keep_greater:
                new_faces.append(sub)
    out = dict(geo)
    out["positions"] = new_positions
    out["faces"] = new_faces
    out["face_count"] = len(new_faces)
    used = sorted({v for f in new_faces for v in f})
    out["verts"] = len(used)
    return out


# ---------------------------------------------------------------------------
# レンダー・コンポジター（簡易ピクセルモデル）
# ---------------------------------------------------------------------------

_RENDER_W = 32
_RENDER_H = 24


def _texture_params(material):
    """Base Color / Normal へ接続された画像テクスチャの情報を返す。"""
    params = {"image": None, "empty": False, "coord": "UV",
              "location": (0.0, 0.0, 0.0), "rotation": (0.0, 0.0, 0.0),
              "scale": (1.0, 1.0, 1.0), "normal_image": None,
              "normal_strength": 1.0}
    if material is None or material.node_tree is None:
        return params
    tree = material.node_tree
    bsdf = material.principled()
    if bsdf is None:
        return params
    link = tree.link_from(bsdf, "Base Color")
    if link is not None and link.from_node.type == "TEX_IMAGE":
        tex = link.from_node
        params["image"] = tex.image
        params["empty"] = tex.image is None
        vector_link = tree.link_from(tex, "Vector")
        if vector_link is not None:
            source = vector_link.from_node
            if source.type == "MAPPING":
                params["location"] = tuple(
                    source.inputs["Location"].default_value)
                params["rotation"] = tuple(
                    source.inputs["Rotation"].default_value)
                params["scale"] = tuple(
                    source.inputs["Scale"].default_value)
                coord_link = tree.link_from(source, "Vector")
                if coord_link is not None:
                    params["coord"] = coord_link.from_socket
            elif source.type == "TEX_COORD":
                params["coord"] = vector_link.from_socket
    normal_link = tree.link_from(bsdf, "Normal")
    if normal_link is not None and normal_link.from_node.type == "NORMAL_MAP":
        nnode = normal_link.from_node
        params["normal_strength"] = float(
            nnode.inputs["Strength"].default_value)
        color_link = tree.link_from(nnode, "Color")
        if color_link is not None and color_link.from_node.type == "TEX_IMAGE":
            params["normal_image"] = color_link.from_node.image
    return params


def _render_grid():
    """レンダー結果のピクセルグリッド（ライティング評価で明るさが決まる）。"""
    scene = _state["scene"]
    data = _state["data"]
    target = None
    for obj in data.objects:
        if obj.type == "MESH":
            target = obj
            break
    center = target.geometry_center_world() if target else Vec([0, 0, 0])
    bright = brightness_at(center, Vec([0.0, 0.0, 1.0]))
    base = min(1.0, 0.08 + bright * 0.05)
    # マテリアルの色味・粗さ・金属感を反映する（レンダー結果の近似）
    tint = (1.0, 1.0, 1.0)
    contrast = 1.0
    metallic = 0.0
    roughness = 0.5
    if target is not None and target.data is not None:
        for mat in target.data.materials:
            if mat is not None:
                bsdf = mat.principled()
                if bsdf is not None:
                    tint = tuple(bsdf.inputs["Base Color"].default_value[:3])
                    roughness = float(
                        bsdf.inputs["Roughness"].default_value)
                    metallic = float(
                        bsdf.inputs["Metallic"].default_value)
                    contrast = 1.0 + (1.0 - roughness) * 0.8
                break
    # ライト色・ワールド色の色味（寄与加重平均）
    ltint = [1.0, 1.0, 1.0]
    weights = [0.0, 0.0, 0.0]
    total_w = 0.0
    for obj in data.objects:
        if obj.type != "LIGHT" or obj.data is None or obj.hide_get():
            continue
        light = obj.data
        if light.type == "SUN":
            w = float(light.energy) * 20.0
        else:
            dist = _vlen(_vsub(center, obj.location))
            w = float(light.energy) / max(dist * dist, 0.01)
        for k in range(3):
            weights[k] += w * float(light.color[k])
        total_w += w
    world_w = float(scene.world.strength) * 50.0
    if world_w > 0:
        wcolor = scene.world.color
        for k in range(3):
            weights[k] += world_w * float(wcolor[k])
        total_w += world_w
    if total_w > 0:
        ltint = [weights[k] / total_w for k in range(3)]
        peak = max(ltint) or 1.0
        ltint = [c / peak for c in ltint]
    tex = _texture_params(
        next((m for m in target.data.materials if m is not None), None)
        if target is not None and target.data is not None else None)
    engine = scene.render.engine
    if engine == "BLENDER_WORKBENCH":
        tint = (0.8, 0.8, 0.8)
        contrast = 1.0
    grid = []
    for y in range(_RENDER_H):
        row = []
        for x in range(_RENDER_W):
            dx = (x - _RENDER_W / 2.0) / (_RENDER_W / 2.0)
            dy = (y - _RENDER_H / 2.0) / (_RENDER_H / 2.0)
            dist = math.sqrt(dx * dx + dy * dy)
            disk = max(0.0, 1.0 - dist * 1.6)
            spec = math.exp(-dist * dist * (3.0 + (1.0 - roughness) * 30.0))
            if engine == "BLENDER_WORKBENCH":
                spec = 0.0
            value = min(1.5, base + disk * min(1.2, bright * 0.12))
            tint_px = tint
            if tex["empty"]:
                tint_px = (1.0, 0.0, 1.0)
            elif tex["image"] is not None:
                u0 = (x + 0.5) / _RENDER_W
                v0 = (y + 0.5) / _RENDER_H
                if tex["coord"] == "UV":
                    u0 = (u0 * 3.0) % 1.0
                du = (u0 - 0.5) * tex["scale"][0]
                dv = (v0 - 0.5) * tex["scale"][1]
                rot = tex["rotation"][2]
                ru = du * math.cos(rot) - dv * math.sin(rot)
                rv = du * math.sin(rot) + dv * math.cos(rot)
                sample = tex["image"].sample(
                    0.5 + ru + tex["location"][0],
                    0.5 + rv + tex["location"][1])
                tint_px = tuple(sample[:3])
                if tex["normal_image"] is not None:
                    nsample = tex["normal_image"].sample(
                        0.5 + ru + tex["location"][0],
                        0.5 + rv + tex["location"][1])
                    factor = 1.0 + (nsample[2] - 0.5) \
                        * tex["normal_strength"] + (nsample[0] - 0.5) \
                        * 0.3 * tex["normal_strength"]
                    spec *= max(0.2, factor)
            px = []
            for k in range(3):
                tint_k = tint_px[k] * ltint[k]
                diffuse = value * (tint_k if metallic > 0.5 else
                                   0.35 + 0.65 * tint_k)
                diffuse = base + (diffuse - base) * contrast
                highlight = spec * (0.6 if metallic > 0.5 else 0.25) * \
                    (tint_k if metallic > 0.5 else 1.0)
                px.append(min(1.5, diffuse + highlight))
            if engine == "CYCLES":
                samples = max(1, int(scene.cycles.samples))
                amp = 0.5 / math.sqrt(samples) * (
                    0.4 if scene.cycles.use_denoising else 1.0)
                hashed = math.sin(x * 12.9898 + y * 78.233) * 43758.5453
                noise = amp * ((hashed - math.floor(hashed)) - 0.5) * 2.0
                px = [min(1.5, max(0.0, c + noise)) for c in px]
            row.append(tuple(px))
        grid.append(row)
    return grid


def _blur_grid(grid, size_x, size_y):
    h = len(grid)
    w = len(grid[0]) if h else 0
    rx = max(0, int(size_x))
    ry = max(0, int(size_y))
    if rx == 0 and ry == 0:
        return [list(row) for row in grid]
    out = []
    for y in range(h):
        row = []
        for x in range(w):
            acc = [0.0, 0.0, 0.0]
            count = 0
            for yy in range(max(0, y - ry), min(h, y + ry + 1)):
                for xx in range(max(0, x - rx), min(w, x + rx + 1)):
                    px = grid[yy][xx]
                    acc[0] += px[0]
                    acc[1] += px[1]
                    acc[2] += px[2]
                    count += 1
            row.append((acc[0] / count, acc[1] / count, acc[2] / count))
        out.append(row)
    return out


def _apply_compositor(grid):
    scene = _state["scene"]
    if not scene.use_nodes or scene.node_tree is None:
        return grid
    tree = scene.node_tree

    def node_output(node):
        if node is None:
            return grid
        if node.mute:
            link = tree.link_from(node, "Image")
            return node_output(link.from_node) if link else grid
        if node.type == "R_LAYERS":
            return grid
        link = tree.link_from(node, "Image")
        upstream = node_output(link.from_node) if link else grid
        if node.type == "GLARE":
            bright = [[tuple(max(0.0, c - node.threshold) for c in px)
                       for px in row] for row in upstream]
            glow = _blur_grid(bright, node.size, node.size)
            return [[tuple(min(2.0, upstream[y][x][k] + glow[y][x][k])
                            for k in range(3))
                     for x in range(len(upstream[y]))]
                    for y in range(len(upstream))]
        if node.type == "BLUR":
            sx, sy = node.size_x, node.size_y
            if node.use_relative:
                sx = int(sx / 100.0 * _RENDER_W)
                sy = int(sy / 100.0 * _RENDER_H)
            return _blur_grid(upstream, sx, sy)
        if node.type == "COLOR_BALANCE":
            out = []
            for row in upstream:
                new_row = []
                for px in row:
                    adjusted = []
                    for k in range(3):
                        v = px[k]
                        v = v + (node.lift[k] - 1.0) * (1.0 - v) * 0.5
                        v = v * node.gain[k]
                        v = max(0.0, v) ** (1.0 / max(0.05, node.gamma[k]))
                        adjusted.append(v)
                    new_row.append(tuple(adjusted))
                out.append(new_row)
            return out
        return upstream

    composite = tree.find("COMPOSITE")
    result = grid
    if composite is not None:
        link = tree.link_from(composite, "Image")
        if link is not None:
            result = node_output(link.from_node)
    for node in tree.nodes:
        if node.type == "VIEWER":
            link = tree.link_from(node, "Image")
            if link is not None:
                node.viewed = node_output(link.from_node)
    return result


def render_image():
    """レンダーを実行し、結果画像（FakeImage）を返す。"""
    scene = _state["scene"]
    grid = _render_grid()
    camera = scene.camera
    if camera is not None and camera.data is not None \
            and camera.data.dof.use_dof:
        distances = []
        for obj in _state["data"].objects:
            if obj.type == "MESH":
                distances.append(_vlen(_vsub(
                    obj.geometry_center_world(), camera.location)))
        if distances:
            focus = float(camera.data.dof.focus_distance)
            if camera.data.dof.focus_object is not None:
                focus = _vlen(_vsub(
                    camera.data.dof.focus_object.geometry_center_world(),
                    camera.location))
            depth_span = max(distances) - min(distances)
            blur = int(round(min(3.0, depth_span / max(focus, 1.0)
                                 * (2.8 / max(
                                     camera.data.dof.aperture_fstop, 0.1))
                                 * 0.5)))
            if blur > 0:
                grid = _blur_grid(grid, blur, blur)
    grid = _apply_compositor(grid)
    image = FakeImage("Render Result")
    image.size = (scene.render.resolution_x, scene.render.resolution_y)
    image.pixels = grid
    scene.render_result = image
    return image


def grid_stats(grid):
    values = [px for row in grid for px in row]
    if not values:
        return {"mean": 0.0, "max": 0.0, "variance": 0.0,
                "mean_r": 0.0, "mean_g": 0.0, "mean_b": 0.0}
    lum = [sum(px) / 3.0 for px in values]
    mean = sum(lum) / len(lum)
    variance = sum((v - mean) ** 2 for v in lum) / len(lum)
    return {
        "mean": mean, "max": max(lum), "variance": variance,
        "mean_r": sum(px[0] for px in values) / len(values),
        "mean_g": sum(px[1] for px in values) / len(values),
        "mean_b": sum(px[2] for px in values) / len(values),
    }


# ---------------------------------------------------------------------------
# メッシュ編集操作
# ---------------------------------------------------------------------------

def _selected_verts(mesh):
    return [i for i, v in enumerate(mesh.vertices) if v.select]


def _selected_edges(mesh):
    return [e for e in mesh.edges if e.select]


def _selected_faces(mesh):
    return [i for i, p in enumerate(mesh.polygons) if p.select]


def _deselect_all_elements(mesh):
    for v in mesh.vertices:
        v.select = False
    for e in mesh.edges:
        e.select = False
    for p in mesh.polygons:
        p.select = False
    mesh.selection_order = []


def _sync_element_selection(mesh):
    """面選択→辺・頂点選択への伝播（Blender の選択同期の簡略版）。"""
    for poly in mesh.polygons:
        if poly.select:
            for v in poly.vertices:
                mesh.vertices[v].select = True
    for e in mesh.edges:
        if e.select:
            mesh.vertices[e.vertices[0]].select = True
            mesh.vertices[e.vertices[1]].select = True
    selected = {i for i, v in enumerate(mesh.vertices) if v.select}
    mesh.selection_order = [i for i in mesh.selection_order
                            if i in selected]
    for i in sorted(selected):
        if i not in mesh.selection_order:
            mesh.selection_order.append(i)


def _remap_mesh(mesh, vert_map, new_verts):
    """頂点の対応表でメッシュを作り直す（削除・統合用）。"""
    old_weights = [dict(v.weights) for v in mesh.vertices]
    old_select = [v.select for v in mesh.vertices]
    new_faces = []
    for poly in mesh.polygons:
        mapped = []
        for v in poly.vertices:
            nv = vert_map.get(v)
            if nv is not None and (not mapped or mapped[-1] != nv):
                mapped.append(nv)
        if len(mapped) >= 3 and len(set(mapped)) >= 3:
            new_faces.append(tuple(mapped))
    mesh.vertices = [FakeVert(p) for p in new_verts]
    for old_idx, new_idx in vert_map.items():
        if new_idx < len(mesh.vertices):
            mesh.vertices[new_idx].weights = old_weights[old_idx]
            mesh.vertices[new_idx].select = old_select[old_idx]
    mesh.polygons = [FakePoly(f) for f in new_faces]
    mesh._rebuild_edges()


def mesh_delete(mesh, kind):
    """選択要素の削除。kind: VERT / EDGE / FACE。"""
    if kind == "FACE":
        selected = set(_selected_faces(mesh))
        mesh.polygons = [p for i, p in enumerate(mesh.polygons)
                         if i not in selected]
        mesh._rebuild_edges()
    elif kind == "VERT":
        selected = set(_selected_verts(mesh))
        # Blender の「頂点」削除は、接続する面も一緒に消える
        mesh.polygons = [p for p in mesh.polygons
                         if not any(v in selected for v in p.vertices)]
        keep = [i for i in range(len(mesh.vertices)) if i not in selected]
        vert_map = {old: new for new, old in enumerate(keep)}
        new_verts = [mesh.vertices[i].co for i in keep]
        _remap_mesh(mesh, vert_map, new_verts)
    elif kind == "EDGE":
        selected = {e.vertices for e in _selected_edges(mesh)}
        mesh.polygons = [
            p for p in mesh.polygons
            if not any((min(p.vertices[i], p.vertices[(i + 1) % len(p.vertices)]),
                        max(p.vertices[i], p.vertices[(i + 1) % len(p.vertices)]))
                       in selected for i in range(len(p.vertices)))
        ]
        mesh._rebuild_edges()
    _touch()
    return {"FINISHED"}


def mesh_dissolve_verts(mesh):
    """選択頂点の溶解（穴を面で塞ぎ、形を保つ）。"""
    selected = sorted(_selected_verts(mesh), reverse=True)
    for vi in selected:
        neighbors = []
        for e in mesh.edges:
            if e.vertices[0] == vi:
                neighbors.append(e.vertices[1])
            elif e.vertices[1] == vi:
                neighbors.append(e.vertices[0])
        if len(neighbors) < 3:
            continue
        center = mesh.vertices[vi].co
        # 法線方向を基準に隣接頂点を角度順に並べる
        normal = Vec([0.0, 0.0, 0.0])
        for poly in mesh.polygons:
            if vi in poly.vertices:
                normal = _vadd(normal, mesh.face_normal(poly))
        normal = _vnorm(normal)
        ref = Vec([1.0, 0.0, 0.0])
        if abs(_vdot(ref, normal)) > 0.9:
            ref = Vec([0.0, 1.0, 0.0])
        u = _vnorm(_vcross(normal, ref))
        w = _vcross(normal, u)

        def angle(nv):
            d = _vsub(mesh.vertices[nv].co, center)
            return math.atan2(_vdot(d, w), _vdot(d, u))

        neighbors.sort(key=angle)
        keep = [i for i in range(len(mesh.vertices)) if i != vi]
        vert_map = {old: new for new, old in enumerate(keep)}
        new_verts = [mesh.vertices[i].co for i in keep]
        fill = tuple(vert_map[n] for n in neighbors)
        _remap_mesh(mesh, vert_map, new_verts)
        mesh.polygons.append(FakePoly(fill))
        mesh._rebuild_edges()
    _touch()
    return {"FINISHED"}


def mesh_merge(mesh, at="CENTER"):
    """選択頂点の統合。at: CENTER / LAST。"""
    selected = _selected_verts(mesh)
    if len(selected) < 2:
        return {"CANCELLED"}
    if at == "LAST":
        ordered = [i for i in mesh.selection_order if i in selected]
        target_pos = _v(mesh.vertices[ordered[-1] if ordered
                                      else selected[-1]].co)
    else:
        target_pos = Vec([0.0, 0.0, 0.0])
        for i in selected:
            target_pos = _vadd(target_pos, mesh.vertices[i].co)
        target_pos = _vmul(target_pos, 1.0 / len(selected))
    keep = [i for i in range(len(mesh.vertices)) if i not in selected]
    vert_map = {old: new for new, old in enumerate(keep)}
    merged_index = len(keep)
    for i in selected:
        vert_map[i] = merged_index
    new_verts = [mesh.vertices[i].co for i in keep] + [target_pos]
    _remap_mesh(mesh, vert_map, new_verts)
    _touch()
    return {"FINISHED"}


def mesh_merge_by_distance(mesh, threshold=0.0001):
    """近接頂点の統合。削除数を返す。"""
    parent = list(range(len(mesh.vertices)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    removed = 0
    verts = mesh.vertices
    for i in range(len(verts)):
        for j in range(i + 1, len(verts)):
            if _vlen(_vsub(verts[i].co, verts[j].co)) <= threshold:
                ri, rj = find(i), find(j)
                if ri != rj:
                    parent[rj] = ri
                    removed += 1
    if removed == 0:
        return 0
    groups = {}
    for i in range(len(verts)):
        groups.setdefault(find(i), []).append(i)
    keep = sorted(groups.keys())
    vert_map = {}
    new_verts = []
    for new_idx, root in enumerate(keep):
        members = groups[root]
        avg = Vec([0.0, 0.0, 0.0])
        for m in members:
            avg = _vadd(avg, verts[m].co)
        new_verts.append(_vmul(avg, 1.0 / len(members)))
        for m in members:
            vert_map[m] = new_idx
    _remap_mesh(mesh, vert_map, new_verts)
    _touch()
    return removed


def mesh_extrude(mesh, offset):
    """選択面の押し出し。offset は移動ベクトル。"""
    selected = _selected_faces(mesh)
    if not selected:
        return {"CANCELLED"}
    offset = _v(offset)
    face_set = set(selected)
    # 境界辺（選択面にだけ属する辺）
    edge_face = {}
    for fi, poly in enumerate(mesh.polygons):
        vs = poly.vertices
        for i in range(len(vs)):
            key = (min(vs[i], vs[(i + 1) % len(vs)]),
                   max(vs[i], vs[(i + 1) % len(vs)]))
            edge_face.setdefault(key, []).append(fi)
    vert_map = {}
    new_verts = [v.co for v in mesh.vertices]
    for fi in selected:
        for v in mesh.polygons[fi].vertices:
            if v not in vert_map:
                vert_map[v] = len(new_verts)
                new_verts.append(_vadd(mesh.vertices[v].co, offset))
    new_faces = []
    for fi, poly in enumerate(mesh.polygons):
        if fi not in face_set:
            new_faces.append(tuple(poly.vertices))
    for fi in selected:
        new_faces.append(tuple(vert_map[v] for v in mesh.polygons[fi].vertices))
    # 側面：選択面の有向辺 (v -> w) に対して (v, w, w', v') で張る
    for fi in selected:
        vs = mesh.polygons[fi].vertices
        for i in range(len(vs)):
            v, w = vs[i], vs[(i + 1) % len(vs)]
            key = (min(v, w), max(v, w))
            selected_count = sum(1 for f in edge_face.get(key, [])
                                 if f in face_set)
            if selected_count == 1:
                new_faces.append((v, w, vert_map[w], vert_map[v]))
    mesh.vertices = [FakeVert(p) for p in new_verts]
    mesh.polygons = [FakePoly(f) for f in new_faces]
    mesh._rebuild_edges()
    # 押し出した面を選択状態にする
    _deselect_all_elements(mesh)
    for fi in range(len(mesh.polygons)):
        if fi >= len(mesh.polygons) - len(selected) - 1000:
            pass
    for poly in mesh.polygons:
        if all(v in vert_map.values() for v in poly.vertices):
            poly.select = True
    _sync_element_selection(mesh)
    _touch()
    return {"FINISHED"}


def mesh_inset(mesh, thickness=0.1):
    """選択面のインセット。"""
    selected = _selected_faces(mesh)
    if not selected:
        return {"CANCELLED"}
    new_verts = [v.co for v in mesh.vertices]
    new_faces = []
    selected_set = set(selected)
    for fi, poly in enumerate(mesh.polygons):
        if fi not in selected_set:
            new_faces.append(tuple(poly.vertices))
    inner_faces = []
    for fi in selected:
        poly = mesh.polygons[fi]
        center = mesh.face_center(poly)
        radius = min(_vlen(_vsub(mesh.vertices[v].co, center))
                     for v in poly.vertices)
        frac = max(0.05, min(0.45, thickness / max(radius, 1e-9)))
        inner = []
        for v in poly.vertices:
            p = mesh.vertices[v].co
            inner.append(len(new_verts))
            new_verts.append(_vadd(p, _vmul(_vsub(center, p), frac)))
        inner_faces.append(tuple(inner))
        vs = poly.vertices
        for i in range(len(vs)):
            a = vs[i]
            b = vs[(i + 1) % len(vs)]
            new_faces.append((a, b, inner[(i + 1) % len(vs)], inner[i]))
    new_faces.extend(inner_faces)
    mesh.vertices = [FakeVert(p) for p in new_verts]
    mesh.polygons = [FakePoly(f) for f in new_faces]
    mesh._rebuild_edges()
    _deselect_all_elements(mesh)
    for poly in mesh.polygons:
        if tuple(poly.vertices) in inner_faces:
            poly.select = True
    _sync_element_selection(mesh)
    _touch()
    return {"FINISHED"}


def mesh_bevel_edges(mesh, offset=0.1, segments=1):
    """選択辺のベベル（四角面に挟まれた辺を対象にした簡易実装）。"""
    selected = [e.vertices for e in _selected_edges(mesh)]
    if not selected:
        return {"CANCELLED"}
    for edge_key in selected:
        _bevel_one_edge(mesh, edge_key, offset, segments)
    _touch()
    return {"FINISHED"}


def _bevel_one_edge(mesh, edge_key, offset, segments):
    a_idx, b_idx = edge_key
    # 辺に隣接する面（2つ）を探す
    adjacent = []
    for fi, poly in enumerate(mesh.polygons):
        vs = poly.vertices
        for i in range(len(vs)):
            key = (min(vs[i], vs[(i + 1) % len(vs)]),
                   max(vs[i], vs[(i + 1) % len(vs)]))
            if key == edge_key:
                adjacent.append(fi)
    if len(adjacent) != 2:
        return
    f1, f2 = adjacent
    a = mesh.vertices[a_idx].co
    b = mesh.vertices[b_idx].co

    def offset_point(vertex_idx, face_idx):
        """頂点を面の内側へ offset だけ寄せた点（辺方向の平均で近似）。"""
        poly = mesh.polygons[face_idx]
        vs = list(poly.vertices)
        pos = vs.index(vertex_idx)
        prev_v = mesh.vertices[vs[pos - 1]].co
        next_v = mesh.vertices[vs[(pos + 1) % len(vs)]].co
        origin = mesh.vertices[vertex_idx].co
        d1 = _vnorm(_vsub(prev_v, origin))
        d2 = _vnorm(_vsub(next_v, origin))
        direction = _vnorm(_vadd(d1, d2))
        return _vadd(origin, _vmul(direction, offset))

    # 各端点×各面のオフセット点を作る
    new_verts = [v.co for v in mesh.vertices]
    points = {}
    for v_idx in (a_idx, b_idx):
        for fi in adjacent:
            points[(v_idx, fi)] = len(new_verts)
            new_verts.append(offset_point(v_idx, fi))

    def fan_around(v_idx):
        """頂点 v_idx の周りの面を循環順に返す（f1 から開始）。"""
        # 有向辺 (v -> w) を持つ面
        directed = {}
        for fi, poly in enumerate(mesh.polygons):
            vs = poly.vertices
            if v_idx not in vs:
                continue
            pos = vs.index(v_idx)
            directed[vs[(pos + 1) % len(vs)]] = fi
        order = [f1]
        current = f1
        for _ in range(len(mesh.polygons) + 2):
            vs = list(mesh.polygons[current].vertices)
            pos = vs.index(v_idx)
            w = vs[(pos + 1) % len(vs)]
            # 辺 (v, w) の反対側の面 = 有向辺 (w -> v) を持つ面
            nxt = None
            for fi, poly in enumerate(mesh.polygons):
                pvs = poly.vertices
                if w not in pvs:
                    continue
                ppos = pvs.index(w)
                if pvs[(ppos + 1) % len(pvs)] == v_idx:
                    nxt = fi
                    break
            if nxt is None or nxt == f1:
                break
            order.append(nxt)
            current = nxt
        return order

    def replace_vertex(face_idx, v_idx, replacement):
        vs = list(mesh.polygons[face_idx].vertices)
        out = []
        for v in vs:
            if v == v_idx:
                out.extend(replacement)
            else:
                out.append(v)
        return tuple(out)

    new_faces_map = {}
    corner_faces = []
    # ベベル面帯のプロファイル点（角パッチが沿う輪郭）
    profiles = {}
    for v_idx, v_co in ((a_idx, a), (b_idx, b)):
        p1 = points[(v_idx, f1)]
        p2 = points[(v_idx, f2)]
        profile = [p1]
        if segments > 1:
            for s in range(1, segments):
                t = s / segments
                profile.append(len(new_verts))
                new_verts.append(_quad_bezier(
                    new_verts[p1], v_co, new_verts[p2], t))
        profile.append(p2)
        profiles[v_idx] = profile
    for v_idx in (a_idx, b_idx):
        p1 = points[(v_idx, f1)]
        p2 = points[(v_idx, f2)]
        profile = profiles[v_idx]
        order = fan_around(v_idx)
        if f2 not in order:
            chain = []
        else:
            idx2 = order.index(f2)
            chain_a = order[1:idx2]
            chain_b = order[idx2 + 1:]
            # f1 と f2 は辺を共有するので一方は空。f1 側から f2 側へ並べる
            chain = chain_a if chain_a else list(reversed(chain_b))
        # 隣接面はオフセット点へ置換
        new_faces_map[(f1, v_idx)] = [p1]
        new_faces_map[(f2, v_idx)] = [p2]
        if len(chain) == 1:
            g = chain[0]
            # f1 側の点が先に来る順序でプロファイルを挿入する
            vs = list(mesh.polygons[g].vertices)
            pos = vs.index(v_idx)
            nxt_v = vs[(pos + 1) % len(vs)]
            f1_vs = list(mesh.polygons[f1].vertices)
            f1_pos = f1_vs.index(v_idx)
            shared = {f1_vs[f1_pos - 1], f1_vs[(f1_pos + 1) % len(f1_vs)]}
            if nxt_v in shared:
                new_faces_map[(g, v_idx)] = list(reversed(profile))
            else:
                new_faces_map[(g, v_idx)] = list(profile)
        elif len(chain) == 2:
            g1, g2 = chain
            new_faces_map[(g1, v_idx)] = [p1]
            new_faces_map[(g2, v_idx)] = [p2]
            shared_v = (set(mesh.polygons[g1].vertices)
                        & set(mesh.polygons[g2].vertices)) - {v_idx}
            y = next(iter(shared_v))
            corner_faces.append(tuple([p1, y] + list(reversed(profile[1:]))))
        elif len(chain) >= 3:
            cv = len(new_verts)
            new_verts.append(mesh.vertices[v_idx].co)
            new_faces_map[(chain[0], v_idx)] = [p1]
            new_faces_map[(chain[-1], v_idx)] = [p2]
            for g in chain[1:-1]:
                new_faces_map[(g, v_idx)] = [cv]
            y_first = (set(mesh.polygons[chain[0]].vertices)
                       & set(mesh.polygons[chain[1]].vertices)) - {v_idx}
            y_last = (set(mesh.polygons[chain[-1]].vertices)
                      & set(mesh.polygons[chain[-2]].vertices)) - {v_idx}
            corner_faces.append((p1, next(iter(y_first)), cv))
            corner_faces.append((cv, next(iter(y_last)), p2))
            corner_faces.append(tuple(profile + [cv]))

    new_faces = []
    for fi, poly in enumerate(mesh.polygons):
        vs = list(poly.vertices)
        out = []
        for v in vs:
            replacement = new_faces_map.get((fi, v))
            if replacement is not None:
                out.extend(replacement)
            else:
                out.append(v)
        new_faces.append(tuple(out))
    new_faces.extend(corner_faces)
    # ベベル面帯（segments 分割）
    rows_a = profiles[a_idx]
    rows_b = profiles[b_idx]
    for s in range(len(rows_a) - 1):
        new_faces.append((rows_a[s], rows_b[s],
                          rows_b[s + 1], rows_a[s + 1]))
    mesh.vertices = [FakeVert(p) for p in new_verts]
    mesh.polygons = [FakePoly(f) for f in new_faces]
    mesh._rebuild_edges()


def _quad_bezier(p0, p1, p2, t):
    u = 1.0 - t
    return Vec([u * u * p0[k] + 2 * u * t * p1[k] + t * t * p2[k]
                for k in range(3)])


def mesh_loopcut(mesh, axis=2, cuts=1):
    """平面分割によるループカット。新しいループ辺の loop_id を返す。"""
    lo, hi = mesh.bbox()
    span = hi[axis] - lo[axis]
    if span <= 0:
        return None
    loop_id = max([e.loop_id or 0 for e in mesh.edges] + [0]) + 1
    for c in range(cuts):
        threshold = lo[axis] + span * (c + 1) / (cuts + 1)
        _split_mesh_by_plane(mesh, axis, threshold, loop_id + c)
    _touch()
    return loop_id


def _split_mesh_by_plane(mesh, axis, threshold, loop_id=None):
    """平面で面を分割する。交点は共有頂点として溶接する。"""
    new_verts = [v.co for v in mesh.vertices]
    welded = {}

    def vert_index(point, original_index=None):
        if original_index is not None:
            return original_index
        key = tuple(round(float(c), 6) for c in point)
        if key not in welded:
            welded[key] = len(new_verts)
            new_verts.append(point)
        return welded[key]

    new_faces = []

    def clip(poly_pts, keep_greater):
        """(点, 元頂点index or None) のリストをクリップする。"""
        out = []
        for i in range(len(poly_pts)):
            cur, cur_idx = poly_pts[i]
            prev, prev_idx = poly_pts[i - 1]
            cur_in = (cur[axis] > threshold) == keep_greater
            prev_in = (prev[axis] > threshold) == keep_greater
            if cur_in != prev_in:
                t = (threshold - prev[axis]) / (cur[axis] - prev[axis])
                out.append((Vec([prev[k] + (cur[k] - prev[k]) * t
                                 for k in range(3)]), None))
            if cur_in:
                out.append((cur, cur_idx))
        return out

    for poly in mesh.polygons:
        pts = [(mesh.vertices[v].co, v) for v in poly.vertices]
        values = [p[axis] for p, _i in pts]
        if min(values) < threshold < max(values):
            for keep in (True, False):
                clipped = clip(pts, keep)
                if len(clipped) >= 3:
                    new_faces.append(tuple(
                        vert_index(p, idx) for p, idx in clipped))
        else:
            new_faces.append(tuple(poly.vertices))
    mesh.vertices = [FakeVert(p) for p in new_verts]
    mesh.polygons = [FakePoly(f) for f in new_faces]
    mesh._rebuild_edges()
    if loop_id is not None:
        for e in mesh.edges:
            a = mesh.vertices[e.vertices[0]].co
            b = mesh.vertices[e.vertices[1]].co
            if abs(a[axis] - threshold) < 1e-6 and abs(b[axis] - threshold) < 1e-6:
                e.loop_id = loop_id


def mesh_edge_loop(mesh, start_edge):
    """辺からエッジループを辿る。

    頂点周りの面ファンを辿り、辺サイクルを2つ進んだ辺へ進む
    （valence 4 では対辺、valence 3 の角ではループが曲がる）。
    """
    edge_faces = {}
    for fi, poly in enumerate(mesh.polygons):
        vs = poly.vertices
        for i in range(len(vs)):
            key = (min(vs[i], vs[(i + 1) % len(vs)]),
                   max(vs[i], vs[(i + 1) % len(vs)]))
            edge_faces.setdefault(key, []).append(fi)

    def edge_cycle(v):
        """頂点 v の周りの辺を面ファンの順序で返す。"""
        faces = [fi for fi, p in enumerate(mesh.polygons)
                 if v in p.vertices]
        if not faces:
            return []
        order = [faces[0]]
        current = faces[0]
        for _ in range(len(faces) + 1):
            vs = list(mesh.polygons[current].vertices)
            pos = vs.index(v)
            w = vs[(pos + 1) % len(vs)]
            key = (min(v, w), max(v, w))
            nxt = None
            for fi in edge_faces.get(key, []):
                if fi != current:
                    nxt = fi
                    break
            if nxt is None or nxt == order[0]:
                break
            order.append(nxt)
            current = nxt
        cycle = []
        for i in range(len(order)):
            f_a = mesh.polygons[order[i]]
            f_b = mesh.polygons[order[(i + 1) % len(order)]]
            shared = (set(f_a.vertices) & set(f_b.vertices)) - {v}
            if shared:
                w = next(iter(shared))
                cycle.append((min(v, w), max(v, w)))
        return cycle

    def extend(start, vertex, sign):
        chain = []
        current = start
        v = vertex
        visited = {start}
        while True:
            cycle = edge_cycle(v)
            if current not in cycle or len(cycle) < 2:
                break
            idx = cycle.index(current)
            nxt = cycle[(idx + 2 * sign) % len(cycle)]
            if nxt == current or nxt in visited:
                break
            chain.append(nxt)
            visited.add(nxt)
            v = nxt[0] if nxt[1] == v else nxt[1]
            current = nxt
        return chain

    start = tuple(sorted(start_edge.vertices))
    loop = [start]
    for vertex, sign in ((start[0], -1), (start[1], 1)):
        for e in extend(start, vertex, sign):
            if e not in loop:
                loop.append(e)
    return loop


def mesh_edge_slide(mesh, factor=0.3):
    """選択ループ辺を面に沿って滑らせる。

    factor の符号方向にある隣接頂点（レール）へ向けて移動する。
    """
    selected = {e.vertices for e in _selected_edges(mesh)}
    if not selected:
        return {"CANCELLED"}
    loop_verts = sorted({v for e in selected for v in e})
    loop_set = set(loop_verts)
    side = 1.0 if factor >= 0 else -1.0
    moves = {}
    for vi in loop_verts:
        neighbors = []
        for e in mesh.edges:
            if e.vertices in selected:
                continue
            if e.vertices[0] == vi and e.vertices[1] not in loop_set:
                neighbors.append(e.vertices[1])
            elif e.vertices[1] == vi and e.vertices[0] not in loop_set:
                neighbors.append(e.vertices[0])
        if not neighbors:
            continue
        co = mesh.vertices[vi].co
        offsets = [_vsub(mesh.vertices[n].co, co) for n in neighbors]
        axis = max(range(3), key=lambda k: sum(abs(o[k]) for o in offsets))
        targets = [n for n, o in zip(neighbors, offsets)
                   if o[axis] * side > 1e-9]
        if not targets:
            continue
        avg = Vec([0.0, 0.0, 0.0])
        for n in targets:
            avg = _vadd(avg, mesh.vertices[n].co)
        avg = _vmul(avg, 1.0 / len(targets))
        moves[vi] = _vadd(co, _vmul(_vsub(avg, co), abs(factor)))
    for vi, new_co in moves.items():
        mesh.vertices[vi].co = new_co
    _touch()
    return {"FINISHED"}


def mesh_knife(mesh, face_index):
    """選択面を対辺の中点を結ぶ線で分割する（ナイフの簡易版）。"""
    poly = mesh.polygons[face_index]
    vs = list(poly.vertices)
    if len(vs) != 4:
        return {"CANCELLED"}
    new_verts = [v.co for v in mesh.vertices]
    m1 = _vmul(_vadd(mesh.vertices[vs[0]].co, mesh.vertices[vs[1]].co), 0.5)
    m2 = _vmul(_vadd(mesh.vertices[vs[2]].co, mesh.vertices[vs[3]].co), 0.5)
    i1 = len(new_verts)
    new_verts.append(m1)
    i2 = len(new_verts)
    new_verts.append(m2)
    # 隣接面も同じ辺で分割する（T字接合を作らない）
    inserts = {(min(vs[0], vs[1]), max(vs[0], vs[1])): i1,
               (min(vs[2], vs[3]), max(vs[2], vs[3])): i2}
    new_faces = []
    for i, p in enumerate(mesh.polygons):
        if i == face_index:
            continue
        pvs = list(p.vertices)
        out = []
        for j in range(len(pvs)):
            out.append(pvs[j])
            key = (min(pvs[j], pvs[(j + 1) % len(pvs)]),
                   max(pvs[j], pvs[(j + 1) % len(pvs)]))
            if key in inserts:
                out.append(inserts[key])
        new_faces.append(tuple(out))
    new_faces.append((vs[0], i1, i2, vs[3]))
    new_faces.append((i1, vs[1], vs[2], i2))
    mesh.vertices = [FakeVert(p) for p in new_verts]
    mesh.polygons = [FakePoly(f) for f in new_faces]
    mesh._rebuild_edges()
    _touch()
    return {"FINISHED"}


def mesh_fill(mesh):
    """選択境界辺のループに面を張る。"""
    selected = [e.vertices for e in _selected_edges(mesh)]
    if len(selected) < 3:
        return {"CANCELLED"}
    # 辺を辿ってループ順に並べる
    adjacency = {}
    for a, b in selected:
        adjacency.setdefault(a, []).append(b)
        adjacency.setdefault(b, []).append(a)
    start = selected[0][0]
    loop = [start]
    prev = None
    current = start
    while True:
        nxt = None
        for cand in adjacency.get(current, []):
            if cand != prev:
                nxt = cand
                break
        if nxt is None or nxt == start:
            break
        loop.append(nxt)
        prev, current = current, nxt
        if len(loop) > len(selected) + 2:
            break
    if len(loop) < 3:
        return {"CANCELLED"}
    mesh.polygons.append(FakePoly(tuple(loop)))
    mesh._rebuild_edges()
    _touch()
    return {"FINISHED"}


def mesh_bridge(mesh):
    """選択された2つの境界ループ間を面でつなぐ。"""
    boundary = mesh.boundary_edges()
    selected = [e for e in boundary if e.select]
    if len(selected) < 6:
        return {"CANCELLED"}
    # 連結成分ごとにループを分ける
    components = []
    remaining = list(selected)
    while remaining:
        comp = [remaining.pop(0)]
        changed = True
        while changed:
            changed = False
            verts = {v for e in comp for v in e.vertices}
            for e in list(remaining):
                if e.vertices[0] in verts or e.vertices[1] in verts:
                    comp.append(e)
                    remaining.remove(e)
                    changed = True
        components.append(comp)
    if len(components) != 2:
        return {"CANCELLED"}

    def order_loop(comp):
        adjacency = {}
        for e in comp:
            a, b = e.vertices
            adjacency.setdefault(a, []).append(b)
            adjacency.setdefault(b, []).append(a)
        start = comp[0].vertices[0]
        loop = [start]
        prev = None
        current = start
        while True:
            nxt = None
            for cand in adjacency.get(current, []):
                if cand != prev:
                    nxt = cand
                    break
            if nxt is None or nxt == start:
                break
            loop.append(nxt)
            prev, current = current, nxt
        return loop

    loop_a = order_loop(components[0])
    loop_b = order_loop(components[1])
    if len(loop_a) != len(loop_b) or len(loop_a) < 3:
        return {"CANCELLED"}
    # 向きをそろえる（中心方向の符号で判定）
    ca = Vec([0.0, 0.0, 0.0])
    for v in loop_a:
        ca = _vadd(ca, mesh.vertices[v].co)
    ca = _vmul(ca, 1.0 / len(loop_a))
    cb = Vec([0.0, 0.0, 0.0])
    for v in loop_b:
        cb = _vadd(cb, mesh.vertices[v].co)
    cb = _vmul(cb, 1.0 / len(loop_b))
    # 開始点を最近傍に合わせる
    best = min(range(len(loop_b)),
               key=lambda i: _vlen(_vsub(mesh.vertices[loop_b[i]].co,
                                         mesh.vertices[loop_a[0]].co)))
    loop_b = loop_b[best:] + loop_b[:best]
    for i in range(len(loop_a)):
        a = loop_a[i]
        a_next = loop_a[(i + 1) % len(loop_a)]
        b = loop_b[i]
        b_next = loop_b[(i + 1) % len(loop_b)]
        mesh.polygons.append(FakePoly((a, a_next, b_next, b)))
    mesh._rebuild_edges()
    _touch()
    return {"FINISHED"}


def mesh_rip(mesh, offset):
    """選択辺を切り裂く（片側の面の頂点を複製してずらす）。"""
    selected = [e.vertices for e in _selected_edges(mesh)]
    if not selected:
        return {"CANCELLED"}
    offset = _v(offset)
    new_verts = [v.co for v in mesh.vertices]
    dup = {}
    for a, b in selected:
        for v in (a, b):
            if v not in dup:
                dup[v] = len(new_verts)
                new_verts.append(_vadd(mesh.vertices[v].co, offset))
    new_faces = []
    for poly in mesh.polygons:
        vs = list(poly.vertices)
        uses = any((min(vs[i], vs[(i + 1) % len(vs)]),
                    max(vs[i], vs[(i + 1) % len(vs)])) in selected
                   for i in range(len(vs)))
        if uses and poly.select:
            vs = [dup.get(v, v) for v in vs]
        new_faces.append(tuple(vs))
    mesh.vertices = [FakeVert(p) for p in new_verts]
    mesh.polygons = [FakePoly(f) for f in new_faces]
    mesh._rebuild_edges()
    _touch()
    return {"FINISHED"}


def mesh_split(mesh, offset):
    """選択面を切り離す（頂点を複製して浮かせる）。"""
    selected = set(_selected_faces(mesh))
    if not selected:
        return {"CANCELLED"}
    offset = _v(offset)
    new_verts = [v.co for v in mesh.vertices]
    dup = {}
    new_faces = []
    for fi, poly in enumerate(mesh.polygons):
        if fi in selected:
            vs = []
            for v in poly.vertices:
                if v not in dup:
                    dup[v] = len(new_verts)
                    new_verts.append(_vadd(mesh.vertices[v].co, offset))
                vs.append(dup[v])
            new_faces.append(tuple(vs))
        else:
            new_faces.append(tuple(poly.vertices))
    mesh.vertices = [FakeVert(p) for p in new_verts]
    mesh.polygons = [FakePoly(f) for f in new_faces]
    mesh._rebuild_edges()
    _touch()
    return {"FINISHED"}


def mesh_triangulate(mesh):
    selected = set(_selected_faces(mesh))
    new_faces = []
    for fi, poly in enumerate(mesh.polygons):
        if fi in selected and len(poly.vertices) > 3:
            vs = poly.vertices
            for i in range(1, len(vs) - 1):
                new_faces.append((vs[0], vs[i], vs[i + 1]))
        else:
            new_faces.append(tuple(poly.vertices))
    mesh.polygons = [FakePoly(f) for f in new_faces]
    mesh._rebuild_edges()
    _touch()
    return {"FINISHED"}


def mesh_flip_normals(mesh):
    for poly in mesh.polygons:
        if poly.select:
            poly.vertices = tuple(reversed(poly.vertices))
    mesh._rebuild_edges()
    _touch()
    return {"FINISHED"}


def mesh_normals_make_consistent(mesh):
    center = mesh.center()
    for poly in mesh.polygons:
        if not poly.select:
            continue
        normal = mesh.face_normal(poly)
        outward = _vsub(mesh.face_center(poly), center)
        if _vdot(normal, outward) < 0:
            poly.vertices = tuple(reversed(poly.vertices))
    mesh._rebuild_edges()
    _touch()
    return {"FINISHED"}


def face_is_outward(mesh, poly):
    normal = mesh.face_normal(poly)
    outward = _vsub(mesh.face_center(poly), mesh.center())
    return _vdot(normal, outward) > 0


def mesh_select_non_manifold(mesh):
    counts = mesh.edge_face_counts()
    _deselect_all_elements(mesh)
    found = 0
    for e in mesh.edges:
        if counts.get(e.vertices, 0) != 2:
            e.select = True
            mesh.vertices[e.vertices[0]].select = True
            mesh.vertices[e.vertices[1]].select = True
            found += 1
    return found


def mesh_translate_verts(mesh, delta, proportional_radius=None):
    """選択頂点の移動（プロポーショナル編集対応）。"""
    delta = _v(delta)
    selected = _selected_verts(mesh)
    if not selected:
        return {"CANCELLED"}
    centers = [mesh.vertices[i].co for i in selected]
    for i, vert in enumerate(mesh.vertices):
        if vert.select:
            vert.co = _vadd(vert.co, delta)
        elif proportional_radius:
            dist = min(_vlen(_vsub(vert.co, c)) for c in centers)
            if dist < proportional_radius:
                w = (1.0 - dist / proportional_radius) ** 2
                vert.co = _vadd(vert.co, _vmul(delta, w))
    _touch()
    return {"FINISHED"}


def mesh_duplicate_verts(mesh):
    """選択頂点の複製（Edit Mode の Shift+D その場確定）。"""
    selected = _selected_verts(mesh)
    if not selected:
        return {"CANCELLED"}
    new_indices = []
    for vi in selected:
        dup = FakeVert(_v(mesh.vertices[vi].co))
        dup.select = True
        mesh.vertices.append(dup)
        new_indices.append(len(mesh.vertices) - 1)
    for vi in selected:
        mesh.vertices[vi].select = False
    mesh.selection_order = new_indices
    mesh._rebuild_edges()
    _touch()
    return {"FINISHED"}


def mesh_rotate_verts(mesh, axis, degrees, pivot=None):
    """選択頂点をピボット中心に回転する。"""
    selected = _selected_verts(mesh)
    if not selected:
        return {"CANCELLED"}
    if pivot is None:
        pivot = Vec([0.0, 0.0, 0.0])
        for vi in selected:
            pivot = _vadd(pivot, mesh.vertices[vi].co)
        pivot = _vmul(pivot, 1.0 / len(selected))
    angle = math.radians(degrees)
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    others = [k for k in range(3) if k != axis]
    for vi in selected:
        rel = _vsub(mesh.vertices[vi].co, pivot)
        a, b = others
        rel[a], rel[b] = (rel[a] * cos_a - rel[b] * sin_a,
                          rel[a] * sin_a + rel[b] * cos_a)
        mesh.vertices[vi].co = _vadd(pivot, rel)
    _touch()
    return {"FINISHED"}


def mesh_separate(obj):
    """選択面を別オブジェクトへ分離する。新オブジェクトを返す。"""
    mesh = obj.data
    selected = set(_selected_faces(mesh))
    if not selected:
        return None
    data = _state["data"]
    used = []
    for fi in selected:
        for v in mesh.polygons[fi].vertices:
            if v not in used:
                used.append(v)
    vert_map = {old: new for new, old in enumerate(used)}
    new_verts = [mesh.vertices[i].co for i in used]
    new_faces = [tuple(vert_map[v] for v in mesh.polygons[fi].vertices)
                 for fi in sorted(selected)]
    new_mesh = FakeMeshData(0, 0, "")
    new_mesh.from_pydata(new_verts, [], new_faces)
    new_obj = FakeObject(
        _uniquify(obj.name, data._names(data.objects)), "MESH",
        data=new_mesh)
    new_mesh.name = new_obj.name
    new_obj.location = _v(obj.location)
    new_obj.rotation_euler = _v(obj.rotation_euler)
    new_obj.scale = _v(obj.scale)
    mesh.polygons = [p for i, p in enumerate(mesh.polygons)
                     if i not in selected]
    mesh._rebuild_edges()
    _add_object(new_obj)
    return new_obj


def mesh_join(active, others):
    """他オブジェクトのメッシュをアクティブへ結合する。"""
    target = active.data
    base_verts = [v.co for v in target.vertices]
    base_faces = [tuple(p.vertices) for p in target.polygons]
    inv_rot = _mat_transpose(_mat_from_euler(active.rotation_euler))
    for other in others:
        if other.type != "MESH" or other.data is None:
            continue
        offset = len(base_verts)
        for vert in other.data.vertices:
            world = other.local_to_world(vert.co)
            local = _mat_vec(inv_rot, _vsub(world, active.location))
            local = Vec([local[i] / max(active.scale[i], 1e-9)
                         for i in range(3)])
            base_verts.append(local)
        for poly in other.data.polygons:
            base_faces.append(tuple(v + offset for v in poly.vertices))
    target.from_pydata(base_verts, [], base_faces)
    for other in others:
        _remove_object(other)
    _touch()
    return {"FINISHED"}


# ---------------------------------------------------------------------------
# UV 操作
# ---------------------------------------------------------------------------

def _uv_islands_from_seams(mesh):
    """シームで区切られた面の連結成分（アイランド）を返す。"""
    seam_keys = {e.vertices for e in mesh.edges if e.use_seam}
    adjacency = {}
    for fi, poly in enumerate(mesh.polygons):
        vs = poly.vertices
        for i in range(len(vs)):
            key = (min(vs[i], vs[(i + 1) % len(vs)]),
                   max(vs[i], vs[(i + 1) % len(vs)]))
            if key in seam_keys:
                continue
            for fj, other in enumerate(mesh.polygons):
                if fj == fi:
                    continue
                ovs = other.vertices
                okeys = {(min(ovs[j], ovs[(j + 1) % len(ovs)]),
                          max(ovs[j], ovs[(j + 1) % len(ovs)]))
                         for j in range(len(ovs))}
                if key in okeys:
                    adjacency.setdefault(fi, set()).add(fj)
    islands = []
    seen = set()
    for fi in range(len(mesh.polygons)):
        if fi in seen:
            continue
        stack = [fi]
        comp = []
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            comp.append(cur)
            stack.extend(adjacency.get(cur, set()))
        islands.append(comp)
    return islands


def _island_adjacency(mesh, faces):
    face_set = set(faces)
    edge_faces = {}
    for fi in faces:
        vs = mesh.polygons[fi].vertices
        for i in range(len(vs)):
            key = (min(vs[i], vs[(i + 1) % len(vs)]),
                   max(vs[i], vs[(i + 1) % len(vs)]))
            edge_faces.setdefault(key, []).append(fi)
    adjacency = {fi: set() for fi in faces}
    for flist in edge_faces.values():
        for fi in flist:
            for fj in flist:
                if fi != fj and fj in face_set:
                    adjacency[fi].add(fj)
    return adjacency


def _island_order(mesh, faces):
    """アイランド内の面順序。鎖状（円柱側面等）は一列に並べる。"""
    if not faces:
        return [], False
    adjacency = _island_adjacency(mesh, faces)
    max_degree = max((len(adjacency[fi]) for fi in faces), default=0)
    if max_degree <= 2 and len(faces) > 2:
        start = next((fi for fi in faces if len(adjacency[fi]) < 2),
                     faces[0])
        order = []
        prev = None
        cur = start
        while cur is not None and cur not in order:
            order.append(cur)
            nxt = [fj for fj in adjacency[cur] if fj != prev]
            prev, cur = cur, (nxt[0] if nxt else None)
        if len(order) == len(faces):
            return order, True
    order = []
    seen = set()
    for fi in faces:
        if fi in seen:
            continue
        stack = [fi]
        while stack:
            cur = stack.pop(0)
            if cur in seen:
                continue
            seen.add(cur)
            order.append(cur)
            for fj in sorted(adjacency[cur]):
                if fj not in seen:
                    stack.append(fj)
    return order, False


def _layout_islands(mesh, layer, islands, area_proportional=False):
    """アイランドを UV 空間へ配置する（展開結果の簡易レイアウト）。

    area_proportional=True（Unwrap）では UV 面積が 3D 面積に比例する
    よう配置する。投影系では格子配置を使い、円柱側面のような鎖状
    アイランドは帯状に一列へ並べる。
    """
    layer.face_uvs = [None] * len(mesh.polygons)
    layer.face_islands = [0] * len(mesh.polygons)
    if area_proportional:
        infos = []
        for island_id, faces in enumerate(islands):
            order, is_chain = _island_order(mesh, faces)
            radii = {}
            for fi in order:
                poly = mesh.polygons[fi]
                n = max(3, len(poly.vertices))
                factor = (n / 2.0) * math.sin(2.0 * math.pi / n)
                area = _face_area_3d(mesh, poly)
                radii[fi] = math.sqrt(area / factor) if area > 0 else 0.01
            spacing = 2.0 * max(radii.values(), default=0.01) * 1.02
            if is_chain:
                cols = len(order)
                rows = 1
            else:
                cols = int(math.ceil(math.sqrt(len(order))))
                rows = int(math.ceil(len(order) / max(1, cols)))
            infos.append({
                "id": island_id, "order": order, "radii": radii,
                "spacing": spacing, "cols": cols, "rows": rows,
                "w": cols * spacing, "h": rows * spacing,
            })
        infos.sort(key=lambda info: -info["h"])
        x = 0.0
        y = 0.0
        row_h = 0.0
        total_w = 0.0
        for info in infos:
            if x > 0 and x + info["w"] > max(
                    (i["w"] for i in infos), default=1.0) * 2.0:
                x = 0.0
                y += row_h
                row_h = 0.0
            info["x"] = x
            info["y"] = y
            x += info["w"]
            row_h = max(row_h, info["h"])
            total_w = max(total_w, x)
        total_h = y + row_h
        scale = min(0.98 / max(total_w, 1e-9), 0.98 / max(total_h, 1e-9))
        ox = (1.0 - total_w * scale) / 2.0
        oy = (1.0 - total_h * scale) / 2.0
        for info in infos:
            spacing = info["spacing"] * scale
            for k, fi in enumerate(info["order"]):
                cx = ox + (info["x"] + (k % info["cols"] + 0.5)
                           * info["spacing"]) * scale
                cy = oy + (info["y"] + (k // info["cols"] + 0.5)
                           * info["spacing"]) * scale
                radius = info["radii"][fi] * scale
                poly = mesh.polygons[fi]
                uvs = []
                for j in range(len(poly.vertices)):
                    ang = 2.0 * math.pi * j / max(1, len(poly.vertices))
                    uvs.append((cx + radius * math.cos(ang),
                                cy + radius * math.sin(ang)))
                layer.face_uvs[fi] = uvs
                layer.face_islands[fi] = info["id"]
        return
    count = max(1, len(islands))
    cols = int(math.ceil(math.sqrt(count)))
    cell = 1.0 / cols
    for island_id, faces in enumerate(islands):
        cx0 = (island_id % cols) * cell
        cy0 = (island_id // cols) * cell
        order, is_chain = _island_order(mesh, faces)
        if is_chain:
            spacing = cell * 0.9 / max(1, len(order))
            radius = min(cell * 0.2, cell * 0.05 + spacing * 0.5)
            for k, fi in enumerate(order):
                fx = cx0 + cell * 0.05 + (k + 0.5) * spacing
                fy = cy0 + cell * 0.5
                poly = mesh.polygons[fi]
                uvs = []
                for j in range(len(poly.vertices)):
                    ang = 2.0 * math.pi * j / max(1, len(poly.vertices))
                    uvs.append((fx + radius * math.cos(ang),
                                fy + radius * math.sin(ang)))
                layer.face_uvs[fi] = uvs
                layer.face_islands[fi] = island_id
            continue
        fcols = int(math.ceil(math.sqrt(len(order))))
        fcell = cell * 0.9 / max(1, fcols)
        for k, fi in enumerate(order):
            fx = cx0 + (k % fcols) * fcell + cell * 0.05
            fy = cy0 + (k // fcols) * fcell + cell * 0.05
            poly = mesh.polygons[fi]
            uvs = []
            for j in range(len(poly.vertices)):
                ang = 2.0 * math.pi * j / max(1, len(poly.vertices))
                uvs.append((fx + fcell * 0.5 + fcell * 0.45 * math.cos(ang),
                            fy + fcell * 0.5 + fcell * 0.45 * math.sin(ang)))
            layer.face_uvs[fi] = uvs
            layer.face_islands[fi] = island_id


def uv_unwrap(mesh):
    layer = mesh.ensure_uv_layer()
    islands = _uv_islands_from_seams(mesh)
    _layout_islands(mesh, layer, islands, area_proportional=True)
    _touch()
    return islands


def uv_cube_project(mesh):
    layer = mesh.ensure_uv_layer()
    groups = {}
    for fi, poly in enumerate(mesh.polygons):
        n = mesh.face_normal(poly)
        axis = max(range(3), key=lambda i: abs(n[i]))
        key = (axis, 1 if n[axis] > 0 else -1)
        groups.setdefault(key, []).append(fi)
    islands = list(groups.values())
    _layout_islands(mesh, layer, islands)
    _touch()
    return islands


def uv_cylinder_project(mesh):
    layer = mesh.ensure_uv_layer()
    side, top, bottom = [], [], []
    for fi, poly in enumerate(mesh.polygons):
        n = mesh.face_normal(poly)
        if n[2] > 0.7:
            top.append(fi)
        elif n[2] < -0.7:
            bottom.append(fi)
        else:
            side.append(fi)
    islands = [g for g in (side, top, bottom) if g]
    _layout_islands(mesh, layer, islands)
    _touch()
    return islands


def uv_sphere_project(mesh):
    layer = mesh.ensure_uv_layer()
    islands = [list(range(len(mesh.polygons)))]
    _layout_islands(mesh, layer, islands)
    _touch()
    return islands


def uv_smart_project(mesh, angle_limit_deg=66.0):
    """角度制限で面を分割する Smart UV Project の簡易版。

    シード面の法線との角度で領域を広げる（角度制限を厳しくすると
    アイランドが細かくなる）。
    """
    layer = mesh.ensure_uv_layer()
    limit = math.radians(angle_limit_deg)
    edge_faces = {}
    for fi, poly in enumerate(mesh.polygons):
        vs = poly.vertices
        for i in range(len(vs)):
            key = (min(vs[i], vs[(i + 1) % len(vs)]),
                   max(vs[i], vs[(i + 1) % len(vs)]))
            edge_faces.setdefault(key, []).append(fi)
    adjacency = {}
    for key, flist in edge_faces.items():
        if len(flist) != 2:
            continue
        adjacency.setdefault(flist[0], set()).add(flist[1])
        adjacency.setdefault(flist[1], set()).add(flist[0])
    normals = [mesh.face_normal(p) for p in mesh.polygons]
    islands = []
    seen = set()
    for fi in range(len(mesh.polygons)):
        if fi in seen:
            continue
        seed_normal = normals[fi]
        stack = [fi]
        comp = []
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            cosang = max(-1.0, min(1.0, _vdot(seed_normal, normals[cur])))
            if math.acos(cosang) > limit:
                continue
            seen.add(cur)
            comp.append(cur)
            stack.extend(adjacency.get(cur, set()))
        islands.append(comp)
    _layout_islands(mesh, layer, islands)
    _touch()
    return islands


def _island_uv_bounds(layer, island_id):
    pts = []
    for fi, uvs in enumerate(layer.face_uvs):
        if layer.face_islands[fi] == island_id and uvs:
            pts.extend(uvs)
    if not pts:
        return (0.0, 0.0, 0.0, 0.0)
    us = [p[0] for p in pts]
    vs = [p[1] for p in pts]
    return (min(us), min(vs), max(us), max(vs))


def uv_island_transform(mesh, island_id, delta=(0.0, 0.0),
                        rotate_deg=0.0, scale=1.0):
    layer = mesh.ensure_uv_layer()
    bounds = _island_uv_bounds(layer, island_id)
    cx = (bounds[0] + bounds[2]) / 2.0
    cy = (bounds[1] + bounds[3]) / 2.0
    ang = math.radians(rotate_deg)
    for fi, uvs in enumerate(layer.face_uvs):
        if layer.face_islands[fi] != island_id or not uvs:
            continue
        new_uvs = []
        for u, v in uvs:
            du, dv = (u - cx) * scale, (v - cy) * scale
            ru = du * math.cos(ang) - dv * math.sin(ang)
            rv = du * math.sin(ang) + dv * math.cos(ang)
            new_uvs.append((cx + ru + delta[0], cy + rv + delta[1]))
        layer.face_uvs[fi] = new_uvs
    _touch()


def _face_area_3d(mesh, poly):
    pts = [mesh.vertices[v].co for v in poly.vertices]
    return _polygon_area(pts)


def _face_area_uv(uvs):
    if not uvs:
        return 0.0
    pts = [Vec([u, v, 0.0]) for u, v in uvs]
    return _polygon_area(pts)


def uv_average_island_scale(mesh):
    layer = mesh.ensure_uv_layer()
    island_ids = sorted(set(layer.face_islands))
    ratios = {}
    for iid in island_ids:
        area3d = sum(_face_area_3d(mesh, mesh.polygons[fi])
                     for fi in range(len(mesh.polygons))
                     if layer.face_islands[fi] == iid)
        areauv = sum(_face_area_uv(layer.face_uvs[fi])
                     for fi in range(len(mesh.polygons))
                     if layer.face_islands[fi] == iid)
        ratios[iid] = areauv / area3d if area3d > 0 else 0.0
    mean_ratio = sum(ratios.values()) / max(1, len(ratios))
    for iid in island_ids:
        if ratios[iid] > 0:
            factor = math.sqrt(mean_ratio / ratios[iid])
            uv_island_transform(mesh, iid, scale=factor)
    _touch()
    return ratios


def uv_pack_islands(mesh, margin=0.01, rotate=False):
    """アイランドを枠内に収まるよう縮小して敷き詰める。"""
    layer = mesh.ensure_uv_layer()
    island_ids = sorted(set(layer.face_islands))
    if rotate:
        for iid in island_ids:
            bounds = _island_uv_bounds(layer, iid)
            if bounds[3] - bounds[1] > bounds[2] - bounds[0]:
                uv_island_transform(mesh, iid, rotate_deg=90.0)
    boxes = []
    for iid in island_ids:
        bounds = _island_uv_bounds(layer, iid)
        boxes.append((iid, bounds[2] - bounds[0], bounds[3] - bounds[1],
                      bounds))
    boxes.sort(key=lambda b: -b[2])
    # まず敷き詰めて必要サイズを測る
    def layout(scale):
        x = margin
        y = margin
        row_h = 0.0
        placements = []
        for iid, w, h, bounds in boxes:
            sw, sh = w * scale, h * scale
            if x + sw > 1.0 - margin and x > margin:
                x = margin
                y += row_h + margin
                row_h = 0.0
            placements.append((iid, x, y, bounds))
            x += sw + margin
            row_h = max(row_h, sh)
        return placements, y + row_h

    scale = 1.0
    placements, total_h = layout(scale)
    if total_h > 1.0 - margin:
        scale = (1.0 - 2 * margin) / max(total_h - margin, 1e-9)
        scale = min(scale, 1.0)
        placements, total_h = layout(scale)
    for iid, x, y, bounds in placements:
        if scale < 1.0:
            uv_island_transform(mesh, iid, scale=scale)
            bounds = _island_uv_bounds(layer, iid)
        uv_island_transform(mesh, iid,
                            delta=(x - bounds[0], y - bounds[1]))
    _touch()


def uv_overlap_count(mesh):
    layer = mesh.ensure_uv_layer()
    island_ids = sorted(set(layer.face_islands))
    bounds = {iid: _island_uv_bounds(layer, iid) for iid in island_ids}
    overlaps = 0
    ids = list(bounds)
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            a, b = bounds[ids[i]], bounds[ids[j]]
            if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                overlaps += 1
    return overlaps


def uv_stretch_max(mesh):
    """ストレッチ指標（面積比のばらつき）。小さいほど歪みが少ない。"""
    layer = mesh.ensure_uv_layer()
    ratios = []
    for fi, poly in enumerate(mesh.polygons):
        a3 = _face_area_3d(mesh, poly)
        auv = _face_area_uv(layer.face_uvs[fi])
        if a3 > 0 and auv > 0:
            ratios.append(auv / a3)
    if not ratios:
        return 0.0
    mean = sum(ratios) / len(ratios)
    return max(abs(math.log(r / mean)) for r in ratios)


def uv_within_bounds(mesh):
    layer = mesh.ensure_uv_layer()
    for uvs in layer.face_uvs:
        if not uvs:
            continue
        for u, v in uvs:
            if not (-0.001 <= u <= 1.001 and -0.001 <= v <= 1.001):
                return False
    return True


# ---------------------------------------------------------------------------
# スカルプト操作
# ---------------------------------------------------------------------------

def _vert_normals(mesh):
    normals = [Vec([0.0, 0.0, 0.0]) for _ in mesh.vertices]
    for poly in mesh.polygons:
        n = mesh.face_normal(poly)
        for v in poly.vertices:
            normals[v] = _vadd(normals[v], n)
    return [_vnorm(n) for n in normals]


def _neighbor_map(mesh):
    neighbors = {i: set() for i in range(len(mesh.vertices))}
    for e in mesh.edges:
        neighbors[e.vertices[0]].add(e.vertices[1])
        neighbors[e.vertices[1]].add(e.vertices[0])
    return neighbors


def sculpt_stroke(mesh, brush, center, radius=0.5, strength=0.5,
                  delta=None, end=None, spacing=0.1, symmetry_x=False,
                  falloff="SMOOTH"):
    """ブラシストローク。center から end へなでる（省略時は1点）。"""
    center = _v(center)
    end = _v(end) if end is not None else center
    normals = _vert_normals(mesh)
    neighbors = _neighbor_map(mesh)
    # ストロークのスタンプ位置（spacing が大きいほど間隔が開く）
    path_len = _vlen(_vsub(end, center))
    step = max(0.01, spacing * radius * 2.0)
    stamps = []
    if path_len < 1e-9:
        stamps = [center]
    else:
        n = max(1, int(path_len / step))
        for i in range(n + 1):
            stamps.append(_vadd(center, _vmul(_vsub(end, center), i / n)))
    if symmetry_x:
        mirrored = []
        for s in stamps:
            m = _v(s)
            m[0] = -m[0]
            mirrored.append(m)
        stamps.extend(mirrored)
    affected = set()
    for stamp in stamps:
        for i, vert in enumerate(mesh.vertices):
            dist = _vlen(_vsub(vert.co, stamp))
            if dist > radius:
                continue
            t = dist / radius
            if falloff == "SMOOTH":
                w = (1.0 - t * t) ** 2
            elif falloff == "SPHERE":
                w = math.sqrt(max(0.0, 1.0 - t * t))
            else:
                w = 1.0 - t
            w *= (1.0 - vert.mask)
            if w <= 0:
                continue
            affected.add(i)
            if brush == "DRAW":
                vert.co = _vadd(vert.co, _vmul(normals[i], strength * w * 0.2))
            elif brush == "CLAY":
                plane = _vadd(stamp, _vmul(normals[i], strength * 0.1))
                vert.co = _vadd(vert.co, _vmul(_vsub(plane, vert.co), w * 0.6))
            elif brush == "SMOOTH":
                ns = neighbors.get(i, set())
                if ns:
                    avg = Vec([0.0, 0.0, 0.0])
                    for nidx in ns:
                        avg = _vadd(avg, mesh.vertices[nidx].co)
                    avg = _vmul(avg, 1.0 / len(ns))
                    vert.co = _vadd(vert.co,
                                    _vmul(_vsub(avg, vert.co), strength * w))
            elif brush == "GRAB":
                move = _v(delta) if delta is not None else Vec([0.3, 0, 0])
                vert.co = _vadd(vert.co, _vmul(move, w))
            elif brush == "CREASE":
                vert.co = _vadd(vert.co, _vmul(normals[i], -strength * w * 0.15))
                vert.co = _vadd(vert.co,
                                _vmul(_vsub(stamp, vert.co), w * 0.2))
            elif brush == "INFLATE":
                vert.co = _vadd(vert.co, _vmul(normals[i], strength * w * 0.2))
            elif brush == "MASK":
                vert.mask = max(vert.mask, min(1.0, w * strength * 2.0))
    if brush == "FACE_SET":
        face_set_id = max([p.face_set for p in mesh.polygons] + [0]) + 1
        for poly in mesh.polygons:
            c = mesh.face_center(poly)
            if any(_vlen(_vsub(c, s)) <= radius for s in stamps):
                poly.face_set = face_set_id
    _touch()
    return affected


def sculpt_dyntopo_stroke(mesh, center, radius=0.4):
    """Dyntopo: ストローク範囲の面だけを細分化する。"""
    center = _v(center)
    new_faces = []
    subdivided = 0
    for poly in mesh.polygons:
        c = mesh.face_center(poly)
        if _vlen(_vsub(c, center)) <= radius and len(poly.vertices) >= 3:
            vs = list(poly.vertices)
            mids = []
            for i in range(len(vs)):
                a = mesh.vertices[vs[i]].co
                b = mesh.vertices[vs[(i + 1) % len(vs)]].co
                mesh.vertices.append(FakeVert(_vmul(_vadd(a, b), 0.5)))
                mids.append(len(mesh.vertices) - 1)
            center_idx = len(mesh.vertices)
            mesh.vertices.append(FakeVert(c))
            for i in range(len(vs)):
                new_faces.append((vs[i], mids[i], center_idx,
                                  mids[i - 1]))
            subdivided += 1
        else:
            new_faces.append(tuple(poly.vertices))
    mesh.polygons = [FakePoly(f) for f in new_faces]
    mesh._rebuild_edges()
    _touch()
    return subdivided


def voxel_remesh(mesh, voxel_size=0.1):
    """ボクセルリメッシュ（均一な球面メッシュへの作り直しで近似）。"""
    lo, hi = mesh.bbox()
    center = _vmul(_vadd(lo, hi), 0.5)
    radius = max(_vlen(_vsub(hi, lo)) / 2.0, 0.1)
    segments = max(8, min(64, int(2 * math.pi * radius / voxel_size)))
    rings = max(4, segments // 2)
    new_mesh = make_uv_sphere_mesh(mesh.name, segments, rings, radius)
    # 元の bbox を保つよう軸ごとにスケールする（形の保存）
    half = _vmul(_vsub(hi, lo), 0.5)
    for vert in new_mesh.vertices:
        vert.co = Vec([center[k] + vert.co[k] / radius * max(half[k], 0.05)
                       for k in range(3)])
    mesh.vertices = new_mesh.vertices
    mesh.polygons = new_mesh.polygons
    mesh._rebuild_edges()
    _touch()
    return {"FINISHED"}


# ---------------------------------------------------------------------------
# トランスフォーム適用・原点操作
# ---------------------------------------------------------------------------

def apply_transform(obj, location=False, rotation=False, scale=False):
    """Apply Transform（数値をジオメトリへ焼き込む）。"""
    if obj.type != "MESH" or obj.data is None:
        return {"CANCELLED"}
    rot = _mat_from_euler(obj.rotation_euler)
    for vert in obj.data.vertices:
        co = _v(vert.co)
        if scale:
            co = Vec([co[0] * obj.scale[0], co[1] * obj.scale[1],
                      co[2] * obj.scale[2]])
        if rotation:
            co = _mat_vec(rot, co)
        if location:
            co = _vadd(co, obj.location)
        vert.co = co
    if scale:
        obj.scale = Vec([1.0, 1.0, 1.0])
    if rotation:
        obj.rotation_euler = Vec([0.0, 0.0, 0.0])
    if location:
        obj.location = Vec([0.0, 0.0, 0.0])
        obj.origin_offset = Vec([0.0, 0.0, 0.0])
    _touch()
    return {"FINISHED"}


def set_origin(obj, mode):
    """原点設定。mode: ORIGIN_GEOMETRY / ORIGIN_CURSOR。"""
    scene = _state["scene"]
    center_world = obj.geometry_center_world()
    if mode == "ORIGIN_GEOMETRY":
        obj.origin_offset = Vec([0.0, 0.0, 0.0])
        obj.location = _v(center_world)
    elif mode == "ORIGIN_CURSOR":
        cursor = _v(scene.cursor.location)
        # ジオメトリ中心は不変、原点だけカーソルへ
        delta = _vsub(center_world, cursor)
        inv_rot = _mat_transpose(_mat_from_euler(obj.rotation_euler))
        local_delta = _mat_vec(inv_rot, delta)
        local_delta = Vec([local_delta[i] / max(obj.scale[i], 1e-9)
                           for i in range(3)])
        mesh_center = obj.data.center() if obj.data else Vec([0, 0, 0])
        obj.origin_offset = _vsub(local_delta, mesh_center)
        obj.location = cursor
    _touch()
    return {"FINISHED"}


# ---------------------------------------------------------------------------
# シリアライズ（保存・開く・アペンド・リンク・FBX）
# ---------------------------------------------------------------------------

def _serialize_mesh(mesh):
    if mesh is None:
        return None
    layer = mesh.uv_layers[mesh.active_uv_index] if mesh.uv_layers else None
    return {
        "name": mesh.name,
        "verts": [list(v.co) for v in mesh.vertices],
        "faces": [list(p.vertices) for p in mesh.polygons],
        "seams": [list(e.vertices) for e in mesh.edges if e.use_seam],
        "face_materials": [p.material_index for p in mesh.polygons],
        "uv_islands": list(layer.face_islands) if layer else [],
        "uv_layers": [
            {
                "name": item.name,
                "face_uvs": [[list(uv) for uv in uvs] if uvs else []
                             for uvs in item.face_uvs],
                "face_islands": list(item.face_islands),
                "active_render": bool(item.active_render),
            }
            for item in mesh.uv_layers
        ],
        "active_uv_index": mesh.active_uv_index,
        "weights": [dict(v.weights) for v in mesh.vertices],
    }


def _deserialize_mesh(data):
    mesh = FakeMeshData(0, 0, data.get("name", ""))
    mesh.from_pydata(data.get("verts", []), [], data.get("faces", []))
    seam_keys = {tuple(s) for s in data.get("seams", [])}
    for e in mesh.edges:
        if e.vertices in seam_keys:
            e.use_seam = True
    for poly, mi in zip(mesh.polygons, data.get("face_materials", [])):
        poly.material_index = mi
    for vert, weights in zip(mesh.vertices, data.get("weights", [])):
        vert.weights = dict(weights)
    if data.get("uv_layers"):
        mesh.uv_layers = []
        for item in data["uv_layers"]:
            layer = FakeUVLayer(item.get("name", "UVMap"))
            layer.face_uvs = [[tuple(uv) for uv in uvs] if uvs else []
                              for uvs in item.get("face_uvs", [])]
            layer.face_islands = list(item.get("face_islands", []))
            layer.active_render = bool(item.get("active_render", False))
            mesh.uv_layers.append(layer)
        mesh.active_uv_index = min(
            int(data.get("active_uv_index", 0)), len(mesh.uv_layers) - 1)
    elif data.get("uv_islands"):
        layer = mesh.ensure_uv_layer()
        layer.face_islands = list(data["uv_islands"])
        _layout_islands(mesh, layer,
                        _uv_islands_from_seams(mesh))
    return mesh


def _serialize_object(obj, mesh_index=None):
    entry = {
        "name": obj.name, "type": obj.type,
        "location": list(obj.location),
        "rotation": list(obj.rotation_euler),
        "scale": list(obj.scale),
        "origin_offset": list(obj.origin_offset),
        "hidden": obj.hide_get(),
        "parent": obj.parent.name if obj.parent else None,
        "library": obj.library,
        "props": dict(obj._props),
        "modifiers": [],
        "materials": [s.material.name if s.material else None
                      for s in (obj.material_slots or
                                [FakeSlot(m) for m in
                                 getattr(obj.data, "materials", [])])],
        "vertex_groups": [g.name for g in obj.vertex_groups],
    }
    for mod in obj.modifiers:
        mod_entry = {"type": mod.type, "name": mod.name,
                     "show_viewport": mod.show_viewport}
        for key in ("levels", "render_levels", "width", "segments",
                    "limit_method", "use_clip", "use_mirror_merge",
                    "count", "thickness", "operation"):
            if hasattr(mod, key):
                mod_entry[key] = getattr(mod, key)
        if hasattr(mod, "use_axis"):
            mod_entry["use_axis"] = list(mod.use_axis)
        if hasattr(mod, "relative_offset_displace"):
            mod_entry["relative_offset_displace"] = list(
                mod.relative_offset_displace)
        if getattr(mod, "object", None) is not None:
            mod_entry["object"] = mod.object.name
        if mod.type == "NODES":
            mod_entry["node_group"] = (mod.node_group.name
                                       if mod.node_group else None)
            mod_entry["gn_values"] = {
                k: _jsonable_value(v)
                for k, v in (getattr(mod, "gn_values", {}) or {}).items()}
        entry["modifiers"].append(mod_entry)
    if obj.type == "MESH":
        entry["mesh"] = _serialize_mesh(obj.data)
        # リンク複製（メッシュ共有）を保存・復元で保つための参照
        if mesh_index is not None and obj.data is not None:
            entry["mesh_ref"] = mesh_index[id(obj.data)]
    elif obj.type == "LIGHT" and obj.data is not None:
        entry["light"] = {
            "type": obj.data.type, "energy": obj.data.energy,
            "color": list(obj.data.color),
            "use_shadow": obj.data.use_shadow,
        }
    elif obj.type == "CAMERA" and obj.data is not None:
        entry["camera"] = {
            "type": obj.data.type, "lens": obj.data.lens,
            "ortho_scale": obj.data.ortho_scale,
        }
    elif obj.type == "ARMATURE" and obj.data is not None:
        entry["bones"] = [
            {"name": b.name, "head": list(b.head), "tail": list(b.tail),
             "parent": b.parent, "use_connect": b.use_connect}
            for b in obj.data.edit_bones
        ]
    anim = getattr(obj, "animation_data", None)
    action = getattr(anim, "action", None) if anim else None
    entry["action"] = action.name if action else None
    return entry


def _serialize_action(action):
    return {
        "name": action.name, "use_fake_user": action.use_fake_user,
        "fcurves": [
            {"data_path": fc.data_path, "array_index": fc.array_index,
             "keys": [[kp.co[0], kp.co[1], kp.interpolation]
                      for kp in fc.keyframe_points],
             "modifiers": list(fc.modifiers)}
            for fc in action.fcurves
        ],
    }


def _mesh_index(objects):
    """オブジェクト群が参照するメッシュの共有インデックスを作る。

    返り値: ({id(mesh): 番号}, [シリアライズ済みメッシュ...])
    """
    index = {}
    meshes = []
    for obj in objects:
        if obj.type == "MESH" and obj.data is not None \
                and id(obj.data) not in index:
            index[id(obj.data)] = len(meshes)
            meshes.append(_serialize_mesh(obj.data))
    return index, meshes


def _jsonable_value(value):
    if isinstance(value, Vec):
        return [float(v) for v in value]
    if isinstance(value, (list, tuple)):
        return [float(v) if isinstance(v, (int, float)) else v
                for v in value]
    if isinstance(value, (int, float, bool, str)) or value is None:
        return value
    return str(value)


def _serialize_node_tree(tree):
    if tree is None:
        return None
    nodes = []
    for node in tree.nodes:
        nodes.append({
            "type": node.type, "name": node.name,
            "location": [float(v) for v in node.location],
            "label": getattr(node, "label", ""),
            "mute": bool(getattr(node, "mute", False)),
            "parent": node.parent.name if getattr(node, "parent", None)
            else None,
            "image": node.image.name
            if getattr(node, "image", None) is not None else None,
            "extension": getattr(node, "extension", None),
            "data_type": getattr(node, "data_type", None),
            "operation": getattr(node, "operation", None),
            "inputs": {key: _jsonable_value(sock.default_value)
                       for key, sock in node.inputs.items()},
        })
    links = [{"from": link.from_node.name,
              "from_socket": link.from_socket,
              "to": link.to_node.name, "to_socket": link.to_socket}
             for link in tree.links]
    return {"nodes": nodes, "links": links}


def _restore_tree_nodes(tree, tree_data, images_by_name):
    if not tree_data or tree is None:
        return
    by_name = {node.name: node for node in tree.nodes}
    for entry in tree_data.get("nodes", []):
        node = by_name.get(entry["name"])
        if node is None:
            node = tree.add_node(entry["type"], entry["name"])
            by_name[node.name] = node
        node.location = _v(entry.get("location", [0, 0, 0]))
        node.label = entry.get("label", "")
        node.mute = bool(entry.get("mute", False))
        if entry.get("extension") is not None:
            node.extension = entry["extension"]
        if entry.get("data_type") is not None:
            node.data_type = entry["data_type"]
        if entry.get("operation") is not None:
            node.operation = entry["operation"]
        if entry.get("image"):
            node.image = images_by_name.get(entry["image"])
        for key, value in entry.get("inputs", {}).items():
            if key in node.inputs:
                node.inputs[key].default_value = (
                    tuple(value) if isinstance(value, list) else value)
    for entry in tree_data.get("nodes", []):
        if entry.get("parent"):
            node = by_name.get(entry["name"])
            parent = by_name.get(entry["parent"])
            if node is not None and parent is not None:
                node.parent = parent
    tree.links = []
    for link_entry in tree_data.get("links", []):
        from_node = by_name.get(link_entry["from"])
        to_node = by_name.get(link_entry["to"])
        if from_node is None or to_node is None:
            continue
        try:
            tree.link(from_node, link_entry["from_socket"],
                      to_node, link_entry["to_socket"])
        except ValueError:
            continue


def _restore_node_tree(material, tree_data, images_by_name):
    if material.node_tree is None:
        return
    _restore_tree_nodes(material.node_tree, tree_data, images_by_name)


def serialize_scene():
    data = _state["data"]
    ctx = _state["context"]
    scene = _state["scene"]
    mesh_index, meshes = _mesh_index(list(data.objects))
    return {
        "format": "PL_STUB_BLEND_V1",
        "meshes": meshes,
        "objects": [_serialize_object(o, mesh_index) for o in data.objects],
        "collections": [
            {"name": c.name,
             "objects": [o.name for o in c.objects],
             "children": [ch.name for ch in c.children],
             "props": dict(getattr(c, "_props", {}))}
            for c in data.collections
        ],
        "materials": [
            {"name": m.name, "base_color": list(m.base_color()),
             "roughness": (m.principled().inputs["Roughness"].default_value
                           if m.principled() is not None else 0.5),
             "metallic": (m.principled().inputs["Metallic"].default_value
                          if m.principled() is not None else 0.0),
             "use_fake_user": m.use_fake_user,
             "node_tree": _serialize_node_tree(m.node_tree)}
            for m in data.materials
        ],
        "actions": [_serialize_action(a) for a in data.actions],
        "node_groups": [
            {"name": t.name,
             "group_inputs": [
                 {"name": e["name"], "type": e["type"],
                  "default": _jsonable_value(e.get("default")),
                  "min": e.get("min"), "max": e.get("max")}
                 for e in t.group_inputs],
             **(_serialize_node_tree(t) or {"nodes": [], "links": []})}
            for t in data.node_groups
        ],
        "images": [
            {"name": im.name, "filepath": im.filepath,
             "packed": im.packed_file is not None}
            for im in data.images
        ],
        "texts": [
            {"name": t.name, "body": t.as_string()} for t in data.texts
        ],
        "scene": {
            "frame_current": scene.frame_current,
            "frame_start": scene.frame_start,
            "frame_end": scene.frame_end,
            "cursor": list(scene.cursor.location),
            "markers": [{"name": m.name, "frame": m.frame}
                        for m in scene.timeline_markers],
            "render": {"engine": scene.render.engine,
                       "resolution_x": scene.render.resolution_x,
                       "resolution_y": scene.render.resolution_y,
                       "fps": scene.render.fps,
                       "filepath": scene.render.filepath,
                       "file_format": scene.render.image_settings.file_format},
            "workspace": ctx.workspace.name,
            "mode": ctx.mode,
            "selected": [o.name for o in data.objects if o.select_get()],
            "active": (ctx.view_layer.objects.active.name
                       if ctx.view_layer.objects.active else None),
        },
    }


def _deserialize_object(entry, materials_by_name, meshes=None):
    obj_type = entry["type"]
    if obj_type == "MESH":
        ref = entry.get("mesh_ref")
        if meshes is not None and ref is not None and ref < len(meshes):
            mesh_data = meshes[ref]
        else:
            mesh_data = _deserialize_mesh(entry.get("mesh") or {})
        slots = [materials_by_name.get(n) if n else None
                 for n in entry.get("materials", [])]
        if slots:
            mesh_data.materials = slots
    elif obj_type == "CAMERA":
        mesh_data = FakeCameraData(entry["name"])
        cam = entry.get("camera", {})
        mesh_data.type = cam.get("type", "PERSP")
        mesh_data.lens = cam.get("lens", 50.0)
        mesh_data.ortho_scale = cam.get("ortho_scale", 6.0)
    elif obj_type == "LIGHT":
        light = entry.get("light", {})
        mesh_data = FakeLightData(entry["name"], light.get("type", "POINT"))
        mesh_data.energy = light.get("energy", 1000.0)
        mesh_data.color = _v(light.get("color", [1, 1, 1]))
        mesh_data.use_shadow = light.get("use_shadow", True)
    elif obj_type == "ARMATURE":
        mesh_data = FakeArmatureData(entry["name"])
        for bone in entry.get("bones", []):
            mesh_data.add_edit_bone(
                bone["name"], _v(bone["head"]), _v(bone["tail"]),
                parent=bone.get("parent"),
                use_connect=bone.get("use_connect", False))
    else:
        mesh_data = None
    obj = FakeObject(entry["name"], obj_type, data=mesh_data)
    obj.location = _v(entry.get("location", [0, 0, 0]))
    obj.rotation_euler = _v(entry.get("rotation", [0, 0, 0]))
    obj.scale = _v(entry.get("scale", [1, 1, 1]))
    obj.origin_offset = _v(entry.get("origin_offset", [0, 0, 0]))
    obj._props = dict(entry.get("props", {}))
    obj._hidden = bool(entry.get("hidden", False))
    obj.library = entry.get("library")
    for group_name in entry.get("vertex_groups", []):
        obj.vertex_groups.new(group_name)
    return obj


def deserialize_scene(payload):
    data = _state["data"]
    ctx = _state["context"]
    scene = _state["scene"]
    factories = {
        "materials_new": data.materials.new,
        "actions_new": data.actions.new,
        "objects_new": data.objects.new,
        "collections_new": data.collections.new,
        "images_load": data.images.load,
        "images_new": data.images.new,
        "texts_new": data.texts.new,
        "node_groups_new": data.node_groups.new,
    }
    data.node_groups = DataList()
    data.node_groups.new = factories["node_groups_new"]
    node_groups_by_name = {}
    for entry in payload.get("node_groups", []):
        tree = data.node_groups.new(entry["name"])
        group_inputs = []
        for e in entry.get("group_inputs", []):
            default = e.get("default")
            group_inputs.append({
                "name": e["name"], "type": e["type"],
                "default": tuple(default) if isinstance(default, list)
                else default,
                "min": e.get("min"), "max": e.get("max")})
        tree.group_inputs = group_inputs
        group_input = tree.find("GROUP_INPUT")
        if group_input is not None:
            for e in group_inputs:
                group_input.outputs[e["name"]] = types.SimpleNamespace(
                    name=e["name"], type=e["type"])
        _restore_tree_nodes(tree, entry, {})
        node_groups_by_name[tree.name] = tree
    materials_by_name = {}
    for entry in payload.get("materials", []):
        mat = FakeMaterial(entry["name"])
        mat.set_base_color(tuple(entry.get("base_color", (1, 1, 1, 1))))
        bsdf = mat.principled()
        if bsdf is not None:
            if entry.get("roughness") is not None:
                bsdf.inputs["Roughness"].default_value = entry["roughness"]
            if entry.get("metallic") is not None:
                bsdf.inputs["Metallic"].default_value = entry["metallic"]
        mat.use_fake_user = entry.get("use_fake_user", False)
        materials_by_name[mat.name] = mat
    data.materials = DataList(materials_by_name.values())
    data.materials.new = factories["materials_new"]
    actions_by_name = {}
    for entry in payload.get("actions", []):
        action = FakeAction(entry["name"])
        action.use_fake_user = entry.get("use_fake_user", False)
        for fc_entry in entry.get("fcurves", []):
            fc = action.fcurve(fc_entry["data_path"],
                               fc_entry.get("array_index", 0))
            for frame, value, interp in fc_entry.get("keys", []):
                kp = fc.add_key(frame, value)
                kp.interpolation = interp
            fc.modifiers = list(fc_entry.get("modifiers", []))
        actions_by_name[entry["name"]] = action
    data.actions = DataList(actions_by_name.values())
    data.actions.new = factories["actions_new"]

    meshes = [_deserialize_mesh(m) for m in payload.get("meshes", [])]
    objects_by_name = {}
    new_objects = []
    for entry in payload.get("objects", []):
        obj = _deserialize_object(entry, materials_by_name, meshes)
        objects_by_name[obj.name] = obj
        new_objects.append(obj)
    # 親子・モディファイア参照・アクションの解決
    for entry, obj in zip(payload.get("objects", []), new_objects):
        if entry.get("parent"):
            obj.parent = objects_by_name.get(entry["parent"])
        for mod_entry in entry.get("modifiers", []):
            mod = obj.modifiers.new(mod_entry.get("name", mod_entry["type"]),
                                    mod_entry["type"])
            for key, value in mod_entry.items():
                if key in ("type", "name"):
                    continue
                if key == "object":
                    mod.object = objects_by_name.get(value)
                elif key == "node_group":
                    mod.node_group = node_groups_by_name.get(value)
                elif key == "gn_values":
                    mod.gn_values = {
                        k: tuple(v) if isinstance(v, list) else v
                        for k, v in (value or {}).items()}
                elif key == "use_axis":
                    mod.use_axis = tuple(value)
                elif key == "relative_offset_displace":
                    mod.relative_offset_displace = tuple(value)
                else:
                    setattr(mod, key, value)
        if entry.get("action"):
            anim = obj.animation_data_create()
            anim.action = actions_by_name.get(entry["action"])
    data.objects = DataList(new_objects)
    data.objects.new = factories["objects_new"]

    collections_by_name = {}
    for entry in payload.get("collections", []):
        col = FakeCollection(entry["name"])
        col._props = dict(entry.get("props", {}))
        collections_by_name[col.name] = col
    for entry in payload.get("collections", []):
        col = collections_by_name[entry["name"]]
        for oname in entry.get("objects", []):
            if oname in objects_by_name:
                col.objects.link(objects_by_name[oname])
        for cname in entry.get("children", []):
            if cname in collections_by_name:
                col.children.link(collections_by_name[cname])
    data.collections = DataList(collections_by_name.values())
    data.collections.new = factories["collections_new"]
    scene.collection = collections_by_name.get("Scene Collection")
    if scene.collection is None and data.collections:
        scene.collection = data.collections[0]

    data.images = DataList()
    data.images.load = factories["images_load"]
    data.images.new = factories["images_new"]
    images_by_name = {}
    for entry in payload.get("images", []):
        img = FakeImage(entry["name"], entry.get("filepath", ""))
        if entry.get("packed"):
            img.pack()
        data.images.append(img)
        images_by_name[img.name] = img
    for entry in payload.get("materials", []):
        mat = materials_by_name.get(entry["name"])
        if mat is not None:
            _restore_node_tree(mat, entry.get("node_tree"), images_by_name)
    data.texts = DataList()
    data.texts.new = factories["texts_new"]
    for entry in payload.get("texts", []):
        text = FakeText(entry["name"])
        text.write(entry.get("body", ""))
        data.texts.append(text)

    scene_info = payload.get("scene", {})
    scene.frame_current = scene_info.get("frame_current", 1)
    scene.frame_start = scene_info.get("frame_start", 1)
    scene.frame_end = scene_info.get("frame_end", 250)
    scene.cursor.location = _v(scene_info.get("cursor", [0, 0, 0]))
    scene.timeline_markers = [
        types.SimpleNamespace(name=m["name"], frame=m["frame"])
        for m in scene_info.get("markers", [])
    ]
    render_info = scene_info.get("render", {})
    scene.render.engine = render_info.get("engine", "BLENDER_EEVEE_NEXT")
    scene.render.resolution_x = render_info.get("resolution_x", 1920)
    scene.render.resolution_y = render_info.get("resolution_y", 1080)
    scene.render.fps = render_info.get("fps", 24)
    scene.render.filepath = render_info.get("filepath", "/tmp/")
    scene.render.image_settings.file_format = render_info.get(
        "file_format", "PNG")
    workspace_name = scene_info.get("workspace", "Layout")
    ctx.workspace.name = workspace_name
    ctx.screen.areas = _areas_for_workspace(workspace_name)
    scene.camera = objects_by_name.get("Camera")
    ctx.mode = scene_info.get("mode", "OBJECT")
    _sync_view_layer()
    selected_names = set(scene_info.get("selected", []))
    for obj in new_objects:
        obj._selected = obj.name in selected_names
    _sync_selection()
    active = objects_by_name.get(scene_info.get("active") or "")
    _set_active(active or objects_by_name.get("Cube") or
                (new_objects[0] if new_objects else None))
    _apply_animation(scene.frame_current)


def save_mainfile(filepath):
    payload = serialize_scene()
    directory = os.path.dirname(os.path.abspath(filepath))
    os.makedirs(directory, exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(payload, f)
    data = _state["data"]
    data.filepath = filepath
    data.is_saved = True
    return {"FINISHED"}


def open_mainfile(filepath):
    with open(filepath, encoding="utf-8") as f:
        payload = json.load(f)
    deserialize_scene(payload)
    data = _state["data"]
    data.filepath = filepath
    data.is_saved = True
    return {"FINISHED"}


def append_object(filepath, object_name, link=False):
    """別ファイルからオブジェクトを取り込む（Append / Link）。"""
    with open(filepath, encoding="utf-8") as f:
        payload = json.load(f)
    data = _state["data"]
    materials_by_name = {m.name: m for m in data.materials}
    for entry in payload.get("materials", []):
        if entry["name"] not in materials_by_name:
            mat = FakeMaterial(entry["name"])
            mat.set_base_color(tuple(entry.get("base_color", (1, 1, 1, 1))))
            data.materials.append(mat)
            materials_by_name[entry["name"]] = mat
    entry = next((o for o in payload.get("objects", [])
                  if o["name"] == object_name), None)
    if entry is None:
        return None
    obj = _deserialize_object(entry, materials_by_name)
    obj.name = _uniquify(obj.name, data._names(data.objects))
    if obj.data is not None and hasattr(obj.data, "name"):
        obj.data.name = obj.name
    if link:
        obj.library = filepath
    _add_object(obj)
    return obj


def export_fbx(filepath, use_selection=False, path_mode="AUTO",
               bake_anim=True):
    """FBX 書き出し（JSON マニフェストを .fbx として書く近似）。"""
    data = _state["data"]
    ctx = _state["context"]
    if use_selection:
        objects = [o for o in data.objects if o.select_get()]
    else:
        objects = list(data.objects)
    mesh_index, meshes = _mesh_index(objects)
    manifest = {
        "format": "PL_STUB_FBX_V1",
        "meshes": meshes,
        "objects": [_serialize_object(o, mesh_index) for o in objects],
        "materials": [
            {"name": m.name, "base_color": list(m.base_color()),
             "image": (m.node_tree.find("TEX_IMAGE").image.name
                       if m.node_tree is not None
                       and m.node_tree.find("TEX_IMAGE") is not None
                       and m.node_tree.find("TEX_IMAGE").image is not None
                       else None),
             "image_filepath": (
                 m.node_tree.find("TEX_IMAGE").image.filepath
                 if m.node_tree is not None
                 and m.node_tree.find("TEX_IMAGE") is not None
                 and m.node_tree.find("TEX_IMAGE").image is not None
                 else "")}
            for m in data.materials
        ],
        "actions": [_serialize_action(a) for a in data.actions]
        if bake_anim else [],
        "textures": [],
    }
    directory = os.path.dirname(os.path.abspath(filepath))
    os.makedirs(directory, exist_ok=True)
    if path_mode == "COPY":
        for image in data.images:
            tex_name = os.path.basename(image.filepath or image.name)
            if not tex_name.endswith((".png", ".jpg", ".jpeg")):
                tex_name += ".png"
            tex_path = os.path.join(directory, tex_name)
            image.save(tex_path)
            manifest["textures"].append(tex_name)
    if path_mode == "EMBED":
        for image in data.images:
            tex_name = os.path.basename(image.filepath or image.name)
            if not tex_name.endswith((".png", ".jpg", ".jpeg")):
                tex_name += ".png"
            manifest["textures"].append(tex_name)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(manifest, f)
    return {"FINISHED"}


def import_fbx(filepath):
    """FBX 読み戻し。取り込んだオブジェクト名のリストを返す。"""
    with open(filepath, encoding="utf-8") as f:
        manifest = json.load(f)
    data = _state["data"]
    materials_by_name = {m.name: m for m in data.materials}
    for entry in manifest.get("materials", []):
        if entry["name"] not in materials_by_name:
            mat = FakeMaterial(entry["name"])
            mat.set_base_color(tuple(entry.get("base_color", (1, 1, 1, 1))))
            data.materials.append(mat)
            materials_by_name[entry["name"]] = mat
        if entry.get("image"):
            mat = materials_by_name[entry["name"]]
            tex_name = entry["image"]
            fbx_dir = os.path.dirname(os.path.abspath(filepath))
            candidate = os.path.join(fbx_dir, os.path.basename(tex_name))
            image_filepath = candidate if os.path.exists(candidate) \
                else entry.get("image_filepath", "")
            image = next((im for im in data.images if im.name == tex_name),
                         None)
            if image is None:
                image = FakeImage(tex_name, image_filepath)
                data.images.append(image)
            if mat.node_tree is not None \
                    and mat.node_tree.find("TEX_IMAGE") is None:
                tex = mat.node_tree.add_node("TEX_IMAGE", "Image Texture")
                tex.image = image
                mat.node_tree.link(tex, "Color", mat.principled(),
                                   "Base Color")
    actions_by_name = {}
    for entry in manifest.get("actions", []):
        action = FakeAction(
            _uniquify(entry["name"], data._names(data.actions)))
        for fc_entry in entry.get("fcurves", []):
            fc = action.fcurve(fc_entry["data_path"],
                               fc_entry.get("array_index", 0))
            for frame, value, interp in fc_entry.get("keys", []):
                kp = fc.add_key(frame, value)
                kp.interpolation = interp
        data.actions.append(action)
        actions_by_name[entry["name"]] = action
    meshes = [_deserialize_mesh(m) for m in manifest.get("meshes", [])]
    imported = []
    objects_by_name = {}
    for entry in manifest.get("objects", []):
        obj = _deserialize_object(entry, materials_by_name, meshes)
        obj.name = _uniquify(obj.name, data._names(data.objects))
        objects_by_name[entry["name"]] = obj
        if entry.get("action"):
            anim = obj.animation_data_create()
            anim.action = actions_by_name.get(entry["action"])
        _add_object(obj)
        imported.append(obj.name)
    for entry in manifest.get("objects", []):
        obj = objects_by_name[entry["name"]]
        if entry.get("parent"):
            obj.parent = objects_by_name.get(entry["parent"])
        for mod_entry in entry.get("modifiers", []):
            mod = obj.modifiers.new(mod_entry.get("name", mod_entry["type"]),
                                    mod_entry["type"])
            if mod_entry.get("object"):
                mod.object = objects_by_name.get(mod_entry["object"])
    return imported


# ---------------------------------------------------------------------------
# bpy.ops の組み立て
# ---------------------------------------------------------------------------

def _make_ops():
    ops = types.SimpleNamespace()

    # -- object -------------------------------------------------------
    obj_ns = types.SimpleNamespace()

    def _select_all(action="SELECT"):
        data = _state["data"]
        ctx = _state["context"]
        if ctx.mode.startswith("EDIT") or ctx.mode == "POSE":
            active = ctx.view_layer.objects.active
            if active is not None and active.type == "MESH" and active.data:
                mesh = active.data
                if action == "SELECT":
                    for v in mesh.vertices:
                        v.select = True
                    for e in mesh.edges:
                        e.select = True
                    for p in mesh.polygons:
                        p.select = True
                elif action == "DESELECT":
                    _deselect_all_elements(mesh)
                elif action == "INVERT":
                    for v in mesh.vertices:
                        v.select = not v.select
                    _sync_element_selection(mesh)
            return {"FINISHED"}
        if action == "SELECT":
            for o in data.objects:
                o._selected = True
        elif action == "DESELECT":
            for o in data.objects:
                o._selected = False
        elif action == "INVERT":
            for o in data.objects:
                o._selected = not o._selected
        _sync_selection()
        return {"FINISHED"}

    def _object_delete():
        data = _state["data"]
        for obj in [o for o in data.objects if o.select_get()]:
            _remove_object(obj)
        return {"FINISHED"}

    def _object_duplicate(linked=False):
        data = _state["data"]
        ctx = _state["context"]
        selected = [o for o in data.objects if o.select_get()]
        new_objects = []
        for obj in selected:
            if linked:
                new_data = obj.data
            elif obj.type == "MESH" and obj.data is not None:
                new_data = copy.deepcopy(obj.data)
            else:
                new_data = copy.deepcopy(obj.data)
            new_obj = FakeObject(
                _uniquify(obj.name, data._names(data.objects)),
                obj.type, parent=obj.parent, data=new_data)
            if new_data is not None and hasattr(new_data, "name") \
                    and not linked:
                new_data.name = new_obj.name
            new_obj.location = _v(obj.location)
            new_obj.rotation_euler = _v(obj.rotation_euler)
            new_obj.scale = _v(obj.scale)
            new_obj.origin_offset = _v(obj.origin_offset)
            for slot in obj.material_slots:
                new_obj.material_slots.append(FakeSlot(slot.material))
            if new_obj.type == "MESH" and new_obj.data is not None \
                    and not linked:
                new_obj.data.materials = [
                    s.material for s in new_obj.material_slots]
            for mod in obj.modifiers:
                new_mod = new_obj.modifiers.new(mod.name, mod.type)
                for key, value in vars(mod).items():
                    if key not in ("type", "name"):
                        setattr(new_mod, key, copy.deepcopy(value))
            _add_object(new_obj)
            new_objects.append(new_obj)
        for o in data.objects:
            o._selected = o in new_objects
        _sync_selection()
        if new_objects:
            _set_active(new_objects[-1])
        _touch()
        return {"FINISHED"}

    def _object_join():
        ctx = _state["context"]
        data = _state["data"]
        active = ctx.view_layer.objects.active
        if active is None:
            return {"CANCELLED"}
        others = [o for o in data.objects
                  if o.select_get() and o is not active]
        mesh_join(active, others)
        active._selected = True
        _sync_selection()
        _set_active(active)
        return {"FINISHED"}

    def _mode_set(mode="OBJECT"):
        ctx = _state["context"]
        active = ctx.view_layer.objects.active
        if mode == "EDIT":
            if active is not None and active.library:
                return {"CANCELLED"}
            if active is not None and active.type == "ARMATURE":
                ctx.mode = "EDIT_ARMATURE"
            else:
                ctx.mode = "EDIT_MESH"
        elif mode == "POSE":
            ctx.mode = "POSE"
        elif mode == "SCULPT":
            ctx.mode = "SCULPT"
        elif mode == "WEIGHT_PAINT":
            ctx.mode = "PAINT_WEIGHT"
        else:
            ctx.mode = "OBJECT"
        return {"FINISHED"}

    def _modifier_add(type="SUBSURF"):
        ctx = _state["context"]
        active = ctx.view_layer.objects.active
        if active is None:
            return {"CANCELLED"}
        name = type.title()
        active.modifiers.new(name, type)
        _touch()
        return {"FINISHED"}

    def _modifier_remove(modifier=None):
        ctx = _state["context"]
        active = ctx.view_layer.objects.active
        if active is None:
            return {"CANCELLED"}
        for mod in list(active.modifiers):
            if mod.name == modifier or modifier is None:
                active.modifiers.remove(mod)
                break
        _touch()
        return {"FINISHED"}

    def _modifier_apply(modifier=None):
        ctx = _state["context"]
        active = ctx.view_layer.objects.active
        if active is None:
            return {"CANCELLED"}
        for mod in list(active.modifiers):
            if mod.name == modifier:
                return apply_modifier(active, mod)
        return {"CANCELLED"}

    def _transform_apply(location=False, rotation=False, scale=False):
        ctx = _state["context"]
        active = ctx.view_layer.objects.active
        if active is None:
            return {"CANCELLED"}
        return apply_transform(active, location, rotation, scale)

    def _origin_set(type="ORIGIN_GEOMETRY"):
        ctx = _state["context"]
        active = ctx.view_layer.objects.active
        if active is None:
            return {"CANCELLED"}
        return set_origin(active, type)

    def _shade_smooth():
        ctx = _state["context"]
        active = ctx.view_layer.objects.active
        if active is not None and active.type == "MESH" and active.data:
            for poly in active.data.polygons:
                poly.use_smooth = True
        _touch()
        return {"FINISHED"}

    def _parent_set(type="OBJECT"):
        ctx = _state["context"]
        data = _state["data"]
        active = ctx.view_layer.objects.active
        if active is None:
            return {"CANCELLED"}
        children = [o for o in data.objects
                    if o.select_get() and o is not active]
        for child in children:
            child.parent = active
            if type in ("ARMATURE_AUTO", "ARMATURE"):
                mod = child.modifiers.new("Armature", "ARMATURE")
                mod.object = active
                if type == "ARMATURE_AUTO":
                    automatic_weights(child, active)
        _touch()
        return {"FINISHED"}

    def _parent_clear(type="CLEAR"):
        data = _state["data"]
        for obj in data.objects:
            if obj.select_get():
                obj.parent = None
        _touch()
        return {"FINISHED"}

    obj_ns.select_all = _select_all
    obj_ns.delete = _object_delete
    obj_ns.duplicate = _object_duplicate
    obj_ns.join = _object_join
    obj_ns.mode_set = _mode_set
    obj_ns.modifier_add = _modifier_add
    obj_ns.modifier_remove = _modifier_remove
    obj_ns.modifier_apply = _modifier_apply
    obj_ns.transform_apply = _transform_apply
    obj_ns.origin_set = _origin_set
    obj_ns.shade_smooth = _shade_smooth
    obj_ns.parent_set = _parent_set
    obj_ns.parent_clear = _parent_clear
    ops.object = obj_ns

    # -- mesh ---------------------------------------------------------
    mesh_ns = types.SimpleNamespace()

    def _primitive_add(kind, **kwargs):
        ctx = _state["context"]
        scene = _state["scene"]
        data = _state["data"]
        location = kwargs.pop("location", None)
        if location is None:
            location = _v(scene.cursor.location)
        builder = PRIMITIVE_BUILDERS[kind]
        base_name = PRIMITIVE_OBJECT_NAMES[kind]
        name = _uniquify(base_name, data._names(data.objects))
        mesh = builder(name, **kwargs)
        if ctx.mode == "EDIT_MESH":
            active = ctx.view_layer.objects.active
            if active is not None and active.type == "MESH":
                target = active.data
                offset = len(target.vertices)
                inv_rot = _mat_transpose(
                    _mat_from_euler(active.rotation_euler))
                for vert in mesh.vertices:
                    world = _vadd(_v(location), vert.co)
                    local = _mat_vec(inv_rot,
                                     _vsub(world, active.location))
                    local = Vec([local[i] / max(active.scale[i], 1e-9)
                                 for i in range(3)])
                    new_vert = FakeVert(local)
                    new_vert.select = True
                    target.vertices.append(new_vert)
                for poly in mesh.polygons:
                    new_poly = FakePoly(
                        tuple(v + offset for v in poly.vertices))
                    new_poly.select = True
                    target.polygons.append(new_poly)
                target._rebuild_edges()
                _touch()
                return {"FINISHED"}
        obj = FakeObject(name, "MESH", data=mesh)
        obj.location = _v(location)
        _add_object(obj)
        for o in data.objects:
            o._selected = o is obj
        _sync_selection()
        _set_active(obj)
        return {"FINISHED"}

    mesh_ns.primitive_cube_add = lambda **kw: _primitive_add("cube", **kw)
    mesh_ns.primitive_plane_add = lambda **kw: _primitive_add("plane", **kw)
    mesh_ns.primitive_uv_sphere_add = lambda **kw: _primitive_add(
        "uv_sphere", **kw)
    mesh_ns.primitive_ico_sphere_add = lambda **kw: _primitive_add(
        "ico_sphere", **kw)
    mesh_ns.primitive_cylinder_add = lambda **kw: _primitive_add(
        "cylinder", **kw)
    mesh_ns.primitive_cone_add = lambda **kw: _primitive_add("cone", **kw)
    mesh_ns.primitive_torus_add = lambda **kw: _primitive_add("torus", **kw)
    mesh_ns.primitive_grid_add = lambda **kw: _primitive_add("grid", **kw)
    mesh_ns.primitive_circle_add = lambda **kw: _primitive_add(
        "circle", **kw)
    mesh_ns.primitive_monkey_add = lambda **kw: _primitive_add(
        "monkey", **kw)

    def _active_mesh():
        ctx = _state["context"]
        active = ctx.view_layer.objects.active
        if active is not None and active.type == "MESH":
            return active
        return None

    def _select_mode(type="VERT"):
        ctx = _state["context"]
        ctx.tool_settings.mesh_select_mode = (
            type == "VERT", type == "EDGE", type == "FACE")
        return {"FINISHED"}

    def _mesh_delete(type="VERT"):
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        return mesh_delete(obj.data, type)

    def _mesh_dissolve(type="VERT"):
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        if type == "VERT":
            return mesh_dissolve_verts(obj.data)
        return {"CANCELLED"}

    def _mesh_merge(type="CENTER"):
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        at = "LAST" if type == "LAST" else "CENTER"
        return mesh_merge(obj.data, at)

    def _mesh_merge_by_distance(threshold=0.0001):
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        mesh_merge_by_distance(obj.data, threshold)
        return {"FINISHED"}

    def _mesh_separate(type="SELECTED"):
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        new_obj = mesh_separate(obj)
        return {"FINISHED"} if new_obj else {"CANCELLED"}

    def _mesh_extrude(offset=(0, 0, 1)):
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        return mesh_extrude(obj.data, offset)

    def _mesh_inset(thickness=0.1):
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        return mesh_inset(obj.data, thickness)

    def _mesh_bevel(offset=0.1, segments=1):
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        return mesh_bevel_edges(obj.data, offset, segments)

    def _mesh_loopcut(axis=2, cuts=1):
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        mesh_loopcut(obj.data, axis, cuts)
        return {"FINISHED"}

    def _mesh_knife():
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        selected = _selected_faces(obj.data)
        if not selected:
            return {"CANCELLED"}
        return mesh_knife(obj.data, selected[0])

    def _mesh_fill():
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        return mesh_fill(obj.data)

    def _mesh_bridge():
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        return mesh_bridge(obj.data)

    def _mesh_rip(offset=(0.3, 0, 0)):
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        return mesh_rip(obj.data, offset)

    def _mesh_split(offset=(0, 0, 0.3)):
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        return mesh_split(obj.data, offset)

    def _mesh_triangulate():
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        return mesh_triangulate(obj.data)

    def _mesh_flip_normals():
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        return mesh_flip_normals(obj.data)

    def _mesh_normals_consistent():
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        return mesh_normals_make_consistent(obj.data)

    def _mesh_select_non_manifold():
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        mesh_select_non_manifold(obj.data)
        return {"FINISHED"}

    def _mesh_mark_seam(clear=False):
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        for e in obj.data.edges:
            if e.select:
                e.use_seam = not clear
        _touch()
        return {"FINISHED"}

    def _mesh_edge_slide(factor=0.3):
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        return mesh_edge_slide(obj.data, factor)

    def _mesh_duplicate():
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        return mesh_duplicate_verts(obj.data)

    def _mesh_rotate(axis=2, degrees=30.0, pivot=None):
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        return mesh_rotate_verts(obj.data, axis, degrees, pivot)

    def _mesh_loopcut_at(axis=2, position=0.0, loop_id=None):
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        _split_mesh_by_plane(obj.data, axis, position, loop_id)
        _touch()
        return {"FINISHED"}

    mesh_ns.select_mode = _select_mode
    mesh_ns.delete = _mesh_delete
    mesh_ns.dissolve = _mesh_dissolve
    mesh_ns.merge = _mesh_merge
    mesh_ns.merge_by_distance = _mesh_merge_by_distance
    mesh_ns.separate = _mesh_separate
    mesh_ns.extrude_region = _mesh_extrude
    mesh_ns.inset = _mesh_inset
    mesh_ns.bevel = _mesh_bevel
    mesh_ns.loopcut = _mesh_loopcut
    mesh_ns.knife = _mesh_knife
    mesh_ns.edge_face_add = _mesh_fill
    mesh_ns.bridge_edge_loops = _mesh_bridge
    mesh_ns.rip_edge = _mesh_rip
    mesh_ns.split = _mesh_split
    mesh_ns.triangulate = _mesh_triangulate
    mesh_ns.flip_normals = _mesh_flip_normals
    mesh_ns.normals_make_consistent = _mesh_normals_consistent
    mesh_ns.select_non_manifold = _mesh_select_non_manifold
    mesh_ns.mark_seam = lambda: _mesh_mark_seam(False)
    mesh_ns.clear_seam = lambda: _mesh_mark_seam(True)
    mesh_ns.edge_slide = _mesh_edge_slide
    mesh_ns.duplicate = _mesh_duplicate
    mesh_ns.rotate = _mesh_rotate
    mesh_ns.loopcut_at = _mesh_loopcut_at
    ops.mesh = mesh_ns

    # -- uv ------------------------------------------------------------
    uv_ns = types.SimpleNamespace()

    def _uv_op(func, **kwargs):
        obj = _active_mesh()
        if obj is None:
            return {"CANCELLED"}
        func(obj.data, **kwargs)
        return {"FINISHED"}

    uv_ns.unwrap = lambda: _uv_op(uv_unwrap)
    uv_ns.cube_project = lambda: _uv_op(uv_cube_project)
    uv_ns.cylinder_project = lambda: _uv_op(uv_cylinder_project)
    uv_ns.sphere_project = lambda: _uv_op(uv_sphere_project)
    uv_ns.smart_project = lambda angle_limit=66.0: _uv_op(
        uv_smart_project, angle_limit_deg=angle_limit)
    uv_ns.average_islands_scale = lambda: _uv_op(uv_average_island_scale)
    uv_ns.pack_islands = lambda margin=0.01, rotate=False: _uv_op(
        uv_pack_islands, margin=margin, rotate=rotate)
    ops.uv = uv_ns

    # -- transform ------------------------------------------------------
    tr_ns = types.SimpleNamespace()

    def _translate(value=(0, 0, 0)):
        ctx = _state["context"]
        data = _state["data"]
        if ctx.mode == "EDIT_MESH":
            obj = _active_mesh()
            if obj is None:
                return {"CANCELLED"}
            radius = (ctx.tool_settings.proportional_size
                      if ctx.tool_settings.use_proportional_edit else None)
            return mesh_translate_verts(obj.data, value, radius)
        if ctx.mode == "POSE":
            active = ctx.view_layer.objects.active
            if active is not None and active.type == "ARMATURE":
                for pose in active.data.pose_bones.values():
                    pose.location = _vadd(pose.location, _v(value))
                _touch()
            return {"FINISHED"}
        for obj in data.objects:
            if obj.select_get():
                obj.location = _vadd(obj.location, _v(value))
        _touch()
        return {"FINISHED"}

    def _rotate(value=0.0, orient_axis="Z"):
        ctx = _state["context"]
        data = _state["data"]
        axis = {"X": 0, "Y": 1, "Z": 2}[orient_axis]
        if ctx.mode == "POSE":
            active = ctx.view_layer.objects.active
            if active is not None and active.type == "ARMATURE":
                for pose in active.data.pose_bones.values():
                    pose.rotation_euler[axis] += value
                _touch()
            return {"FINISHED"}
        for obj in data.objects:
            if obj.select_get():
                obj.rotation_euler[axis] += value
        _touch()
        return {"FINISHED"}

    def _resize(value=(1, 1, 1)):
        data = _state["data"]
        for obj in data.objects:
            if obj.select_get():
                obj.scale = Vec([obj.scale[i] * value[i] for i in range(3)])
        _touch()
        return {"FINISHED"}

    tr_ns.translate = _translate
    tr_ns.rotate = _rotate
    tr_ns.resize = _resize
    ops.transform = tr_ns

    # -- view3d -----------------------------------------------------------
    view_ns = types.SimpleNamespace()

    def _view3d_space():
        ctx = _state["context"]
        for area in ctx.screen.areas:
            if area.type == "VIEW_3D":
                return area.space
        return None

    def _view_axis(type="FRONT"):
        space = _view3d_space()
        if space is None:
            return {"CANCELLED"}
        eulers = {
            "FRONT": (math.radians(90), 0.0, 0.0),
            "BACK": (math.radians(90), 0.0, math.radians(180)),
            "RIGHT": (math.radians(90), 0.0, math.radians(90)),
            "LEFT": (math.radians(90), 0.0, math.radians(-90)),
            "TOP": (0.0, 0.0, 0.0),
            "BOTTOM": (math.radians(180), 0.0, 0.0),
        }
        euler = eulers.get(type, (0.0, 0.0, 0.0))
        space.region_3d.view_rotation = _euler_to_quat(euler)
        space.region_3d.view_perspective = "ORTHO"
        return {"FINISHED"}

    def _view_persp_ortho():
        space = _view3d_space()
        if space is None:
            return {"CANCELLED"}
        current = space.region_3d.view_perspective
        space.region_3d.view_perspective = (
            "ORTHO" if current == "PERSP" else "PERSP")
        return {"FINISHED"}

    def _view_selected():
        space = _view3d_space()
        ctx = _state["context"]
        active = ctx.view_layer.objects.active
        if space is None or active is None:
            return {"CANCELLED"}
        space.region_3d.view_location = active.geometry_center_world()
        space.region_3d.view_distance = 4.0
        return {"FINISHED"}

    def _view_all():
        space = _view3d_space()
        data = _state["data"]
        if space is None:
            return {"CANCELLED"}
        centers = [o.geometry_center_world() for o in data.objects
                   if o.type == "MESH"]
        if centers:
            avg = Vec([0.0, 0.0, 0.0])
            for c in centers:
                avg = _vadd(avg, c)
            space.region_3d.view_location = _vmul(
                avg, 1.0 / len(centers))
        space.region_3d.view_distance = 12.0
        return {"FINISHED"}

    def _view_camera():
        space = _view3d_space()
        if space is None:
            return {"CANCELLED"}
        space.region_3d.view_perspective = "CAMERA"
        return {"FINISHED"}

    def _camera_to_view():
        scene = _state["scene"]
        space = _view3d_space()
        cam = scene.camera
        if cam is None or space is None:
            return {"CANCELLED"}
        euler = _quat_to_euler(space.region_3d.view_rotation)
        cam.rotation_euler = euler
        rot = _mat_from_euler(euler)
        forward = _mat_vec(rot, Vec([0.0, 0.0, -1.0]))
        cam.location = _vsub(
            space.region_3d.view_location,
            _vmul(forward, space.region_3d.view_distance))
        _touch()
        return {"FINISHED"}

    view_ns.view_axis = _view_axis
    view_ns.view_persp_ortho = _view_persp_ortho
    view_ns.view_selected = _view_selected
    view_ns.view_all = _view_all
    view_ns.view_camera = _view_camera
    view_ns.camera_to_view = _camera_to_view
    ops.view3d = view_ns

    # -- armature / pose ---------------------------------------------------
    arm_ns = types.SimpleNamespace()

    def _armature_add():
        data = _state["data"]
        scene = _state["scene"]
        name = _uniquify("Armature", data._names(data.objects))
        arm_data = FakeArmatureData(name)
        cursor = _v(scene.cursor.location)
        arm_data.add_edit_bone(
            "Bone", cursor, _vadd(cursor, Vec([0.0, 0.0, 1.0])))
        obj = FakeObject(name, "ARMATURE", data=arm_data)
        _add_object(obj)
        for o in data.objects:
            o._selected = o is obj
        _sync_selection()
        _set_active(obj)
        return {"FINISHED"}

    def _bone_extrude(offset=(0, 0, 1.0)):
        ctx = _state["context"]
        active = ctx.view_layer.objects.active
        if active is None or active.type != "ARMATURE":
            return {"CANCELLED"}
        arm_data = active.data
        # 最後に追加されたボーンの先端から押し出す（選択の簡略化）
        parent = arm_data.edit_bones[-1] if arm_data.edit_bones else None
        if parent is None:
            return {"CANCELLED"}
        name = _uniquify("Bone", set(arm_data.bone_names()))
        arm_data.add_edit_bone(
            name, _v(parent.tail), _vadd(parent.tail, _v(offset)),
            parent=parent.name, use_connect=True)
        _touch()
        return {"FINISHED"}

    def _bone_symmetrize():
        ctx = _state["context"]
        active = ctx.view_layer.objects.active
        if active is None or active.type != "ARMATURE":
            return {"CANCELLED"}
        arm_data = active.data
        for bone in list(arm_data.edit_bones):
            if bone.name.endswith(".L"):
                new_name = bone.name[:-2] + ".R"
                if arm_data.get_bone(new_name) is None:
                    head = _v(bone.head)
                    tail = _v(bone.tail)
                    head[0] = -head[0]
                    tail[0] = -tail[0]
                    parent = bone.parent
                    if parent and parent.endswith(".L"):
                        parent = parent[:-2] + ".R"
                    arm_data.add_edit_bone(
                        new_name, head, tail, parent,
                        bone.use_connect)
        _touch()
        return {"FINISHED"}

    arm_ns.armature_add = _armature_add
    arm_ns.extrude = _bone_extrude
    arm_ns.symmetrize = _bone_symmetrize
    ops.armature = arm_ns

    pose_ns = types.SimpleNamespace()

    def _pose_transforms_clear():
        ctx = _state["context"]
        active = ctx.view_layer.objects.active
        if active is not None and active.type == "ARMATURE":
            for pose in active.data.pose_bones.values():
                pose.rotation_euler = Vec([0.0, 0.0, 0.0])
                pose.location = Vec([0.0, 0.0, 0.0])
                pose.scale = Vec([1.0, 1.0, 1.0])
            _touch()
        return {"FINISHED"}

    pose_ns.transforms_clear = _pose_transforms_clear
    ops.pose = pose_ns

    # -- sculpt --------------------------------------------------------------
    sculpt_ns = types.SimpleNamespace()

    def _sculpt_stroke(brush=None, center=(0, 0, 1), radius=None,
                       strength=None, delta=None, end=None):
        ctx = _state["context"]
        active = ctx.view_layer.objects.active
        if active is None or active.type != "MESH":
            return {"CANCELLED"}
        settings = ctx.tool_settings.sculpt
        sculpt_stroke(
            active.data, brush or settings.brush, center,
            radius=radius if radius is not None else 0.5,
            strength=strength if strength is not None else settings.strength,
            delta=delta, end=end, spacing=settings.spacing,
            symmetry_x=settings.use_symmetry_x,
            falloff=settings.falloff)
        return {"FINISHED"}

    sculpt_ns.brush_stroke = _sculpt_stroke
    ops.sculpt = sculpt_ns

    # -- wm / render / export -------------------------------------------------
    wm_ns = types.SimpleNamespace()

    def _save_as(filepath):
        return save_mainfile(filepath)

    def _save():
        data = _state["data"]
        if not data.filepath:
            return {"CANCELLED"}
        return save_mainfile(data.filepath)

    def _open(filepath):
        return open_mainfile(filepath)

    def _new_file():
        fresh = _build()
        bpy = sys.modules["bpy"]
        bpy.data = fresh.data
        bpy.context = fresh.context
        bpy.app = fresh.app
        bpy.ops = fresh.ops
        _state["data"] = fresh.data
        _state["context"] = fresh.context
        _state["scene"] = fresh.context.scene
        return {"FINISHED"}

    def _append(filepath, object_name, link=False):
        obj = append_object(filepath, object_name, link=link)
        return {"FINISHED"} if obj else {"CANCELLED"}

    def _pack_all():
        data = _state["data"]
        for image in data.images:
            image.pack()
        _touch()
        return {"FINISHED"}

    wm_ns.save_as_mainfile = _save_as
    wm_ns.save_mainfile = _save
    wm_ns.open_mainfile = _open
    wm_ns.read_factory_settings = _new_file
    wm_ns.append = _append
    ops.wm = wm_ns

    file_ns = types.SimpleNamespace()
    file_ns.pack_all = _pack_all
    ops.file = file_ns

    render_ns = types.SimpleNamespace()

    def _render(animation=False, write_still=False):
        scene = _state["scene"]
        if animation:
            return _render_animation()
        image = render_image()
        if write_still:
            image.save(scene.render.filepath)
        return {"FINISHED"}

    def _render_animation():
        scene = _state["scene"]
        frames = scene.frame_end - scene.frame_start + 1
        path = scene.render.filepath
        if not path.endswith((".mp4", ".mov", ".mkv")):
            path = path.rstrip("/") + "/animation.mp4"
        directory = os.path.dirname(os.path.abspath(path))
        os.makedirs(directory, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"format": "PL_STUB_VIDEO", "frames": frames,
                       "fps": scene.render.fps}, f)
        scene.render.filepath = path
        return {"FINISHED"}

    render_ns.render = _render
    render_ns.opengl = lambda animation=False: (
        _render_animation() if animation else _render())
    ops.render = render_ns

    export_ns = types.SimpleNamespace()
    export_ns.fbx = lambda filepath, **kw: export_fbx(filepath, **kw)
    ops.export_scene = export_ns
    import_ns = types.SimpleNamespace()
    import_ns.fbx = lambda filepath: (
        {"FINISHED"} if import_fbx(filepath) else {"CANCELLED"})
    ops.import_scene = import_ns

    # -- screen ---------------------------------------------------------------
    screen_ns = types.SimpleNamespace()

    def _workspace_switch(name):
        ctx = _state["context"]
        ctx.workspace.name = name
        ctx.screen.areas = _areas_for_workspace(name)
        return {"FINISHED"}

    screen_ns.workspace_switch = _workspace_switch
    ops.screen = screen_ns

    return ops
