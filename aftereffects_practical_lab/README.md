# CG PRACTICAL LAB — After Effects 編（ScriptUI パネル）

初心者向けCG教材システム CG PRACTICAL LAB の After Effects 編です。
Blender 編（Blender アドオン）/ Unity 編（Unity Editor 拡張）と同一の
Lesson JSON スキーマ・同一の判定セマンティクスで動作します。

ホスト技術は **ExtendScript（JSX）+ ScriptUI ドッキング可能パネル** です。
AE 標準のスクリプトパネル方式（ウィンドウ メニューから開く）で、
CEP を使わないため署名やインストーラが不要です。学校への寄贈・配布が
簡単な形を優先しました。

## インストール

1. `panel/` フォルダの中身（`CG_Practical_Lab.jsx` と `Lessons/` フォルダ）を、
   After Effects の **Scripts/ScriptUI Panels** フォルダへコピーします。
   - Windows: `C:\Program Files\Adobe\Adobe After Effects 2025\Support Files\Scripts\ScriptUI Panels\`
   - Mac: `/Applications/Adobe After Effects 2025/Scripts/ScriptUI Panels/`
2. After Effects を再起動します。
3. **ウィンドウ** メニューから「CG_Practical_Lab.jsx」を開きます。
   パネルはドッキング可能です。

> 注意: `CG_Practical_Lab.jsx` は UTF-8（BOM付き）で保存されています。
> テキストエディタで開いて保存し直す場合は、文字コードを UTF-8 の
> ままにしてください（Shift_JIS で保存すると日本語が文字化けします）。

## フォルダ構成

```
aftereffects_practical_lab/
├── panel/
│   ├── CG_Practical_Lab.jsx   パネル本体（この1ファイルで完結）
│   └── Lessons/               カリキュラムデータ（Lesson JSON）
│       ├── catalog.json
│       ├── AE-00.json
│       └── ... AE-28.json
└── tests/
    └── run_jsx_tests.js       Node.js による検証ハーネス
