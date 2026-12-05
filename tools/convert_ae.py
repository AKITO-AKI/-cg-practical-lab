#!/usr/bin/env python3
"""CG PRACTICAL LAB カリキュラム一括変換ツール（After Effects 編）。

v3 統合マスター文書（docx）から After Effects 編 AE-00〜AE-28 の
Lesson JSON を生成し、AE パネル（ScriptUI）の Lessons/ へ配置する。
出力スキーマは Blender 編（tools/convert_curriculum.py）/
Unity 編（tools/convert_unity.py）と同一。

使い方:
    python3 tools/convert_ae.py [--docx PATH] [--lessons-dir PATH]

文書内の After Effects 関連記述は次の3系統に分かれる。
  1. 付録の Module 一覧: ID とタイトルの正本リスト
     （「AE-XX-NN」行 + タイトル行、「Summary」行 + Summary 題名、
       Lesson 間は「Module」「学習内容」行で区切られる）
  2. 詳細操作仕様（AE-00〜19）: 「AE-XX-NN　題名」（全角空白区切り）
     見出し + 項目行（学習目標 / 実操作手順 / Clear条件 / 判定方式 /
     ヒント / 注意事項）。Summary は「AE-XX-Summary　Lesson課題」+
     課題：/ Clear条件：/ 判定方式：。
  3. 詳細操作仕様（AE-20〜28）: 「AE-XX-NN｜題名」見出し + 項目行。
     実操作手順は「実操作手順：」の後に番号付き複数行で続く。
     Summary は「Summary｜題名」見出し + 項目行。

変換方針（保守的マッピング）:
- Clear条件は、ExtendScript が app.project に対して忠実に評価できる
  場合にだけ自動条件化する。具体的には、判定方式に該当種別を含み、
  Clear条件文に評価可能な中核（プロジェクト保存状態、Project 内
  アイテム存在、Composition 存在、Keyframe 2 件以上、Camera Layer
  存在、Effect 存在、Pre-comp Layer 化、Shape Group 存在、3D Layer 化）
  が明記されている場合のみ、対応する check を発行する。
- 中核以外の qualitative な部分（「意図どおり」「視認できる」等）が
  条件文に残る場合は、全文を説明文とする MANUAL 条件を併記し、
  自動条件だけで Clear しない。
- 判定方式 VISUAL のみの Module は VISUAL 条件として保持する
  （パネル側でチェックリスト付き本人確認へ縮退する。Blender/Unity 編
  と同じ扱い）。
- Summary は通常 Module の Clear 状態から自動 Clear しない。
  AE-00〜19 の Summary は文書が「プロジェクト保存状態も確認」と
  明記するため、VISUAL 条件に STATE project_saved を併記する。
- 詳細仕様が存在しない Lesson は data_status="title_only" の
  プレースホルダとして出力する（本変換では全 Lesson に詳細がある
  見込みだが、欠けた場合は警告する）。
"""

import argparse
import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

LESSON_IDS = [f"AE-{i:02d}" for i in range(29)]
_MODULE_ID_RE = re.compile(r"^AE-\d\d-\d\d$")
_BARE_ID_RE = re.compile(r"^AE-\d\d-\d\d$")
_LESSON_TITLE_RE = re.compile(r"^(AE-\d\d)｜(.+)$")
_DETAIL_A_RE = re.compile(r"^(AE-\d\d-\d\d)　(.+)$")
_DETAIL_A_SUMMARY_RE = re.compile(r"^(AE-\d\d)-Summary　(.+)$")
_DETAIL_B_RE = re.compile(r"^(AE-\d\d-\d\d)｜(.+)$")
_DETAIL_B_SUMMARY_RE = re.compile(r"^Summary｜(.+)$")
_STEP_NUM_RE = re.compile(r"^\d+\.\s*(.+)$")

