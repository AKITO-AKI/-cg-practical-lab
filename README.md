# CG PRACTICAL LAB

初心者向けCG教材システム。Blender / Unity / After Effects を、実際のソフトを操作しながら学ぶインタラクティブ教材です。

## ダウンロード（学習者・デモプレイの方へ）

**配布用パッケージは Google Drive のリリース ZIP です：**
`CG_PRACTICAL_LAB_v0.1.2_リリース一式.zip`
（Drive「01_CG・映像」フォルダ内の「CG_PRACTICAL_LAB_v0.1.2_デモプレイ配布」フォルダ）

1. zip をダウンロードして**展開**する
2. 展開したフォルダの `00_はじめに.md` を開く
3. Windows は `05_DesktopApp/CGPracticalLab.exe`、macOS は `installers/macos_setup.command` でセットアップする
4. デモプレイの方は `07_デモプレイ記録シート.md` の課題を実施する

このリポジトリは**ソースコード置き場**です。GitHub から ZIP で
ダウンロードしても配布用パッケージ（Blender アドオン ZIP、
Unity パッケージ .tgz、デスクトップアプリ exe）は含まれません
（バイナリは Drive で配布する運用のため）。
学習・デモプレイには必ず Drive のリリース ZIP を使ってください。

## 概要

- カリキュラム：全 **99 Lessons / 888 学習単位**（番号付きModule 789 + Summary 99）
  - Blender BL-00〜32（33 Lessons）
  - Unity UN-00〜36（37 Lessons）
  - After Effects AE-00〜28（29 Lessons）
- 各Moduleに学習目標・操作手順・Clear条件・判定方式（STATE / PROPERTY / STRUCTURE / VISUAL / MANUAL）・ヒント・注意事項を定義
- 学習者側にAI・API・ネット接続を要求しない設計
- 進捗は書類フォルダ `Documents/CG_Practical_Lab/` に保存
  （Blender：`progress_blender.json`、Unity：`progress_unity.json`、AE：`progress.json`。旧保存先からは自動移行）

## 製品構成

| ディレクトリ | 内容 |
|---|---|
| `blender_practical_lab/` | Blenderアドオン（Python / Blender 5.3対象） |
| `unity_practical_lab/` | Unity Editor拡張（C# / UPMパッケージ `com.cg-practical-lab.unity` / Unity 6.3 LTS対象） |
| `aftereffects_practical_lab/` | After Effects ScriptUIパネル（ExtendScript / AE 2024以降想定、`panel/CG_Practical_Lab.jsx`） |
| `hub_app/` | 統合アプリ（ゼロビルドのローカルWebアプリ。ダッシュボード・カリキュラム閲覧・3領域の進捗統合。`index.html` をブラウザで開くだけで動作） |
| `desktop_app/` | Windows デスクトップアプリ（.NET 8 WinForms、単一ファイル `CGPracticalLab.exe`。セットアップ・進捗ダッシュボード・カリキュラム閲覧を統合。Windows の正規ルート） |
| `setup/` | セットアップガイド（`SETUP.md`）と実機検証チェックリスト（`REAL_MACHINE_CHECKLIST.md`） |
| `release/` | リリース用ステージング（テキストのみ。詳細は `release/README.md`）。配布用 ZIP は Drive で配布 |
| `tools/` | カリキュラム変換・統合データ生成ツール |
| `docs/` | ロードマップ等のドキュメント |

カリキュラム確定文書（統合マスター最終版v3）と製品の全体説明
（`CG_PRACTICAL_LAB_全容ドキュメント.md`）は Google Drive に保管しています（01_CG・映像 フォルダ）。

## 現状（2026-12-06、v0.1.2 リリース）

- **現行バージョン：v0.1.2**（デスクトップアプリ／Blenderアドオン／Unityパッケージ／AEパネル共通表示）
- フェーズ 1〜6（Blender実装 / Unity実装 / After Effects実装 /
  統合アプリ作成 / 環境構築 / 通し統合）が完了し、デモプレイ第1〜2回の
  フィードバック対応（初心者向け導線の再設計、OneDrive 対策、
  日本語UIでの名前非依存判定、進捗の Documents 統一、
  解答リプレイ検証による手順の事実誤り修正）を反映済み
- 機械検証：Blender テスト 311 件＋解答リプレイ検証 307/318 モジュール、
  AE テスト 128 件、デスクトップアプリ テスト 109 件、Unity スタブビルド 0 エラー
- 自動判定率（条件ベース実測）：Blender 11.4% / Unity 15.0% / AE 46.6%
  （Blender・Unity の自動判定拡大が次の改善テーマ）
- 残るのは **デモプレイ第3回**（実機での初回導線確認）→
  フィードバック → ブラッシュアップ → 情報デザイン部へ寄贈
- 対象バージョン：Blender 5.3 / Unity 6.3 LTS / After Effects 2024 以降

## ロードマップ

1. Blender実装 ✅
2. Unity実装 ✅
3. After Effects実装 ✅
4. 統合アプリ作成 ✅
5. 環境構築 ✅
6. 通し統合（プロダクト仮完成）✅
7. デモプレイ（第3回実施中）
8. フィードバック
9. ブラッシュアップ → 情報デザイン部へ寄贈

## 設計方針

- 完全初心者向け・前提知識を要求しない
- カリキュラムはLesson JSONとしてデータ分離し、UIや判定コードに本文をハードコードしない
- 判定は操作結果・データ状態を中心に行い、自動判定できない部分は Manual Check として明示する
- 練習は専用ファイル／Sceneに隔離し、既存データを壊さない
- 進捗はローカルJSONに保存する