```

## データの置き場所

| データ | 場所 |
|---|---|
| Lesson JSON | スクリプトと同じフォルダの `Lessons/`（見つからない場合は `Documents/CG_Practical_Lab/Lessons/`、それも無ければ起動時にフォルダ選択ダイアログ） |
| 進捗 JSON | `Documents/CG_Practical_Lab/progress.json`（スクリプトを入れ直しても進捗が残る） |

進捗は Module ごとに `NOT_STARTED / IN_PROGRESS / CLEARED`、
試行回数、Clear 日時、手動完了かどうかを記録します。
保存形式は Blender 編 / Unity 編と共通のネスト形式
（`lessons → modules`）に統一されています。旧バージョンの
フラット形式（トップレベル `modules`）の progress.json が残って
いる場合は、起動時の読み込みでネスト形式へ自動移行し、
保存し直します（記録内容は保持されます）。

## 対応バージョン

- After Effects **2024 / 2025** を想定（ExtendScript / ScriptUI の
  範囲で実装し、新しい API には依存していません）。

## パネルのガイド表示（Blender 編 / Unity 編と同構成）

Module を選ぶと、ガイドは次の順で表示されます。

1. **タイトル＋状態**（Clear済み / 進行中 / 未着手、試行回数）
2. **【目標】** その Module でできるようになること
3. **【解説】** 概念や操作の意味（2〜4文）
4. **【達成条件】** Clear条件の一覧。「確認する」を押すと条件ごとに
   状態マーカーが付きます: ［合格］ / ［未達成］ / ［要確認］
   （MANUAL・VISUAL など自分の目で確かめる条件）/ ［未確認］
   （まだ確認していない）。MANUAL / VISUAL 条件には確認用
   チェックリストが併記されます。
5. **【やること】** 全手順を番号付きで一覧表示。現在の手順は ▶、
   終わった手順は ✓、これからの手順は ・ で示します。
   「前の手順 / 次の手順」ボタンで現在位置を移動できます。
6. **【ヒント】** 現在の手順のヒント（常時表示）
7. **【注意事項】** その Module 固有の注意（ある場合のみ表示）
8. **【場所：…】** 現在の手順を操作する場所（パネル名やメニュー）
9. **「操作先を表示」ボタン** 手順の対象が具体的に決まっている場合
   にだけ押せます。練習コンポをビューアで開く、対象レイヤーを
   選択する、といった形で「どこを触るか」を AE 側に示します。
   対象が見つからない場合は理由が【確認結果】に表示されます。

カリキュラムデータ（AE-00〜28、全 253 Module）は全 Module に
解説・場所（location）を持ち、手順は「どこで・どのように・
どうなれば成功か」まで具体化されています。対象が決まる手順には
操作先（focus）が設定されています。

## 判定仕様

各 Module の Clear条件は、Blender 編 / Unity 編と共通の種別で判定します。

| 種別 | AE パネルでの扱い |
|---|---|
| STATE | プロジェクト保存状態、Project 内アイテム数、Composition 数、Layer 種別の存在、Effect の存在を `app.project` から自動判定 |
| PROPERTY | Composition の寸法・FPS・デュレーション、Layer の `threeDLayer` 等のプロパティ値、プロパティの現在時刻での値を自動判定 |
| STRUCTURE | Composition の存在、Layer の存在（名前・種別）、Effect の存在、Keyframe の存在（プロパティツリー走査）、Shape の Group 存在を自動判定 |
| VISUAL | 見た目の確認はスクリプトでは合否を確定できないため、**チェックリスト付き本人確認（MANUAL）へ縮退** |
| MANUAL | 本人確認。自動条件に FAIL がある間は手動完了できない |

自動判定は、ExtendScript が `app.project` に対して忠実に評価できる
条件だけに限定しています（カリキュラム変換時の方針は
`tools/convert_ae.py` の冒頭コメントを参照）。定性的な条件文
（「意図どおり」「視認できる」等）は MANUAL として併記され、
自動条件だけで Clear することはありません。

練習環境は Project パネル内の専用フォルダ **PL_Practice** に隔離
されます。「練習コンポ作成」は Lesson ごとの練習コンポ
（`PL_AE-00` のような名前、1920×1080 / 30fps / 10秒）を作り、
「練習リセット」は PL_Practice フォルダの中身だけを削除します。
フォルダ外のユーザーの素材・Composition は削除しません。

## 未検証事項（正直な記録）

- 作成環境に **After Effects 本体が無いため、実機でのパネル描画・
  動作確認は未実施** です。実機確認はデモプレイ工程で最初に行います。
- 検証済みの範囲（`tests/run_jsx_tests.js`、53 項目すべてパス）:
  - JSX の構文チェック（`#target` 等のディレクティブ行を除去した
    うえで `node --check` 相当 + vm によるコンパイル）
  - 自前 JSON ポリフィルで実データ全 29 Lesson / 253 Module を
    パースできること
  - ExtendScript オブジェクトモデルのスタブ上での Validator 動作
    （保存状態、アイテム数、Layer 種別、Effect、Keyframe、
    Shape Group、3D Layer、VISUAL→MANUAL 縮退、前提ロック）
  - ガイド表示ロジック（条件マーカー、全手順一覧）と操作先
    ハイライト（コンポ表示・レイヤー選択、対象不在時の安全な失敗）
  - 拡充データの品質監査（全 253 Module の explanation / 手順数 /
    location / checklist / 定型文残存ゼロ）
- ScriptUI のレイアウト（パネルの見た目・折り返し）は実機での
  最終確認が必要です。特に今回刷新したガイド表示（達成条件の
  マーカー、全手順一覧、注意事項の表示/非表示切替）と
  「操作先を表示」ボタンの実挙動は未検証です。表示専用テキスト欄は
  edittext で実装しているため、誤って編集しても教材データ自体は
  変わりません。
- Null レイヤーの判定は「source を持たない AVLayer」という
  ヒューリスティクスで実装しています（ExtendScript には Null
  専用の型が無いため）。実機で誤判定があれば調整が必要です。