_FIELD_PREFIXES = [
    ("Summary学習目標：", "objective"),
    ("学習目標：", "objective"),
    ("実操作手順：", "procedure"),
    ("操作手順：", "procedure"),
    ("Clear条件：", "clear"),
    ("判定方式：", "judgment"),
    ("ヒント：", "hint"),
    ("注意事項：", "notes"),
    ("課題：", "objective"),
]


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
# 付録（正本リスト）のパース
# ---------------------------------------------------------------------------

def parse_appendix(lines):
    """付録の Module 一覧: {lesson: {"modules": {id: title}, "summary": title}}"""
    result = {}
    try:
        start = lines.index("AE-00-01")
    except ValueError:
        return result
    i = start
    current = None
    while i < len(lines):
        line = lines[i]
        if _BARE_ID_RE.match(line) and i + 1 < len(lines):
            current = line[:5]
            entry = result.setdefault(current, {"modules": {}, "summary": ""})
            entry["modules"][line] = lines[i + 1]
            i += 2
            continue
        if line == "Summary" and current and i + 1 < len(lines):
            result[current]["summary"] = lines[i + 1]
            i += 2
            continue
        if line.startswith("AE-") and not _BARE_ID_RE.match(line):
            # AE 節を抜けたら終了（他領域の付録へ進まない）
            if current and len(result) >= 29:
                break
        i += 1
    return result


# ---------------------------------------------------------------------------
# 詳細操作仕様のパース
# ---------------------------------------------------------------------------

def _read_fields(lines, start):
    """項目行（学習目標：等）を連続して読む。(fields, 次の index)

    「実操作手順：」の直後に番号付き行が続く場合は手順の続きとして
    procedure_lines に集める（AE-20〜28 形式）。
    """
    fields = {}
    i = start
    last_key = None
    while i < len(lines):
        line = lines[i]
        matched = False
        for prefix, key in _FIELD_PREFIXES:
            if line.startswith(prefix):
                fields[key] = line[len(prefix):].strip()
                last_key = key
                matched = True
                break
        if matched:
            i += 1
            continue
        m = _STEP_NUM_RE.match(line)
        if m and last_key == "procedure":
            fields.setdefault("procedure_lines", []).append(m.group(1).strip())
            i += 1
            continue
        break
    return fields, i


def parse_details(lines):
    """詳細操作仕様（AE-00〜28 両形式）。

    戻り値: (modules {mid: fields+title}, summaries {lesson: fields+title},
             lesson_titles {lesson: title}, lesson_notes {lesson: text})
    """
    modules = {}
    summaries = {}
    lesson_titles = {}
    lesson_notes = {}
    current_lesson = None
    i = 0
    while i < len(lines):
        line = lines[i]
        m = _LESSON_TITLE_RE.match(line)
        if m:
            current_lesson = m.group(1)
            lesson_titles.setdefault(current_lesson, m.group(2).strip())
            i += 1
            continue
        if line.startswith("前提：") and current_lesson:
            lesson_notes.setdefault(
                current_lesson, line[len("前提："):].strip())
            i += 1
            continue
        m = _DETAIL_A_RE.match(line) or _DETAIL_B_RE.match(line)
        if m:
            fields, j = _read_fields(lines, i + 1)
            fields["title"] = m.group(2).strip()
            modules[m.group(1)] = fields
            i = max(j, i + 1)
            continue
        m = _DETAIL_A_SUMMARY_RE.match(line)
        if m:
            fields, j = _read_fields(lines, i + 1)
            fields["title"] = m.group(2).strip()
            summaries[m.group(1)] = fields
            i = max(j, i + 1)
            continue
        m = _DETAIL_B_SUMMARY_RE.match(line)
        if m and current_lesson and current_lesson >= "AE-20":
            fields, j = _read_fields(lines, i + 1)
            fields["title"] = m.group(1).strip()
            summaries[current_lesson] = fields
            i = max(j, i + 1)
            continue
        i += 1
    return modules, summaries, lesson_titles, lesson_notes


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


def _judgment_head(judgment):
    """判定方式の第1文だけを取り出す（括弧内の補足を除く本体判定用とは別）。"""
    return judgment.split("。")[0].strip()


