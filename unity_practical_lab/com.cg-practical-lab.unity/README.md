# CG PRACTICAL LAB（Unity Editor 拡張）

実操作で学ぶ、完全初心者向けのチュートリアル拡張機能です。
Unity Editor 内に専用ウィンドウ「PRACTICAL LAB」を追加し、
Lesson / Module の手順をガイドしながら、実際の操作結果を判定します。

- 対象: Unity 6.3 LTS（確定：2026-12-05 本人決定。詳細は「前提と未検証事項」）
- 学習者の環境にネット接続・AI は不要です（進捗は PC 内にのみ保存）
- カリキュラム: Unity 編 全37 Lessons（UN-00〜UN-36）
  - 番号付き Module 280件 + Summary 37件 + 補足演習 10件
  - UN-00 と UN-01〜UN-09 は手作業で作成した詳細データ
    （手順・ヒント・本人確認チェックリストつき。UN-01〜UN-09 は
    カリキュラム文書にタイトルしか無かったため、UN-00 の形式に合わせて
    2026-12-05 に新規作成した）
  - UN-10〜UN-36 は変換データ（変換ツール: パッケージ外の
    `tools/convert_unity.py`）を土台に、2026-12-05 に全 Module を
    詳細データへ拡充済み（解説、手順ごとの場所タグ・操作先フォーカス、
    達成条件の平易な説明とチェックリスト、モジュール固有の注意事項）

## インストール手順

次のどちらかの方法でプロジェクトへ取り込みます。

方法 A（フォルダコピー）:

1. この `com.cg-practical-lab.unity` フォルダを、プロジェクトの
   `Packages/` フォルダの中にコピーします。

方法 B（ローカルパス追加）:

1. Unity Editor で Window > Package Manager を開きます。
2. 左上の「+」から「Add package from disk...」を選び、
   このフォルダの `package.json` を指定します。

取り込み後、メニュー **Window > PRACTICAL LAB** からウィンドウを開きます。

## 使い方

進め方は3ステップです。①「いまやること」の手順を操作する
②「確認する」を押して判定する ③「次の手順へ」／「次のModuleへ」で進む。

1. 初回（進捗が無いとき）はスタート画面が出ます。進め方の説明を読んで
   開始ボタンを押すと、最初の Module が始まります。
2. 左カラムで Lesson / Module を選べます（移動は自由。前の Module を
   Clear すると次が解放されます。補足演習はいつでも選べます）。
   Module は選んだだけでは始まらず、ガイドの「このModuleを始める」
   ボタンで開始します。
3. 右カラム最上部に「いまやること」カードが固定表示されます。
   現在の手順1件・見分け方・ヒント・自動チェックの状態がここに出ます。
   手順の対象を選ぶなどの操作をすると、自動で手順に✓が付いて
   次の手順へ進みます（検知できない手順は「次の手順へ」で進めます）。
   手順に対象が決まっている場合は「操作先を表示」ボタンで
   GameObject や Asset を選択・表示できます。
4. カード下の達成条件チェックリストは常時表示され、条件ごとに
   状態（［未確認］［合格］［未達成］［要確認］）が付きます
   （［要確認］は MANUAL / VISUAL など自分の目で確かめる条件です）。
   目標・解説・全手順・注意事項は折りたたみ表示です。
5. 操作が終わったらカードの「確認する」を押します。Clear 条件を
   満たせば Clear です。満たしていない場合は、未達成の条件と
   次にやることがカードに表示されます。
6. 本人確認（MANUAL）の条件がある Module は、自動条件を満たしたあとに
   「手動で完了にする」ボタンで Clear を記録します。
   視覚確認（VISUAL）の条件も、確認項目を見ながら本人確認で
   完了させる方式です。
7. Clear すると「次のModuleへ」が押せるようになります。
   「やり直す」で手順の最初から再実施できます。

### 練習環境（Practice）

ガイド下部の「練習環境」から使います。

- 「練習エリアを作成」: Scene 内に練習専用の Root GameObject
  `PL_Practice` と、Lesson 専用の子エリア `PL_Practice/<Lesson ID>` を
  用意します。練習はこの中だけで行い、既存の GameObject には触れません。
- 「練習エリアを初期状態に戻す」: その Lesson のエリア
  （`PL_Practice/<Lesson ID>`）を作り直します。エリアの外側は
  一切変更しません。
- 「このModuleを初期状態に戻す」（いまやることカード内）: エリアの
  再構築に加えて手順を最初に戻します。進捗（Clear・試行回数）は
  消えません。確認ダイアログが出ます。
- 作成・再構築は Undo で取り消せます。

進捗（未着手 / 進行中 / Clear、試行回数、Clear 日時）は、ドキュメント内
`CG_Practical_Lab/progress_unity.json` に保存されます（v0.1.2 で
プロジェクトの `Library/CgPracticalLab/progress.json` から移行。
Library を削除しても進捗は残ります）。旧保存先に進捗が残っている場合は
初回読み込み時に自動で移行し、旧ファイルは `progress.json.migrated` に
リネームされます。保存のたびに直近3世代のバックアップ
（`progress_unity.json.bak1`〜`bak3`）を回し、進捗ファイルが壊れていた
場合は最新バックアップから自動復旧して、ガイド画面にお知らせを表示
します。進捗のリセットはウィンドウ上部の「進捗をリセット」から
行えます（直前の進捗はバックアップに残ります）。ガイド画面のヘッダーに
教材バージョン（v0.1.2）が表示されます。

