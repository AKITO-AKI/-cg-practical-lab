# CG PRACTICAL LAB デスクトップアプリ（Windows）

リリースの表側になる単一ファイルの Windows GUI アプリです。
従来のインストーラースクリプト（installers/）と Web 版統合アプリ
（hub_app）が担っていた役割を、1つの `CGPracticalLab.exe` に統合しました。

- **セットアップ**タブ: Blender / Unity / After Effects の検出と
  教材セットアップ（インストーラーと同一処理）。3ステップの状態
  （未実行／実行中／完了／スキップ／失敗）をカードで常時表示する
- **ダッシュボード**タブ: 3ホストの progress.json を統合して進捗表示
  （統合ルール・分母 888 は hub_app と同一）
- **カリキュラム**タブ: 全99レッスンの閲覧・検索
  （データは hub_app/data/curriculum.json を埋め込み）
- **はじめに**タブ: 使い方の要点

見た目はダーク基調（深いチャコール＋シアン〜ミント系アクセント）の
カード型レイアウトで、状態は色＋記号（○／▶／✓／―／✕）で示す。
3ホストのガイドと同じ言葉（「いまやること」「達成条件」「確認する」）で
案内する。

## v0.1.2（2026-12-06、外部レビュー対応）

- **ペイロード不在ダイアログ**: exe 単体コピー・zip 未展開起動で
  教材ファイル（01_Blender 等）が見つからない場合、起動時と
  セットアップ実行時に専用ダイアログで
  「zipファイルを展開してから、そのフォルダ内のアプリを起動してください。
  exeだけをコピーしても動きません」と案内し、
  「展開済みフォルダを選ぶ」からリリースルートを指定して救済できる。
  選んだフォルダは設定（`releaseRootOverride`）に保存され、
  次回起動時も優先される。AE の管理者昇格コピー（--ae-copy）へも
  `--payload-root` で引き継ぐ。不在判定は自己修復ルート
  （ソースからの ZIP 生成・リポジトリ側フォールバック）も
  「見つかっている」扱いにし、代替経路では誤警告しない。
  セットアップタブにも警告バナー＋同じ導線を表示する。
  教材なしでもカリキュラム閲覧・進捗表示は使えるため、
  起動自体は止めない。
- **バージョン統一**: 表示・アセンブリとも v0.1.2
  （タイトルバー・ヘッダー副題・はじめにタブに表示。
  正本は csproj の Version、表示は `Ui/AppVersion.cs` 経由）。

## セットアップの堅牢化（2026-12-06、デモプレイ第2回対応）

Unity プロジェクトが OneDrive 配下にある環境でセットアップが毎回
失敗する問題への対応。フォルダの入れ替え（Unity パッケージ /
AE の Lessons）は「削除→コピー」ではなく
**ステージング＋入れ替え方式**に変更した:

1. コピー先の隣のステージングフォルダ（`.cgpl-staging-<guid>`）へ完全コピー
   （失敗しても旧フォルダは無傷。半端に消えた状態が残らない）
2. 旧フォルダをリネームで退避（`.cgpl-backup-<guid>`）→
   ステージングを本名へリネーム（失敗したら退避分を戻す）
3. 退避分の削除はベストエフォート（失敗してもセットアップは成功扱い、
   警告ログのみ。`.` 始まりフォルダは Unity に取り込まれない）

あわせて、コピー・削除・リネーム前に読み取り専用属性を再帰解除し、
IOException / UnauthorizedAccessException には短い待機付きで3回まで
リトライする。Blender 側（アドオン ZIP 生成・導入用スクリプト展開）も
同じ堅牢コピーを通す。AE の管理者昇格フロー（--ae-copy）は従来どおり。

事前チェック（Unity）:

- プロジェクトパスが OneDrive 配下なら、警告＋対処案内
  （Unity を閉じ同期を一時停止／OneDrive 外への移動を推奨）を出して続行