def _judgment_types(judgment):
    """判定方式文字列を種別の集合へ正規化する。括弧内は本体に含めない。"""
    text = _judgment_head(judgment)
    text = re.sub(r"（[^）]*）", "", text)
    parts = re.split(r"[＋+/・、\s]+", text)
    return {p for p in parts if p in
            ("STATE", "PROPERTY", "STRUCTURE", "VISUAL", "MANUAL")}


def convert_clear_conditions(fields, is_summary=False):
    """文書の Clear条件を clear_conditions へ変換する。

    自動化するのは、判定方式に該当種別を含み、Clear条件文に
    ExtendScript で忠実に評価できる中核が明記されている場合だけ。
    中核以外の qualitative な確認が文中に残る場合は MANUAL を併記する。
    """
    clear_text = (fields or {}).get("clear", "")
    judgment = (fields or {}).get("judgment", "")
    types = _judgment_types(judgment)

    if not clear_text:
        return [_manual_condition(
            "（詳細仕様は文書に未記載）タイトルの内容を実施し、結果を確認する。"
        )]

    if is_summary:
        conditions = []
        if "VISUAL" in types:
            conditions.append({"type": "VISUAL", "description": clear_text})
        else:
            conditions.append(_manual_condition(clear_text))
        # 文書が保存状態の確認を明記している Summary のみ併記する
        if "保存状態" in judgment or ".aep" in clear_text:
            conditions.append({
                "type": "STATE",
                "check": "project_saved",
                "operator": "==",
                "value": True,
                "description": "プロジェクトが .aep ファイルとして保存されている",
            })
        return conditions

    if types == {"VISUAL"}:
        return [{"type": "VISUAL", "description": clear_text}]

    has_auto_type = bool(types & {"STATE", "PROPERTY", "STRUCTURE"})

    # --- 評価可能な中核へのルール（上から順に最初に一致したものを採用） ---
    if has_auto_type and "保存できる" in clear_text and ".aep" in clear_text:
        # プロジェクトの保存（AE-00）。保存先フォルダは文書で未指定の
        # ため、保存済みであること自体を判定中核とする。
        return [{
            "type": "STATE",
            "check": "project_saved",
            "operator": "==",
            "value": True,
            "description": clear_text,
        }]

    if has_auto_type and "Projectパネルに存在" in clear_text:
        return [
            {
                "type": "STATE",
                "check": "project_items_count",
                "operator": ">=",
                "value": 1,
                "description": "素材がProjectパネルに存在する",
            },
            _manual_condition(clear_text),
        ]

    if has_auto_type and "新Compositionが作られ" in clear_text:
        return [
            {
                "type": "STATE",
                "check": "comps_count",
                "operator": ">=",
                "value": 1,
                "description": "Projectに新しいCompositionが作られている",
            },
            _manual_condition(clear_text),
        ]

    if has_auto_type and "少なくとも2時点のKeyframe" in clear_text:
        return [
            {
                "type": "STRUCTURE",
                "check": "keyframe_exists",
                "min_keys": 2,
                "operator": ">=",
                "value": 2,
                "description": "いずれかのプロパティに2時点以上のKeyframeがある",
            },
            _manual_condition(clear_text),
        ]

    if has_auto_type and "Cameraレイヤーが存在" in clear_text:
        return [
            {
                "type": "STATE",
                "check": "layer_kind_exists",
                "layer_kind": "camera",
                "operator": ">=",
                "value": 1,
                "description": "アクティブなCompositionにCamera Layerが存在する",
            },
            _manual_condition(clear_text),
        ]

    if has_auto_type and "Effect Controlsに項目が追加" in clear_text:
        return [{
            "type": "STATE",
            "check": "effect_exists",
            "operator": ">=",
            "value": 1,
            "description": clear_text,
        }]

    if has_auto_type and "Pre-comp Layerへ" in clear_text:
        return [
            {
                "type": "STRUCTURE",
                "check": "layer_kind_exists",
                "layer_kind": "comp",
                "operator": ">=",
                "value": 1,
                "description": "選択LayerがPre-comp Layerにまとまっている",
            },
            _manual_condition(clear_text),
        ]

    if has_auto_type and "Contents階層にGroup" in clear_text:
        return [
            {
                "type": "STRUCTURE",
                "check": "shape_group_exists",
                "operator": ">=",
                "value": 1,
                "description": "Shape LayerのContents階層にGroupがある",
            },
            _manual_condition(clear_text),
        ]

    if has_auto_type and "Shape LayerがTimelineに追加" in clear_text:
        return [
            {
                "type": "STATE",
                "check": "layer_kind_exists",
                "layer_kind": "shape",
                "operator": ">=",
                "value": 1,
                "description": "Shape LayerがTimelineに追加されている",
            },
            _manual_condition(clear_text),
        ]

    if "PROPERTY" in types and "対象レイヤーが3D化され" in clear_text:
        # 3D化で3軸の位置・回転項目が使えるようになることは
        # threeDLayer フラグから含意されるため、自動条件のみとする。
        return [{
            "type": "PROPERTY",
            "check": "layer_property_exists",
            "property": "threeDLayer",
            "operator": "==",
            "value": True,
            "description": clear_text,
        }]

    return [_manual_condition(clear_text)]


