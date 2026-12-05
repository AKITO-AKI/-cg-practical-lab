#!/bin/bash
# ============================================================
#  CG PRACTICAL LAB かんたんセットアップ (macOS)
#
#  このファイルをダブルクリックするだけで、入っているソフトを
#  自動で見つけて、教材を使える状態にします。
#  ・Blender        … アドオンをインストールして有効化
#  ・After Effects  … パネル用ファイルを所定のフォルダへコピー
#  ・Unity          … プロジェクトを選ぶとパッケージをコピー
#  ・統合アプリ     … 書類フォルダへコピーして最後に開く
#
#  入っていないソフトは自動でスキップされます。
#  何度実行しても大丈夫です（コピーは上書き更新されます）。
#  このスクリプトが消すのは、自分がコピーした先の中身だけです。
#
#  初回だけ: ダブルクリックで開けない場合は、このファイルを
#  右クリック（control+クリック）→「開く」を選んでください。
# ============================================================

RELEASE_DIR="$(cd "$(dirname "$0")/.." && pwd)"

# テスト・保守用の上書き指定（通常は使いません）
#   CPL_BLENDER_BIN   : Blender 実行ファイルの場所
#   CPL_AE_APP_DIR    : "Adobe After Effects 20xx" フォルダの場所
#   CPL_UNITY_PROJECT : Unity プロジェクトフォルダの場所
#   CPL_HUB_DIR       : 統合アプリのコピー先
#   CPL_NO_SUDO=1     : AE コピーで sudo を使わない
#   CPL_SKIP_OPEN=1   : 最後に統合アプリを開かない

SUDO="sudo"
if [ "${CPL_NO_SUDO:-0}" = "1" ]; then SUDO=""; fi

RESULT_BLENDER="未実施"
RESULT_AE="未実施"
RESULT_UNITY="未実施"
RESULT_HUB="未実施"

step() {
  echo ""
  echo "============================================================"
  echo "  $1"
  echo "============================================================"
}

# ------------------------------------------------------------
# 1. Blender
# ------------------------------------------------------------
find_blender() {
  if [ -n "${CPL_BLENDER_BIN:-}" ] && [ -x "${CPL_BLENDER_BIN}" ]; then
    echo "${CPL_BLENDER_BIN}"; return 0
  fi
  if [ -x "/Applications/Blender.app/Contents/MacOS/Blender" ]; then
    echo "/Applications/Blender.app/Contents/MacOS/Blender"; return 0
  fi
  local app
  for app in "/Applications"/Blender*.app; do
    if [ -x "$app/Contents/MacOS/Blender" ]; then
      echo "$app/Contents/MacOS/Blender"; return 0
    fi
  done
  if command -v blender >/dev/null 2>&1; then
    command -v blender; return 0
  fi
  return 1
}

step_blender() {
  step "1/4  Blender のセットアップ"
  local blender_bin zip_path out
  if ! blender_bin="$(find_blender)"; then
    echo "Blender が見つかりませんでした。この手順はスキップします。"
    echo "Blender 4.5 LTS は https://www.blender.org/download/ から"
    echo "無料で入れられます。入れたあと、もう一度このファイルを"
    echo "実行すれば続きがセットアップされます。"
    RESULT_BLENDER="スキップ（Blender が見つかりません）"
    return 0
  fi
  echo "Blender が見つかりました: $blender_bin"
  zip_path="$RELEASE_DIR/01_Blender/blender_practical_lab.zip"
  echo "アドオンをインストールしています（Blender は画面に出ません）…"
  out="$("$blender_bin" --background \
        --python "$RELEASE_DIR/installers/install_blender_addon.py" \
        -- "$zip_path" 2>&1)"
  echo "$out" | grep -E "CPL_INSTALL_(OK|ERROR)" || true
  if echo "$out" | grep -q "CPL_INSTALL_OK"; then
    echo "完了しました。Blender を開いて、3D Viewport で N キーを押し、"
    echo "サイドバーの「PRACTICAL LAB」タブを開いてください。"
    RESULT_BLENDER="完了"
  else
    echo "自動インストールがうまくいきませんでした。"
    echo "お手数ですが 00_はじめに.md の「手動で入れる場合（Blender）」"
    echo "の3ステップをお試しください。"
    RESULT_BLENDER="失敗（手動手順をご覧ください）"
  fi
}

# ------------------------------------------------------------
# 2. After Effects
# ------------------------------------------------------------
find_ae_panels_dir() {
  if [ -n "${CPL_AE_APP_DIR:-}" ]; then
    echo "${CPL_AE_APP_DIR}/Scripts/ScriptUI Panels"; return 0
  fi
  local app best=""
  for app in "/Applications"/Adobe\ After\ Effects\ */; do
    [ -d "${app}Scripts" ] || continue
    # 名前の辞書順が新しい順になるよう、最後に残ったものを採用
    best="${app}Scripts/ScriptUI Panels"
  done
  if [ -n "$best" ]; then echo "$best"; return 0; fi
  return 1
}

