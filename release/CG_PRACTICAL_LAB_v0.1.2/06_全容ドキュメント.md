# CG PRACTICAL LAB 全容ドキュメント

作成日：2026-12-06（デモプレイ第2回フィードバック対応の再設計実装後）
対象バージョン：v0.1.2（デスクトップアプリ／Blenderアドオン／Unityパッケージ／AEパネル共通表示。Blender 5.3対象、Unity 6.3 LTS対象）

---

## 1. 目的と設計原則

CG PRACTICAL LAB は、**完全初心者が Blender・Unity・After Effects を実操作で学べる教材システム**である。最終目的は、制作者本人の技術習得と、情報デザイン部への寄贈による後輩の学習資産化。

### 設計原則

1. **初心者ファースト（第一原則）**：「初心者に手厚く」を全ての判断基準にする。制作者本人が初心者であることを前提に、「初見で何をすればいいか見当がつく」ことを最優先する。
2. **実操作中心の判定**：読み物で終わらせず、実際にソフトを操作した結果を機械判定する（STATE / PROPERTY / STRUCTURE / VISUAL / CUSTOM バリデータ）。自動判定できないものは MANUAL（本人確認）として明示し、確認項目（チェックリスト）を提示する。
3. **1 Lesson = 8 Module + 1 Summary** を基本単位とする（レッスンにより増減あり）。
4. **流れが見えるUI**：「いまやること → 確認する → 次へ」の学習ループを常に画面上で示す。ボタンがスクロール先に消える構造を作らない。
5. **コンテンツと器の分離**：レッスンはJSONデータとしてコードから分離し、器（各ホストのUI・判定エンジン）と中身を独立に更新できる。
6. **旅程で検証する**：部品単位のテストに加え、「初見の学習者がセットアップから最初の数モジュールを通しで歩けるか」を検証対象にする。

---

## 2. システム構造

### 2.1 全体像

```
                        ┌─────────────────────────────────┐
                        │  デスクトップ統合アプリ (C#)      │
                        │  セットアップ実行・進捗ダッシュ   │
                        │  ボード・カリキュラム閲覧         │
                        └───────┬──────────┬──────────┬───┘
                     インストール │          │          │
                ┌───────────────▼┐ ┌───────▼──────┐ ┌─▼────────────────┐
                │ Blenderアドオン │ │ Unityパッケージ│ │ AEパネル (JSX)    │
                │ (Python)        │ │ (C# Editor)   │ │ (ExtendScript)   │
                └───────┬────────┘ └──────┬───────┘ └──────┬───────────┘
                        │                 │                │
              レッスンJSON（ホストごとに同梱）・進捗JSON（ホストごとに保存）
                        │                 │                │
                        └──────┬──────────┴────────────────┘
                               │ 進捗のエクスポート／インポート（マージ）
                        ┌──────▼───────┐
                        │  Hubアプリ    │  全体の進捗集計（分母888）
                        │  (Web・ローカル)│
                        └──────────────┘
```

### 2.2 各コンポーネントの役割

| コンポーネント | 実装 | 役割 |
|---|---|---|
| デスクトップ統合アプリ | C# WinForms（.NET 8、単一ファイル自己完結 win-x64、v0.1.2） | セットアップ（3ホストへの導入）、進捗ダッシュボード、カリキュラム閲覧、はじめに（使い方説明）。ダーク基調＋アクセントカラーのカード型UI。ペイロード不在時の専用ダイアログ（展開済みフォルダ選択で救済）付き |
| Blenderアドオン | Python（Blender 5.3対象） | Nパネル「PRACTICAL LAB」。レッスンJSONを読み、ガイド表示・判定・進捗保存・ビューポートバナー・操作先フォーカスを行う |
| Unityパッケージ | C# Editor拡張（Unity 6.3 LTS、UPMパッケージ `com.cg-practical-lab.unity`） | EditorWindow（Window > PRACTICAL LAB）。ガイド表示・判定・進捗保存・練習シーン管理 |
| AEパネル | ExtendScript 単一ファイル `CG_Practical_Lab.jsx`（ES3） | ScriptUIパネル。ガイド表示・判定・進捗保存・練習コンポ管理 |
| Hubアプリ | ゼロビルドのローカルWebアプリ | 3ホストの進捗を集計表示（分母888学習単位）。進捗のインポート／マージ（進んでいる方を優先） |