- `Temp/UnityLockfile` があれば Unity 起動中とみなし、
  「Unity Editor を閉じてから再実行」を案内してスキップ（失敗扱いにしない）

エラー表示は学習者向け日本語＋次の一手に統一した（生の英語例外は
主メッセージに出さず、ログの「詳細:」行に残す）。

## ビルド方法

必要なもの: .NET 8 SDK

```bat
dotnet publish -c Release -r win-x64 --self-contained true ^
  -p:PublishSingleFile=true ^
  -p:IncludeNativeLibrariesForSelfExtract=true ^
  -p:EnableCompressionInSingleFile=true ^
  -o publish
```

`publish/CGPracticalLab.exe`（単一ファイル、自己完結型。
学習者の PC に .NET ランタイムは不要）が出力されます。
配布時はリリースフォルダの `05_DesktopApp/` に置きます。

> 作成環境（Linux）での実績: .NET SDK 8.0.404 で
> ビルド 0 エラー / 0 ワーニング、publish で単一 exe
> （71,772,361 バイト ≒ 68.5 MiB、PE32+ x86-64 GUI）を確認。
> WinForms の実機起動確認は Windows 実機で行います
> （`setup/REAL_MACHINE_CHECKLIST.md` 参照）。

## マニフェストについて（2026-12-05 変更）

初版は手書きのカスタム `app.manifest` を使っていましたが、
作者の Windows 実機で「このアプリケーションのサイド バイ サイド
構成が正しくないため、アプリケーションを開始できませんでした」
というエラーで起動できませんでした。手書きマニフェストには
WinForms アプリが通常持つ `Microsoft.Windows.Common-Controls`
6.0.0.0 への `<dependency>` が無く、アクティベーション
コンテキストが壊れていたことが原因と考えられます。

対応:

- csproj の `<ApplicationManifest>` 指定を削除し、**SDK 既定の
  マニフェスト**を使うようにしました（assemblyIdentity は
  既定の `MyApplication.app`、requestedExecutionLevel は
  既定で asInvoker なので、カスタムで得るものはありませんでした）。
  なお SDK 8.0.404 既定マニフェスト自体は最小構成で、
  Common-Controls への依存は含みません（標準の .NET 8 WinForms
  アプリはすべてこのマニフェストで出荷されています）。
- DPI 対応はマニフェストから `Program.cs` の
  `Application.SetHighDpiMode(HighDpiMode.PerMonitorV2)` に移行。
- 旧ファイルは `app.manifest.unused` として残しています
  （参考用。有効化しないでください）。
- 検証: 修正後 exe の埋め込みマニフェストを抽出確認済み。
  旧カスタムの assemblyIdentity `CGPracticalLab.app` は含まれず、
  SDK 既定マニフェストに置き換わっています。

## 構成

```
desktop_app/
├── CGPracticalLab.csproj     本体プロジェクト（net8.0-windows / WinForms）
├── app.manifest.unused       旧カスタムマニフェスト（不使用・参考用）
├── Program.cs                入口。DPI 設定と --ae-copy モードの振り分けもここ
├── Core/
│   ├── Curriculum.cs         カリキュラムのモデルと索引
│   ├── Progress.cs           progress.json の読み込み・統合・集計
│   ├── Hosts.cs              ホスト検出と進捗ファイルの場所
│   ├── Payload.cs            リリース内ペイロードの解決・アドオンZIP生成
│   ├── SetupChecks.cs        Unity 事前チェック（OneDrive／起動中）と日本語エラー文
│   ├── Settings.cs           アプリ設定（%APPDATA%\CGPracticalLab\settings.json）
│   ├── SetupActions.cs       プロセス実行・権限まわり（本体専用）
│   └── FileOps（Payload.cs 内）堅牢コピー（ステージング入れ替え・属性解除・リトライ）
├── Ui/
│   ├── MainForm.cs / AppState.cs / SetupTab.cs / DashboardTab.cs
│   ├── CurriculumTab.cs / IntroTab.cs
│   ├── PayloadMissingDialog.cs  ペイロード不在案内（v0.1.2）
│   ├── AppVersion.cs            表示バージョン（csproj が正本）
│   ├── Theme.cs              配色・フォントの共通設定
│   └── Controls.cs           カード・進捗バー・ステップカード等の自前描画部品
└── Tests/                    Core ロジックの検証ハーネス（下記）
```

