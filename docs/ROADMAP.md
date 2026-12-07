# ロードマップ

## フェーズ

1. **Blender実装** ✅ — Blenderアドオン（NパネルUI、Lesson JSON、Validator、進捗保存）
2. **Unity実装** ✅ — Unity Editor拡張
3. **After Effects実装** ✅
4. **統合アプリ作成** ✅ — 3領域を束ねるアプリ
5. **環境構築** ✅ — `setup/SETUP.md`（統合セットアップガイド＋フォルダマップ＋初回スモークチェック）
6. **通し統合（プロダクト仮完成）** ✅ — 進捗フォーマット統一（下記 P6）と全スイート監査を完了し仮完成
7. **デモプレイ** ⬜ — 制作者自身が学習者として通しで使う
8. **フィードバック** ⬜
9. **ブラッシュアップ** ⬜ — 完成後、情報デザイン部へ寄贈

## 環境構築・通し統合のマイルストーン

- **P5 環境構築** ✅：`setup/SETUP.md` に新規マシン向けの統合手順を一本化（必要ソフトとバージョン、導入順、各ホストの導入手順と進捗ファイルの場所、製品フォルダマップ、初回スモークチェック）。Unity の対象バージョンは文書基準 6.3 LTS とパッケージ互換 2022.3 を併記していたが、2026-12-05 に本人が **Unity 6.3 LTS で確定**し、全ドキュメントへ反映済み
- **P6 通し統合** ✅：
  - **進捗フォーマット統一**: AE パネルがフラット形式（トップレベル `modules`）で書いていた progress.json を、Blender / Unity と共通のネスト形式（`lessons → modules`）へ変更。旧フラット形式のファイルは読み込み時に自動移行（状態・試行回数・手動完了フラグを保持し、Lesson 状態を再計算して保存し直す）。AE テストに移行ケースを追加し 35 件全パス。統合アプリは両形式対応のまま（後方互換として維持）
  - **全スイート監査（2026-12-05）**: Blender スタブテスト 54 件全パス / AE ロジックテスト 35 件全パス / 統合アプリ スモークテスト 9 件全パス（`hub_app/tests/run_hub_smoke.js` として新規に保存）/ Unity C# 機械チェック OK / `tools/build_hub_data.py` 再生成で 99 Lessons・番号付き 789・Summary 99・補足演習 10 を再確認
  - **データ整合性監査**: 3 ホスト全 Lesson JSON のパース、Module ID の全域一意性（898 件・重複 0）、各ホストの catalog と Lesson ファイルの一致、module の lesson_id 整合、前提（prerequisites）参照の存在と同一 Lesson 内であることを検証し、問題 0 件
- **P7 リリースパッケージ＆インストーラー** ✅：`release/CG_PRACTICAL_LAB_v0.1/` を作成。入口ドキュメント `00_はじめに.md`、Blender アドオン ZIP（フォルダごと圧縮、そのまま「ディスクからインストール」可能）、Unity UPM tarball（`package/` プレフィックス）＋フォルダ版、AE パネル一式、統合アプリを同梱。インストーラー `installers/macos_setup.command`（ダブルクリック実行。Blender 自動導入＝ヘッドレスで install_blender_addon.py を実行し install→enable→設定保存、AE は sudo コピー、Unity は osascript のフォルダ選択で Packages へコピー、統合アプリは書類フォルダへコピーして開く）と Windows 用2部構成インストーラー（`installers/windows_setup.bat`＝薄いランチャー＋`windows_setup.ps1`＝本体。PowerShell 5.1 対応、UAC 自動昇格（拒否時は AE のみスキップ）、Unity はフォルダ選択ダイアログ、実行ログ `install_log.txt` 出力。macOS 版とステップ・対象・冪等性・環境変数名を一致させた）を実装。検証: ZIP 解凍コピーに対するスタブテスト 54 件全パス、install_blender_addon.py は偽 bpy で呼び出し順と成功/失敗マーカーを検証、macOS スクリプトはサンドボックス（スタブ Blender・偽 AE/プロジェクト・仮 HOME）で4ステップ完了＋冪等性＋全スキップ時の graceful 終了を確認。Windows 版は PowerShell 7.4（Linux）の公式パーサーで構文エラー 0 件を確認し、環境変数オーバーライド＋スタブ Blender によるスモークテストで4ステップ完了・冪等性・未検出時の graceful スキップ・ログ出力を実測（UAC 昇格とフォルダ選択ダイアログは Windows 専用 API のため実機確認に残置）。実機（Mac/Windows）での実行確認は REAL_MACHINE_CHECKLIST の最優先項目として残置

