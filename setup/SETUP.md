# CG PRACTICAL LAB セットアップガイド

新しい PC に CG PRACTICAL LAB を導入するための統合手順です。
学習者の環境にネット接続・AI・API は不要で、進捗はすべて
PC 内のローカル JSON に保存されます。

## 一番かんたんな導入（推奨）

**リリースフォルダ `release/CG_PRACTICAL_LAB_v0.1/` を使ってください。**
入口はその中の **`00_はじめに.md`** です。

- **Windows（正規ルート）**: `05_DesktopApp/CGPracticalLab.exe` を
  ダブルクリックして、アプリの「セットアップ」タブで
  「セットアップを実行」を押す。デスクトップアプリは
  セットアップ・進捗ダッシュボード・カリキュラム閲覧を1つに
  統合したもので、進捗確認にブラウザは不要です。
  初回は SmartScreen（「Windows によって PC が保護されました」）が
  出ることがあります。「詳細情報」→「実行」で起動してください。
  AE コピーに必要な管理者権限は、その手順のときだけ自動で
  昇格を試みます（断った場合は AE だけスキップ）。
- **macOS**: `installers/macos_setup.command` をダブルクリック
- **Windows（予備）**: `installers/windows_setup.bat` をダブルクリック
  （本体は `windows_setup.ps1`。After Effects のコピーに必要な
  管理者権限は、途中で出る「ユーザー アカウント制御」で「はい」を
  押せば自動で昇格します。断った場合は AE だけスキップされ、
  他はそのまま完了します）

セットアップ（デスクトップアプリ／スクリプト）が、入っている
ホストアプリを自動で見つけて次をすべて行います
（入っていないソフトは自動でスキップ、
再実行すると上書き更新されるので何度実行しても安全です）。

| 対象 | セットアップがやること |
|---|---|
| Blender | アドオンのインストール＋有効化＋設定保存 |
| After Effects | `Scripts/ScriptUI Panels` へパネルと Lessons をコピー（macOS は sudo、Windows は管理者権限が必要） |
| Unity | プロジェクトをフォルダ選択ダイアログで選ぶと `Packages/` へパッケージをコピー |
| 統合アプリ | 書類フォルダの `CG_Practical_LAB_Hub` へコピーし、最後にブラウザで開く（スクリプト版の場合。デスクトップアプリは内蔵ダッシュボードで代替） |

以下（第1節〜）は、スクリプトが使えない場合の **手動導入の
フォールバック手順** です。内容は同じ状態になります。

## 1. 必要なソフトウェア

| ソフト | バージョン | 備考 |
|---|---|---|
| Blender | **4.5 LTS** | Blender 編の対象バージョン（開発想定）。作者の実機は **5.3** で、導入を確認中（導入経路は 4.x / 5.x 共通の `bpy.ops.preferences.addon_install` を使用。拡張機能システムには移行しない） |
| Unity | **6.3 LTS** | Unity 編の対象バージョン（確定：2026-12-05 本人決定） |
| After Effects | **2024 / 2025** | ExtendScript / ScriptUI の範囲で実装 |
| Web ブラウザ | 現在の主要ブラウザ | 統合アプリ（hub_app）用。file:// で動作 |

### Unity のバージョンについて（確定済み）

- 対象バージョン: **Unity 6.3 LTS**（確定：2026-12-05 本人決定。
  カリキュラム文書＝統合マスター最終版 v3 の基準に一致）
- パッケージ（`com.cg-practical-lab.unity`）の互換設定も **Unity 6.3**
  （`package.json` の `"unity": "6000.3"`）
- コードは Unity 6.3 / 2022.3 の両方で使える API のみに限定してあるが、
  導入・実機検証（`setup/REAL_MACHINE_CHECKLIST.md`）は 6.3 LTS で
  行ってください。

## 2. 導入の順番

1. ホストアプリ本体（Blender → Unity → After Effects の順は任意）
2. 各ホストへのコンポーネント導入（第3節）
3. 統合アプリ（hub_app）は最後。ブラウザで開くだけで、
   進捗ファイルが無くても閲覧機能は動作します

## 3. コンポーネントの導入手順

### 3.1 Blender 編（アドオン）

1. 製品フォルダの `blender_practical_lab/` を ZIP に圧縮する
   （フォルダごと圧縮でよい）。
2. Blender を起動し、**Edit > Preferences > Add-ons** を開く。
3. 「Install…」から ZIP を選び、「CG PRACTICAL LAB」に
   チェックを入れて有効化する。
4. 3D Viewport で **N キー**を押し、サイドバーの
   **「PRACTICAL LAB」** タブを開く。

- 進捗ファイル: Blender のユーザーフォルダ内
  `cg_practical_lab/progress.json`
  - Windows: `%APPDATA%\Blender Foundation\Blender\4.5\config\cg_practical_lab\progress.json`
  - macOS: `~/Library/Application Support/Blender/4.5/config/cg_practical_lab/progress.json`

### 3.2 Unity 編（Editor 拡張）

方法 A（フォルダコピー）:

1. `unity_practical_lab/com.cg-practical-lab.unity/` フォルダを、
   学習用プロジェクトの `Packages/` フォルダの中にコピーする。

方法 B（ローカルパス追加）:

1. Unity Editor で **Window > Package Manager** を開く。
2. 左上の「+」から「Add package from disk...」を選び、
   `com.cg-practical-lab.unity/package.json` を指定する。

取り込み後、メニュー **Window > PRACTICAL LAB** からウィンドウを開く。

