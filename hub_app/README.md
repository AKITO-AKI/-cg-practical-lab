# CG PRACTICAL LAB — 統合アプリ（hub_app）

CG PRACTICAL LAB 全体の「入口」になるローカル Web アプリです。
ビルド不要・サーバー不要・ネットワーク不要で、ブラウザで開くだけで動きます。

## 開き方

`index.html` をブラウザでダブルクリックして開くだけです
（`file://` プロトコルで動作します）。

## できること

- **ダッシュボード**: Blender（33 Lessons）/ Unity（37）/ After Effects（29）
  の領域ごとと全体の進み具合をバーで表示
- **カリキュラム閲覧**: 全 99 Lessons とその Module（タイトル・学習目標・
  判定種別・手順数）を、キーワード検索と領域フィルタで探せる
- **進捗の統合表示**: 各ホストの `progress.json` を読み込むと、3領域の進捗が
  1つの画面にまとまる
  - 読み込み方法は2つ: 領域ごとのファイル選択ボタン／まとめて
    ドラッグ＆ドロップ（ファイル内容から領域を自動判定）
  - 統合した進捗はブラウザの localStorage に保存され、次回も残る
    （外部に送信されることはありません）
  - 「統合した進捗を JSON で書き出す」で1ファイルに書き出し可能。
    書き出したファイル自体も読み込み直せる
- **はじめに**: 各ホストの導入手順（要約）と進捗ファイルの場所、
  おすすめの学習順序と領域間の接続点
  （BL-30 FBX Export → BL-31 Unity連携 → UN-07 3DモデルのImport）

## 進捗ファイルの形式について

3ホストの progress.json は `lessons → modules` のネスト形式に
統一されました（After Effects 編は旧バージョンがフラット形式で
書き出していましたが、現行パネルは読み込み時にネスト形式へ
自動移行します）。

| ホスト | 場所 | 構造 |
|---|---|---|
| Blender | ユーザーフォルダ内 `cg_practical_lab/progress.json` | `lessons → modules` のネスト形式 |
| Unity | `Documents/CG_Practical_Lab/progress_unity.json`（v0.1.2 以降。旧保存先のプロジェクト内 `Library/CgPracticalLab/progress.json` は Unity 起動時に自動移行され、移行前のファイルも読み込める） | 同上（ネスト形式） |
| After Effects | `Documents/CG_Practical_Lab/progress.json` | 同上（ネスト形式。旧フラット形式は自動移行） |

- 本アプリは後方互換のため、旧フラット形式（トップレベル
  `modules`）のファイルも引き続き読み込めます。
- どちらの形式でも Module ID の接頭辞（BL- / UN- / AE-）で領域を判定します。
- 同じ Module に複数の記録がある場合は、より進んでいる状態
  （Clear > 進行中 > 未着手）を採用し、同状態なら試行回数が多い方、
  それも同じなら Clear 日時が新しい方を採用します。
- 進捗率の分母は「番号付き Module + Summary」の 888 件です。
  補足演習（EX、全10件）は任意課題のため進捗率に含めず、別枠で表示します。

## データの再生成

カリキュラムデータは `data/curriculum.js`（と検証用の `curriculum.json`）に
まとまっています。各ホストの Lesson JSON を更新したら、次で再生成してください。

```
python3 ../tools/build_hub_data.py
```

- アプリは `fetch` を使わず、`data/curriculum.js` が
  `window.CPL_CURRICULUM` に代入するデータを読みます
  （`file://` でも JSON を直接読めないための方式です）。
- Module ごとに保持する項目は閲覧用の軽量サマリのみです
  （id / タイトル / 学習目標 / 種別（番号付き・Summary・補足演習）/
  判定種別 / 手順数 / 目安時間）。手順本文や Clear 条件の詳細は
  各ホスト側の Lesson JSON が正本です。

## フォルダ構成

```
hub_app/
  index.html          画面本体
  style.css           スタイル
  app.js              ロジック（フレームワークなし、素の JavaScript）
  data/
    curriculum.js     カリキュラムデータ（自動生成・アプリが読む）
    curriculum.json   同内容の JSON（自動生成・検証用）
```
