#!/usr/bin/env python3
"""CG PRACTICAL LAB 統合アプリ（hub_app）用データ生成スクリプト。

3つのホスト実装（Blender アドオン / Unity パッケージ / AE パネル）の
catalog.json と全 Lesson JSON を読み、統合アプリが参照する単一データに
まとめて出力する。

出力:
  hub_app/data/curriculum.json  … 検証・再利用用（アプリ本体は読まない）
  hub_app/data/curriculum.js    … window.CPL_CURRICULUM へ代入する形式。
                                  file:// で index.html を開いても fetch なしで
                                  読み込めるようにするための本命ファイル。

Module ごとに残す項目（閲覧に必要な軽量サマリのみ）:
  id / title / objective / kind(numbered|summary|ex) /
  judgment（Clear条件の種別一覧。無ければ source_judgment にフォールバック）/
  source_judgment（文書側の判定方式。ある場合のみ）/
  steps（手順数）/ estimated_minutes
手順本文・解説・ヒント・Clear条件の詳細は各ホスト側の Lesson JSON が正本で、
統合アプリには含めない（アプリは「入口」と「進捗の合算」が役割のため）。

使い方:
  python3 tools/build_hub_data.py
"""

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

FILES_DIR = Path(__file__).resolve().parent.parent
HUB_DIR = FILES_DIR / "hub_app"
DATA_DIR = HUB_DIR / "data"

DOMAINS = [
    {
        "key": "blender",
        "prefix": "BL",
        "name": "Blender",
        "lessons_dir": FILES_DIR / "blender_practical_lab" / "lessons",
    },
    {
        "key": "unity",
        "prefix": "UN",
        "name": "Unity",
        "lessons_dir": FILES_DIR / "unity_practical_lab" / "com.cg-practical-lab.unity" / "Lessons",
    },
    {
        "key": "aftereffects",
        "prefix": "AE",
        "name": "After Effects",
        "lessons_dir": FILES_DIR / "aftereffects_practical_lab" / "panel" / "Lessons",
    },
]

EXPECTED = {  # (lessons, numbered, summary, ex)
    "blender": (33, 285, 33, 0),
    "unity": (37, 280, 37, 10),
    "aftereffects": (29, 224, 29, 0),
}


def module_kind(module_id: str) -> str:
    if "-EX" in module_id:
        return "ex"
    if module_id.endswith("-SUMMARY") or module_id.endswith("-S"):
        return "summary"
    return "numbered"


def module_judgment(module: dict) -> list:
    types = []
    for cond in module.get("clear_conditions") or []:
        t = cond.get("type")
        if t and t not in types:
            types.append(t)
    if not types and module.get("source_judgment"):
        types = [module["source_judgment"]]
    return types


def build_domain(spec: dict) -> dict:
    lessons_dir = spec["lessons_dir"]
    catalog = json.loads((lessons_dir / "catalog.json").read_text(encoding="utf-8"))
    lessons = []
    counts = {"numbered": 0, "summary": 0, "ex": 0}
    for entry in catalog["lessons"]:
        lesson_file = lessons_dir / entry["file"]
        data = json.loads(lesson_file.read_text(encoding="utf-8"))
        modules = []
        for m in data.get("modules", []):
            kind = module_kind(m["id"])
            counts[kind] += 1
            mod = {
                "id": m["id"],
                "title": m.get("title", ""),
                "objective": m.get("objective", ""),
                "kind": kind,
                "judgment": module_judgment(m),
                "steps": len(m.get("steps") or []),
                "estimated_minutes": m.get("estimated_minutes"),
            }
            if m.get("source_judgment"):
                mod["source_judgment"] = m["source_judgment"]
            modules.append(mod)
        lessons.append(
            {
                "id": data.get("lesson_id", entry["id"]),
                "title": data.get("title", entry.get("title", "")),
                "objective": data.get("objective", ""),
                "prerequisites": data.get("prerequisites", []),
                "modules": modules,
            }
        )
    return {
        "key": spec["key"],
        "prefix": spec["prefix"],
        "name": spec["name"],
        "lesson_count": len(lessons),
        "module_counts": counts,
        "lessons": lessons,
    }


def main() -> int:
    domains = []
    total = {"lessons": 0, "numbered": 0, "summary": 0, "ex": 0}
    ok = True
    for spec in DOMAINS:
        domain = build_domain(spec)
        domains.append(domain)
        got = (
            domain["lesson_count"],
            domain["module_counts"]["numbered"],
            domain["module_counts"]["summary"],
            domain["module_counts"]["ex"],
        )
        total["lessons"] += got[0]
        total["numbered"] += got[1]
        total["summary"] += got[2]
        total["ex"] += got[3]
        exp = EXPECTED[spec["key"]]
        mark = "OK " if got == exp else "MISMATCH"
        if got != exp:
            ok = False
        print(
            f"[{mark}] {spec['name']}: lessons={got[0]} numbered={got[1]} "
            f"summary={got[2]} ex={got[3]} (expected {exp})"
        )
    grand = total["numbered"] + total["summary"] + total["ex"]
    print(
        f"TOTAL: lessons={total['lessons']} numbered={total['numbered']} "
        f"summary={total['summary']} ex={total['ex']} modules={grand}"
    )
    if total["lessons"] != 99 or total["numbered"] != 789 or total["summary"] != 99 or total["ex"] != 10:
        ok = False
        print("ERROR: 合計が想定（99 lessons / 789 + 99 + 10 = 898 modules）と一致しません", file=sys.stderr)

    payload = {
        "course_id": "cg_practical_lab",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "totals": {**total, "modules": grand},
        "domains": domains,
    }

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    json_path = DATA_DIR / "curriculum.json"
    js_path = DATA_DIR / "curriculum.js"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    js_text = (
        "// CG PRACTICAL LAB 統合アプリ用カリキュラムデータ（自動生成）。\n"
        "// 生成: tools/build_hub_data.py — 直接編集しないでください。\n"
        "window.CPL_CURRICULUM = "
        + json.dumps(payload, ensure_ascii=False)
        + ";\n"
    )
    js_path.write_text(js_text, encoding="utf-8")
    print(f"wrote {json_path} ({json_path.stat().st_size} bytes)")
    print(f"wrote {js_path} ({js_path.stat().st_size} bytes)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
