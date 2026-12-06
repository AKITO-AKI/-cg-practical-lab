# Unity 編の検証記録

## ガイド再設計（2026-12-06、デモプレイ第2回フィードバック対応）

診断（`demo-play-feedback-02-diagnosis.md` 第2・3・5節）に基づき、
3ホスト共通の設計言語でガイドを作り替えた。レッスンデータ
（総数・ID・判定仕様）は変更していない。

### UI（PracticalLabWindow.cs）

- 「いまやること」カードを右カラム最上部に固定: 現在の手順1件＋
  見分け方＋自動チェック状態＋大きな「確認する」＋確認結果＋
  「次の手順へ」「次のModuleへ」。ボタンがスクロール先に消える
  構造を廃止した。
- 達成条件チェックリストをカード直下に常時表示（カードと条件は
  スクロール外）。目標・解説・全手順・注意事項は Foldout 化し、
  スクロール領域へ後退させた。
- 初回（進捗なし）はスタート画面（説明＋進め方3ステップ＋開始
  ボタン）を表示。Module は選択しただけでは開始せず
  「このModuleを始める」ボタンで開始する（従来の選択時自動
  IN_PROGRESS 化を廃止）。進捗リセット時はスタート画面に戻る。
- Lesson 最終 Module の Clear 後は「次のLessonへ」を提示する。
- 手動完了後の本人確認条件は［合格］に読み替える（AE 編と統一）。

### 手順の自動検知（StepAutoDetector.cs 新規）

- `Selection.selectionChanged` / `hierarchyChanged` /
  `projectChanged` で再描画し、OnGUI で現在手順を評価する。
- 検知規則: focus 対象（GameObject/Asset）の選択・出現、
  再生（PLAY）/ 停止（STOP）/ Scene 保存（SAVE）/
  GameObject 作成・削除 / 選択 / ウィンドウのフォーカス
  （Console 等）。検知不能な手順は「次の手順へ」で手動進行。
- 手順が現在手順になった時点を基準として記録し、未達成→達成の
  遷移でのみ自動進行する（最初から満たされている手順で
  手応えなく進まないため）。最終判定は従来どおり
  ValidatorEngine（「確認する」押下時）。
- ProgressStore に `HasAnyProgress`（スタート画面判定）を追加。

### 検証

- スタブコンパイル: `hidden_files/unity_stub/` のスタブに
  `Selection.selectionChanged` / `Selection.gameObjects` /
  `EditorApplication.hierarchyChanged` / `projectChanged` /
  `EditorWindow.focusedWindow` / `EditorGUILayout.Foldout` /
  `GUIStyle.fontSize` を追加し、Editor 全7ファイルを
  .NET SDK 8.0.404 でコンパイル → **0 エラー / 0 警告**。
- check_cs_balance.py: 全7ファイル OK。
- Hub データ再生成: レッスンデータ未変更のため不要。
- 未検証: 実機でのカード固定表示のレイアウト、自動検知の
  誤検知・未検知（最初の3 Module の通し確認が必要）。

## ガイドUI刷新と UN-10〜36 コンテンツ拡充（2026-12-05）

Blender 編ガイドに合わせた UI 刷新と、変換データのままだった
UN-10〜36 の全 Module のコンテンツ拡充を実施した。

### UI（PracticalLabWindow.cs）

- ガイド表示順を Blender 編と統一: 目標 → 解説 → 達成条件 →
  やること（手順）→ 確認結果 → 注意事項 → ボタン群。
- 達成条件に条件ごとの状態マーカーを追加（［未確認］［合格］
  ［未達成］［要確認］）。「確認する」実行時の ModuleResult を
  条件オブジェクト参照で突き合わせて表示する。MANUAL / VISUAL
  （= ManualPending）と未実装タイプは、本人が確認するまで
  ［要確認］のまま。
- 手順は1件ずつ表示を廃止し、全手順を番号付き一覧表示
  （現在 ▶＋太字、完了 ✓、未達 ・）。前の手順／次の手順ボタンは
  強調移動として存続。現在手順のヒントは常時表示（トグル廃止）。
- 現在手順の【場所：…】表示（StepData.Location）と
  「操作先を表示」ボタンを追加。focus 定義
  （object / inspector / asset）から対象を解決できた場合のみ
  ボタンを出し、選択＋Ping＋Scene ビューの FrameSelected を行う。
  解決・表示はすべて例外ガード付きで、失敗しても Editor は落とさない。

