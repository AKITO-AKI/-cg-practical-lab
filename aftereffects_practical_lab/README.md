# CG PRACTICAL LAB — After Effects 編（ScriptUI パネル） v0.1.2

初心者向けCG教材システム CG PRACTICAL LAB の After Effects 編です。
Blender 編（Blender アドオン）/ Unity 編（Unity Editor 拡張）と同一の
Lesson JSON スキーマ・同一の判定セマンティクスで動作します。

ホスト技術は **ExtendScript（JSX）+ ScriptUI ドッキング可能パネル** です。
AE 標準のスクリプトパネル方式（ウィンドウ メニューから開く）で、
CEP を使わないため署名やインストーラが不要です。学校への寄贈・配布が
簡単な形を優先しました。

## インストールと起動

起動方法は2つあります。学校PCなど管理者権限が無い環境では B を使ってください。

### A. ドッキング可能パネルとして使う（管理者権限が必要な場合あり）

1. `panel/` フォルダの中身（`CG_Practical_Lab.jsx` と `Lessons/` フォルダ）を、
   After Effects の **Scripts/ScriptUI Panels** フォルダへコピーします。
   - Windows: `C:\Program Files\Adobe\Adobe After Effects 2025\Support Files\Scripts\ScriptUI Panels\`
   - Mac: `/Applications/Adobe After Effects 2025/Scripts/ScriptUI Panels/`
2. After Effects を再起動します。
3. **ウィンドウ（Window）** メニューから「CG_Practical_Lab.jsx」を開きます。
   パネルはドッキング可能です。

### B. 管理者権限なしで使う（直接実行）

1. `panel/` フォルダの中身（`CG_Practical_Lab.jsx` と `Lessons/` フォルダ）を、
   書き込める場所（デスクトップやドキュメントなど）に置きます。
2. After Effects の **ファイル（File）＞スクリプト（Scripts）＞
   スクリプトファイルを実行（Run Script File）** から
   `CG_Practical_Lab.jsx` を選びます。パレットウィンドウとして開きます。
   同梱の `CG_Practical_Lab_Launcher.jsx` から開いても同じです
   （本体を同じフォルダ、無ければ `Documents/CG_Practical_Lab/` から探します）。
3. もう一度実行してもパレットは増えません（前回分を閉じて開き直します）。

### 必須設定: スクリプトによるファイル書き込みの許可

進捗の保存には、**編集（Edit）＞環境設定（Preferences）＞
スクリプトとエクスプレッション（Scripting & Expressions）** で
「**スクリプトによるファイルへの書き込みとネットワークへのアクセスを
許可（Allow Scripts to Write Files and Access Network）**」を有効に
する必要があります（Mac は「After Effects」メニュー＞「設定（Settings）」
から開きます）。パネルは起動時に実際に試行書き込みで検査し、オフの
場合はパネル上部に警告と直し方を表示します（学習自体は続けられますが、
進捗は保存されません）。設定を直したら「もう一度検査する」を押すと、
その時点で現在の進捗が保存されます。

> 注意: `CG_Practical_Lab.jsx` は UTF-8（BOM付き）で保存されています。
> テキストエディタで開いて保存し直す場合は、文字コードを UTF-8 の
> ままにしてください（Shift_JIS で保存すると日本語が文字化けします）。

## フォルダ構成

```
aftereffects_practical_lab/
├── panel/
│   ├── CG_Practical_Lab.jsx   パネル本体（この1ファイルで完結）
│   ├── CG_Practical_Lab_Launcher.jsx  本体を開くだけのランチャー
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
| 進捗 JSON | `Documents/CG_Practical_Lab/progress.json`（スクリプトを入れ直しても進捗が残る）。直近世代バックアップ `progress.json.bak` を保存前に回し、本体が壊れた場合は起動時に自動復旧する |

進捗は Module ごとに `NOT_STARTED / IN_PROGRESS / CLEARED`、
試行回数、Clear 日時、手動完了かどうかを記録します。
保存形式は Blender 編 / Unity 編と共通のネスト形式
（`lessons → modules`、`schema_version` 付き）に統一されています。
旧バージョンのフラット形式（トップレベル `modules`）や
`schema_version` の無い旧ネスト形式の progress.json が残って
いる場合は、起動時の読み込みで現行形式へ自動移行し、
保存し直します（記録内容は保持されます）。保存に失敗した場合は
パネル上部に「進捗を保存できませんでした」と理由・対処が表示されます。

## 対応バージョン

- After Effects **2024 / 2025** を想定（ExtendScript / ScriptUI の
  範囲で実装し、新しい API には依存していません）。