step_aftereffects() {
  step "2/4  After Effects のセットアップ"
  local panels src
  if ! panels="$(find_ae_panels_dir)"; then
    echo "After Effects が見つかりませんでした。この手順はスキップします。"
    echo "After Effects（2024 / 2025）を入れたあと、もう一度この"
    echo "ファイルを実行すれば続きがセットアップされます。"
    RESULT_AE="スキップ（After Effects が見つかりません）"
    return 0
  fi
  echo "コピー先: $panels"
  echo "このフォルダは管理者だけが書き換えられる場所なので、"
  echo "途中で Mac のパスワードを聞かれます。入力しても画面には"
  echo "何も表示されませんが、そのまま Enter を押してください。"
  src="$RELEASE_DIR/03_AfterEffects"
  if $SUDO mkdir -p "$panels" \
     && $SUDO cp -f "$src/CG_Practical_Lab.jsx" "$panels/" \
     && $SUDO rm -rf "$panels/Lessons" \
     && $SUDO cp -R "$src/Lessons" "$panels/Lessons"; then
    echo "完了しました。After Effects を（再）起動して、"
    echo "「ウィンドウ」メニューから「CG_Practical_Lab.jsx」を開いてください。"
    RESULT_AE="完了"
  else
    echo "コピーに失敗しました。お手数ですが 00_はじめに.md の"
    echo "「手動で入れる場合（After Effects）」の3ステップをお試しください。"
    RESULT_AE="失敗（手動手順をご覧ください）"
  fi
}

# ------------------------------------------------------------
# 3. Unity
# ------------------------------------------------------------
step_unity() {
  step "3/4  Unity のセットアップ"
  local project dest
  project="${CPL_UNITY_PROJECT:-}"
  if [ -z "$project" ] && command -v osascript >/dev/null 2>&1; then
    echo "ダイアログが出ます。教材を使いたい Unity プロジェクトの"
    echo "フォルダを選んでください（あとからでも手動で入れられます）。"
    project="$(osascript -e 'POSIX path of (choose folder with prompt "CG PRACTICAL LAB を使う Unity プロジェクトのフォルダを選んでください")' 2>/dev/null || true)"
  fi
  if [ -z "$project" ]; then
    echo "プロジェクトが選ばれなかったので、この手順はスキップします。"
    echo "あとから入れる場合は、プロジェクトの Packages フォルダへ"
    echo "「02_Unity/com.cg-practical-lab.unity」フォルダをコピーする"
    echo "だけで完了です。"
    RESULT_UNITY="スキップ（プロジェクト未選択）"
    return 0
  fi
  project="${project%/}"
  if [ ! -d "$project/Assets" ]; then
    echo "注意: $project には Assets フォルダが見当たりません。"
    echo "Unity プロジェクトではないかもしれませんが、コピーは続けます。"
  fi
  dest="$project/Packages/com.cg-practical-lab.unity"
  mkdir -p "$project/Packages"
  rm -rf "$dest"
  if cp -R "$RELEASE_DIR/02_Unity/com.cg-practical-lab.unity" "$dest"; then
    echo "完了しました: $dest"
    echo "Unity Editor でプロジェクトを開き、メニュー"
    echo "「Window > PRACTICAL LAB」からウィンドウを開いてください。"
    RESULT_UNITY="完了"
  else
    echo "コピーに失敗しました。お手数ですが 00_はじめに.md の"
    echo "「手動で入れる場合（Unity）」の3ステップをお試しください。"
    RESULT_UNITY="失敗（手動手順をご覧ください）"
  fi
}

# ------------------------------------------------------------
# 4. 統合アプリ (Hub)
# ------------------------------------------------------------
step_hub() {
  step "4/4  統合アプリのセットアップ"
  local hub_dir
  hub_dir="${CPL_HUB_DIR:-$HOME/Documents/CG_PRACTICAL_LAB_Hub}"
  mkdir -p "$hub_dir"
  if cp -R "$RELEASE_DIR/04_Hub/." "$hub_dir/"; then
    echo "統合アプリをコピーしました: $hub_dir"
    RESULT_HUB="完了"
    if [ "${CPL_SKIP_OPEN:-0}" != "1" ] && command -v open >/dev/null 2>&1; then
      open "$hub_dir/index.html" || true
    fi
  else
    echo "コピーに失敗しました。リリースフォルダ内の"
    echo "「04_Hub/index.html」を直接開いても同じように使えます。"
    RESULT_HUB="失敗（04_Hub を直接開いてください）"
  fi
}

# ------------------------------------------------------------
# 実行
# ------------------------------------------------------------
echo "CG PRACTICAL LAB かんたんセットアップへようこそ。"
echo "入っているソフトを自動で見つけて、教材をセットアップします。"

step_blender
step_aftereffects
step_unity
step_hub

step "おつかれさまでした"
echo "結果:"
echo "  Blender        : $RESULT_BLENDER"
echo "  After Effects  : $RESULT_AE"
echo "  Unity          : $RESULT_UNITY"
echo "  統合アプリ     : $RESULT_HUB"
echo ""
echo "デモプレイは統合アプリ（ブラウザで開いたページ）から始めます。"
echo "まず Blender を開いて、最初のレッスン BL-00 に進んでください。"
echo "このウィンドウは閉じて大丈夫です。"