### データモデル（LessonData.cs）

- StepData に Location（string）と Focus（FocusData: kind / name /
  component / path）を追加し、ParseModule で読み込む。
  location / focus の無い UN-00〜09 のデータでも従来どおり動作する
  （場所行・ボタンは出ない）。

### コンテンツ拡充（UN-10〜36、全244 Module）

- 対象: 番号付き 207 + 補足演習 10 + Summary 27 = 244 Module、
  手順 1,007 件、全手順に location、focus 200 件。
- 全 Module に解説（2〜4文）／手順3〜6件（どこで・どのように・
  期待される結果＋手順固有ヒント）／達成条件の平易な書き換え＋
  チェックリスト／モジュール固有の注意事項／目安時間を設定。
  定型文の残存 0 件、ヒント文のモジュール間重複 0 件（監査済み）。
- 保持検証: 適用前スナップショットとの照合で、ID・タイトル・
  学習目標・prerequisites・retry_policy・source_judgment・
  allow_manual_completion・全 Clear 条件の判定仕様
  （type/target/property/operator/value/check/component/
  name_pattern/tag/parent_pattern）の差分 0 件。
  作業記録は `hidden_files/enrich_unity/`（specs/docx/data/apply.py/
  audit.py/backup/）。
- 補完フラグ: docx 詳細表は大半のモジュールで「操作手順1行＋
  Clear条件短文」のみのため、具体的なオブジェクト名・数値・
  コード断片は標準的な Unity 6.x 操作から補った箇所が多い
  （例: UN-19 の moveSpeed=5f / gravity=-20f 等の教授用数値、
  UN-26 の RaycastPractice 等の Script 名例、UN-31 の
  `rb.linearVelocity` を使う Unity 6 形式のコード）。
  モジュール単位の補完一覧は上記 enrich_unity の作業報告に残した。
  UN-17-07 では Input System（UN-18 の範囲）より前の段階として
  旧 Input Manager API（Input.GetKeyDown）を意図的に使っている。

### 検証

- スタブコンパイル: UnityEngine / UnityEditor スタブを
  `hidden_files/unity_stub/` に恒久保存し（従来の /tmp ハーネスは
  セッション間で消えるため移設）、Editor 全6ファイルを
  .NET SDK 8.0.404 でコンパイル → **0 エラー / 0 警告**。
  再実行: `~/.dotnet-sdk/dotnet build
  hidden_files/unity_stub/unity_stub.csproj
  -p:PackageEditorDir=<Editor フォルダの絶対パス>`。
- check_cs_balance.py: 全6ファイル OK。
- Hub データ再生成: 99 Lessons / 898 Modules のアサーション通過。
- 反映先: 本体パッケージ、リリース同梱コピー（フォルダ版と .tgz
  両方。中身の location / focus / 新 UI コードの存在を抽出確認）、
  リリース側 Hub データ、リリース zip 再構築済み。
- 未検証（従来どおり実機確認が必要）: 新レイアウトの実機描画、
  「操作先を表示」の実挙動（SceneView の寄せ・Asset の Ping）、
  UN-10〜36 の拡充手順どおりに操作した場合の自動判定の実挙動。

## 実機コンパイルエラーと修正（2026-12-05）

- 利用者の Unity 6.3 実機で初回コンパイル時に CS0266 が2件発生した
  （ProgressStore.cs 125行・151行）。
  - 原因: `JsonMap.GetDict` の戻り値型が `IDictionary<string, object>`
    だったのに対し、`ProgressStore.LessonEntry` / `ModuleEntry` は
    `Dictionary<string, object>` を返す宣言で GetDict の結果を直接
    return していた（暗黙変換不可）。
  - 修正: MiniJson のパーサが生成する辞書は常に
    `Dictionary<string, object>` であるため、GetDict の戻り値型を
    `Dictionary<string, object>` に絞り込み、実装を `as` キャスト＋
    null フォールバックに変更した（LessonData.cs）。
    IDictionary 変数への代入は暗黙のアップキャストで従来どおり可能。
  - 監査: Editor フォルダ全6ファイルの GetDict / GetList / GetString /
    GetBool / TryGetNumber / MiniJson.Parse の全呼び出し箇所を走査し、
    同種の型不一致が他に無いことを確認した。
  - 検証: .NET SDK 8.0.404 で UnityEngine / UnityEditor の使用 API 分の
    スタブを用意し、Editor フォルダ全6ファイルをスタブ相手にコンパイル
    → **0 エラー / 0 警告**（生成 DLL に ProgressStore / LessonData /
    MiniJson / ValidatorEngine / LessonLoader / PracticalLabWindow /
    PracticeSceneUtility の各型が含まれることも確認）。
    スタブは検証用ハーネス側のみのもので、パッケージ側コードは
    弱めていない。
  - 反映先: 本体パッケージ、リリース同梱コピー
    （release/.../02_Unity/ のフォルダ版と .tgz 両方）、
    リリース zip を再構築済み。

