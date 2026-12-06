"""解答リプレイ検証の実行入口。

使い方:
    python3 tests/replay/run_replay.py [--lesson BL-00] [--module BL-00-01]
                                       [--tier 1|2] [--verbose]
                                       [--json PATH] [--list]

終了コード: 0 = 全て合格（既知の不整合・理由付きカバー不可を除く）、
1 = 新規不整合またはエラーあり。
"""

import argparse
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_TESTS_DIR = os.path.dirname(_HERE)
sys.path.insert(0, _TESTS_DIR)

from replay import findings as findings_mod  # noqa: E402
from replay import harness  # noqa: E402
from replay.solutions import SOLUTIONS  # noqa: E402


def _is_known(module_id, kind):
    return kind in findings_mod.KNOWN_FINDINGS.get(module_id, {})


def main():
    parser = argparse.ArgumentParser(description="解答リプレイ検証")
    parser.add_argument("--lesson", help="Lesson ID で絞る（例: BL-00）")
    parser.add_argument("--module", help="Module ID で絞る（例: BL-00-01）")
    parser.add_argument("--tier", type=int, choices=(1, 2),
                        help="Tier で絞る")
    parser.add_argument("--verbose", action="store_true",
                        help="check の詳細も表示する")
    parser.add_argument("--json", help="結果 JSON の出力先")
    parser.add_argument("--list", action="store_true",
                        help="対象 Module 一覧だけ表示して終了")
    args = parser.parse_args()

    modules = harness.load_all_modules()
    if args.lesson:
        modules = [(l, m) for l, m in modules if l == args.lesson]
    if args.module:
        modules = [(l, m) for l, m in modules if m.get("id") == args.module]
    if args.tier:
        modules = [(l, m) for l, m in modules
                   if harness.classify(m) == args.tier]

    if args.list:
        for lesson_id, module in modules:
            tier = harness.classify(module)
            covered = module.get("id") in SOLUTIONS
            print(f"{module.get('id')} Tier{tier} "
                  f"{'covered' if covered else 'uncovered'} "
                  f"{module.get('title', '')}")
        return 0

    results = []
    failures = 0
    for lesson_id, module in modules:
        module_id = module.get("id", "")
        solution = SOLUTIONS.get(module_id)
        result = harness.run_module(lesson_id, module, solution)
        if result.status == "UNCOVERED":
            reason = findings_mod.UNCOVERED.get(module_id)
            if reason is None:
                result.status = "ERROR"
                result.error = ("解答が無く、カバー不可の理由も"
                                "登録されていません")
                failures += 1
                print(f"[ERROR] {module_id} (Tier{result.tier}) "
                      f"{result.error}")
            else:
                result.uncovered_reason, result.uncovered_note = reason
                print(f"[UNCOVERED] {module_id} (Tier{result.tier}) "
                      f"{reason[0]}: {reason[1]}")
            results.append(result)
            continue

        if result.status == "ERROR":
            failures += 1
            print(f"[ERROR] {module_id} (Tier{result.tier})")
            print(result.error)
            results.append(result)
            continue

        new_findings = [
            (kind, detail) for kind, detail in result.findings
            if not _is_known(module_id, kind)
        ]
        known_findings = [
            (kind, detail) for kind, detail in result.findings
            if _is_known(module_id, kind)
        ]
        if new_findings:
            failures += 1
            result.status = "FINDING_NEW"
            for kind, detail in new_findings:
                print(f"[FINDING:NEW] {module_id} (Tier{result.tier}) "
                      f"{kind}: {detail}")
        elif known_findings:
            result.status = "FINDING_KNOWN"
            for kind, detail in known_findings:
                note = findings_mod.KNOWN_FINDINGS[module_id][kind]
                print(f"[FINDING:KNOWN] {module_id} (Tier{result.tier}) "
                      f"{kind}: {note}")
        else:
            result.status = "PASS"
            if result.tier == 1:
                print(f"[PASS] {module_id} (Tier1) 自動条件 "
                      f"{result.auto_pre_pass}/{result.auto_total} -> "
                      f"{result.auto_post_pass}/{result.auto_total}"
                      f"（MANUAL系 {result.manual_total} 件は対象外）")
            else:
                print(f"[PASS] {module_id} (Tier2) 到達状態 "
                      f"{sum(1 for c in result.checks if c[1])}/"
                      f"{len(result.checks)} 件合格")
        if args.verbose and result.checks:
            for label, ok, detail in result.checks:
                mark = "ok" if ok else "NG"
                print(f"    [{mark}] {label}" + (f" -- {detail}" if detail else ""))
        results.append(result)

    # 集計
    all_modules = harness.load_all_modules()
    total = len(all_modules)
    tier1_total = sum(1 for _l, m in all_modules if harness.classify(m) == 1)
    tier2_total = total - tier1_total
    tier1_covered = sum(
        1 for _l, m in all_modules
        if harness.classify(m) == 1 and m.get("id") in SOLUTIONS)
    tier2_covered = sum(
        1 for _l, m in all_modules
        if harness.classify(m) == 2 and m.get("id") in SOLUTIONS)
    uncovered_count = sum(
        1 for r in results if r.status == "UNCOVERED")

    print()
    print("=" * 60)
    print(f"全 Module: {total} 件")
    print(f"Tier1（自動検証）: 対象 {tier1_total} 件 / カバー {tier1_covered} 件"
          f"（Tier内 {tier1_covered / tier1_total:.1%}、"
          f"全体比 {tier1_covered / total:.1%}）")
    print(f"Tier2（実行検証）: 対象 {tier2_total} 件 / カバー {tier2_covered} 件"
          f"（Tier内 {tier2_covered / tier2_total:.1%}、"
          f"全体比 {tier2_covered / total:.1%}）")
    print(f"カバー合計: {tier1_covered + tier2_covered} / {total} 件"
          f"（{(tier1_covered + tier2_covered) / total:.1%}）")
    if uncovered_count:
        print(f"カバー不可（理由付き）: {uncovered_count} 件")
    known = [r for r in results if r.status == "FINDING_KNOWN"]
    if known:
        print(f"既知の不整合: {len(known)} 件"
              f"（{', '.join(r.module_id for r in known)}）")
    print(f"結果: {'合格' if failures == 0 else f'失敗 {failures} 件'}")

    if args.json:
        payload = {
            "total_modules": total,
            "tier1": {"total": tier1_total, "covered": tier1_covered},
            "tier2": {"total": tier2_total, "covered": tier2_covered},
            "results": [r.to_dict() for r in results],
            "analytical_notes": [
                {"module_id": mid, "note": note}
                for mid, note in findings_mod.ANALYTICAL_NOTES
            ],
        }
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