# ---------------------------------------------------------------------------
# Lesson JSON の構築
# ---------------------------------------------------------------------------

def _steps_from_fields(fields):
    """手順を step 配列へ変換する。

    番号付き複数行（procedure_lines）があればそれを steps とし、
    無ければ単一行の手順文を「→」区切りで分割する。
    ヒントは最後の step に付ける。
    """
    fields = fields or {}
    hint = fields.get("hint", "")
    parts = []
    if fields.get("procedure_lines"):
        parts = list(fields["procedure_lines"])
        head = fields.get("procedure", "").strip()
        if head:
            parts.insert(0, head)
    elif fields.get("procedure"):
        parts = [p.strip() for p in fields["procedure"].split("→")]
        parts = [p for p in parts if p]
    steps = []
    for idx, part in enumerate(parts):
        step = {"instruction": part, "expected_action": "", "hint": ""}
        if idx == len(parts) - 1:
            step["hint"] = hint or ""
        steps.append(step)
    return steps


def _build_module(mid, lesson_id, title, fields, warnings):
    fields = fields or {}
    if fields.get("title") and fields["title"] != title:
        warnings.append(
            f"{mid}: 題名の不一致（正本「{title}」/ 詳細「{fields['title']}」）"
            "→ 詳細側を採用"
        )
        title = fields["title"]
    conditions = convert_clear_conditions(fields)
    module = {
        "id": mid,
        "lesson_id": lesson_id,
        "title": title,
        "objective": fields.get("objective", ""),
        "explanation": "",
        "prerequisites": [],
        "steps": _steps_from_fields(fields),
        "clear_conditions": conditions,
        "retry_policy": "FAILED_ITEMS_ONLY",
        "allow_manual_completion": not all(
            c["type"] in ("STRUCTURE", "STATE", "PROPERTY")
            for c in conditions
        ),
        "notes": fields.get("notes", ""),
        "source_judgment": _judgment_head(fields.get("judgment", "")),
    }
    if not fields:
        module["data_status"] = "title_only"
    return module


def _build_summary(lesson_id, title, fields, module_ids):
    fields = fields or {}
    summary_title = f"Summary｜{title}" if title else "Summary"
    summary = {
        "id": f"{lesson_id}-SUMMARY",
        "lesson_id": lesson_id,
        "title": summary_title,
        "objective": fields.get("objective", ""),
        "explanation": "",
        "prerequisites": list(module_ids),
        "steps": _steps_from_fields(fields),
        "clear_conditions": convert_clear_conditions(fields, is_summary=True),
        "retry_policy": "FAILED_ITEMS_ONLY",
        "allow_manual_completion": True,
        "notes": fields.get("notes", ""),
        "source_judgment": _judgment_head(fields.get("judgment", "")),
    }
    if not fields:
        summary["data_status"] = "title_only"
    return summary