## 検証環境の制約（正直な範囲）

- 作成環境に Unity 本体は無い（実機コンパイルは 2026-12-05 に利用者環境で
  初回実施され、上記 CS0266 の検出・修正に至った。動作確認は引き続き
  デモプレイ工程で実施）。
- 当初は C# コンパイラも環境に無かったが、後に .NET SDK 8.0.404 を
  導入し、上記のとおりスタブ相手のコンパイル検証を実施済み。
- 以下の機械的チェックと手動整合性確認も併せて実施した。

## 機械的チェック（実施済み）

- `tests/check_cs_balance.py`: 状態機械でコメント・文字列・文字リテラルを
  読み飛ばしながら括弧バランスを検証。全6ファイルとも深度 0 で正常終了。
  （正規表現ベースの簡易チェックは文字リテラル内の記号で誤検出したため、
  状態機械方式に切り替えて再検証した）
- 名前空間: 全ファイル `CG.PracticalLab.Editor` で統一。
- クラス名とファイル名の一致: `PracticalLabWindow : EditorWindow` が
  PracticalLabWindow.cs にあることを確認（EditorWindow はファイル名一致が
  Unity の要件）。その他のクラスもファイル名と一致させている。
- Blender 固有概念の混入チェック: `bpy`、`bl_info`、`Nパネル`、
  `Outliner` 等の文字列が無いことを走査で確認。
- package.json / asmdef が JSON として妥当で、名前が
  `com.cg-practical-lab.unity` / `CG.PracticalLab.Editor` であることを確認。
- Lesson JSON（catalog + UN-00〜36）は変換ツールの検証で
  番号付き 280件 + Summary 37件 + 補足演習 10件、ID 一意・連番・
  全 JSON パース可能を確認済み。

## 手動整合性確認（実施済み）

- 対象は Unity 6.3 LTS（確定：2026-12-05 本人決定）。使用 API は
  Unity 6.3 / 2022.3 の双方に存在するものに限定した
  （EditorWindow、AssetDatabase、SerializedObject/SerializedProperty、
  EditorPrefs、Undo、SceneManager 等）。
- SerializedProperty の型分岐（Integer/Float/Boolean/String/Enum/
  ObjectReference）と、Enum の期待値（文字列なら列挙名、数値なら
  インデックス）の扱いをコード上で突き合わせた。
- 進捗データの構造は Blender 編 core/progress.py と同じ
  （lessons → modules → status/attempts/cleared_at/last_attempt_at/manual）。
- 判定の総合優先順位（FAIL > MANUAL_PENDING > NOT_IMPLEMENTED > PASS）は
  Blender 編 validators/engine.py と一致させた。

## 未検証（実機で確認が必要）

- Unity Editor 上でのコンパイルエラー有無
  （CS0266 は修正済み・スタブコンパイルで 0 エラー確認済み。
  実機での再コンパイル確認は未実施）
- ウィンドウの描画・レイアウト（特に日本語ラベルの折り返し）
- AssetDatabase による `Packages/com.cg-practical-lab.unity/Lessons/...`
  パスの解決（ローカルパッケージ配置時）
- UN-30-04 / UN-31-01 / UN-10-07 の STRUCTURE 自動判定の実挙動
- 進捗 JSON の保存・復元（ドメインリロードまたぎ）
- PL_Practice の作成・リセットと Undo の挙動

実機確認は、利用者のデモプレイ工程で最初に行う想定。
問題が出た場合は該当ファイル単位で修正する。
