#!/usr/bin/env python3
"""CG PRACTICAL LAB カリキュラム一括変換ツール（Unity 編）。

v3 統合マスター文書（docx）から Unity 編 UN-00〜UN-36 の
Lesson JSON を生成し、Unity パッケージの Lessons/ へ配置する。
出力スキーマは Blender 編（tools/convert_curriculum.py）と同一。

使い方:
    python3 tools/convert_unity.py [--docx PATH] [--lessons-dir PATH]

文書内の Unity 関連記述は次の4系統に分かれる。
  1. 付録の Module 一覧（UN-00〜19）: ID とタイトルの正本リスト
  2. Lesson 別事前リスト（UN-20〜36）: 「UN-XX｜題名 / Module / 学習内容」
     に続く ID・タイトル列挙、補足演習（IDなし）、Summary 題名
  3. 詳細操作仕様（UN-10〜19）: 「UN-XX-NN｜題名」見出し + 項目行
     （学習目標 / 実操作手順 / Clear条件 / 判定方式 / ヒント / 注意事項）
  4. 詳細操作仕様（UN-20〜36）: 「Module N — 題名」見出し + 項目行
     （手順見出しは「操作手順」「実操作手順」の表記揺れあり）

変換方針（保守的マッピング）:
- Clear条件は、Unity Editor 側で忠実に評価できる場合にだけ自動条件化する。
  具体的には、判定方式に STRUCTURE を含み、Clear条件文に存在・配置の
  明記があり、手順・条件文から対象 Component が一意に特定できる場合のみ
  「component_exists」条件にする。それ以外は自動ルールを発明せず、
  文書の Clear条件文をそのまま説明文にした MANUAL / VISUAL 条件にする。
- 判定方式 VISUAL のみの Module は VISUAL 条件として保持する
  （拡張機能側でチェックリスト付き本人確認へ縮退する。Blender 編の
  手作りデータと同じ扱い）。
- UN-00〜UN-09 は文書内に詳細仕様が存在しない（タイトルのみ）ため、
  data_status="title_only" のプレースホルダとして出力する
  （UN-00 は手作業データがあればそちらを保持する）。
- 事前リストで「（IDなし）」とされた補足演習・補足説明・追加確認は、
  番号付き Module に数えず、id="UN-XX-EXnn" / supplementary=true で
  保持する（v3 確定時の「番号なし補足演習として内容を保持」方針に倣う）。
"""

import argparse
import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

LESSON_IDS = [f"UN-{i:02d}" for i in range(37)]
_MODULE_ID_RE = re.compile(r"^UN-\d\d-\d\d$")
_LESSON_TITLE_RE = re.compile(r"^(UN-\d\d)｜(.+)$")
_DETAIL_HEADER_10_RE = re.compile(r"^(UN-1\d-\d\d)｜(.+)$")
_DETAIL_SUMMARY_10_RE = re.compile(r"^(UN-1\d)-Summary｜")
_MODULE_N_RE = re.compile(r"^Module (\d+) — (.+)$")
_DETAIL_LESSON_20_RE = re.compile(r"^(UN-2\d) — (.+)$")
_DETAIL_LESSON_30_RE = re.compile(r"^(UN-3\d)：(.+)$")
_EXTRA_MARKER_RE = re.compile(r"^.+（IDなし）$")
_TRAILING_ID_PAREN_RE = re.compile(r"（UN-\d\d-\d\d）$")

