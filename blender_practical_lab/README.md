# CG PRACTICAL LAB（Blender アドオン）

実操作で学ぶ、完全初心者向けのチュートリアルアドオンです。
3D Viewport のサイドバー（Nパネル）に「PRACTICAL LAB」タブを追加し、
Lesson / Module の手順をガイドしながら、実際の操作結果を判定します。

- 対象: Blender 4.5 LTS
- 学習者の環境にネット接続・AI は不要です（進捗は PC 内にのみ保存）

## インストール手順

1. この `blender_practical_lab` フォルダを ZIP に圧縮します
   （ZIP の直下に `blender_practical_lab` フォルダが入る形でも、
   フォルダの中身が直下に入る形でも構いません。通常はフォルダごと圧縮）。
2. Blender を起動し、Edit > Preferences > Add-ons を開きます。
3. 「Install…」から ZIP を選び、「CG PRACTICAL LAB」のチェックを入れて有効化します。
4. 3D Viewport で N キーを押し、サイドバーの「PRACTICAL LAB」タブを開きます。

## 使い方

1. 「Lesson / Module」パネルで Module を選びます
   （前の Module を Clear すると次が解放されます。Lesson の移動は自由です）。
2. 「Moduleガイド」に表示される手順を1つずつ実施します。
   困ったら「ヒント」ボタンで段階的にヒントを表示できます。
3. 操作が終わったら「確認する」を押します。Clear 条件を満たせば Clear です。
   満たしていない場合は、未達成の条件だけが表示されます。
4. 本人確認（MANUAL）の条件がある Module は、自動条件を満たしたあとに
   「手動で完了にする」ボタンで Clear を記録します。
5. 「やり直す」で Module を進行中に戻し、手順の最初から再実施できます。

進捗（未着手 / 進行中 / Clear、試行回数、Clear 日時）は
Blender のユーザーフォルダ内の
`cg_practical_lab/progress.json` に保存され、再起動後も保持されます。
保存先の確認と進捗のリセットは、アドオン設定（Preferences）から行えます。

## M1（このバージョン）に含まれるもの

- Nパネル一式（ヘッダー / Lesson・Module 一覧 / Module ガイド）
- Lesson BL-00「Blender導入・初期設定」の実データ
  （BL-00-01〜07 ＋ Summary、全 Module に目標・解説・手順・ヒント・Clear 条件）
- 判定エンジン: STATE / PROPERTY の自動判定
  （シーン内オブジェクト数、保存状態、ワークスペース名、
  Preferences 値、Blender バージョンなど）
- MANUAL（本人確認）の手動完了フロー
- 進捗のローカル JSON 保存と、Preferences からのリセット

## 後続マイルストーンで実装予定（M1 ではスタブ / 未対応）

- M2: Lesson ごとの専用 Validator、STRUCTURE / VISUAL 判定の本実装
- M3: 練習用 Scene の生成・リセット（Scene Factory）とファイル保護まわり
- M4: 全 Lesson（BL-01 以降）のデータをカリキュラム文書から一括変換して収録

STRUCTURE / VISUAL の条件は、M1 では「未対応」と表示され、
Module 側で許可されていれば手動完了へ進めるようになっています。

## フォルダ構成

```
blender_practical_lab/
  __init__.py        エントリポイント（bl_info / register）
  preferences.py     アドオン設定（進捗パス表示・リセット）
  lessons/           カリキュラムデータ（catalog.json / BL-00.json）
  core/              loader（JSON読込）/ progress（進捗保存）/ session（表示状態）
  validators/        engine（判定）/ manual_check（本人確認）
  operators/         確認 / やり直す / 次のModule / 手動完了 など
  ui/                sidebar / lesson_panel / guide_panel
```