### 2.3 データの流れ

**レッスンJSON（コンテンツ）**
- ホストごとに同梱：Blender `blender_practical_lab/lessons/BL-xx.json`＋`catalog.json`／Unity `Lessons/UN-xx.json`／AE `Lessons/AE-xx.json`
- 正本は統合マスター（99 Lessons）。変換ツール（`tools/convert_*.py`）でホスト別JSONを生成し、Hub用データは `tools/build_hub_data.py` がレッスンJSONから生成する（`hub_app/data/curriculum.json/.js`）

**モジュール（学習単位）の構造**

| フィールド | 内容 |
|---|---|
| `id` / `lesson_id` / `title` | 例：BL-00-01 |
| `objective` | 目標（何ができるようになるか） |
| `explanation` | 解説（2〜4文） |
| `steps[]` | 手順。各手順は `instruction`（どこで・どのように・期待される結果）、`hint`、`location`（操作場所）、`focus`（操作先表示の対象、任意）、`expected_action`（自動検知用の期待アクション、任意） |
| `clear_conditions[]` | 達成条件。各条件は `type`（STATE/PROPERTY/STRUCTURE/VISUAL/CUSTOM/MANUAL）、`target`、`property`、`operator`、`value`、`description`（学習者向け文言）、`checklist`（本人確認の項目、任意） |
| `prerequisites` / `retry_policy` / `estimated_minutes` / `notes` | 前提、再試行方針、目安時間、注意事項 |

**進捗の保存場所と形式**

| ホスト | 保存場所 | 形式 |
|---|---|---|
| Blender | `Documents/CG_Practical_Lab/progress_blender.json`（v0.1.2以降。旧保存先＝Blender設定フォルダ配下からは自動移行） | Moduleごとの状態（未着手／進行中／Clear済み）と試行記録 |
| Unity | `Documents/CG_Practical_Lab/progress_unity.json`（v0.1.2以降。旧保存先＝プロジェクト内 `Library/CgPracticalLab/progress.json` からは自動移行） | 同上 |
| AE | `Documents/CG_Practical_Lab/progress.json` | ネスト形式（旧フラット形式は自動移行） |
| Hub | 各ホストの進捗をインポートしてマージ | より進んでいる状態を優先 |

- v0.1.2で3ホストとも保存先を `Documents/CG_Practical_Lab/` に統一した（UnityはLibrary削除で進捗が消える問題、Blenderはバージョン別設定フォルダで更新時に進捗が消えたように見える問題への対処）。ファイル名でホストが分かる形にし、デスクトップアプリのダッシュボードも新保存先を読む（旧保存先は互換読み込み）
- 全ホスト共通で `schema_version` 付与、保存時の世代バックアップ（Unity/Blenderは直近3世代、AEは直近1世代）、破損時の自動復旧（壊れたファイルは `.corrupt` 等へ退避し、復旧した旨を表示）を持つ。旧形式（schema_version無し・AE旧フラット形式）も読める

**判定エンジン**
- 学習者が「確認する」を押すと、そのモジュールの `clear_conditions` を順に評価する
- STATE：シーン内のオブジェクト数等の状態／PROPERTY：プロパティ値の比較／STRUCTURE：構造（階層・構成）／VISUAL：見た目判定（自動化できない場合はMANUALへ降格）／CUSTOM：ホスト固有のカスタム判定（例：Blenderの `selection_history_includes`＝実際に選択した履歴、`check_button_pressed`）／MANUAL：本人確認（チェックリスト提示→「手動で完了にする」）
- 条件ごとの結果は［合格］［未達成］［要確認］［未確認］のマーカーで表示される
- **判定の名前非依存化（Blender、v0.1.2）**：日本語UI＋「新規データ」翻訳ONではオブジェクト名が「立方体」等になり、名前一致の判定が落ちる。識別基盤 `core/identity.py` が「型→メッシュ形状フィンガープリント（頂点数・面数）→教材タグ（`pl_tag`）→日英エイリアス（補助）→唯一候補→序数」で対象を特定し、判定・自動検知・フォーカス誘導のすべてが名前非依存になった（学習者が自分で付ける名前の検査のみ名前照合を維持）。起動時にUI言語・翻訳設定を検出し、ガイド上部に案内を表示する。入口レッスン（BL-00〜05／UN-00〜06／AE-00〜05）の手順文にはメニュー・操作名の日英併記を入れた