UI はすべて手書きコード（デザイナーファイルなし）です。

## ペイロードの解決ルール

教材ファイル（アドオン ZIP、AE パネル、Unity パッケージ）は
exe には埋め込まず、**exe の隣のリリースフォルダ構成**から読みます。

- リリースルート = exe のフォルダ、またはその親フォルダのうち
  `01_Blender` / `03_AfterEffects` を含む方
  （標準配置: exe は `05_DesktopApp/`、ペイロードはその兄弟フォルダ）
- Blender アドオン: `01_Blender/blender_practical_lab.zip` を優先。
  無ければソースフォルダ（リリース内 → リポジトリ直下の順）から
  一時 ZIP を自動生成（インストーラーの自己修復と同じルール）
- Blender 導入用スクリプト（install_blender_addon.py）と
  カリキュラムデータ（curriculum.json）だけは exe に埋め込み、
  前者は実行時に一時フォルダへ展開して使います
- AE パネル: `03_AfterEffects/`（jsx + Lessons）
- Unity パッケージ: `02_Unity/com.cg-practical-lab.unity`、
  無ければリポジトリ側の `unity_practical_lab/com.cg-practical-lab.unity`

## 進捗ファイルの場所（ダッシュボード）

| ホスト | 場所 |
|---|---|
| Blender | ドキュメント `CG_Practical_Lab\progress_blender.json`（v0.1.2以降。旧保存先 `%APPDATA%\Blender Foundation\Blender\<バージョン>\config\cg_practical_lab\progress.json` の全バージョン分も互換のため統合して読む） |
| Unity | ドキュメント `CG_Practical_Lab\progress_unity.json`（無い場合は旧保存先の選択プロジェクト内 `Library\CgPracticalLab\progress.json` をフォールバックで読む） |
| After Effects | ドキュメント `CG_Practical_Lab\progress.json` |

Blender の場所は `bpy.utils.user_resource("CONFIG")` の実フォルダに
対応します（アドオン側 core/progress.py の保存先）。

## 権限と SmartScreen

- アプリ本体は **asInvoker**（一般権限）で起動します。
  管理者が要るのは AE パネルコピー（Program Files への書き込み）だけ。
  その手順のときだけ、自分自身を `--ae-copy` 引数付きで管理者に
  昇格して起動し直し、結果ファイル経由で成否を受け取ります。
  UAC でキャンセルされた場合は AE だけスキップして他を続けます。
- 署名のない exe のため、初回起動時に SmartScreen の
  「Windows によって PC が保護されました」が出ることがあります。
  「詳細情報」→「実行」で起動できます（案内はリリースの
  `00_はじめに.md` に記載）。

## テスト

Core ロジック（進捗統合・パス解決・ホスト検出・ZIP 生成・コピー・
設定の往復・ステージング入れ替え・リトライ／属性解除・OneDrive／
ロック判定・日本語エラー文）は、GUI 不要のコンソールハーネスで
検証できます。

```bat
dotnet run --project Tests/CgPracticalLab.CoreTests.csproj
```

実績: 71 件全 PASS（2026-12-06。フィクスチャは Tests/fixtures/。
統合の競合解決は hub_app と同じ優先順位
＝ 状態ランク → 試行回数 → cleared_at で検証。
ステージング入れ替えは「コピー失敗時に旧パッケージが無傷で残る」
「読み取り専用ファイルがあっても入れ替わる」「`.cgpl-*` の残骸が
残らない」ことを含めて検証）。