- 進捗ファイル: `Documents/CG_Practical_Lab/progress_unity.json`
  （v0.1.2 以降。プロジェクトの Library を消しても進捗は残ります。
  旧保存先のプロジェクト内 `Library/CgPracticalLab/progress.json` に
  進捗が残っている場合は、Unity を開いたときに自動で移行されます）

### 3.3 After Effects 編（ScriptUI パネル）

1. `aftereffects_practical_lab/panel/` の中身
   （`CG_Practical_Lab.jsx` と `Lessons/` フォルダ）を、
   After Effects の **Scripts/ScriptUI Panels** フォルダへコピーする。
   - Windows: `C:\Program Files\Adobe\Adobe After Effects 2025\Support Files\Scripts\ScriptUI Panels\`
     （2024 の場合は `Adobe After Effects 2024` フォルダ）
   - macOS: `/Applications/Adobe After Effects 2025/Scripts/ScriptUI Panels/`
2. After Effects を再起動する。
3. **ウィンドウ** メニューから「CG_Practical_Lab.jsx」を開く
   （ドッキング可能）。

> `CG_Practical_Lab.jsx` は UTF-8（BOM付き）です。エディタで
> 保存し直す場合は文字コードを UTF-8 のままにしてください。

- 進捗ファイル: `Documents/CG_Practical_Lab/progress.json`
  - Windows: `%USERPROFILE%\Documents\CG_Practical_Lab\progress.json`
  - macOS: `~/Documents/CG_Practical_Lab/progress.json`
- 旧バージョンのフラット形式で書かれた progress.json が残って
  いても、起動時にネスト形式へ自動移行します（記録は保持）。

### 3.4 統合アプリ（hub_app）

1. `hub_app/index.html` をブラウザで開く（ダブルクリックでよい）。
2. 「進捗を取り込む」で各ホストの進捗ファイル（Unity は
   `progress_unity.json`）を選ぶ
   （まとめてドラッグ＆ドロップでも可。領域は自動判定される）。
3. 統合した進捗はブラウザの localStorage に保存され、次回も残る。
   「統合した進捗を JSON で書き出す」で持ち運びもできる。

## 4. 製品フォルダマップ

### 4.1 配布物（このリポジトリ／フォルダ）の構成

```
files/
├── README.md                        製品概要
├── docs/ROADMAP.md                  開発ロードマップ
├── setup/
│   ├── SETUP.md                     本書
│   └── REAL_MACHINE_CHECKLIST.md    実機検証チェックリスト
├── blender_practical_lab/           Blender アドオン（ZIP 化して導入）
│   ├── lessons/                     Blender 編カリキュラム（BL-00〜32）
│   └── tests/                       スタブ検証（Blender 不要）
├── unity_practical_lab/
│   ├── com.cg-practical-lab.unity/  Unity パッケージ（Packages/ へ導入）
│   │   └── Lessons/                 Unity 編カリキュラム（UN-00〜36）
│   └── tests/                       機械的整合性チェック
├── aftereffects_practical_lab/
│   ├── panel/                       AE パネル（ScriptUI Panels へ導入）
│   │   ├── CG_Practical_Lab.jsx
│   │   └── Lessons/                 AE 編カリキュラム（AE-00〜28）
│   └── tests/                       Node.js 検証ハーネス
├── hub_app/                         統合アプリ（index.html を開く）
│   ├── data/                        カリキュラム統合データ（自動生成）
│   └── tests/                       Node.js スモークテスト
└── tools/                           カリキュラム変換・データ生成ツール
```

### 4.2 学習者の PC 上での配置

| 製品要素 | 配置先 |
|---|---|
| Blender アドオン | Blender のアドオンフォルダ（Install で自動配置） |
| Blender 進捗 | Blender ユーザーフォルダ内 `cg_practical_lab/progress.json` |
| Unity パッケージ | 学習用プロジェクトの `Packages/com.cg-practical-lab.unity/` |
| Unity 進捗 | `Documents/CG_Practical_Lab/progress_unity.json`（旧保存先はプロジェクト内 `Library/CgPracticalLab/progress.json`） |
| AE パネル + Lessons | AE の `Scripts/ScriptUI Panels/` |
| AE 進捗 | `Documents/CG_Practical_Lab/progress.json` |
| 統合アプリ | 任意の場所（`hub_app/index.html` をブラウザで開く） |

## 5. 初回スモークチェック

導入直後に、次を順に確認してください（所要 10 分程度）。

- [ ] **Blender**: N パネルに「PRACTICAL LAB」タブが出る
- [ ] **Blender**: BL-00-01 を開き、手順を進めて「手動で完了にする」
      で Clear できる
- [ ] **Blender**: `cg_practical_lab/progress.json` が作成され、
      BL-00-01 が `CLEARED` で記録されている
- [ ] **Unity**: Window > PRACTICAL LAB が開き、Lesson 一覧
      （37 件）が表示される
- [ ] **Unity**: UN-00-01 を Clear できる
- [ ] **Unity**: ドキュメント内 `CG_Practical_Lab/progress_unity.json`
      が作成されている
- [ ] **After Effects**: ウィンドウ メニューからパネルが開き、
      Lesson 一覧（29 件）が表示される
- [ ] **After Effects**: AE-00-01 を Clear できる
- [ ] **After Effects**: `Documents/CG_Practical_Lab/progress.json`
      が作成され、ネスト形式（`lessons` キー）で記録されている
- [ ] **統合アプリ**: 3 つの進捗ファイルを取り込むと、
      ダッシュボードに 3 領域ぶんの Clear が反映される

実機ならではの詳細確認項目は `REAL_MACHINE_CHECKLIST.md` に
まとめています。