**操作先フォーカス表示**
- 手順に `focus` が解決できる場合、「操作先を表示」ボタンが出る
- Blender：対象オブジェクトの選択＋フレーミング、プロパティタブ切替（Blender APIの制約上、他エディタのUI要素自体のハイライトは不可。タブ切替＋バナー＋場所表示で代替）
- Unity：Selection＋Ping＋SceneViewのフレーミング
- AE：コンポをビューアで開く／レイヤー選択

**手順の自動検知（2026-12-06再設計で追加）**
- 手順データの `expected_action` を使い、手順完了を自動で✓表示して次の手順を強調する。最終判定（Clear）は従来通り「確認する」のバリデータで取る
- 検知は「手順が現在手順になった時点の状態（baseline）」と現在状態の差分で判定し、未達成→達成の遷移でのみ自動進行する。最初から満たされている手順は自動では進まず「すでにできている状態です」と示して手動進行させる（手応えの確保）
- Blender：`bpy.app.timers` 0.3秒ポーリングでスナップショット比較（選択・モード・オブジェクト追加削除・Transform・保存等）。検知ロジックはbpy非依存の純粋関数（`core/detection.py`）で単体テスト可能。検知率458/1184手順（38.7%。残りは観察・確認系が中心で手動ページングで進める）
- Unity：`Selection.selectionChanged` / `hierarchyChanged` / `projectChanged` で再描画し評価（focus対象の選択・出現、再生/停止、保存、作成・削除、ウィンドウフォーカス等）
- AE：ExtendScriptに選択変更イベントが無くタイマー監視も不安定なため常時監視はせず、パネル操作のたびに現在状態を評価する方式（layer/compの存在・選択、保存、練習コンポの検知）

**練習環境の分離**
- Blender：`PL_Practice_<Lesson ID>` コレクション等で練習用オブジェクトを分離
- Unity：`PL_Practice/<Lesson ID>` シーン
- AE：`PL_AE-XX` 練習コンポ（`PL_Practice` フォルダ）

---

## 3. セットアップの流れ

入口はデスクトップ統合アプリの「セットアップを実行」。リリース一式（zipを展開したフォルダ）の中から起動する（exeは兄弟フォルダのペイロードを解決するため、単体では動かない）。ペイロードが見つからない場合は専用ダイアログで「zipを展開してから起動してください」と案内し、展開済みフォルダを選んで救済できる（選んだフォルダは設定に保存され次回も使われる）。未署名exeのためSmartScreen警告が出る場合の対処手順は `00_はじめに.md` に記載。対応OS：Windowsは統合アプリが正規ルート、Macは統合アプリ非対応で `macos_setup.command`＋ブラウザ版Hubで代替（3ホストの教材自体は両OS対応。Mac実機の通し検証は未実施）。

### 3.1 Blender
1. Blenderのインストールを検出（例：`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`）
2. アドオンをヘッドレスでインストール＋有効化（`CPL_INSTALL_OK` を確認）
3. 完了後：Blenderを開き、3D Viewportで Nキー → サイドバー「PRACTICAL LAB」タブ

### 3.2 After Effects
1. AEの ScriptUI Panels フォルダを検出
2. 管理者権限でパネル（jsx＋Lessons）をコピー（UACで「はい」。キャンセルしても他ホストは続行可能）
3. 完了後：AEを（再）起動し、「ウィンドウ」メニューから「CG_Practical_Lab.jsx」を開く
4. 前提設定：進捗保存には「スクリプトによるファイルへの書き込みとネットワークへのアクセスを許可」が必要。パネル起動時に試行書き込みで実際に検査し、OFFの場合は設定手順をパネル内に表示する（学習は続けられるが保存できない旨を明示）。管理者権限が無い環境では「ファイル＞スクリプト＞スクリプトファイルを実行」から `CG_Practical_Lab.jsx`（または `CG_Practical_Lab_Launcher.jsx`）を直接実行してパレットとして開ける（ドッキング不可）

