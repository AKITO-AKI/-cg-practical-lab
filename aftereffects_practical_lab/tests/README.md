# After Effects 編の検証記録

作成環境に After Effects 本体が無いため、実機検証の代わりに
Node.js 上で機械的検証を行った。実機確認はデモプレイ工程で最初に行う。

## 実施した検証

### 1. JSX 構文チェック

`panel/CG_Practical_Lab.jsx` は ExtendScript 固有の
`#target` / `#targetengine` ディレクティブ行を含むため、そのままでは
Node.js でパースできない。検証では先頭が `#` の行を除去したコピーに
対して `node --check` を実行し、構文エラーが無いことを確認した
（2026-12-05、Node v24）。

### 2. ロジック検証ハーネス（run_jsx_tests.js）

ExtendScript のオブジェクトモデル（`app.project` / CompItem /
FootageItem / FolderItem / Layer 各種 / Property ツリー）と
File / Folder I/O をスタブで再現し、UI を起動せずにパネルの
中核ロジックだけを実行して検証する。35 項目すべてパス（2026-12-05）。

- 自前 JSON ポリフィルで catalog + 全 29 Lesson（253 Module:
  番号付き 224 + Summary 29）をパースできること
- JSON stringify → parse のラウンドトリップ
- compareValues（数値の許容誤差、文字列、大小比較）
- STATE: project_saved / project_items_count / comps_count の合否
- STRUCTURE/STATE: layer_kind_exists（Camera は PASS、Light は FAIL）、
  shape_group_exists、keyframe_exists（2キーあり/なし）
- effect_exists（matchName 一致/不一致）
- PROPERTY: layer_property_exists（threeDLayer）
- MANUAL → MANUAL_PENDING、VISUAL → MANUAL_PENDING への縮退
  （degraded_from="VISUAL"、チェックリスト引き継ぎ）
- 実データでの evaluateModule（AE-00-06 は自動 PASS、
  AE-02-01 は自動通過 + 本人確認待ち）
- summarizeResults の優先順位（FAIL > MANUAL_PENDING > PASS）
- prerequisites による Module ロック/解放
- 進捗フォーマットの統一（2026-12-05）: ネスト形式
  （`lessons → modules`、Blender 編 / Unity 編と共通）での
  読み書きと、旧フラット形式 progress.json の読み込み時移行
  （状態・試行回数・手動完了フラグの保持、Lesson 状態の再計算、
  移行後のファイル保存し直し、移行データでのロック判定）

### 3. カリキュラム変換の検証（tools/convert_ae.py）

変換ツールの検証機能で、生成した Lesson JSON が
番号付き Module 224 件 + Summary 29 件、ID 一意・連番、
全 JSON パース可能であることを確認済み。

## 未検証（実機でのみ確認可能）

- ScriptUI パネルの描画・レイアウト・日本語表示
- ドッキング時のリサイズ挙動
- 実プロジェクトに対する Validator の実測精度
  （特に Null レイヤー判定と Property ツリー走査の速度）
- After Effects 2024 と 2025 での差異