_FIELD_PREFIXES = [
    ("Summary学習目標：", "objective"),
    ("学習目標：", "objective"),
    ("実操作手順：", "procedure"),
    ("操作手順：", "procedure"),
    ("Clear条件：", "clear"),
    ("判定方式：", "judgment"),
    ("ヒント：", "hint"),
    ("注意事項：", "notes"),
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
# 各系統のパース
# ---------------------------------------------------------------------------

def parse_lesson_titles(lines):
    """「UN-XX｜題名」の行から Lesson 題名を集める（最初の出現を採用）。"""
    titles = {}
    for line in lines:
        m = _LESSON_TITLE_RE.match(line)
        if m:
            titles.setdefault(m.group(1), m.group(2).strip())
    return titles


def _read_id_title_block(lines, start):
    """ID/タイトル列挙ブロックを読む。

    戻り値: (modules {id: title}, extras [title], summary_title, 次の index)
    """
    modules = {}
    extras = []
    summary = ""
    i = start
    while i < len(lines):
        line = lines[i]
        if _MODULE_ID_RE.match(line) and i + 1 < len(lines):
            modules[line] = lines[i + 1]
            i += 2
            continue
        if _EXTRA_MARKER_RE.match(line) and i + 1 < len(lines):
            extras.append(lines[i + 1])
            i += 2
            continue
        if line == "Summary" and i + 1 < len(lines):
            summary = lines[i + 1]
            i += 2
            break
        if line in ("Module", "学習内容", ""):
            i += 1
            continue
        break
    return modules, extras, summary, i


def parse_appendix(lines):
    """付録の Module 一覧（UN-00〜19）: {lesson: {modules, extras, summary}}"""
    result = {}
    try:
        start = lines.index("UN-00-01")
    except ValueError:
        return result
    # 直前が最初の ID 行なので、その1つ前から走査を開始する
    i = start - 1
    current = None
    while i < len(lines):
        line = lines[i]
        if _MODULE_ID_RE.match(line):
            current = line[:5]
            modules, extras, summary, j = _read_id_title_block(lines, i)
            entry = result.setdefault(
                current, {"modules": {}, "extras": [], "summary": ""})
            entry["modules"].update(modules)
            entry["extras"].extend(extras)
            if summary:
                entry["summary"] = summary
            i = max(j, i + 1)
            continue
        i += 1
    return result


def parse_prelist(lines):
    """Lesson 別事前リスト（UN-20〜36）: {lesson: {modules, extras, summary}}"""
    result = {}
    i = 0
    while i < len(lines):
        m = _LESSON_TITLE_RE.match(lines[i])
        if (
            m
            and m.group(1) >= "UN-20"
            and i + 2 < len(lines)
            and lines[i + 1] == "Module"
            and lines[i + 2] == "学習内容"
        ):
            lesson = m.group(1)
            modules, extras, summary, j = _read_id_title_block(lines, i + 3)
            result[lesson] = {
                "modules": modules, "extras": extras, "summary": summary,
            }
            i = max(j, i + 1)
            continue
        i += 1
    return result


def _read_fields(lines, start):
    """項目行（学習目標：等）を連続して読む。(fields, 次の index)"""
    fields = {}
    i = start
    while i < len(lines):
        line = lines[i]
        matched = False
        for prefix, key in _FIELD_PREFIXES:
            if line.startswith(prefix):
                fields[key] = line[len(prefix):].strip()
                matched = True
                break
        if not matched:
            break
        i += 1
    return fields, i


def parse_details_10(lines):
    """詳細操作仕様（UN-10〜19）。

    戻り値: (modules {mid: fields+title}, summaries {lesson: fields},
             lesson_objectives {lesson: text})
    """
    modules = {}
    summaries = {}
    objectives = {}
    i = 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^(UN-1\d) — ", line)
        if m and i + 1 < len(lines) and lines[i + 1].startswith("Lesson目標："):
            objectives[m.group(1)] = lines[i + 1][len("Lesson目標："):].strip()
            i += 2
            continue
        m = _DETAIL_HEADER_10_RE.match(line)
        if m:
            fields, j = _read_fields(lines, i + 1)
            fields["title"] = m.group(2).strip()
            modules[m.group(1)] = fields
            i = max(j, i + 1)
            continue
        m = _DETAIL_SUMMARY_10_RE.match(line)
        if m:
            fields, j = _read_fields(lines, i + 1)
            summaries[m.group(1)] = fields
            i = max(j, i + 1)
            continue
        i += 1
    return modules, summaries, objectives


def parse_details_module_n(lines):
    """詳細操作仕様（UN-20〜36、「Module N — 題名」形式）。

    戻り値: (details {lesson: [fields+title, ...]}（出現順）,
             lesson_objectives {lesson: text})
    """
    details = {}
    objectives = {}
    current = None
    i = 0
    while i < len(lines):
        line = lines[i]
        m = _DETAIL_LESSON_20_RE.match(line) or _DETAIL_LESSON_30_RE.match(line)
        if m:
            current = m.group(1)
            details.setdefault(current, [])
            i += 1
            continue
        if _LESSON_TITLE_RE.match(line):
            # 事前リスト側の見出しに移ったら詳細文脈を解除する
            current = None
            i += 1
            continue
        if current and (
            line.startswith("Lesson目標：")
            or line.startswith("Lesson学習目標：")
        ):
            prefix = "Lesson目標：" if line.startswith("Lesson目標：") \
                else "Lesson学習目標："
            objectives.setdefault(current, line[len(prefix):].strip())
            i += 1
            continue
        m = _MODULE_N_RE.match(line)
        if m and current:
            fields, j = _read_fields(lines, i + 1)
            title = _TRAILING_ID_PAREN_RE.sub("", m.group(2)).strip()
            fields["title"] = title
            details[current].append(fields)
            i = max(j, i + 1)
            continue
        i += 1
    return details, objectives


# ---------------------------------------------------------------------------
# Clear条件への変換（保守的マッピング）
# ---------------------------------------------------------------------------

# 手順・条件文から対象 Component を一意に特定するためのキーワード表。
# 表記揺れを吸収するため長い表記から順に並べる。
_COMPONENT_KEYWORDS = [
    ("Reflection Probe", "ReflectionProbe"),
    ("ReflectionProbe", "ReflectionProbe"),
    ("Rigidbody 2D", "Rigidbody2D"),
    ("Rigidbody2D", "Rigidbody2D"),
    ("Rigidbody", "Rigidbody"),
    ("Collider 2D", "Collider2D"),
    ("Collider2D", "Collider2D"),
    ("Collider", "Collider"),
    ("Character Controller", "CharacterController"),
    ("CharacterController", "CharacterController"),
    ("Audio Source", "AudioSource"),
    ("Audio Listener", "AudioListener"),
    ("Sprite Renderer", "SpriteRenderer"),
    ("SpriteRenderer", "SpriteRenderer"),
    ("Animator Controller", "Animator"),
    ("Animator", "Animator"),
    ("Tilemap", "Tilemap"),
    ("Canvas", "Canvas"),
    ("Event System", "EventSystem"),
    ("EventSystem", "EventSystem"),
    ("Camera", "Camera"),
    ("Light", "Light"),
]

_EXISTENCE_PHRASES = ("存在", "配置されている", "配置され", "追加された",
                      "追加されている")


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
    """判定方式の第1文だけを取り出す。

    UN-20〜29 の Summary では判定方式の段落に
    「Summaryは通常ModuleのClear状態だけで自動Clearしない」という
    注意文が同居しているため、第1文を判定方式本体とする。
    """
    return judgment.split("。")[0].strip()


def _judgment_types(judgment):
    """判定方式文字列を種別の集合へ正規化する。"""
    text = _judgment_head(judgment)
    text = re.sub(r"（[^）]*）", "", text)
    parts = re.split(r"[＋+/・、\s]+", text)
    return {p for p in parts if p}


def _find_components(text):
    """文中に現れる Component キーワードを重複なく返す。

    「Rigidbody」が「Rigidbody 2D」の一部として二重に数えられないよう、
    長いキーワードから優先してスパン（出現範囲）を占有させる。
    """
    spans = []
    for keyword, component in _COMPONENT_KEYWORDS:
        start = 0
        while True:
            idx = text.find(keyword, start)
            if idx < 0:
                break
            spans.append((idx, idx + len(keyword), component))
            start = idx + len(keyword)
    spans.sort(key=lambda s: (-(s[1] - s[0]), s[0]))
    occupied = []
    found = []
    for begin, end, component in spans:
        if any(begin < o_end and o_begin < end for o_begin, o_end in occupied):
            continue
        occupied.append((begin, end))
        if component not in found:
            found.append(component)
    return found


def _procedure_components(procedure):
    """手順文から Component を検出する。

    「GameObject > Light > Reflection Probeを作成」のような
    メニュー階層では、生成対象は階層の末尾要素だけなので、
    「>」を含む step は末尾要素の範囲だけで検出する
    （途中の「Light」はメニューの分類名にすぎない）。
    """
    found = []
    for step in procedure.split("→"):
        if ">" in step:
            step = step.rsplit(">", 1)[1]
        for component in _find_components(step):
            if component not in found:
                found.append(component)
    return found


def convert_clear_conditions(fields, is_summary=False):
    """文書の Clear条件を clear_conditions へ変換する。

    自動化するのは次の全てを満たす場合だけ（本文書の変換方針を参照）:
    - Summary ではない（Summary は文書の定めにより自動 Clear しない）
    - 判定方式が STRUCTURE 単独である
    - Clear条件文に存在・配置の明記があり、その主語が単一である
      （「・」で複数の成果物が列挙されている場合は対象外）
    - Clear条件文に現れる Component がちょうど1種で、手順にも現れる
      → STRUCTURE component_exists >= 1
    判定方式が VISUAL のみの場合は VISUAL 条件として保持する。
    それ以外は文書の Clear条件文を説明文とする MANUAL 条件にする。
    """
    clear_text = (fields or {}).get("clear", "")
    judgment = (fields or {}).get("judgment", "")
    procedure = (fields or {}).get("procedure", "")
    types = _judgment_types(judgment)

    if not clear_text:
        return [_manual_condition(
            "（詳細仕様は文書に未記載）タイトルの内容を実施し、結果を確認する。"
        )]

    if is_summary:
        return [_manual_condition(clear_text)]

    if types == {"VISUAL"}:
        return [{"type": "VISUAL", "description": clear_text}]

    if types == {"STRUCTURE"}:
        existence_at = min(
            (clear_text.find(p) for p in _EXISTENCE_PHRASES
             if p in clear_text),
            default=-1,
        )
        # 対象 Component は Clear条件文と手順の合算で特定する
        # （条件文が「Sprite」と略し、手順で「Sprite Renderer」と
        # 明示するケースがあるため）。手順側に現れることを必須とする。
        components = _find_components(clear_text)
        for component in _procedure_components(procedure):
            if component not in components:
                components.append(component)
        if (
            existence_at >= 0
            and len(components) == 1
            and "・" not in clear_text[:existence_at]
            and components[0] in _procedure_components(procedure)
        ):
            return [{
                "type": "STRUCTURE",
                "check": "component_exists",
                "component": components[0],
                "operator": ">=",
                "value": 1,
                "description": clear_text,
            }]

    return [_manual_condition(clear_text)]


# ---------------------------------------------------------------------------
# Lesson JSON の構築
# ---------------------------------------------------------------------------

def _steps_from_procedure(procedure, hint):
    """手順文を step 配列へ変換する。「→」区切りで分割し、
    ヒントは最後の step に付ける。"""
    if not procedure:
        return []
    parts = [p.strip() for p in procedure.split("→")]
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
        "steps": _steps_from_procedure(
            fields.get("procedure", ""), fields.get("hint", "")),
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
        "steps": _steps_from_procedure(
            fields.get("procedure", ""), fields.get("hint", "")),
        "clear_conditions": convert_clear_conditions(fields, is_summary=True),
        "retry_policy": "FAILED_ITEMS_ONLY",
        "allow_manual_completion": True,
        "notes": fields.get("notes", ""),
        "source_judgment": _judgment_head(fields.get("judgment", "")),
    }
    if not fields:
        summary["data_status"] = "title_only"
    return summary


