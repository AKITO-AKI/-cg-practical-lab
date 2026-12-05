"""MANUAL（本人確認）まわりの補助。

設計方針（元設計書 4.4）:
- API で安定して検査できないもの（視覚確認・理解確認）は MANUAL チェック
  として明示し、学習者本人の申告で完了を記録する。
- MANUAL 条件を含む Module、または allow_manual_completion が true の
  Module は、自動判定で未達成がない場合に限り手動完了できる。
"""

from . import engine


def has_manual_conditions(module):
    return any(
        str(c.get("type", "")).upper() == "MANUAL"
        for c in module.get("clear_conditions", [])
    )


def can_manual_complete(module, result):
    """手動完了が許可される状態かどうか。

    条件: 自動判定に FAIL がなく、かつ本人確認を要する項目が残っており、
    次のいずれかを満たす。
      - MANUAL 条件を含む
      - allow_manual_completion が true
      - VISUAL 条件が本人確認へ縮退している
        （視覚確認は設計上、本人確認で扱うことが決まっているため、
         allow_manual_completion の指定がなくても手動完了できる）
      - 未実装の条件だけが残っている場合は allow_manual_completion が必要
    """
    if result is None:
        return False
    items = result.get("items", [])
    statuses = [i["status"] for i in items]
    if engine.FAIL in statuses:
        return False
    needs_manual = (
        engine.MANUAL_PENDING in statuses
        or engine.NOT_IMPLEMENTED_YET in statuses
    )
    if not needs_manual:
        # 自動判定だけで完結する Module は「確認する」でそのまま Clear になる
        return False
    if engine.degraded_items(result):
        return True
    return bool(
        module.get("allow_manual_completion", False)
        or has_manual_conditions(module)
    )


def complete_manually(progress_data, lesson_id, module):
    """手動完了を進捗へ記録する（manual=True で区別できるようにする）。"""
    from ..core import progress as progress_mod

    progress_mod.record_attempt(
        progress_data, lesson_id, module.get("id"), cleared=True, manual=True
    )
