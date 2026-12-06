# CG PRACTICAL LAB（Blender アドオン）

実操作で学ぶ、完全初心者向けのチュートリアルアドオンです。
3D Viewport のサイドバー（Nパネル）に「PRACTICAL LAB」タブを追加し、
Lesson / Module の手順をガイドしながら、実際の操作結果を判定します。

- バージョン: v0.1.2
- 対象: Blender 5.3 以降
- 学習者の環境にネット接続・AI は不要です（進捗は PC 内にのみ保存）
- 日本語 UI でもそのまま進められます。判定はオブジェクト名ではなく
  種類（メッシュ／カメラ／ライト等）と形状で見るため、
  「新規データ名の翻訳」が ON で名前が「立方体」になっても合格します。
  手順のメニュー名は日英併記です（例：Add（追加）> Mesh（メッシュ）>
  Cube（立方体））。ガイド上部にも UI 言語の案内が表示されます。

## インストール手順

1. この `blender_practical_lab` フォルダを ZIP に圧縮します
   （ZIP の直下に `blender_practical_lab` フォルダが入る形でも、
   フォルダの中身が直下に入る形でも構いません。通常はフォルダごと圧縮）。
2. Blender を起動し、Edit > Preferences > Add-ons を開きます。
3. 「Install…」から ZIP を選び、「CG PRACTICAL LAB」のチェックを入れて有効化します。
4. 3D Viewport で N キーを押し、サイドバーの「PRACTICAL LAB」タブを開きます。

## 使い方

1. 初回起動時はスタート画面が表示されます。「BL-00-01を始める」を
   押すと最初の Module が始まります（自動では始まりません）。
   以後は「Lesson / Module」パネルで Module を選べます
   （前の Module を Clear すると次が解放されます。Lesson の移動は自由です）。
2. 「Moduleガイド」最上部の「いまやること」カードに、現在の手順1件と
   「できたかどうかの見分け方」、大きな「確認する」ボタン、
   「次の手順へ」「次のModule」ボタンがまとまっています。
   その下に「達成条件」のチェックリスト（条件ごとの状態マーカーつき）と
   全手順の一覧が表示され、目標・解説・ヒント・注意事項は
   「詳しく」を開くと読めます。
   手順によっては、操作ができると自動で✓が付いて次の手順が強調されます
   （検知できない手順は「次の手順へ」で進められます）。
   手順によっては「操作先を表示」ボタンで、対象オブジェクトへの
   視点移動やプロパティエディターのタブ切替ができます。
   また、3D Viewport 左側には「いまやること」と場所を示すバナーが常時
   表示されます（ガイドパネル下部で ON/OFF 切替）。
3. 操作が終わったら「確認する」を押します。Clear 条件を満たせば Clear です。
   満たしていない場合は、達成条件の各行のマーカーが
   ［合格］／［未達成］／［要確認］／［未確認］で更新されます。
4. 本人確認（MANUAL）の条件がある Module は、自動条件を満たしたあとに
   「手動で完了にする」ボタンで Clear を記録します。
   視覚確認（VISUAL）の条件も、確認項目（チェックリスト）を見ながら
   本人確認で完了させる方式です。
5. 「やり直す」で Module を進行中に戻し、手順の最初から再実施できます。
6. 「初期状態に戻す」で、現在の Module の練習エリア
   （`PL_Practice_<Lesson ID>`）だけを初期状態へ再構築できます
   （確認ダイアログ付き。進捗は消えません。練習エリア外の
   オブジェクトには触りません。不足した初期オブジェクト
   （立方体・カメラ・ライト）は練習エリア内に作り直されます）。

### 練習環境（Practice）

「Lesson / Module」パネル下部の「練習環境」から使います。

- 「練習エリアを作成」: Lesson 専用の Practice Collection
  （`PL_Practice_<Lesson ID>`）を用意します。練習はこの中だけで行い、
  既存のシーンやオブジェクトには触れません。
- 「リセット」: Practice Collection の中身だけを初期状態に戻します。
  他の Collection と共有されているオブジェクトは削除されず、
  練習エリア側のリンクだけが解除されます。
