# CG PRACTICAL LAB デスクトップアプリ（Windows）

リリースの表側になる単一ファイルの Windows GUI アプリです。
従来のインストーラースクリプト（installers/）と Web 版統合アプリ
（hub_app）が担っていた役割を、1つの `CGPracticalLab.exe` に統合しました。

- **セットアップ**タブ: Blender / Unity / After Effects の検出と
  教材セットアップ（インストーラーと同一処理）
- **ダッシュボード**タブ: 3ホストの progress.json を統合して進捗表示
  （統合ルール・分母 888 は hub_app と同一）
- **カリキュラム**タブ: 全99レッスンの閲覧・検索
  （データは hub_app/data/curriculum.json を埋め込み）
- **はじめに**タブ: 使い方の要点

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
> （71,773,726 バイト ≒ 68.5 MiB、PE32+ x86-64 GUI）を確認。
> WinForms の実機起動確認は Windows 実機で行います
> （`setup/REAL_MACHINE_CHECKLIST.md` 参照）。

## 構成

```
desktop_app/
├── CGPracticalLab.csproj     本体プロジェクト（net8.0-windows / WinForms）
├── app.manifest              asInvoker（通常は一般権限で起動）
├── Program.cs                入口。--ae-copy モードの振り分けもここ
├── Core/
│   ├── Curriculum.cs         カリキュラムのモデルと索引
│   ├── Progress.cs           progress.json の読み込み・統合・集計
│   ├── Hosts.cs              ホスト検出と進捗ファイルの場所
│   ├── Payload.cs            リリース内ペイロードの解決・アドオンZIP生成
│   ├── Settings.cs           アプリ設定（%APPDATA%\CGPracticalLab\settings.json）
│   ├── SetupActions.cs       プロセス実行・権限まわり（本体専用）
│   └── FileOps（Payload.cs 内）コピー処理
├── Ui/
│   ├── MainForm.cs / AppState.cs / SetupTab.cs / DashboardTab.cs
│   ├── CurriculumTab.cs / IntroTab.cs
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
| Blender | `%APPDATA%\Blender Foundation\Blender\<バージョン>\config\cg_practical_lab\progress.json`（全バージョン分を統合） |
| Unity | 選択したプロジェクトの `Library\CgPracticalLab\progress.json` |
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
設定の往復）は、GUI 不要のコンソールハーネスで検証できます。

```bat
dotnet run --project Tests/CgPracticalLab.CoreTests.csproj
```

実績: 40 件全 PASS（フィクスチャは Tests/fixtures/。
統合の競合解決は hub_app と同じ優先順位
＝ 状態ランク → 試行回数 → cleared_at で検証）。
