# 実機検証チェックリスト

作成環境には Blender / Unity / After Effects 本体が無いため、
以下の項目は実機でのみ確認できます。仮完成（フェーズ6）時点の
未検証事項を、デモプレイ（フェーズ7）の前に潰すためのリストです。
基本の導入確認は `setup/SETUP.md` の「初回スモークチェック」を
先に済ませてください。

## 作者の実機環境（2026-12-05 実測）

作者の Windows 実機でインストーラーを実際に実行した記録です。

| 項目 | 内容 |
|---|---|
| OS | Windows |
| Blender | **5.3**（`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe` を検出）※開発想定は 4.5 LTS。導入は 4.x / 5.x 共通の `bpy.ops.preferences.addon_install` 経由 |
| After Effects | **2027** — パネルのコピー手順は **成功を確認済み**（`Support Files\Scripts\ScriptUI Panels` へ配置完了） |
| Unity | フォルダ選択ダイアログ経由のコピーは成功 |
| 統合アプリ | ドキュメントフォルダへのコピーと起動は成功 |

- [ ] **Blender 手順の再確認（修正後）**: 初回実行では、GitHub の
      リポジトリ ZIP から実行したため配布用 ZIP が存在せず
      `CPL_INSTALL_ERROR: ZIP が見つかりません` で失敗した。
      インストーラーを自己修復化（ソースフォルダから一時 ZIP を
      自動生成）＋エラー表示の ASCII 化で修正済み。
      同じ配置で再実行し、Blender 5.3 でアドオンの導入と
      有効化まで完了することを確認する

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
        （検出は 2026-12-05 に Blender 5.3 で確認済み。導入は
        配布 ZIP 不在で失敗 → 自己修復化で修正済み、再確認待ち。
        詳細は冒頭の「作者の実機環境」参照）
  - [x] AE コピー: `Adobe After Effects *\Support Files\Scripts\
        ScriptUI Panels` へ jsx と Lessons がコピーされること
        （2026-12-05、After Effects 2027 で確認済み）
  - [x] Unity フォルダ選択ダイアログが表示され、選んだプロジェクトの
        `Packages` へコピーされること（キャンセル時はスキップ表示）
        （2026-12-05 にコピー完了まで確認済み）
  - [x] 日本語表示が文字化けしないこと（.bat は ASCII のみ、
        .ps1 は UTF-8 BOM 付きで保存されている）
        （2026-12-05 確認済み。ただし Blender 本体の Python 出力に
        含まれていた日本語エラーメッセージだけが文字化けしたため、
        install_blender_addon.py の出力を ASCII 化して修正済み）
  - [x] `installers\install_log.txt` に実行ログが残ること
        （2026-12-05 確認済み）

## デスクトップアプリ（Windows 実機・初回起動）

`release/CG_PRACTICAL_LAB_v0.1/05_DesktopApp/CGPracticalLab.exe` は
作成環境（Linux）ではビルドと Core ロジックの検証までしか
できていないため、以下は Windows 実機での初回確認項目です。

> **2026-12-05 発生・修正済み**: 初版 exe が作者の Windows 実機で
> 「このアプリケーションのサイド バイ サイド構成が正しくないため、
> アプリケーションを開始できませんでした」というエラーで
> 起動できませんでした。原因は手書きカスタムマニフェスト
> （`Microsoft.Windows.Common-Controls` 6.0.0.0 への依存が無い）
> と考えられ、SDK 既定マニフェストへの切り替え＋DPI 設定の
> コード移行で修正し、再発行しました（詳細は
> `desktop_app/README.md` の「マニフェストについて」）。
> 下記の最初の項目が、その修正版での再テスト項目です。

- [ ] **（再テスト）** 修正版 exe がサイド バイ サイド構成エラーに
      ならず、ダブルクリックで起動すること
- [ ] ダブルクリックで起動すること。初回に SmartScreen
      （「Windows によって PC が保護されました」）が出た場合は、
      `00_はじめに.md` の案内どおり「詳細情報」→「実行」で
      起動できること
- [ ] 4タブ（セットアップ / ダッシュボード / カリキュラム /
      はじめに）が表示され、日本語が文字化けしないこと
- [ ] セットアップタブで、入っているホスト（Blender / Unity /
      After Effects）が「導入済み」と検出されること
- [ ] 「セットアップを実行」で Blender アドオンの導入が完了し、
      Blender 側の「PRACTICAL LAB」タブが開けること
- [ ] AE の手順で UAC が出て「はい」を押すとコピーが完了すること。
      「いいえ」の場合は AE だけがスキップされ、他が完了すること
- [ ] Unity プロジェクトを選ぶと設定が保存され
      （`%APPDATA%\CGPracticalLab\settings.json`）、再起動後も
      残っていること。プロジェクトの Packages へパッケージが
      コピーされること
- [ ] ダッシュボードタブで、実機の progress.json（ある場合）が
      読み込まれ、領域ごとの進捗が hub_app と同じ数値になること
- [ ] カリキュラムタブで全99レッスンが表示され、検索が効くこと

## Blender（実機。開発想定 4.5 LTS／作者の実機は 5.3）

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
- [ ] 練習エリア（PL_Practice）の作成・初期状態への再構築が動き、
      Undo で取り消せる
- [ ] 「このModuleを初期状態に戻す」でエリアが再構築され、手順が
      最初に戻る一方、進捗（Clear・試行回数）が消えない
- [ ] ガイド画面のヘッダーにバージョン（v0.1.2）が表示される
- [ ] ドメインリロード・Editor 再起動をまたいで進捗が保持される
- [ ] `Documents/CG_Practical_Lab/progress_unity.json` がネスト形式で
      書かれている（schema_version つき）
- [ ] 旧保存先 `Library/CgPracticalLab/progress.json` に進捗がある
      状態で起動すると、新保存先へ自動移行され、旧ファイルが
      `progress.json.migrated` になり、ガイドにお知らせが出る
- [ ] プロジェクトの Library を削除しても進捗が残る
- [ ] 進捗ファイルを壊した状態で起動すると、バックアップ
      （progress_unity.json.bak1）から復旧し、お知らせが出る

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