def build_lesson(lesson_id, canonical, detail_modules, summary_fields,
                 lesson_title, lesson_note, warnings):
    modules = []
    numbered_ids = sorted(canonical["modules"].keys())
    for mid in numbered_ids:
        fields = detail_modules.get(mid)
        if fields is None:
            warnings.append(f"{mid}: 詳細仕様が無くタイトルのみで出力")
        modules.append(_build_module(
            mid, lesson_id, canonical["modules"][mid], fields, warnings))
    modules.append(_build_summary(
        lesson_id, canonical["summary"], summary_fields, numbered_ids))

    numbered = [m for m in modules if _MODULE_ID_RE.match(m["id"])]
    for idx, module in enumerate(numbered):
        if idx > 0:
            module["prerequisites"] = [numbered[idx - 1]["id"]]

    lesson = {
        "lesson_id": lesson_id,
        "title": lesson_title,
        "objective": "",
        "prerequisites": [],
        "modules": modules,
    }
    if lesson_note:
        lesson["notes"] = lesson_note
    return lesson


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
        here, "..", "aftereffects_practical_lab", "panel", "Lessons"))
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
    appendix = parse_appendix(lines)
    det_modules, det_summaries, lesson_titles, lesson_notes = \
        parse_details(lines)
    print(f"パース結果: 付録 {sum(len(v['modules']) for v in appendix.values())} 件 / "
          f"詳細 Module {len(det_modules)} 件 / 詳細 Summary {len(det_summaries)} 件")

    warnings = []
    os.makedirs(args.lessons_dir, exist_ok=True)
    decisions = []
    catalog_lessons = []
    for lesson_id in LESSON_IDS:
        canonical = appendix.get(
            lesson_id, {"modules": {}, "summary": ""})
        details_by_id = {
            mid: f for mid, f in det_modules.items()
            if mid.startswith(lesson_id)
        }
        lesson = build_lesson(
            lesson_id, canonical, details_by_id,
            det_summaries.get(lesson_id),
            lesson_titles.get(lesson_id, ""), 
            lesson_notes.get(lesson_id, ""), warnings)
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
            "チュートリアル。After Effects 編 全29 Lessons"
            "（AE-00〜AE-28）を収録。"
        ),
        "lessons": catalog_lessons,
    }
    with open(os.path.join(args.lessons_dir, "catalog.json"), "w",
              encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2, sort_keys=True)

    for lesson_id, action, count in decisions:
        print(f"  {lesson_id}: {action} ({count} modules)")
    for warning in warnings:
        print(f"  [WARN] {warning}")
    return validate(args.lessons_dir)


def validate(lessons_dir):
    """生成結果の検証: 件数・一意性・連番・JSON 妥当性。"""
    numbered = 0
    summaries = 0
    title_only = []
    all_ids = []
    errors = []
    judgment_mix = {}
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
            if module.get("data_status") == "title_only":
                title_only.append(mid)
            for condition in module.get("clear_conditions", []):
                ctype = condition.get("type", "?")
                judgment_mix[ctype] = judgment_mix.get(ctype, 0) + 1
        if numbers != list(range(1, len(numbers) + 1)):
            errors.append(
                f"{lesson_id}: 番号が連番ではありません: {numbers}")
    if len(all_ids) != len(set(all_ids)):
        errors.append("Module ID に重複があります")
    print(f"検証: 番号付き Module {numbered} 件（期待 224） / "
          f"Summary {summaries} 件（期待 29）")
    print(f"判定ミックス（生成条件の種別）: {judgment_mix}")
    if title_only:
        print(f"title_only の Module: {title_only}")
    if numbered != 224:
        errors.append(f"番号付き Module 数が 224 ではありません: {numbered}")
    if summaries != 29:
        errors.append(f"Summary 数が 29 ではありません: {summaries}")
    for error in errors:
        print(f"  [ERROR] {error}")
    if errors:
        return 1
    print("検証 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