def build_lesson(lesson_id, canonical, details_by_id, detail_sequence,
                 summary_fields, lesson_title, lesson_objective, warnings):
    """1 Lesson 分の JSON を構築する。

    canonical: {"modules": {id: title}, "extras": [title], "summary": title}
    details_by_id: UN-10〜19 用の {mid: fields}
    detail_sequence: UN-20〜36 用の出現順 fields リスト（Summary を含む）
    """
    modules = []
    numbered_ids = sorted(canonical["modules"].keys())

    if detail_sequence is not None:
        # UN-20〜36: 出現順に、正本タイトルとの一致で ID を割り当てる
        extras = list(canonical["extras"])
        summary_detail = None
        pointer = 0
        ex_count = 0
        for fields in detail_sequence:
            title = fields.get("title", "")
            if title == "Summary Module" or title.startswith("Summary"):
                summary_detail = fields
                continue
            if pointer < len(numbered_ids) and \
                    canonical["modules"][numbered_ids[pointer]] == title:
                mid = numbered_ids[pointer]
                pointer += 1
                modules.append(_build_module(
                    mid, lesson_id, title, fields, warnings))
                continue
            if title in extras:
                ex_count += 1
                module = _build_module(
                    f"{lesson_id}-EX{ex_count:02d}", lesson_id, title,
                    fields, warnings)
                module["supplementary"] = True
                modules.append(module)
                continue
            # フォールバック: 位置で割り当てる（警告を出す）
            if pointer < len(numbered_ids):
                mid = numbered_ids[pointer]
                pointer += 1
                warnings.append(
                    f"{mid}: 題名で対応付けできず位置で割り当て"
                    f"（詳細「{title}」）")
                modules.append(_build_module(
                    mid, lesson_id,
                    canonical["modules"][mid], fields, warnings))
            else:
                ex_count += 1
                warnings.append(
                    f"{lesson_id}: 正本に無い詳細 Module「{title}」を"
                    "補足演習として保持")
                module = _build_module(
                    f"{lesson_id}-EX{ex_count:02d}", lesson_id, title,
                    fields, warnings)
                module["supplementary"] = True
                modules.append(module)
        if pointer < len(numbered_ids):
            for mid in numbered_ids[pointer:]:
                warnings.append(f"{mid}: 詳細仕様が無くタイトルのみで出力")
                modules.append(_build_module(
                    mid, lesson_id, canonical["modules"][mid], None,
                    warnings))
        # 番号順に並べ替え（補足演習は末尾＝Summary の直前）
        numbered = [m for m in modules if _MODULE_ID_RE.match(m["id"])]
        extras_m = [m for m in modules if not _MODULE_ID_RE.match(m["id"])]
        numbered.sort(key=lambda m: m["id"])
        modules = numbered + extras_m
        summary = _build_summary(
            lesson_id, canonical["summary"], summary_detail,
            [m["id"] for m in numbered])
        modules.append(summary)
    else:
        # UN-00〜19: ID キーで詳細を引く（詳細が無い Lesson はタイトルのみ）
        for mid in numbered_ids:
            modules.append(_build_module(
                mid, lesson_id, canonical["modules"][mid],
                details_by_id.get(mid), warnings))
        summary = _build_summary(
            lesson_id, canonical["summary"],
            (summary_fields or {}).get(lesson_id), numbered_ids)
        modules.append(summary)

    # prerequisites は Lesson 内の定義順で直前 Module を指す
    numbered = [m for m in modules if _MODULE_ID_RE.match(m["id"])]
    for idx, module in enumerate(numbered):
        if idx > 0:
            module["prerequisites"] = [numbered[idx - 1]["id"]]

    return {
        "lesson_id": lesson_id,
        "title": lesson_title,
        "objective": lesson_objective,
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
        here, "..", "unity_practical_lab", "com.cg-practical-lab.unity",
        "Lessons"))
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
    lesson_titles = parse_lesson_titles(lines)
    appendix = parse_appendix(lines)
    prelist = parse_prelist(lines)
    det10_modules, det10_summaries, det10_objectives = parse_details_10(lines)
    detn_details, detn_objectives = parse_details_module_n(lines)

    canonical_all = {}
    for lesson_id in LESSON_IDS:
        if lesson_id in prelist:
            canonical_all[lesson_id] = prelist[lesson_id]
        else:
            canonical_all[lesson_id] = appendix.get(
                lesson_id, {"modules": {}, "extras": [], "summary": ""})
    print(f"パース結果: 付録 {sum(len(v['modules']) for v in appendix.values())} 件 / "
          f"事前リスト {sum(len(v['modules']) for v in prelist.values())} 件 / "
          f"詳細(UN-10〜19) {len(det10_modules)} 件 / "
          f"詳細(UN-20〜36) {sum(len(v) for v in detn_details.values())} 件")

    warnings = []
    os.makedirs(args.lessons_dir, exist_ok=True)
    decisions = []
    catalog_lessons = []
    for lesson_id in LESSON_IDS:
        canonical = canonical_all[lesson_id]
        if lesson_id in detn_details:
            lesson = build_lesson(
                lesson_id, canonical, {}, detn_details[lesson_id], None,
                lesson_titles.get(lesson_id, ""),
                detn_objectives.get(lesson_id, ""), warnings)
        else:
            details_by_id = {
                mid: f for mid, f in det10_modules.items()
                if mid.startswith(lesson_id)
            }
            lesson = build_lesson(
                lesson_id, canonical, details_by_id, None,
                det10_summaries, lesson_titles.get(lesson_id, ""),
                det10_objectives.get(lesson_id, ""), warnings)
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
            "チュートリアル。Unity 編 全37 Lessons（UN-00〜UN-36）を収録。"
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
    extras = 0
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
            elif re.match(rf"^{lesson_id}-EX\d\d$", mid):
                extras += 1
            else:
                errors.append(f"{lesson_id}: 想定外の Module ID: {mid}")
            for condition in module.get("clear_conditions", []):
                ctype = condition.get("type", "?")
                judgment_mix[ctype] = judgment_mix.get(ctype, 0) + 1
        if numbers != list(range(1, len(numbers) + 1)):
            errors.append(
                f"{lesson_id}: 番号が連番ではありません: {numbers}")
    if len(all_ids) != len(set(all_ids)):
        errors.append("Module ID に重複があります")
    print(f"検証: 番号付き Module {numbered} 件（期待 280） / "
          f"Summary {summaries} 件（期待 37） / 補足演習 {extras} 件")
    print(f"判定ミックス（生成条件の種別）: {judgment_mix}")
    if numbered != 280:
        errors.append(f"番号付き Module 数が 280 ではありません: {numbered}")
    if summaries != 37:
        errors.append(f"Summary 数が 37 ではありません: {summaries}")
    for error in errors:
        print(f"  [ERROR] {error}")
    if errors:
        return 1
    print("検証 OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