## 判定の仕組み

- STATE: Scene の GameObject 数、Editor の再生状態、Scene の保存状態など
- PROPERTY: GameObject / Component のプロパティ値を SerializedObject の
  ドットパスで取得して比較（対応型: Integer / Float / Boolean / String /
  Enum / ObjectReference の一部）
- STRUCTURE: GameObject の存在（名前パターン・タグ）、Component の有無、
  親子関係（子孫の数）
- MANUAL: 本人確認（チェックリスト対応）
- VISUAL: Editor 内では合否を確定せず、本人確認へ自動で切り替える
- 未対応の条件は「判定不可」として正直に表示し、Clear にはしません

### データに関する注意

- 手作成データ（UN-01〜UN-09）の Clear 条件は、ValidatorEngine が実際に
  評価できる範囲でのみ自動判定化しています（27 Module に自動条件 41件:
  Scene 名・保存状態の STATE、Transform／Camera／Material 割り当ての
  PROPERTY、GameObject・Component・親子関係の STRUCTURE）。
  それ以外は具体的な確認項目つきの本人確認（MANUAL）です。
- 変換データ（UN-10 以降）の Clear 条件は、文書の判定方式を Unity Editor
  側で忠実に評価できる場合にのみ自動判定化し、それ以外は文書の
  Clear 条件文をそのまま使った本人確認（MANUAL）または視覚確認
  （VISUAL）にしています。自動判定化したのは次の3件のみです。
  - UN-10-07: ReflectionProbe が Scene に存在する
  - UN-30-04: SpriteRenderer が Scene に存在する
  - UN-31-01: Rigidbody2D が Scene に存在する
- 各 Module の `source_judgment` に文書側の判定方式が残してあるので、
  今後 Validator を追加するときの手がかりになります。
- 補足演習（ID が `UN-XX-EXnn` の Module）は、文書で「IDなし」とされた
  補足課題です。任意で取り組め、進捗率の計算には含めません。

## フォルダ構成

```
com.cg-practical-lab.unity/
  package.json          UPM パッケージ定義（Unity 6.3 LTS 対象）
  Lessons/              カリキュラムデータ（catalog.json / UN-00.json 〜 UN-36.json）
  Editor/
    CG.PracticalLab.Editor.asmdef
    LessonData.cs       データモデル + JSON パーサ（MiniJson）
    LessonLoader.cs     AssetDatabase 経由のデータ読み込み
    ProgressStore.cs    進捗のローカル JSON 保存（Documents/CG_Practical_Lab/progress_unity.json。旧 Library 保存先からの移行・3世代バックアップ・破損復旧つき）
    ValidatorEngine.cs  判定エンジン + Scene 検索補助
    PracticeSceneUtility.cs  練習エリア（PL_Practice）の作成・リセット
    StepAutoDetector.cs      手順の自動検知（選択・作成・再生・保存等）
    PracticalLabWindow.cs    メインウィンドウ（Window > PRACTICAL LAB）
```

データ読み込み方式の決定: Lesson JSON はパッケージ内の `Lessons/` に置き、
`Packages/com.cg-practical-lab.unity/Lessons/...` のパスで AssetDatabase
から TextAsset として読み込みます（見つからない場合は FindAssets で
フォールバック検索）。Player 用の StreamingAssets は使いません。

## 前提と未検証事項

- Unity バージョンは **Unity 6.3 LTS** を対象とします
  （確定：2026-12-05 本人決定。カリキュラム文書の基準に一致）。
  本パッケージのコードは Unity 6.3 / 2022.3 の両方で使える API のみに
  限定していますが、対象・実機検証は 6.3 LTS で行います。
- 本パッケージは Unity 本体のない環境で作成されました。
  **Unity 実機でのコンパイル・動作確認は未実施**です。
  作成環境で可能な範囲として、C# の手動整合性確認（名前空間、
  クラス名とファイル名の一致、Blender 固有概念の混入チェック、
  括弧バランス等）を実施しています。詳細はパッケージ外の
  `unity_practical_lab/tests/README.md` を参照してください。
- 初回の実機確認では、ウィンドウの表示、UN-00 のガイド進行、
  UN-30-04 等の自動判定、進捗の保存・復元を確認してください。
- ガイド再設計（2026-12-06）で追加した「いまやること」カード固定表示、
  スタート画面、手順の自動検知（Selection 監視等）はスタブコンパイル
  （0エラー / 0警告）まで検証済みで、実機での描画・検知の実挙動は
  未検証です。特に自動検知の誤検知・未検知がないか、最初の3 Module を
  通しで確認してください。
- v0.1.2 の進捗保存先移行（Library → ドキュメント）・3世代バックアップ・
  破損復旧・Module 単位の初期状態リセット・バージョン表示は、
  スタブコンパイルと保存ロジックの実行ハーネス（移行・回転・復旧の
  シナリオ）で検証済みです。実機では、旧保存先に進捗がある状態での
  起動（自動移行とお知らせ表示）、Library 削除後も進捗が残ること、
  「このModuleを初期状態に戻す」で進捗が消えないことを確認してください。
