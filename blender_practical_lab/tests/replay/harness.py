"""解答リプレイ検証ハーネス本体（Blender）。

各 Module について「初期状態の構築 → 判定（適用前）→ 解答スクリプト
適用 → 判定（適用後）」を回し、手順どおり操作すれば Clear 条件を
満たせることを機械的に裏付ける。

判定は本体の判定エンジン（validators/engine.py）をそのまま使う。
判定ロジックの複製はしない。

検証の2段構え:
- Tier1（自動検証）: 自動判定条件（STATE / PROPERTY / STRUCTURE /
  CUSTOM）を持つ Module。適用前は自動条件部分が未達成（全 PASS で
  ない）、適用後は全 PASS であることを assert する。MANUAL / VISUAL
  条件は対象外として件数を明示する。
- Tier2（実行検証）: MANUAL / VISUAL のみの Module。解答スクリプトが
  例外なく実行でき、手順が述べる到達状態を check() が assert する。

「適用前」の判定は、学習者が Module 開始直後に「確認する」を押した
状態を再現する（確認ボタン記録を付けてから判定する。本体の
PL_OT_Check と同じ順序）。選択履歴の蓄積は core/watcher.py の
ポーリング処理（選択中＋アクティブを記述子で記録）を再現する。

実行入口は run_replay.py。既存の run_tests.py とは独立。
"""

import importlib
import os
import sys
import tempfile
import traceback
import types

_HERE = os.path.dirname(os.path.abspath(__file__))
_TESTS_DIR = os.path.dirname(_HERE)
_PACKAGE_DIR = os.path.dirname(_TESTS_DIR)

sys.path.insert(0, _TESTS_DIR)
import bpy_stub  # noqa: E402

bpy_stub.install()

# パッケージの __init__.py（UI 登録を含む）は実行せず、サブパッケージだけ
# 読み込む（run_tests.py と同じ足場）
_pkg = types.ModuleType("blender_practical_lab")
_pkg.__path__ = [_PACKAGE_DIR]
sys.modules["blender_practical_lab"] = _pkg


