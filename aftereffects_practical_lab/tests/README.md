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
中核ロジックだけを実行して検証する。v0.1.2 時点で
128 項目すべてパス（2026-12-06。v0.1.2 の追加分は下記 2d）。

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

### 2b. ガイド表示・操作先ハイライトの検証（2026-12-05 追加）

パネル UI を Blender 編 / Unity 編と同構成に刷新した際に、
表示用ロジックと操作先ハイライトを検証項目へ追加した。

- 達成条件マーカー `conditionMarker`: 結果なし→［未確認］、
  PASS→［合格］、FAIL→［未達成］、MANUAL_PENDING /
  NOT_IMPLEMENTED→［要確認］、手動完了で CLEARED の場合は
  本人確認分も［合格］へ読み替え
- `buildConditionsText`: マーカー付き条件一覧、VISUAL の
  「本人確認」表記、チェックリスト併記、未確認時の案内文
- `buildStepsText`: 全手順一覧の ✓（完了）/ ▶（現在）/ ・（未達）
  マーカーと番号付け
- 操作先ハイライト: `findCompItemByName` / `findLayerInComp` の
  名前検索、`applyFocus` によるコンポ表示とレイヤー選択
  （他のレイヤーの選択解除を含む）、対象が無い場合・未対応 kind・
  focus 自体が無い場合に例外を投げず ok=false と理由を返すこと
- 拡充データ品質監査: 全 29 Lesson / 253 Module について
  explanation 非空、手順 3〜6 件、全手順に location、
  MANUAL・VISUAL 条件への checklist 付与、定型文
  （ボイラープレート）の残存ゼロを機械チェック

### 2c. ガイド再設計の検証（2026-12-06 追加、26 項目）

デモプレイ第2回フィードバック対応で、パネルを「いまやること」
カード最上部＋達成条件常時表示＋折りたたみ＋初回スタート画面へ
作り替えた。レッスンデータは変更していない。検証項目:

- `hasAnyProgress`: 進捗なし→false、進行中/試行のみ→true
  （スタート画面の表示判定）
- `detectStep`（手順の自動検知）: layer-focus の存在/選択、
  comp-focus のアクティブ判定、SAVE_PROJECT の保存状態、
  OPEN_PRACTICE_COMP、理解系手順の検知不能、見分け方テキスト
- `shouldAutoAdvance`: 未達成→達成の遷移でのみ自動進行し、
  最初から達成済み・完了済みでは進まない
- `nextIncompleteIndex`: 次の未完了手順の探索
- `buildStepsText` の completedMap 版（✓/▶）、
  `buildAutoCheckText` / `buildHowToTell` / `buildNowCardHeader` /
  `buildResultsText`（次の一手の案内）/ `buildStartScreenText`
- `applyAutoDetection` 統合: 実データの layer-focus 手順で
  検知→✓→次手順への進行と、基準達成済み時の非進行
- Module 開始の明示化: 選択直後は未開始、
  `startCurrentModule` で IN_PROGRESS になる

自動検知の方式判断: ExtendScript には選択変更イベントが無く、
`app.scheduleTask` のタイマー監視はパネル終了時などに不安定に
なりやすいため常時監視はしない。パネル操作（「自動チェックを
更新」「操作先を表示」「確認する」等）のたびに現在状態を
評価する方式とした。

### 2d. v0.1.2 の検証（2026-12-06 追加、49 項目）

外部レビュー指摘（書き込み許可設定の検査なし・管理者権限前提の
導入）への対応として追加した。

- 書き込み許可の検査: `evaluateWriteProbe` の判定
  （設定オフ→pref_off、設定オンでも書けない→write_failed、
  フォルダ作成失敗・読み戻し失敗・例外）、警告文
  `buildWritePermissionText`（設定手順の日英併記）、実ファイルでの
  試行書き込み（成功時はプローブファイルが残らない）、
  書き込み不可環境の再現（FileStub.failWrites）と
  `app.preferences` の値による切り分け
- 保存失敗の可視化: `buildSaveFailureText` /
  `buildStorageWarningText` の優先順位（保存失敗 > 検査失敗 >
  復旧通知。検査と保存の前後関係は通し番号で判定し、古い
  保存成功で直近の検査失敗を隠さない）
- 進捗JSON: `parseProgressText`（ネスト/旧フラット/破損/空）、
  `normalizeProgressData`（schema_version 補完）、
  `shouldRotateBackup` / `chooseProgressSource`、統合検証として
  保存→`.bak` 回転→本体破損→自動復旧→本体書き戻し、
  本体欠落時の復旧、本体・`.bak` とも破損時の初期化＋通知、
  保存失敗の検出と回復、schema_version 無しの旧ネスト形式の互換
- Module単位の初期化: `isPracticeCompTarget`（PL_Practice 内の
  対象Lessonのコンポだけ）、`rebuildPracticeComp` 統合
  （フォルダ外同名コンポ・他Lessonのコンポは無事、Undoグループ使用）、
  `resetModulePracticeState`（手順は最初へ、Clear・試行回数は不変）
- 起動方式: `decideLaunchMode` の判定、ScriptUI スタブによる
  起動統合（Panel配置→ドッキング構築、直接実行→パレット表示、
  二重実行でパレットが増えない、v0.1.2 表示、書き込み可能時は
  警告なし）、ランチャー jsx の構文チェック
- 入口レッスン AE-00〜05 の日英併記（メニュー名・パネル名・
  プロパティ名）の存在確認と、AE-00-05 への書き込み許可設定の
  手順追加。判定仕様（clear_conditions）と Module ID 体系は
  編集前ハッシュとの一致で不変を確認済み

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
- v0.1.2 追加分: 書き込み許可オフ時の実際の挙動
  （試行書き込みの失敗の出方、警告表示）、
  「環境設定を開く」ボタン（コマンドID 3131）が
  スクリプトとエクスプレッションを開くこと、
  「スクリプトファイルを実行」からの直接実行と
  ランチャー経由の起動、練習コンポ再構築の実プロジェクトでの挙動
