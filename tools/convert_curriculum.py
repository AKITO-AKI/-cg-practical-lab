#!/usr/bin/env python3
"""CG PRACTICAL LAB カリキュラム一括変換ツール（M4）。

v3 統合マスター文書（docx）から Blender 編 BL-00〜BL-32 の
Lesson JSON を生成し、アドオンパッケージの lessons/ へ配置する。

使い方:
    python3 tools/convert_curriculum.py [--docx PATH] [--lessons-dir PATH]

変換方針（保守的マッピング）:
- 文書内の3系統の記述を統合する。
  1. 付録の詳細表（BL-00〜19）: 学習目標 / 実技・操作 / Clear条件 / 判定方式
  2. 補完記録（BL-00〜29）: 学習目標（補完）/ 操作手順（補完） /
     Clear条件（補完）/ 判定区分（補完）/ ヒント（補完）/ 注意事項（補完）
  3. 付録の Module 一覧（全 Lesson）: ID とタイトルの正本リスト
- Clear条件は、自動判定へ忠実に表現できる場合にだけ自動条件化する。
  それ以外は、文書の Clear条件文をそのまま説明文にした MANUAL 条件にする
  （自動ルールを発明しない）。
- 既存の Lesson JSON（手作業で作成した BL-00 / BL-01 等）の方が
  内容が豊富な場合は、そちらを保持する（上書きしない）。

既知の文書内不整合（変換時の判断）:
- BL-02 / BL-14 は、補完記録・一覧側が8 Module、詳細表側が9 Module で
  タイトルも異なる。詳細表側を採用する理由: 文書末尾の最終照合
  （Batch 01 = 89件、Blender 合計 285件）と件数が一致するのは
  詳細表側のみのため。
- BL-30〜BL-32 は文書内にタイトルしか存在しない。詳細を発明せず、
  data_status="title_only" のプレースホルダとして出力する。
"""

import argparse
import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

_W_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}

LESSON_IDS = [f"BL-{i:02d}" for i in range(33)]
_MODULE_ID_RE = re.compile(r"^BL-\d\d-\d\d$")
_ROW_HEADER_RE = re.compile(r"^(BL-\d\d-\d\d)\s+(.+)$")
_SUPPLEMENT_HEADER_RE = re.compile(r"^(BL-\d\d-\d\d)｜(.+)$")
_LESSON_HEADER_RE = re.compile(r"^(BL-\d\d)｜(.+)$")
_SUMMARY_SUPPLEMENT_RE = re.compile(r"^Summary｜(.+)$")

_SUPPLEMENT_FIELDS = {
    "学習目標（補完）：": "objective",
    "操作手順（補完）：": "procedure",
    "Clear条件（補完）：": "clear",
    "判定区分（補完）：": "judgment",
    "ヒント（補完）：": "hint",
    "注意事項（補完）：": "notes",
}


# ---------------------------------------------------------------------------
# docx → 段落リスト
# ---------------------------------------------------------------------------