### 3.3 Unity
1. 学習者がUnityプロジェクトを選択
2. 事前チェック：パスに `\OneDrive\` を含む場合は警告＋対処案内を表示して続行。Unity起動中（`Temp/UnityLockfile` 検出）の場合は「Unity Editorを閉じてから再実行」と案内してスキップ
3. パッケージを**ステージング＋入れ替え方式**でコピー：別名フォルダへ完全コピー→旧フォルダをリネーム退避→本名へ入れ替え→退避分はベストエフォート削除。読み取り専用属性の解除と3回までのリトライ付き
4. 完了後：Unity Editorでプロジェクトを開き、「Window > PRACTICAL LAB」

### 3.4 失敗時の対処
- エラーは学習者向け日本語＋次の一手で表示される（生の英語例外はログの「詳細」行にのみ残る）
- Unityで失敗する場合：Unityを閉じる／OneDrive同期を一時停止する／プロジェクトをOneDrive外（例：`C:\UnityProjects\`）へ移す（恒久的推奨）
- 手動導入手順はリリース内の `00_はじめに.md` に記載（Blender／AE／Unityそれぞれ）

---

## 4. 学習の流れ（ジャーニー）

1. **スタート画面（初回のみ）**：進捗が無い初回は、各ホストのガイドにスタート画面が出る（これは何か／進め方3ステップ／開始ボタン）。モジュールはボタンで開始し、開いただけで「進行中」にはならない
2. **モジュール開始**：パネル最上部の「いまやること」カードに現在の手順1件が表示される（場所タグ、ヒント、見分け方つき）
3. **手順をやる**：操作すると自動検知で✓が付き、次の手順が強調される（検知できない手順は「次の手順へ」で手動進行）
4. **確認する**：大きな「確認する」ボタンで判定。達成条件チェックリストに［合格］［未達成］［要確認］が表示され、未達成には次の一手が案内される
5. **本人確認**：MANUAL条件が残る場合はチェックリストで自分の目で確認し、「手動で完了にする」
6. **次へ**：「次のModuleへ」で進む。Lesson最終ModuleのClear後は「次のLessonへ」が提示される（Unity）
7. **全体像**：デスクトップアプリのダッシュボードとHubアプリで全体進捗（888学習単位）を確認できる
8. **詰まったときの救済（v0.1.2）**：各ホストのガイドに「初期状態に戻す」ボタンがあり、現在のModuleの練習環境（Blender：練習コレクション／Unity：練習シーン／AE：練習コンポ）だけを再構築できる。進捗（Clear・試行回数）は消えず、練習環境外の学習者のデータには触らない

最初のモジュール BL-00-01「教材の使い方と3DCGの基本」は、このループ自体を学ぶモジュールになっている（ガイド確認→Cube/Camera/Lightを実際に選択→「確認する」を押す→結果を読む、の6手順。条件は存在チェックではなく選択検知）。

---

## 5. コンテンツ全容

### 5.1 内訳

| 領域 | Lessons | 番号付きModule | Summary | 合計Module |
|---|---|---|---|---|
| Blender | 33（BL-00〜32） | 285 | 33 | 318 |
| Unity | 37（UN-00〜36） | 280 | 37 | 327（補充EX 10件含む） |
| After Effects | 29（AE-00〜28） | 224 | 29 | 253 |
| **合計** | **99** | **789** | **99** | **898** |

学習単位数：番号付き789＋Summary 99＝**888学習単位**（Hubアプリの分母）。Unityの補充EX演習10件は番号なしの追加演習。

**自動判定率（2026-12-06実測、v0.1.2時点）**：最終判定（clear_conditions）のうち、機械が自動判定できる条件（MANUAL以外）の割合。

| ホスト | 条件ベース | Moduleベース（自動条件を1つでも持つModule） | 条件種別の内訳 |
|---|---|---|---|
| Blender | 39/343（11.4%） | 24/318（7.5%） | MANUAL 304／STATE 12／VISUAL 10／CUSTOM 8／PROPERTY 5／STRUCTURE 4 |
| Unity | 55/367（15.0%） | 41/327（12.5%） | MANUAL 312／STRUCTURE 24／PROPERTY 17／VISUAL 11／STATE 3 |
| AE | 131/281（46.6%） | 121/253（47.8%） | MANUAL 150／VISUAL 100／STATE 22／STRUCTURE 8／PROPERTY 1 |

BlenderはBL-00・BL-01に自動条件が集中し、BL-02以降はほぼMANUAL単独（自己申告でClearできる）。「実操作の機械判定」という設計原則に対する達成度はまだ低く、UV・ウェイト・レンダー結果など数値化できる条件への置き換えが今後の課題（§7）。手順の自動検知率（Blender 458/1184手順＝38.7%）とは別の指標。

### 5.2 代表レッスンの概要

- **BL-00 Blender導入・初期設定**：BL-00-01で教材の使い方と3DCGの基本（シーン／オブジェクト／カメラ／ライト）を学ぶ入口
- **BL-10〜12 基本モデリング〜Sculpting**：モデリングの基礎からキャラクターモデリング、スカルプトまで
- **BL-20〜27 Rigging〜アニメーション**：リギング、スキニング、IK/FK、アニメーション原則、Idle/Walk/Runまで
- **BL-30〜31 FBX Export・Unity連携**：BlenderからUnityへの橋渡し
- **UN-12〜17 C#基礎〜MonoBehaviour**：プログラミング未経験からUnityの実行構造まで段階統合
- **UN-21〜22 Physics・Collision**：物理演算と当たり判定
- **UN-36 最終制作・統合実習**：Unity編の総仕上げ
- **AE-07〜08 Keyframe・Graph Editor**：アニメーションの核
- **AE-19〜23 Compositing〜3D Text**：合成と3D表現
- **AE-28 最終映像制作**：AE編の総仕上げ

### 5.3 レッスン一覧

**Blender（33 Lessons）**

| ID | タイトル |
|---|---|
| BL-00 | Blender導入・初期設定 |
| BL-01 | インターフェースと画面構成 |
| BL-02 | 3D Viewportと空間認識 |
| BL-03 | プロジェクト・ファイル管理 |
| BL-04 | オブジェクト管理 |
| BL-05 | Transform |
| BL-06 | Mesh・Edit Mode基礎 |
| BL-07 | Mesh編集ツール |
| BL-08 | Modifier |
| BL-09 | トポロジーとメッシュ構造 |
| BL-10 | 基本モデリング |
| BL-11 | キャラクターモデリング |
| BL-12 | Sculpting |
| BL-13 | UV展開基礎 |
| BL-14 | UV展開応用 |
| BL-15 | Material基礎 |
| BL-16 | Texture・Shader Node |
| BL-17 | Lighting |
| BL-18 | Camera・Rendering |
| BL-19 | Compositor・画像仕上げ |
| BL-20 | Rigging基礎 |
| BL-21 | Skinning・Weight Paint |
| BL-22 | Constraint・IK・FK |
| BL-23 | Animation基礎 |
| BL-24 | Dope Sheet・Graph Editor |
| BL-25 | アニメーション原則・ポージング |
| BL-26 | Idle・Walk・Run |
| BL-27 | アニメーションの調整・応用 |
| BL-28 | Geometry Nodes基礎 |
| BL-29 | Geometry Nodes応用 |
| BL-30 | FBX Export |
| BL-31 | Unity連携 |
| BL-32 | アセット制作・管理 |

**Unity（37 Lessons）**

| ID | タイトル |
|---|---|
| UN-00 | Unityとは・開発環境 |
| UN-01 | Unity Editor基礎 |
| UN-02 | Project・Asset管理 |
| UN-03 | Scene・GameObject |
| UN-04 | Transform・Hierarchy |
| UN-05 | Componentの仕組み |
| UN-06 | Prefab |
| UN-07 | 3DモデルのImport |
| UN-08 | Material・Shader基礎 |
| UN-09 | Camera |
| UN-10 | Lighting |
| UN-11 | Render Pipeline・Shader Graph |
| UN-12 | C#開発環境 |
| UN-13 | C#変数・データ型・演算子 |
| UN-14 | C#制御構造・メソッド |
| UN-15 | C#配列・クラス・オブジェクト指向 |
| UN-16 | MonoBehaviourとUnityの実行構造 |
| UN-17 | GameObject・Componentの制御 |
| UN-18 | Input System |
| UN-19 | Character Controller |
| UN-20 | Camera Follow |
| UN-21 | Physics基礎 |
| UN-22 | Collision・Trigger |
| UN-23 | Animation Clip |
| UN-24 | Animator Controller |
| UN-25 | Blend Tree |
| UN-26 | Raycast |
| UN-27 | UI・Event System |
| UN-28 | Script間連携・状態管理 |
| UN-29 | Audio |
| UN-30 | 2D制作基礎 |
| UN-31 | 2D Physics・操作 |
| UN-32 | 2D Animation・Tilemap |
| UN-33 | Level Design・空間設計 |
| UN-34 | Debug・Testing・Optimization |
| UN-35 | Build・配布 |
| UN-36 | 最終制作・統合実習 |

**After Effects（29 Lessons）**

| ID | タイトル |
|---|---|
| AE-00 | After Effects導入 |
| AE-01 | インターフェース・画面構成 |
| AE-02 | 素材の読み込み・管理 |
| AE-03 | Composition |
| AE-04 | Layer・Timeline |
| AE-05 | Transform |
| AE-06 | 映像時間・編集基礎 |
| AE-07 | Keyframeアニメーション |
| AE-08 | Interpolation・Graph Editor |
| AE-09 | Text Animation |
| AE-10 | Shape Layer |
| AE-11 | Mask |
| AE-12 | Track Matte |
| AE-13 | Pre-compose・Parenting |
| AE-14 | Effects & Presets |
| AE-15 | Color Correction |
| AE-16 | Glow・光演出 |
| AE-17 | Tracking |
| AE-18 | Stabilization・3D Camera Tracking |
| AE-19 | Compositing |
| AE-20 | 3D Layer |
| AE-21 | Camera |
| AE-22 | Light・Shadow |
| AE-23 | 3D Text・Extrusion |
| AE-24 | Audio・映像同期 |
| AE-25 | Expressions基礎 |
| AE-26 | Motion Graphics・映像構成 |
| AE-27 | Render・Export |
| AE-28 | 最終映像制作 |

---

## 6. ファイル構成と更新・リリース手順

### 6.1 リポジトリ／作業フォルダ構成（`files/` 配下）

```
files/
├─ blender_practical_lab/        Blenderアドオン（core/ ui/ validators/ operators/ lessons/ tests/）
├─ unity_practical_lab/
│  └─ com.cg-practical-lab.unity/  Unityパッケージ（Editor/ Lessons/ package.json）
├─ aftereffects_practical_lab/
│  ├─ panel/                      AEパネル（CG_Practical_Lab.jsx＋Lessons/）
│  └─ tests/                      Nodeテスト
├─ desktop_app/                  デスクトップ統合アプリ（Core/ Ui/ Tests/、publish/にexe）
├─ hub_app/                      Hubアプリ（index.html app.js style.css data/ tests/）
├─ tools/                        変換・生成ツール（convert_*.py、build_hub_data.py）
├─ setup/                        セットアップ関連（SETUP.md、実機検証チェックリスト）
├─ release/CG_PRACTICAL_LAB_v0.1.2/  リリース配置（下記）
└─ CG_PRACTICAL_LAB_Master_Final_v3_reissue.docx  統合マスター（コンテンツ正本）
```

Unityスタブコンパイル用ハーネスは `../hidden_files/unity_stub/`（作業用、配布物ではない）。

### 6.2 リリース配置（v0.1）

```
release/CG_PRACTICAL_LAB_v0.1.2/
├─ 00_はじめに.md        入口ドキュメント（手動導入手順含む）
├─ 01_Blender/           アドオン一式
├─ 02_Unity/             Unityパッケージ
├─ 03_AfterEffects/      AEパネル一式
├─ 04_Hub/               Hubアプリ
├─ 05_DesktopApp/        CGPracticalLab.exe
└─ installers/           macOS／Windows用インストーラ（フォールバック）
```

### 6.3 ビルド方法

| 対象 | 方法 |
|---|---|
| デスクトップアプリ | `dotnet publish`（単一ファイル自己完結 win-x64）。出力は `desktop_app/publish/` とリリース配置 `05_DesktopApp/` の両方へ置く |
| Blenderアドオン | ソースフォルダをzip化（インストーラはzip欠落時にソースから自己修復ビルドする）。GitHub経由の取得はソースのみのためこの仕様 |
| Unityパッケージ | フォルダコピー（UPMローカルパッケージとして `Packages/` へ配置） |
| AEパネル | jsx＋Lessonsのコピー |
| Hubデータ | `tools/build_hub_data.py` でレッスンJSONから再生成 |

### 6.4 Drive／GitHubの役割分担

- **GitHub**（リポジトリ `-cg-practical-lab`、Private）：ソース／テキストのみ。バイナリ（docx／zip／exe）は置かない
- **Google Drive**（フォルダ `01_CG・映像`）：リリースzip（`CG_PRACTICAL_LAB_v0.1.2_リリース一式.zip`）、単体exe、統合マスターdocx等のバイナリ配布物
- 更新手順：本体（`files/` 配下の各ホスト正本）を修正→テスト→リリース配置へ同期→zip再作成→Driveへ再アップロード→GitHubへスナップショットpush（大きなツリーは対象パスを絞ってpushする。リクエストサイズ上限があるため）

### 6.5 テスト（2026-12-06 v0.1.2時点）

| 対象 | テスト | 結果 |
|---|---|---|
| Blenderアドオン | `blender_practical_lab/tests/run_tests.py`（v0.1.1時点202件＋v0.1.2新規109件） | **311件 全合格**（日本語オブジェクト名での判定合格、言語検出、リセット、進捗移行、空マテリアルスロット非計数を含む） |
| Unity | スタブコンパイル（hidden_files/unity_stub、.NET SDK 8.0.404）＋保存ロジック実行ハーネス（実ファイル操作） | **0エラー／0警告**、保存ロジック**41チェック全通過**（移行・世代回転・破損復旧） |
| AEパネル | Nodeテスト（v0.1.1時点79件＋v0.1.2新規49件） | **128件 全合格**（設定検査、保存失敗検出、起動統合、バックアップ復旧を含む） |
| デスクトップアプリ | `desktop_app/Tests` | **109件 全合格**。ビルド0エラー/0ワーニング（v0.1.2、71,785,265バイト） |
| Hubアプリ | スモークテスト | **9件 全合格** |
| 解答リプレイ検証（Blender） | `blender_practical_lab/tests/replay/`（`python3 tests/replay/run_replay.py`） | **カバー307/318件（96.5%）**。Tier1（自動条件の適用前FAIL→適用後PASS）15/15件、Tier2（解答実行＋到達状態assert）292/303件。カバー不可11件はUnity連携が本質のBL-31等。検証で見つかった手順文の事実誤り7件（軸指定の誤り、前処理の欠落、誤った確認項目等）と同種の追加1件、条件の弱さ2件（空マテリアルスロットの誤計数、Armature関連付け未確認）はv0.1.2で修正済み。「適用前から合格してしまう」条件9件はv0.1.2で条件強化して解消（遷移条件 observed_transition＝「切り替えて戻す」操作の観測履歴で判定、BL-00-03は選択履歴条件へ変更）。残る1件（BL-00-02 バージョン条件）は「アドオンが動いている時点でインストール済みが証明される」意図的なものとして登録 |

テスト件数は「器」の検証であり、コンテンツ（手順どおり操作して通るか）の検証は解答リプレイ検証と実機デモプレイが担う。

---

## 7. 既知の制限と今後の課題

### 既知の制限
- **実機未検証項目**：Blender 5.3実機でのパネル描画・確認ダイアログ・タイマー監視の実挙動・プリミティブ形状フィンガープリントの実数値（ずれてもエイリアス／唯一候補フォールバックで判定は通る設計）。Unity 6.3実機でのカードレイアウト・自動検知・進捗移行のお知らせ表示・ModuleリセットのUndo実挙動。AE実機での書き込み許可オフ時の警告表示・「環境設定を開く」ボタン（コマンドID 3131）・直接実行／ランチャー起動・練習コンポ再構築。デスクトップアプリのWinForms実描画と、exe単体コピー起動→ペイロード不在ダイアログ→フォルダ選択救済の実機確認。Mac実機の通し検証は未実施
- **自動判定率の低さ**：§5.1の実測どおり、BlenderはModuleの92.5%がMANUAL単独（自己申告でClear可能）。機械判定の網羅はまだ薄い
- **自動検知の範囲**：Blenderの検知率は458/1184手順（38.7%）。残りは観察・確認系が中心で手動進行になる。Module途中でオブジェクトをリネームするとTransform系の自動検知が取りこぼす場合がある（最終判定には影響しない）
- **AEの自動検知**：ExtendScriptの制約により常時監視はせず、パネル操作時の評価方式。AE-06以降のレッスンの日英併記は未対応（入口AE-00〜05のみ）
- **Blender APIの制約**：他エディタのUI要素自体をハイライトできない（タブ切替＋バナー＋場所表示で代替）
- **Unity進捗の共有**：保存先がDocuments配下のため、複数プロジェクトでパッケージを使うと進捗は共有される（Library削除で消えないための意図した仕様）
- **UPMパッケージのバージョン**：`package.json` は1.0.0のままで、製品バージョン表示（v0.1.2）とは別体系

### 今後の課題
1. **デモプレイ第3回（旅程テスト）**：本人（Blender）と友人（Unity/AE）がテスターシート（`files/demo-play-tester-sheet.md`）で「セットアップ→最初の数モジュール」を通し、詰まりを記録する
2. **自動判定率の引き上げ**：UV（島の重なり・使用率）、ウェイト（正規化・影響ボーン数）、キーフレーム数、レンダー結果の画像統計など、数値化できる条件への置き換えを自動判定率の低いLessonから進める
3. **解答リプレイ検証の拡大**：BL-06以降へのカバー拡大と、不整合が見つかったModuleの手順・条件の是正
4. **リリース自動化**：ビルド→同期→zipを1本のスクリプトにし、手作業ドリフトをなくす
5. **情報デザイン部への寄贈**：デモプレイ完了後、保守者向けドキュメントとライセンス整理を含めて寄贈手続き

---

## 付記：変更履歴（要約）

- 2026-12-05：99 Lessons統合マスター確定、3ホスト＋Hub＋デスクトップアプリ仮完成（v0.1）。デモプレイ第1回フィードバック対応（ガイド文の充実、操作先表示、バナー追加）
- 2026-12-06：デモプレイ第2回フィードバック対応の再設計。セットアップ堅牢化（ステージング方式）、3ホスト共通のガイドUI再設計（いまやることカード、チェックリスト常時表示、折りたたみ）、手順自動検知、初回スタート画面、BL-00-01の使い方モジュール化、デスクトップアプリUI磨き（v0.1.1）
- 2026-12-06：外部レビュー（全容ドキュメントに対する厳格レビュー）対応のv0.1.2。進捗保存先を3ホストともDocuments/CG_Practical_Labへ統一（自動移行・世代バックアップ・破損復旧）、AE書き込み許可設定の検査と非管理者起動、ペイロード不在ダイアログ、Blender判定の名前非依存化とUI言語検出、入口レッスンの日英併記、Module単位の初期状態リセット、解答リプレイ検証ハーネス導入、テスターシート作成。自動判定率の実測値を§5.1に掲載