- 「練習用に保存（別名）」: 保存先とファイル名をダイアログで確認してから
  保存します。既定では既存ファイルと同名にならない名前（連番付き）が
  提案され、上書きを防ぎます。

進捗（未着手 / 進行中 / Clear、試行回数、Clear 日時）は
ドキュメントフォルダ内の
`CG_Practical_Lab/progress_blender.json` に保存され、再起動後も
保持されます（世代バックアップ付き。Blender のバージョンを
更新しても引き継がれます）。旧保存先（Blender のユーザーフォルダ内
`cg_practical_lab/progress.json`）の進捗は、初回読み込み時に
自動で移行されます。保存先の確認と進捗のリセットは、
アドオン設定（Preferences）から行えます。

## 収録内容（M4 時点）

- Nパネル一式（ヘッダー / Lesson・Module 一覧 / Module ガイド）
- Blender 編 全33 Lessons（BL-00〜BL-32）
  - 番号付き Module 285件 + Summary 33件
  - BL-00 / BL-01 は手作業で作成した詳細データ（手順・ヒント・自動判定つき）
  - BL-02 以降はカリキュラム文書（v3 統合マスター）から一括変換したデータを
    元に、詳細データへ拡充済み（解説・具体的な手順とヒント・操作場所・
    達成条件のチェックリスト・目安時間つき）。
    これにより、Blender 編の全33 Lessons（BL-00〜BL-32）はすべて
    詳細データにそろっています
- 判定エンジン
  - STATE / PROPERTY: シーンやファイルの状態、プロパティ値の自動判定
  - STRUCTURE: Object の存在・種類・形状、Collection 所属、Modifier、
    親子関係、Material Slot 数などの構造検査
    （対象の特定は名前ではなく型・形状・タグ・所属で行う）
  - CUSTOM: Lesson 専用 Validator（`validators/custom/` のレジストリ経由。
    アクティブオブジェクト確認、選択履歴、エリア種別、ワークスペース、
    バージョン確認を収録）
  - VISUAL: アドオン内では合否を確定せず、チェックリストつきの
    本人確認へ自動で切り替える
  - MANUAL: 本人確認（チェックリスト対応）
- 練習環境（Practice Collection の作成・リセット）とファイル保護
- 進捗のローカル JSON 保存と、Preferences からのリセット

### データに関する注意

- 変換データ（BL-02 以降）の Clear 条件は、文書の判定方式を忠実に
  表現できる場合にのみ自動判定化し、それ以外は文書の Clear 条件文を
  そのまま使った本人確認（MANUAL）になっています。各 Module の
  `source_judgment` に文書側の判定方式が残してあるので、
  今後 Validator を追加するときの手がかりになります。
- BL-30〜BL-32 は、元のカリキュラム文書にタイトルしか存在しなかったため、
  タイトルとカリキュラムの流れに沿って詳細（手順・ヒント・判定条件）を
  新規に執筆したデータです。BL-31 は作業の大半が Unity 側になるため、
  判定はチェックリストつきの本人確認（MANUAL／VISUAL）が中心です。

## テスト

Blender 本体がない環境でも、判定ロジックとデータ整合性を
スタブで検証できます。

```
python3 tests/run_tests.py
```

（実機 Blender でのパネル描画・Operator 登録の確認は別途必要です）

## フォルダ構成

```
blender_practical_lab/
  __init__.py        エントリポイント（bl_info / register）
  preferences.py     アドオン設定（進捗パス表示・リセット）
  lessons/           カリキュラムデータ（catalog.json / BL-00.json 〜 BL-32.json）
  core/              loader（JSON読込）/ progress（進捗保存）/ session（表示状態）
                     identity（名前非依存な特定）/ detection（自動検知）
                     focus（操作補助）/ watcher（監視）/ locale_check（UI言語検出）
                     reset_plan（初期化計画）/ version（バージョン）
  validators/        engine（判定）/ structure（構造検査）/ manual_check（本人確認）
    custom/          Lesson 専用 Validator（レジストリ + ui_state）
  operators/         actions（確認 / やり直す / 次のModule / 手動完了）
                     scene_factory（練習エリア / リセット / 別名保存）
  ui/                sidebar / lesson_panel / guide_panel
  tests/             bpy スタブと検証テスト（Blender 不要）
```