def extract_paragraphs(docx_path):
    with zipfile.ZipFile(docx_path) as z:
        xml_bytes = z.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    paragraphs = []
    for p in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
        text = "".join(node.text or "" for node in p.iter(
            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"))
        paragraphs.append(text.strip())
    return paragraphs


# ---------------------------------------------------------------------------
# 各系統のパース
# ---------------------------------------------------------------------------

def parse_bare_lists(lines):
    """付録の Module 一覧: {lesson_id: {"modules": {mid: title}, "summary": title}}"""
    result = {}
    i = 0
    current_lesson = None
    while i < len(lines):
        line = lines[i]
        if _MODULE_ID_RE.match(line):
            lesson = line[:5]
            current_lesson = lesson
            entry = result.setdefault(lesson, {"modules": {}, "summary": ""})
            if i + 1 < len(lines):
                entry["modules"][line] = lines[i + 1]
            i += 2
            continue
        if line == "Summary" and current_lesson and i + 1 < len(lines):
            entry = result.setdefault(
                current_lesson, {"modules": {}, "summary": ""})
            if not entry["summary"]:
                entry["summary"] = lines[i + 1]
            i += 2
            continue
        i += 1
    return result


def parse_detailed_tables(lines):
    """詳細表: {mid: {"title","objective","procedure","clear","judgment"}}"""
    result = {}
    header = ["Module", "学習目標", "実技・操作", "Clear条件", "判定方式"]
    i = 0
    while i < len(lines):
        if lines[i:i + 5] == header:
            i += 5
            while i + 4 < len(lines) + 1 and i < len(lines):
                m = _ROW_HEADER_RE.match(lines[i])
                if not m or i + 4 >= len(lines):
                    break
                mid = m.group(1)
                result[mid] = {
                    "title": m.group(2).strip(),
                    "objective": lines[i + 1],
                    "procedure": lines[i + 2],
                    "clear": lines[i + 3],
                    "judgment": lines[i + 4],
                }
                i += 5
            continue
        i += 1
    return result


def _read_supplement_fields(lines, start):
    """補完フィールド群を読む。(fields, 次のインデックス) を返す。"""
    fields = {}
    i = start
    while i < len(lines):
        line = lines[i]
        matched = False
        for prefix, key in _SUPPLEMENT_FIELDS.items():
            if line.startswith(prefix):
                fields[key] = line[len(prefix):].strip()
                matched = True
                break
        if not matched:
            break
        i += 1
    return fields, i


def parse_supplements(lines):
    """補完記録: (modules {mid: fields}, summaries {lesson: fields},
    lesson_titles {lesson: title}, summary_titles {lesson: title})"""
    modules = {}
    summaries = {}
    summary_titles = {}
    lesson_titles = {}
    current_lesson = None
    i = 0
    while i < len(lines):
        line = lines[i]
        m = _LESSON_HEADER_RE.match(line)
        if m:
            current_lesson = m.group(1)
            lesson_titles.setdefault(current_lesson, m.group(2).strip())
            i += 1
            continue
        m = _SUPPLEMENT_HEADER_RE.match(line)
        if m:
            mid = m.group(1)
            current_lesson = mid[:5]
            fields, j = _read_supplement_fields(lines, i + 1)
            # 「不足項目補完：」の見出し行を挟む場合がある
            if not fields and j < len(lines) and lines[j] == "不足項目補完：":
                fields, j = _read_supplement_fields(lines, j + 1)
            elif i + 1 < len(lines) and lines[i + 1] == "不足項目補完：":
                fields, j = _read_supplement_fields(lines, i + 2)
            fields["title"] = m.group(2).strip()
            modules[mid] = fields
            i = max(j, i + 1)
            continue
        m = _SUMMARY_SUPPLEMENT_RE.match(line)
        if m and current_lesson:
            fields, j = _read_supplement_fields(lines, i + 1)
            if not fields and j < len(lines) and lines[j] == "不足項目補完：":
                fields, j = _read_supplement_fields(lines, j + 1)
            elif i + 1 < len(lines) and lines[i + 1] == "不足項目補完：":
                fields, j = _read_supplement_fields(lines, j + 1)
            summary_titles.setdefault(current_lesson, m.group(1).strip())
            summaries.setdefault(current_lesson, fields)
            i = max(j, i + 1)
            continue
        i += 1
    return modules, summaries, lesson_titles, summary_titles


# ---------------------------------------------------------------------------
# Clear条件への変換（保守的マッピング）
# ---------------------------------------------------------------------------

def _manual_condition(description):
    return {
        "type": "MANUAL",
        "target": "self",
        "property": "confirmation",
        "operator": "==",
        "value": True,
        "description": description,
    }


def convert_clear_conditions(detailed, supplement):
    """文書の Clear条件を clear_conditions へ変換する。

    自動化するのは、値まで含めて忠実に表現できる次の2パターンだけ。
    - 判定方式「自動検査：workspace名」かつ Clear条件文に
      「ワークスペース名が<名前>になっている」と明記されている場合
      → PROPERTY workspace.name == <名前>
    - 判定方式に「ファイル確認」を含み、Clear条件文に filepath への
      言及がある場合 → STATE data.filepath != "" / filepath_exists
    それ以外は文書の Clear条件文を説明文とする MANUAL 条件にする。
    """
    if detailed:
        clear_text = detailed.get("clear", "")
        judgment = detailed.get("judgment", "")
        conditions = []
        ws = re.search(r"ワークスペース名が(.+?)になっている", clear_text)
        if "workspace" in judgment and ws:
            conditions.append({
                "type": "PROPERTY",
                "target": "workspace",
                "property": "name",
                "operator": "==",
                "value": ws.group(1).strip(),
                "description": clear_text,
            })
            return conditions
        if "ファイル確認" in judgment and "filepath" in clear_text:
            conditions.append({
                "type": "STATE", "target": "data", "property": "filepath",
                "operator": "!=", "value": "",
                "description": "ファイルに保存先パスが設定されている",
            })
            conditions.append({
                "type": "STATE", "target": "data",
                "property": "filepath_exists",
                "operator": "==", "value": True,
                "description": "保存先に.blendファイルが実際に存在する",
            })
            return conditions
        return [_manual_condition(clear_text)]
    if supplement and supplement.get("clear"):
        return [_manual_condition(supplement["clear"])]
    return [_manual_condition(
        "（詳細仕様は文書に未記載）タイトルの内容を実施し、結果を確認する。"
    )]


# ---------------------------------------------------------------------------
# Lesson JSON の構築
# ---------------------------------------------------------------------------

def build_lesson(lesson_id, bare, detailed_all, supp_modules, supp_summaries,
                 lesson_titles, summary_titles):
    bare_entry = bare.get(lesson_id, {"modules": {}, "summary": ""})
    module_ids = set(bare_entry["modules"].keys())
    module_ids |= {m for m in supp_modules if m.startswith(lesson_id)}
    module_ids |= {m for m in detailed_all if m.startswith(lesson_id)}
    module_ids = sorted(module_ids)

    modules = []
    for mid in module_ids:
        detailed = detailed_all.get(mid)
        supplement = supp_modules.get(mid)
        title = ""
        if detailed:
            title = detailed["title"]
        elif supplement:
            title = supplement.get("title", "")
        if not title:
            title = bare_entry["modules"].get(mid, "")

        objective = ""
        if detailed:
            objective = detailed.get("objective", "")
        elif supplement:
            objective = supplement.get("objective", "")

        procedure = ""
        if detailed:
            procedure = detailed.get("procedure", "")
        elif supplement:
            procedure = supplement.get("procedure", "")
        steps = []
        if procedure:
            steps.append({
                "instruction": procedure,
                "expected_action": "",
                "hint": (supplement or {}).get("hint", ""),
            })

        judgment = ""
        if detailed:
            judgment = detailed.get("judgment", "")
        elif supplement:
            judgment = supplement.get("judgment", "")

        module = {
            "id": mid,
            "lesson_id": lesson_id,
            "title": title,
            "objective": objective,
            "explanation": "",
            "prerequisites": [],
            "steps": steps,
            "clear_conditions": convert_clear_conditions(detailed, supplement),
            "retry_policy": "FAILED_ITEMS_ONLY",
            "allow_manual_completion": True,
            "notes": (supplement or {}).get("notes", ""),
            "source_judgment": judgment,
        }
        if not detailed and not supplement:
            module["data_status"] = "title_only"
        modules.append(module)

    # prerequisites は Lesson 内の定義順で直前 Module を指す
    for idx, module in enumerate(modules):
        if idx > 0:
            module["prerequisites"] = [modules[idx - 1]["id"]]

    # Summary Module
    summary_title = (
        summary_titles.get(lesson_id)
        or bare_entry.get("summary", "")
    )
    summary_fields = supp_summaries.get(lesson_id, {})
    summary_steps = []
    if summary_fields.get("procedure"):
        summary_steps.append({
            "instruction": summary_fields["procedure"],
            "expected_action": "",
            "hint": summary_fields.get("hint", ""),
        })
    summary = {
        "id": f"{lesson_id}-SUMMARY",
        "lesson_id": lesson_id,
        "title": f"Summary｜{summary_title}" if summary_title else "Summary",
        "objective": summary_fields.get("objective", ""),
        "explanation": "",
        "prerequisites": [m["id"] for m in modules],
        "steps": summary_steps,
        "clear_conditions": (
            [_manual_condition(summary_fields["clear"])]
            if summary_fields.get("clear")
            else [_manual_condition(
                "（詳細仕様は文書に未記載）Lessonの内容を通して実施し、"
                "結果を確認する。"
            )]
        ),
        "retry_policy": "FAILED_ITEMS_ONLY",
        "allow_manual_completion": True,
        "notes": summary_fields.get("notes", ""),
        "source_judgment": summary_fields.get("judgment", ""),
    }
    if not summary_fields:
        summary["data_status"] = "title_only"
    modules.append(summary)

    return {
        "lesson_id": lesson_id,
        "title": lesson_titles.get(lesson_id, ""),
        "objective": "",
        "prerequisites": [],
        "modules": modules,
    }


def richness(lesson_data):
    """内容の豊かさの目安（手順数 + Clear条件数の合計）。"""
    score = 0
    for module in lesson_data.get("modules", []):
        score += len(module.get("steps", []))
        score += len(module.get("clear_conditions", []))
        if module.get("objective"):
            score += 1
    return score


# ---------------------------------------------------------------------------
# メイン
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    here = os.path.dirname(os.path.abspath(__file__))
    default_docx = os.path.normpath(os.path.join(
        here, "..", "CG_PRACTICAL_LAB_Master_Final_v3_reissue.docx"))
    default_lessons = os.path.normpath(os.path.join(
        here, "..", "blender_practical_lab", "lessons"))
    parser.add_argument("--docx", default=default_docx)
    parser.add_argument("--lessons-dir", default=default_lessons)
    parser.add_argument(
        "--force", action="store_true",
        help="既存の Lesson JSON が豊富でも生成結果で上書きする",
    )
    args = parser.parse_args()

    if not os.path.exists(args.docx):
        print(f"文書が見つかりません: {args.docx}", file=sys.stderr)
        return 1

    lines = extract_paragraphs(args.docx)
    bare = parse_bare_lists(lines)
    detailed = parse_detailed_tables(lines)
    supp_modules, supp_summaries, lesson_titles, summary_titles = (
        parse_supplements(lines)
    )
    print(f"パース結果: 一覧 {sum(len(v['modules']) for v in bare.values())} 件 / "
          f"詳細表 {len(detailed)} 件 / 補完 {len(supp_modules)} 件")

    os.makedirs(args.lessons_dir, exist_ok=True)
    decisions = []
    catalog_lessons = []
    for lesson_id in LESSON_IDS:
        lesson = build_lesson(
            lesson_id, bare, detailed, supp_modules, supp_summaries,
            lesson_titles, summary_titles,
        )
        path = os.path.join(args.lessons_dir, f"{lesson_id}.json")
        action = "written"
        if os.path.exists(path) and not args.force:
            with open(path, encoding="utf-8") as f:
                existing = json.load(f)
            if richness(existing) >= richness(lesson):
                action = "kept_existing"
                lesson = existing
        if action == "written":
            with open(path, "w", encoding="utf-8") as f:
                json.dump(lesson, f, ensure_ascii=False, indent=2,
                          sort_keys=True)
        decisions.append((lesson_id, action, len(lesson["modules"])))
        catalog_lessons.append({
            "id": lesson_id,
            "file": f"{lesson_id}.json",
            "title": lesson.get("title", ""),
        })

    catalog = {
        "course_id": "cg_practical_lab",
        "title": "CG PRACTICAL LAB",
        "version": "1.0",
        "description": (
            "Blender / Unity / After Effects を実操作で学ぶ初心者向け"
            "チュートリアル。Blender 編 全33 Lessons（BL-00〜BL-32）を収録。"
        ),
        "lessons": catalog_lessons,
    }
    with open(os.path.join(args.lessons_dir, "catalog.json"), "w",
              encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2, sort_keys=True)

    for lesson_id, action, count in decisions:
        print(f"  {lesson_id}: {action} ({count} modules)")
    return validate(args.lessons_dir)


def validate(lessons_dir):
    """生成結果の検証: 件数・一意性・連番・JSON 妥当性。"""
    numbered = 0
    summaries = 0
    all_ids = []
    errors = []
    for lesson_id in LESSON_IDS:
        path = os.path.join(lessons_dir, f"{lesson_id}.json")
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{lesson_id}: JSON を読めません ({exc})")
            continue
        numbers = []
        for module in data.get("modules", []):
            mid = module.get("id", "")
            all_ids.append(mid)
            if _MODULE_ID_RE.match(mid):
                numbered += 1
                numbers.append(int(mid[-2:]))
            elif mid == f"{lesson_id}-SUMMARY":
                summaries += 1
            else:
                errors.append(f"{lesson_id}: 想定外の Module ID: {mid}")
        if numbers != list(range(1, len(numbers) + 1)):
            errors.append(
                f"{lesson_id}: 番号が連番ではありません: {numbers}")
    if len(all_ids) != len(set(all_ids)):
        errors.append("Module ID に重複があります")
    print(f"検証: 番号付き Module {numbered} 件（期待 285） / "
          f"Summary {summaries} 件（期待 33）")
    if numbered != 285:
        errors.append(f"番号付き Module 数が 285 ではありません: {numbered}")
    if summaries != 33:
        errors.append(f"Summary 数が 33 ではありません: {summaries}")
    for error in errors:
        print(f"  [ERROR] {error}")
    if errors:
        return 1
    print("検証 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
