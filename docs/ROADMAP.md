# ロードマップ

## フェーズ

1. **Blender実装** — Blenderアドオン（NパネルUI、Lesson JSON、Validator、進捗保存）
2. **Unity実装** — Unity Editor拡張
3. **After Effects実装**
4. **統合アプリ作成** — 3領域を束ねるアプリ
5. **環境構築**
6. **通し統合（プロダクト仮完成）**
7. **デモプレイ** — 制作者自身が学習者として通しで使う
8. **フィードバック**
9. **ブラッシュアップ** — 完成後、情報デザイン部へ寄贈

## Blenderアドオンのマイルストーン

- **M1 骨格** ✅：Nパネル表示、カタログJSON読み込み、Module表示（目標→解説→手順→ヒント→確認結果）、手動Clear、進捗JSON保存
- **M2 判定エンジン** ✅：STRUCTURE構造検査、VISUAL→本人確認（チェックリスト）への縮退、Lesson専用Validatorレジストリ＋実例2件（アクティブオブジェクト／エリア種別）、BL-01実データ
- **M3 練習環境** ✅：Practice Collectionの作成・リセット（共有オブジェクトは削除せずリンク解除のみ）、保存先を事前表示する別名保存（連番で上書き回避）
- **M4 データ量産** ✅：変換ツール（tools/convert_curriculum.py）でBL-00〜BL-32全33 Lessonsを生成（番号付き285件＋Summary 33件を検証済み）。BL-00/BL-01は手作りデータの方が豊富なため保持。Validator単体テストは tests/run_tests.py（54件）

## Unity Editor拡張のマイルストーン

- **U1 データ量産** ✅：変換ツール（tools/convert_unity.py）でUN-00〜UN-36全37 Lessonsを生成（番号付き280件＋Summary 37件＋補足演習10件を検証済み）。UN-00は手作りの詳細データ。UN-01〜UN-09は文書にタイトルしか無かったため、UN-00の形式で詳細コンテンツを新規作成（2026-12-05、全75 Module）。自動判定は変換分3件（UN-10-07 ReflectionProbe / UN-30-04 SpriteRenderer / UN-31-01 Rigidbody2D）に加え、UN-01〜UN-09の手作成分で41件（STATE 3・STRUCTURE 21・PROPERTY 17）。全Lessonの条件内訳は MANUAL 312件・VISUAL 11件・STRUCTURE 24件・PROPERTY 17件・STATE 3件
- **U2 拡張機能本体** ✅：UPMパッケージ（unity_practical_lab/com.cg-practical-lab.unity）。EditorWindow（Window > PRACTICAL LAB）、AssetDatabase経由のLesson JSON読み込み、判定エンジン（STATE／PROPERTY／STRUCTURE／MANUAL／VISUAL→本人確認への縮退）、進捗のローカルJSON保存（Library/CgPracticalLab/progress.json）、練習エリア（PL_Practice配下のLesson専用エリア）の作成・リセット
- **U3 実機検証** ⬜：Unity実機でのコンパイル・動作確認は未実施（作成環境にUnity本体とC#コンパイラが無いため）。括弧バランス等の機械的チェックと手動整合性確認まで実施済み（記録: unity_practical_lab/tests/README.md）。実機確認はデモプレイ工程で最初に行う

## After Effects パネルのマイルストーン

- **A1 データ量産** ✅：変換ツール（tools/convert_ae.py）でAE-00〜AE-28全29 Lessonsを生成（番号付き224件＋Summary 29件を検証済み）。文書には全Lesson分の詳細仕様があったため title_only は0件。AE-00は手作りの詳細データ（自動判定はプロジェクト保存状態）。自動判定はプロジェクト保存・Project内アイテム存在・Composition存在・Keyframe 2件以上・Camera Layer存在・Effect存在・Pre-comp Layer化・Shape Group存在・3D Layer化など、ExtendScriptで忠実に評価できる中核のみ（定性的な条件文はMANUAL併記）。全Lessonの条件内訳は MANUAL 150件・VISUAL 100件・STATE 22件・STRUCTURE 8件・PROPERTY 1件
- **A2 パネル本体** ✅：ExtendScript（JSX）ScriptUIドッキング可能パネル（aftereffects_practical_lab/panel/CG_Practical_Lab.jsx、単一ファイル）。CEPを使わない標準スクリプトパネル方式。Lesson JSON読み込み（スクリプト隣のLessons/）、判定エンジン（STATE／PROPERTY／STRUCTURE／MANUAL／VISUAL→本人確認への縮退）、進捗のローカルJSON保存（Documents/CG_Practical_Lab/progress.json）、練習環境（Projectパネル内 PL_Practice フォルダへの隔離とリセット）。JSONポリフィルを内蔵
- **A3 実機検証** ⬜：After Effects実機での描画・動作確認は未実施（作成環境にAE本体が無いため）。検証はNode.js上で実施：ディレクティブ行を除去したJSXの構文チェック＋オブジェクトモデルスタブによるロジック検証27項目すべてパス（記録: aftereffects_practical_lab/tests/README.md）。実機確認はデモプレイ工程で最初に行う

## 統合アプリのマイルストーン

- **H1 統合アプリ本体** ✅：ゼロビルドのローカルWebアプリ（hub_app/、素のHTML/CSS/JS、サーバー・ネットワーク不要、file:// で動作）。ダッシュボード（3領域＋全体の進捗バー）、カリキュラム閲覧（全99 Lessons、キーワード検索・領域/進捗フィルタ）、進捗統合（各ホストの progress.json をファイル選択／ドラッグ＆ドロップで取り込み、localStorage に保存、統合JSONの書き出し対応）、はじめに（各ホストの導入手順と接続点 BL-30→BL-31→UN-07 を明記）
- **H2 データ生成** ✅：tools/build_hub_data.py が3ホストの catalog + 全 Lesson JSON を統合し、hub_app/data/curriculum.js（window.CPL_CURRICULUM への代入形式。fetch を使わないための方式）と curriculum.json を生成。件数検証済み（99 Lessons / 番号付き789 + Summary 99 + 補足演習10 = 898 Module）。進捗取り込みはホスト側2形式（Blender/Unity の lessons ネスト形式、AE の modules フラット形式）の両対応を Node スタブテストで検証済み
- 進捗率の分母は番号付き + Summary の888件（補足演習 EX は任意課題のため別枠表示）

## カリキュラム確定値（2026-12-05）

- 99 Lessons（Blender 33 / Unity 37 / After Effects 29）
- 番号付きModule 789件 + Summary 99件 = 888学習単位
- Unity UN-37〜39 は設置しない（37 Lessonsで確定）
- 旧宣言「893 Modules」は廃止し、実数に置き換え済み
