# CG PRACTICAL LAB

初心者向けCG教材システム。Blender / Unity / After Effects を、実際のソフトを操作しながら学ぶインタラクティブ教材です。

- カリキュラム：全 **99 Lessons / 888 学習単位**（番号付きModule 789 + Summary 99）
  - Blender BL-00〜32（33 Lessons）
  - Unity UN-00〜36（37 Lessons）
  - After Effects AE-00〜28（29 Lessons）
- 各Moduleに学習目標・操作手順・Clear条件・判定方式（STATE / PROPERTY / STRUCTURE / VISUAL / MANUAL）・ヒント・注意事項を定義
- 学習者側にAI・API・ネット接続を要求しない設計

## 製品構成

| ディレクトリ | 内容 |
|---|---|
| `blender_practical_lab/` | Blenderアドオン（Python / Blender 4.5 LTS） |
| `unity_practical_lab/` | Unity Editor拡張（C# / UPMパッケージ `com.cg-practical-lab.unity`。バージョンは下記「現状」参照） |
| `aftereffects_practical_lab/` | After Effects ScriptUIパネル（ExtendScript / AE 2024・2025想定、`panel/CG_Practical_Lab.jsx`） |
| `hub_app/` | 統合アプリ（ゼロビルドのローカルWebアプリ。ダッシュボード・カリキュラム閲覧・3領域の進捗統合。`index.html` をブラウザで開くだけで動作） |
| `desktop_app/` | Windows デスクトップアプリ（.NET 8 WinForms、単一ファイル `CGPracticalLab.exe`。セットアップ・進捗ダッシュボード・カリキュラム閲覧を統合し、リリースの表側になる。スクリプト版インストーラーは予備に降格） |
| `setup/` | セットアップガイド（`SETUP.md`）と実機検証チェックリスト（`REAL_MACHINE_CHECKLIST.md`） |
| `release/CG_PRACTICAL_LAB_v0.1/` | 配布用リリースパッケージ。入口は `00_はじめに.md`。Windows 用デスクトップアプリ（`05_DesktopApp/CGPracticalLab.exe`、正規ルート）、ダブルクリックで導入できるインストーラー（`installers/macos_setup.command` / Windows は `windows_setup.bat`＋本体 `windows_setup.ps1`、予備）、Blender アドオン ZIP、Unity パッケージ（.tgz＋フォルダ版）、AE パネル、統合アプリを同梱 |
| `tools/` | カリキュラム変換・統合データ生成ツール |
| `docs/` | ロードマップ等のドキュメント |

導入手順は `setup/SETUP.md` に一本化しています。
3 ホストの進捗ファイル（progress.json）は
`lessons → modules` のネスト形式で統一されています
（AE の旧フラット形式は読み込み時に自動移行）。

カリキュラム確定文書（統合マスター最終版v3）は Google Drive に保管しています（01_CG・映像 フォルダ）。

## 現状（2026-12-05、プロダクト仮完成）

- フェーズ 1〜6（Blender実装 / Unity実装 / After Effects実装 /
  統合アプリ作成 / 環境構築 / 通し統合）が完了し、**仮完成**の状態
- 機械検証は全スイート通過: Blender スタブテスト 54 件、
  AE ロジックテスト 35 件、統合アプリ スモークテスト 9 件、
  カリキュラム整合性監査（99 Lessons / 番号付き 789 +
  Summary 99 + 補足演習 10 = 898 Module、ID の全域一意性・
  カタログ整合・前提参照を検証、問題 0 件）
- **リリース v0.1 を作成**（`release/CG_PRACTICAL_LAB_v0.1/`）:
  ダブルクリックで導入できるインストーラー（macOS / Windows）と
  各ホスト用パッケージを同梱。導入導線はこれが正規ルートで、
  手動手順はフォールバック。インストーラーは Linux サンドボックスで
  ドライラン検証済み（スタブ Blender + 偽アプリ配置で4ステップ
  完了・再実行の冪等性・未導入時の graceful スキップを確認）
- **Windows デスクトップアプリを作成**（`desktop_app/`）:
  セットアップ＋進捗ダッシュボード＋カリキュラム閲覧を
  単一ファイル `CGPracticalLab.exe`（自己完結型、約68.5 MiB）に
  統合し、リリースの `05_DesktopApp/` に同梱。Windows の正規ルートは
  このアプリになり、スクリプト版インストーラーは予備に降格。
  ビルドは 0 エラー / 0 ワーニング、Core ロジックの検証ハーネス
  40 件全 PASS。WinForms の実機起動は未検証（下記チェックリスト）
- 残るのは **実機検証**（`setup/REAL_MACHINE_CHECKLIST.md`。
  作成環境に各ホスト本体が無いため未実施。インストーラーの
  macOS 実機実行とデスクトップアプリの Windows 実機初回起動が
  最優先項目）→ デモプレイ →
  フィードバック → ブラッシュアップ
- Unity の対象バージョンは **Unity 6.3 LTS で確定**
  （2026-12-05 本人決定。コードは 6.3 / 2022.3 両対応の API のみ
  使用しているが、対象・実機検証は 6.3 LTS）

## ロードマップ

1. Blender実装 ✅
2. Unity実装 ✅
3. After Effects実装 ✅
4. 統合アプリ作成 ✅
5. 環境構築 ✅
6. 通し統合（プロダクト仮完成）✅
7. デモプレイ
8. フィードバック
9. ブラッシュアップ → 情報デザイン部へ寄贈

## 設計方針

- 完全初心者向け・前提知識を要求しない
- カリキュラムはLesson JSONとしてデータ分離し、UIや判定コードに本文をハードコードしない
- 判定は操作結果・データ状態を中心に行い、自動判定できない部分は Manual Check として明示する
- 練習は専用ファイル／Sceneに隔離し、既存データを壊さない
- 進捗はローカルJSONに保存する
