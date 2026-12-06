"""操作補助マーカーの解決ロジック（bpy 非依存・テスト可能）。

Lesson データの各 Step は、初心者向けの補助情報を任意で持つ:

- ``location``: 操作場所の表示名（例: "3Dビューポート"、
  "プロパティエディター > モディファイアープロパティ"）。
  パネルの【場所：…】表示とビューポートバナーに使う。
- ``focus``: 「操作先を表示」ボタンの対象定義。
    {"kind": "object", "name": "Cube"}
        そのオブジェクトを選択・アクティブ化し、視点を寄せる。
    {"kind": "properties", "context": "MODIFIER"}
        プロパティエディターの該当タブへ切り替える。

``focus`` が無い／解釈できない Step ではボタンを出さない。
ここでは「データから何をすべきか決める」ことだけを行い、
実際の bpy 操作は operators 側が担う。
"""

# プロパティエディターのタブ（SpaceProperties.context の列挙値）
PROPERTIES_CONTEXTS = frozenset(
    {
        "TOOL",
        "RENDER",
        "OUTPUT",
        "SCENE",
        "WORLD",
        "VIEW_LAYER",
        "OBJECT",
        "CONSTRAINT",
        "MODIFIER",
        "PARTICLES",
        "PHYSICS",
        "DATA",
        "MATERIAL",
        "TEXTURE",
    }
)


def step_location(step):
    """Step の操作場所（表示名）を返す。未定義なら空文字列。"""
    if not isinstance(step, dict):
        return ""
    return str(step.get("location") or "").strip()


def resolve_focus(step):
    """Step の focus 定義を検証し、実行可能な形へ正規化して返す。

    対象を決められない場合は None（=「操作先を表示」ボタンを出さない）。
    返り値:
      {"kind": "object", "name": <オブジェクト名>}
      {"kind": "properties", "context": <タブ列挙値>}
    """
    if not isinstance(step, dict):
        return None
    focus = step.get("focus")
    if not isinstance(focus, dict):
        return None
    kind = str(focus.get("kind") or "").strip().lower()
    if kind == "object":
        name = str(focus.get("name") or "").strip()
        if name:
            return {"kind": "object", "name": name}
        return None
    if kind == "properties":
        context = str(focus.get("context") or "").strip().upper()
        if context in PROPERTIES_CONTEXTS:
            return {"kind": "properties", "context": context}
        return None
    return None


def current_step(module, step_index):
    """Module と手順位置から現在の Step を返す（範囲外は丸める）。"""
    if not isinstance(module, dict):
        return None
    steps = module.get("steps") or []
    if not steps:
        return None
    idx = max(0, min(int(step_index or 0), len(steps) - 1))
    return steps[idx]


def banner_lines(module, step_index):
    """ビューポートバナー／パネル用の表示行を組み立てる。

    返り値: {"header": str, "location": str, "instruction": str,
            "step_index": int, "step_count": int} または None
    （Module や手順が無い場合）。
    """
    step = current_step(module, step_index)
    if step is None:
        return None
    steps = module.get("steps") or []
    idx = max(0, min(int(step_index or 0), len(steps) - 1))
    return {
        "header": f"いまやること {module.get('id', '')} 手順 {idx + 1} / {len(steps)}",
        "location": step_location(step),
        "instruction": str(step.get("instruction") or ""),
        "step_index": idx,
        "step_count": len(steps),
    }