- **P8 Windows デスクトップアプリ** ✅：剥き出しのインストーラースクリプトに代わる表側として、単一ファイルの Windows GUI アプリ `CGPracticalLab.exe`（.NET 8 WinForms、自己完結型、約68.5 MiB）を `desktop_app/` で新規作成し、リリースの `05_DesktopApp/` に同梱。タブ4枚構成（セットアップ＝検出＋アドオン導入＋AE コピー＋Unity 配置／ダッシュボード＝3ホスト進捗の統合表示／カリキュラム＝全99レッスンの閲覧・検索／はじめに）。検出・自己修復・統合ルールはインストーラー／hub_app から忠実に移植。AE コピーは通常 asInvoker で起動し、その手順だけ自分自身を `--ae-copy` で管理者昇格して実行。検証: .NET SDK 8.0.404（Linux）でビルド 0 エラー / 0 ワーニング、publish で単一 exe（PE32+ x86-64 GUI）を確認、Core ロジックの検証ハーネス 40 件全パス（進捗統合の競合解決・分母 888・EX 別枠・パス解決・検出・ZIP 生成）。WinForms の実機起動は未検証（REAL_MACHINE_CHECKLIST に初回起動項目を追加）。Windows の正規ルートはこのアプリになり、スクリプト版インストーラーは予備に降格

## 残っている作業

1. **実機検証**（`setup/REAL_MACHINE_CHECKLIST.md`）— 作成環境に各ホスト本体が無いため未実施。最優先はインストーラーの macOS 実機実行（P7）とデスクトップアプリの Windows 実機初回起動（P8）。主な項目:
   - Blender: 実機でのパネル描画、BL-00 の通し Clear フロー（自動判定 BL-00-04 / BL-00-06 を含む）
   - Unity: 実機コンパイル、UN-00 のガイド進行と UN-01〜UN-09 の PROPERTY 自動判定、変換分自動判定 3 件
   - After Effects: パネルレイアウトと日本語表示、Null レイヤー判定ヒューリスティクスの実測、Property ツリー走査の速度
   - 統合アプリ: 実機で作られた 3 ホストの progress.json 取り込み
2. ~~**Unity バージョンの最終確定**~~ ✅ **Unity 6.3 LTS で確定**（2026-12-05 本人決定）
3. **デモプレイ**（フェーズ7、利用者）→ フィードバック → ブラッシュアップ

## Blenderアドオンのマイルストーン

- **M1 骨格** ✅：Nパネル表示、カタログJSON読み込み、Module表示（目標→解説→手順→ヒント→確認結果）、手動Clear、進捗JSON保存
- **M2 判定エンジン** ✅：STRUCTURE構造検査、VISUAL→本人確認（チェックリスト）への縮退、Lesson専用Validatorレジストリ＋実例2件（アクティブオブジェクト／エリア種別）、BL-01実データ
- **M3 練習環境** ✅：Practice Collectionの作成・リセット（共有オブジェクトは削除せずリンク解除のみ）、保存先を事前表示する別名保存（連番で上書き回避）
- **M4 データ量産** ✅：変換ツール（tools/convert_curriculum.py）でBL-00〜BL-32全33 Lessonsを生成（番号付き285件＋Summary 33件を検証済み）。BL-00/BL-01は手作りデータの方が豊富なため保持。Validator単体テストは tests/run_tests.py（54件）

## Unity Editor拡張のマイルストーン

- **U1 データ量産** ✅：変換ツール（tools/convert_unity.py）でUN-00〜UN-36全37 Lessonsを生成（番号付き280件＋Summary 37件＋補足演習10件を検証済み）。UN-00は手作りの詳細データ。UN-01〜UN-09は文書にタイトルしか無かったため、UN-00の形式で詳細コンテンツを新規作成（2026-12-05、全75 Module）。自動判定は変換分3件（UN-10-07 ReflectionProbe / UN-30-04 SpriteRenderer / UN-31-01 Rigidbody2D）に加え、UN-01〜UN-09の手作成分で41件（STATE 3・STRUCTURE 21・PROPERTY 17）。全Lessonの条件内訳は MANUAL 312件・VISUAL 11件・STRUCTURE 24件・PROPERTY 17件・STATE 3件
- **U2 拡張機能本体** ✅：UPMパッケージ（unity_practical_lab/com.cg-practical-lab.unity）。EditorWindow（Window > PRACTICAL LAB）、AssetDatabase経由のLesson JSON読み込み、判定エンジン（STATE／PROPERTY／STRUCTURE／MANUAL／VISUAL→本人確認への縮退）、進捗のローカルJSON保存（Library/CgPracticalLab/progress.json）、練習エリア（PL_Practice配下のLesson専用エリア）の作成・リセット
- **U3 実機検証** ⬜：Unity実機でのコンパイル・動作確認は未実施（作成環境にUnity本体とC#コンパイラが無いため）。括弧バランス等の機械的チェックと手動整合性確認まで実施済み（記録: unity_practical_lab/tests/README.md）。実機確認はデモプレイ工程で最初に行う
- **U4 v0.1.2 Unity系統** ✅（ソース側）：進捗保存先をプロジェクト内 Library 配下からドキュメント内 `CG_Practical_Lab/progress_unity.json` へ移行（旧保存先からの自動移行・3世代バックアップ・破損時の自動復旧とお知らせ表示つき。Library 削除で進捗が消える問題への対応）、Module 単位の「初期状態に戻す」（練習エリア再構築＋手順リセット、進捗は保持、確認ダイアログつき）、ガイドへのバージョン表示（v0.1.2）、入口レッスン UN-00〜06 の英語UI表記への日本語補助併記（判定仕様は不変）。デスクトップアプリと Hub の読み込み・案内も新保存先へ追随（旧保存先フォールバックつき）。検証: Unity スタブコンパイル 0エラー/0警告、保存ロジック実行ハーネス全シナリオ通過、デスクトップ Core テスト全通過。実機確認は U3 に含めて実施

