# 実機検証チェックリスト

作成環境には Blender / Unity / After Effects 本体が無いため、
以下の項目は実機でのみ確認できます。仮完成（フェーズ6）時点の
未検証事項を、デモプレイ（フェーズ7）の前に潰すためのリストです。
基本の導入確認は `setup/SETUP.md` の「初回スモークチェック」を
先に済ませてください。

## インストーラー（最初に実施）

- [ ] **【最優先】macOS 実機（作者の iMac）で
      `release/CG_PRACTICAL_LAB_v0.1/installers/macos_setup.command`
      をダブルクリック実行**し、4ステップ（Blender / After Effects /
      Unity / 統合アプリ）がすべて完了すること
      （作成環境は Linux のため、スタブ Blender と偽アプリ配置での
      ドライランまでしか検証できていない。実アプリ検出・sudo コピー・
      osascript のフォルダ選択・`open` の実挙動は未検証）
- [ ] 初回実行時の Gatekeeper 挙動（右クリック→「開く」が必要か）を
      確認し、必要なら `00_はじめに.md` の案内どおりで開けること
- [ ] Windows 実機で `windows_setup.bat` をダブルクリック実行し、
      4ステップが完了すること（作成環境では PowerShell の構文検証と
      ロジックのスモークテストまで実施済み。以下は実機でのみ確認可能）
  - [ ] UAC 昇格: 非管理者で起動 →「ユーザー アカウント制御」で
        「はい」→ 管理者で再起動して全ステップが進むこと。
        「いいえ」の場合は AE だけが「管理者権限が必要です」と
        表示されてスキップされ、他が完了すること
  - [ ] Blender 検出: `%ProgramFiles%\Blender Foundation\Blender *`
        から blender.exe が見つかり、アドオン導入まで進むこと
  - [ ] AE コピー: `Adobe After Effects *\Support Files\Scripts\
        ScriptUI Panels` へ jsx と Lessons がコピーされること
  - [ ] Unity フォルダ選択ダイアログが表示され、選んだプロジェクトの
        `Packages` へコピーされること（キャンセル時はスキップ表示）
  - [ ] 日本語表示が文字化けしないこと（.bat は ASCII のみ、
        .ps1 は UTF-8 BOM 付きで保存されている）
  - [ ] `installers\install_log.txt` に実行ログが残ること

## Blender（Blender 4.5 LTS 実機）

- [ ] ZIP からのインストールと有効化で、コンソールにエラーが
      出ない
- [ ] N パネル「PRACTICAL LAB」タブが描画され、日本語が
      文字化けしない
- [ ] ヘッダーの全体進捗（% とバー）が表示される
- [ ] **BL-00 の通し Clear フロー**: BL-00-01〜07 + Summary を
      順に実施し、逐次解放（前 Clear で次が開く）が実機でも
      どおりに動く
- [ ] BL-00-04 の自動判定（ワークスペース名 = Layout）が
      Layout / Modeling の切替で PASS / FAIL する
- [ ] BL-00-06 の自動判定（ファイル保存状態）が、未保存で FAIL、
      保存後に PASS する
- [ ] VISUAL 条件の Module でチェックリスト付き本人確認 UI が
      表示され、手動完了できる
- [ ] 練習エリア（Practice Collection）の作成・リセットが動き、
      既存オブジェクトが消えない
- [ ] 「練習用に保存（別名）」のダイアログで保存先が事前表示され、
      同名時に連番が提案される
- [ ] Blender を再起動しても進捗が保持される
- [ ] Preferences から進捗パスが確認でき、リセットが効く

## Unity（実機。対象バージョン Unity 6.3 LTS で実施）

- [ ] パッケージ取り込みで **コンパイルエラーが 0 件**
      （対象バージョン: Unity 6.3 LTS。確定：2026-12-05 本人決定）
- [ ] Window > PRACTICAL LAB が開き、全 37 Lessons が読み込まれる
- [ ] UN-00 のガイド進行（手順送り・ヒント・確認）が最後まで動く
- [ ] **PROPERTY 自動判定**（UN-01〜UN-09 の手作成分）:
      Transform / Camera / Material 割り当て等の条件が、
      実際の Scene 操作で PASS / FAIL する
- [ ] 変換分の自動判定 3 件が実機で動く:
      UN-10-07（ReflectionProbe 存在）、UN-30-04
      （SpriteRenderer 存在）、UN-31-01（Rigidbody2D 存在）
- [ ] 練習エリア（PL_Practice）の作成・リセットが動き、
      Undo で取り消せる
- [ ] ドメインリロード・Editor 再起動をまたいで進捗が保持される
- [ ] `Library/CgPracticalLab/progress.json` がネスト形式で
      書かれている

## After Effects（2024 / 2025 実機）

- [ ] ウィンドウ メニューからパネルが開き、ドッキングできる
- [ ] **パネルレイアウト**: 日本語テキストの折り返し、狭い幅での
      スクロール、リサイズ時の崩れが無い
- [ ] AE-00 の通し Clear フローが動く（AE-00-06 の保存状態の
      自動判定を含む）
- [ ] **Null レイヤー判定のヒューリスティクス**（source を持たない
      AVLayer を Null とみなす判定）が、実プロジェクトの
      Null / 調整レイヤー / 埋め込みコンポ等で誤判定しない
- [ ] Property ツリー走査（Keyframe 検出）が大きなプロジェクト
      でも実用的な速度で終わる
- [ ] 練習コンポ作成（PL_AE-xx）と PL_Practice フォルダへの
      隔離・リセットが動き、フォルダ外の素材が消えない
- [ ] 進捗が `Documents/CG_Practical_Lab/progress.json` に
      ネスト形式で書かれる
- [ ] 旧フラット形式の progress.json を置いた状態で起動すると、
      記録を保持したままネスト形式へ移行する
- [ ] 2024 と 2025 の両方で同じ動作をする

## 統合アプリ（hub_app）

- [ ] 現在の主要ブラウザで `index.html` を file:// で開ける
- [ ] 実機で作られた 3 ホストの progress.json を取り込むと、
      ダッシュボードの件数が各ホスト側の表示と一致する
- [ ] 統合進捗の書き出し → 読み込み直しのラウンドトリップで
      状態が変わらない

## 完了後

- 全項目が済んだら `docs/ROADMAP.md` の「実機検証」を完了にし、
  次フェーズ（デモプレイ）へ進む。
- 実機で見つけた不具合は、フェーズ9（ブラッシュアップ）の
  入力として記録する。