## パネルのガイド表示（Blender 編 / Unity 編と共通の設計言語）

進め方は3ステップです。①「いまやること」の手順を操作する
②「確認する」を押して判定する ③「次の手順へ」／「次のModuleへ」で進む。

1. **初回スタート画面** 進捗が無いときは、教材の説明と進め方3ステップ、
   開始ボタンが表示されます。Module は選んだだけでは始まらず、
   「このModuleを始める」ボタンで開始します。
2. **「いまやること」カード**（パネル最上部）現在の手順1件・場所・
   見分け方・ヒント・自動チェックの状態を表示します。
   「確認する」ボタンと確認結果、「次の手順へ」「次のModuleへ」も
   このカードの中にあります。
3. **【達成条件】** Clear条件のチェックリスト（常時表示）。
   「確認する」を押すと条件ごとに状態マーカーが付きます:
   ［合格］ / ［未達成］ / ［要確認］（MANUAL・VISUAL など自分の目で
   確かめる条件）/ ［未確認］（まだ確認していない）。
   MANUAL / VISUAL 条件には確認用チェックリストが併記されます。
4. **Lesson / Module の選択** カードの下にあります。
5. **目標・解説・全手順・注意事項** トグルボタンで開閉する
   折りたたみ表示です。全手順では現在の手順は ▶、終わった手順は ✓、
   これからの手順は ・ で示します。
6. **「操作先を表示」ボタン** 手順の対象が具体的に決まっている場合に
   押せます。練習コンポをビューアで開く、対象レイヤーを選択する、
   といった形で「どこを触るか」を AE 側に示します。対象が
   見つからない場合は理由が確認結果欄に表示されます。
7. **自動チェック** ExtendScript には選択変更イベントが無く、
   タイマー監視は不安定になりやすいため常時監視はしません。
   代わりに「自動チェックを更新」や「操作先を表示」などの
   パネル操作のたびに現在状態を評価し、手順完了を検知したら
   ✓を付けて次の手順へ進めます。検知できない手順は
   「次の手順へ」で手動で進めます。最終判定は「確認する」の
   バリデータが行います。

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
「このModuleの練習コンポを初期状態に戻す」は、現在の Lesson の
練習コンポだけを削除して作り直します（確認ダイアログ付き。
進捗の記録は消えず、手順ガイドだけが最初に戻ります）。

入口レッスン AE-00〜05 の手順文には、メニュー名・パネル名・
プロパティ名の日英併記（例：「ウィンドウ（Window）」）を入れて
います。英語版 After Effects でも同じ手順をたどれます。

## 未検証事項（正直な記録）

- 作成環境に **After Effects 本体が無いため、実機でのパネル描画・
  動作確認は未実施** です。実機確認はデモプレイ工程で最初に行います。
- 検証済みの範囲（`tests/run_jsx_tests.js`、79 項目すべてパス）:
  - JSX の構文チェック（`#target` 等のディレクティブ行を除去した
    うえで `node --check` 相当 + vm によるコンパイル）
  - 自前 JSON ポリフィルで実データ全 29 Lesson / 253 Module を
    パースできること
  - ExtendScript オブジェクトモデルのスタブ上での Validator 動作
    （保存状態、アイテム数、Layer 種別、Effect、Keyframe、
    Shape Group、3D Layer、VISUAL→MANUAL 縮退、前提ロック）
  - ガイド表示ロジック（条件マーカー、全手順一覧）と操作先
    ハイライト（コンポ表示・レイヤー選択、対象不在時の安全な失敗）
  - ガイド再設計（2026-12-06）: 手順の自動検知（layer/comp/save の
    検知、遷移のみ自動進行、実データ手順での統合確認）、
    スタート画面判定（hasAnyProgress）、Module 開始の明示化、
    カード表示テキスト（見分け方・自動チェック・結果の次の一手）
  - 拡充データの品質監査（全 253 Module の explanation / 手順数 /
    location / checklist / 定型文残存ゼロ）
- ScriptUI のレイアウト（パネルの見た目・折り返し）は実機での
  最終確認が必要です。特にガイド再設計（2026-12-06）で追加した
  「いまやること」カード、スタート画面、折りたたみ表示、
  自動チェックの実挙動は未検証です。表示専用テキスト欄は
  edittext で実装しているため、誤って編集しても教材データ自体は
  変わりません。
- Null レイヤーの判定は「source を持たない AVLayer」という
  ヒューリスティクスで実装しています（ExtendScript には Null
  専用の型が無いため）。実機で誤判定があれば調整が必要です。