## After Effects パネルのマイルストーン

- **A1 データ量産** ✅：変換ツール（tools/convert_ae.py）でAE-00〜AE-28全29 Lessonsを生成（番号付き224件＋Summary 29件を検証済み）。文書には全Lesson分の詳細仕様があったため title_only は0件。AE-00は手作りの詳細データ（自動判定はプロジェクト保存状態）。自動判定はプロジェクト保存・Project内アイテム存在・Composition存在・Keyframe 2件以上・Camera Layer存在・Effect存在・Pre-comp Layer化・Shape Group存在・3D Layer化など、ExtendScriptで忠実に評価できる中核のみ（定性的な条件文はMANUAL併記）。全Lessonの条件内訳は MANUAL 150件・VISUAL 100件・STATE 22件・STRUCTURE 8件・PROPERTY 1件
- **A2 パネル本体** ✅：ExtendScript（JSX）ScriptUIドッキング可能パネル（aftereffects_practical_lab/panel/CG_Practical_Lab.jsx、単一ファイル）。CEPを使わない標準スクリプトパネル方式。Lesson JSON読み込み（スクリプト隣のLessons/）、判定エンジン（STATE／PROPERTY／STRUCTURE／MANUAL／VISUAL→本人確認への縮退）、進捗のローカルJSON保存（Documents/CG_Practical_Lab/progress.json）、練習環境（Projectパネル内 PL_Practice フォルダへの隔離とリセット）。JSONポリフィルを内蔵
- **A3 実機検証** ⬜：After Effects実機での描画・動作確認は未実施（作成環境にAE本体が無いため）。検証はNode.js上で実施：ディレクティブ行を除去したJSXの構文チェック＋オブジェクトモデルスタブによるロジック検証27項目すべてパス（記録: aftereffects_practical_lab/tests/README.md）。実機確認はデモプレイ工程で最初に行う

## 統合アプリのマイルストーン

- **H1 統合アプリ本体** ✅：ゼロビルドのローカルWebアプリ（hub_app/、素のHTML/CSS/JS、サーバー・ネットワーク不要、file:// で動作）。ダッシュボード（3領域＋全体の進捗バー）、カリキュラム閲覧（全99 Lessons、キーワード検索・領域/進捗フィルタ）、進捗統合（各ホストの progress.json をファイル選択／ドラッグ＆ドロップで取り込み、localStorage に保存、統合JSONの書き出し対応）、はじめに（各ホストの導入手順と接続点 BL-30→BL-31→UN-07 を明記）
- **H2 データ生成** ✅：tools/build_hub_data.py が3ホストの catalog + 全 Lesson JSON を統合し、hub_app/data/curriculum.js（window.CPL_CURRICULUM への代入形式。fetch を使わないための方式）と curriculum.json を生成。件数検証済み（99 Lessons / 番号付き789 + Summary 99 + 補足演習10 = 898 Module）。進捗取り込みは両形式対応（P6 で 3 ホストともネスト形式に統一済み。旧 AE フラット形式は後方互換として取り込み可能）で、`hub_app/tests/run_hub_smoke.js` の Node スモークテストで検証
- 進捗率の分母は番号付き + Summary の888件（補足演習 EX は任意課題のため別枠表示）

## カリキュラム確定値（2026-12-05）

- 99 Lessons（Blender 33 / Unity 37 / After Effects 29）
- 番号付きModule 789件 + Summary 99件 = 888学習単位
- Unity UN-37〜39 は設置しない（37 Lessonsで確定）
- 旧宣言「893 Modules」は廃止し、実数に置き換え済み
