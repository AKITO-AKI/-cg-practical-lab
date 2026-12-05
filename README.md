# CG PRACTICAL LAB

初心者向けCG教材システム。Blender / Unity / After Effects を、実際のソフトを操作しながら学ぶインタラクティブ教材です。

- カリキュラム：全 **99 Lessons / 888 学習単位**（番号付きModule 789 + Summary 99）
  - Blender BL-00〜32（33 Lessons）
  - Unity UN-00〜36（37 Lessons）
  - After Effects AE-00〜28（29 Lessons）
- 各Moduleに学習目標・操作手順・Clear条件・判定方式（STATE / PROPERTY / STRUCTURE / VISUAL / MANUAL）・ヒント・注意事項を定義
- 学習者側にAI・API・ネット接続を要求しない設計

## 構成

| ディレクトリ | 内容 |
|---|---|
| `blender_practical_lab/` | Blenderアドオン（Python / Blender 4.5 LTS） |
| `unity_practical_lab/` | Unity Editor拡張（C# / Unity 2022 LTS想定、UPMパッケージ `com.cg-practical-lab.unity`） |
| `aftereffects_practical_lab/` | After Effects ScriptUIパネル（ExtendScript / AE 2024・2025想定、`panel/CG_Practical_Lab.jsx`） |
| `hub_app/` | 統合アプリ（ゼロビルドのローカルWebアプリ。ダッシュボード・カリキュラム閲覧・3領域の進捗統合。`index.html` をブラウザで開くだけで動作） |
| `docs/` | ロードマップ等のドキュメント |

カリキュラム確定文書（統合マスター最終版v3）は Google Drive に保管しています（01_CG・映像 フォルダ）。

## ロードマップ

1. Blender実装
2. Unity実装
3. After Effects実装
4. 統合アプリ作成
5. 環境構築
6. 通し統合（プロダクト仮完成）
7. デモプレイ
8. フィードバック
9. ブラッシュアップ → 情報デザイン部へ寄贈

## 設計方針

- 完全初心者向け・前提知識を要求しない
- カリキュラムはLesson JSONとしてデータ分離し、UIや判定コードに本文をハードコードしない
- 判定は操作結果・データ状態を中心に行い、自動判定できない部分は Manual Check として明示する
- 練習は専用ファイル／Sceneに隔離し、既存データを壊さない
- 進捗はローカルJSONに保存する