def _load_subpackage(name, rel_dir):
    init_file = os.path.join(_PACKAGE_DIR, rel_dir, "__init__.py")
    spec = importlib.util.spec_from_file_location(
        name, init_file,
        submodule_search_locations=[os.path.join(_PACKAGE_DIR, rel_dir)],
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_load_subpackage("blender_practical_lab.core", "core")
_load_subpackage("blender_practical_lab.validators", "validators")
_load_subpackage(
    "blender_practical_lab.validators.custom",
    os.path.join("validators", "custom"),
)
_load_subpackage("blender_practical_lab.operators", "operators")

loader = importlib.import_module("blender_practical_lab.core.loader")
session_mod = importlib.import_module("blender_practical_lab.core.session")
identity = importlib.import_module("blender_practical_lab.core.identity")
watcher = importlib.import_module("blender_practical_lab.core.watcher")
engine = importlib.import_module("blender_practical_lab.validators.engine")
scene_factory = importlib.import_module(
    "blender_practical_lab.operators.scene_factory")

bpy = sys.modules["bpy"]

AUTO_TYPES = {"STATE", "PROPERTY", "STRUCTURE", "CUSTOM"}


# ---------------------------------------------------------------------------
# Module の読み込みと分類
# ---------------------------------------------------------------------------

def load_all_modules():
    """カタログ順に [(lesson_id, module_dict), ...] を返す。"""
    result = []
    for entry in loader.catalog_lessons():
        lesson_id = entry.get("id")
        lesson_data = loader.load_lesson(lesson_id)
        if not lesson_data:
            continue
        for module in loader.get_modules(lesson_data):
            result.append((lesson_id, module))
    return result


def classify(module):
    """自動判定条件を持てば Tier1、それ以外は Tier2。"""
    types_ = {
        str(c.get("type", "")).upper()
        for c in module.get("clear_conditions", [])
    }
    return 1 if types_ & AUTO_TYPES else 2


def auto_items(result):
    """判定結果のうち自動判定条件の項目だけを返す。"""
    return [
        item for item in result["items"]
        if str(item["condition"].get("type", "")).upper() in AUTO_TYPES
    ]


def manual_items(result):
    return [
        item for item in result["items"]
        if str(item["condition"].get("type", "")).upper()
        in ("MANUAL", "VISUAL")
    ]


# ---------------------------------------------------------------------------
# 解答の定義
# ---------------------------------------------------------------------------

class Solution:
    """1 Module 分の解答。

    setup(ctx): Module 開始時点の前提状態を構築する（前 Module の
        到達状態など）。省略時は Blender 起動直後の初期シーン。
    solve(ctx): 手順（steps）に沿った学習者操作を再現する。
    check(ctx): Tier2 の到達状態 assert。[(ラベル, ok, 詳細), ...]
        を返す。Tier1 でも追加の到達状態確認に使ってよい。
    """

    def __init__(self, solve, setup=None, check=None):
        self.solve = solve
        self.setup = setup
        self.check = check


# ---------------------------------------------------------------------------
# 実行コンテキスト
# ---------------------------------------------------------------------------

class Ctx:
    """解答スクリプトへ渡す実行コンテキスト。"""

    def __init__(self, lesson_id, module, workdir):
        self.lesson_id = lesson_id
        self.module = module
        self.module_id = module.get("id", "")
        self.workdir = workdir
        self.bpy = bpy
        self.stub = bpy_stub
        self.evidence = {}
        from . import actions as _actions
        self.a = _actions.Actions(self)

    # -- 状態参照 -----------------------------------------------------
    @property
    def session(self):
        return bpy.context.window_manager.pl_session

    def obj(self, name):
        """名前でオブジェクトを引く。無ければ KeyError。"""
        for obj in bpy.data.objects:
            if obj.name == name:
                return obj
        raise KeyError(f"オブジェクトがありません: {name}")

    def find_obj(self, name):
        for obj in bpy.data.objects:
            if obj.name == name:
                return obj
        return None

    def objects(self):
        return list(bpy.data.objects)

    def active(self):
        return bpy.context.view_layer.objects.active

    def selected(self):
        return [o for o in bpy.data.objects if o.select_get()]

    def path(self, *parts):
        return os.path.join(self.workdir, *parts)

    def note(self, key, value):
        """操作途中の状態を記録する（check の証拠用）。

        値は必ずその時点の実状態から読み取ったものを渡すこと。
        """
        self.evidence[key] = value

    # -- 判定まわり -----------------------------------------------------
    def poll(self):
        """watcher のポーリング1回分（選択履歴の蓄積）を再現する。"""
        session = self.session
        snapshot = watcher.build_snapshot(
            bpy.context, session, self.module_id)
        names = list(snapshot["selected"])
        if snapshot["active"] and snapshot["active"] not in names:
            names.append(snapshot["active"])
        entries = []
        for name in names:
            info = snapshot["objects"].get(name, {})
            entries.append({
                "name": name,
                "type": info.get("type", ""),
                "light_type": info.get("light_type"),
                "verts": info.get("verts"),
                "faces": info.get("faces"),
                "tag": info.get("tag"),
            })
        session_mod.add_selection_history(
            session, self.module_id, entries)
        watcher.record_observed_from_snapshot(
            session, self.module_id, snapshot, bpy.context)

    def press_check(self):
        """「確認する」を押す（PL_OT_Check.execute と同じ順序）。"""
        session = self.session
        session.check_pressed_for = self.module_id
        result = engine.evaluate_module(self.module)
        session_mod.set_condition_results(
            session, self.module_id, result)
        return result


def _make_session(lesson_id, module_id):
    session = types.SimpleNamespace(
        lesson_id=lesson_id,
        module_id=module_id,
        step_index=0,
        hint_level=0,
        last_result_status="NONE",
        last_result_text="",
        manual_pending=False,
        banner_enabled=True,
        last_result_module_id="",
        last_condition_results="",
        done_steps="",
        done_module_id="",
        selection_history="",
        history_module_id="",
        observed_states="",
        observed_module_id="",
        check_pressed_for="",
        show_details=False,
        locale_notice_dismissed=False,
    )
    bpy.context.window_manager.pl_session = session
    session_mod.reset_module_state(session)
    return session


# ---------------------------------------------------------------------------
# Module 実行
# ---------------------------------------------------------------------------

class ModuleResult:
    def __init__(self, lesson_id, module):
        self.lesson_id = lesson_id
        self.module_id = module.get("id", "")
        self.title = module.get("title", "")
        self.tier = classify(module)
        self.status = "PASS"   # PASS / FINDING / ERROR / UNCOVERED
        self.findings = []     # [(kind, detail), ...]
        self.checks = []       # [(label, ok, detail), ...]
        self.auto_total = 0
        self.auto_pre_pass = 0
        self.auto_post_pass = 0
        self.manual_total = 0
        self.error = ""
        self.uncovered_reason = ""
        self.uncovered_note = ""

    def to_dict(self):
        return {
            "lesson_id": self.lesson_id,
            "module_id": self.module_id,
            "title": self.title,
            "tier": self.tier,
            "status": self.status,
            "findings": [
                {"kind": kind, "detail": detail}
                for kind, detail in self.findings
            ],
            "checks": [
                {"label": label, "ok": bool(ok), "detail": detail}
                for label, ok, detail in self.checks
            ],
            "auto_total": self.auto_total,
            "auto_pre_pass": self.auto_pre_pass,
            "auto_post_pass": self.auto_post_pass,
            "manual_total": self.manual_total,
            "error": self.error,
            "uncovered_reason": self.uncovered_reason,
            "uncovered_note": self.uncovered_note,
        }


def _summarize_items(items):
    lines = []
    for item in items:
        cond = item["condition"]
        lines.append(
            f"{cond.get('type')}/{cond.get('validator') or cond.get('check') or cond.get('property')}"
            f"={item['status']}: {item.get('message', '')}")
    return " | ".join(lines)


def run_module(lesson_id, module, solution):
    """1 Module をリプレイし ModuleResult を返す。"""
    result = ModuleResult(lesson_id, module)
    if solution is None:
        result.status = "UNCOVERED"
        return result

    bpy_stub.reset()
    workdir = tempfile.mkdtemp(prefix="pl_replay_")
    _make_session(lesson_id, result.module_id)
    ctx = Ctx(lesson_id, module, workdir)

    try:
        if solution.setup is not None:
            solution.setup(ctx)
        # Module 開始直後の watcher ポーリング（baseline）
        ctx.poll()
        pre = ctx.press_check()
        solution.solve(ctx)
        post = ctx.press_check()
    except Exception:
        result.status = "ERROR"
        result.error = traceback.format_exc()
        return result

    pre_auto = auto_items(pre)
    post_auto = auto_items(post)
    result.auto_total = len(post_auto)
    result.auto_pre_pass = sum(
        1 for i in pre_auto if i["status"] == engine.PASS)
    result.auto_post_pass = sum(
        1 for i in post_auto if i["status"] == engine.PASS)
    result.manual_total = len(manual_items(post))

    if result.tier == 1:
        if pre_auto and all(i["status"] == engine.PASS for i in pre_auto):
            result.findings.append((
                "pre_pass",
                "適用前から自動条件が全て合格: " + _summarize_items(pre_auto),
            ))
        failed_post = [
            i for i in post_auto if i["status"] != engine.PASS]
        if failed_post:
            result.findings.append((
                "post_fail",
                "適用後も自動条件が合格しない: "
                + _summarize_items(failed_post),
            ))
    else:
        # Tier2: エンジンが MANUAL 系条件で FAIL を出したら不整合
        engine_fails = [
            i for i in post["items"] if i["status"] == engine.FAIL]
        if engine_fails:
            result.findings.append((
                "engine_fail",
                "MANUAL系ModuleでエンジンがFAILを出した: "
                + _summarize_items(engine_fails),
            ))

    if solution.check is not None:
        try:
            result.checks = list(solution.check(ctx) or [])
        except Exception:
            result.status = "ERROR"
            result.error = traceback.format_exc()
            return result
        failed_checks = [c for c in result.checks if not c[1]]
        if failed_checks:
            detail = " | ".join(
                f"{label}: {det}" for label, _ok, det in failed_checks)
            result.findings.append(("check_fail", detail))
    elif result.tier == 2:
        result.status = "ERROR"
        result.error = "Tier2 Module に check() が定義されていません"
        return result

    if result.findings:
        result.status = "FINDING"
    return result
