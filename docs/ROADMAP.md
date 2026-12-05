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

## カリキュラム確定値（2026-12-05）

- 99 Lessons（Blender 33 / Unity 37 / After Effects 29）
- 番号付きModule 789件 + Summary 99件 = 888学習単位
- Unity UN-37〜39 は設置しない（37 Lessonsで確定）
- 旧宣言「893 Modules」は廃止し、実数に置き換え済み
