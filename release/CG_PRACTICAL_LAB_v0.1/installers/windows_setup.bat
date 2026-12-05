@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
rem ============================================================
rem  CG PRACTICAL LAB かんたんセットアップ (Windows)
rem
rem  このファイルをダブルクリックするだけで、入っているソフトを
rem  自動で見つけて、教材を使える状態にします。
rem  ・Blender        … アドオンをインストールして有効化
rem  ・After Effects  … パネル用ファイルを所定のフォルダへコピー
rem                     （管理者権限が必要です。失敗したら、この
rem                       ファイルを右クリック→「管理者として実行」
rem                       でもう一度お試しください）
rem  ・Unity          … プロジェクトの場所を聞くので入力すると
rem                     パッケージをコピー
rem  ・統合アプリ     … ドキュメントフォルダへコピーして最後に開く
rem
rem  入っていないソフトは自動でスキップされます。
rem  何度実行しても大丈夫です（コピーは上書き更新されます）。
rem ============================================================

set "RELEASE=%~dp0.."
set "RESULT_BLENDER=未実施"
set "RESULT_AE=未実施"
set "RESULT_UNITY=未実施"
set "RESULT_HUB=未実施"

echo CG PRACTICAL LAB かんたんセットアップへようこそ。
echo 入っているソフトを自動で見つけて、教材をセットアップします。

rem ------------------------------------------------------------
rem 1. Blender
rem ------------------------------------------------------------
echo.
echo ============================================================
echo   1/4  Blender のセットアップ
echo ============================================================
set "BLENDER_EXE="
if defined CPL_BLENDER_EXE set "BLENDER_EXE=%CPL_BLENDER_EXE%"
if not defined BLENDER_EXE (
  for /d %%D in ("%ProgramFiles%\Blender Foundation\Blender *") do (
    if exist "%%D\blender.exe" set "BLENDER_EXE=%%D\blender.exe"
  )
)
if not defined BLENDER_EXE if exist "%ProgramFiles%\Blender Foundation\Blender\blender.exe" set "BLENDER_EXE=%ProgramFiles%\Blender Foundation\Blender\blender.exe"
if not defined BLENDER_EXE (
  echo Blender が見つかりませんでした。この手順はスキップします。
  echo Blender 4.5 LTS は https://www.blender.org/download/ から
  echo 無料で入れられます。入れたあと、もう一度このファイルを実行
  echo すれば続きがセットアップされます。
  set "RESULT_BLENDER=スキップ（Blender が見つかりません）"
  goto :after_blender
)
echo Blender が見つかりました: %BLENDER_EXE%
echo アドオンをインストールしています（Blender は画面に出ません）…
"%BLENDER_EXE%" --background --python "%RELEASE%\installers\install_blender_addon.py" -- "%RELEASE%\01_Blender\blender_practical_lab.zip" > "%TEMP%\cpl_blender.log" 2>&1
findstr /c:"CPL_INSTALL_OK" "%TEMP%\cpl_blender.log" >nul
if %ERRORLEVEL%==0 (
  echo 完了しました。Blender を開いて、3D Viewport で N キーを押し、
  echo サイドバーの「PRACTICAL LAB」タブを開いてください。
  set "RESULT_BLENDER=完了"
) else (
  echo 自動インストールがうまくいきませんでした。
  echo お手数ですが 00_はじめに.md の「手動で入れる場合（Blender）」
  echo の3ステップをお試しください。
  set "RESULT_BLENDER=失敗（手動手順をご覧ください）"
)
:after_blender

rem ------------------------------------------------------------
rem 2. After Effects
rem ------------------------------------------------------------
echo.
echo ============================================================
echo   2/4  After Effects のセットアップ
echo ============================================================
rem 管理者権限のチェック（AE のフォルダは管理者だけが書き換え可能）
net session >nul 2>&1
if %ERRORLEVEL% neq 0 (
  echo 注意: 管理者権限なしで実行しています。After Effects への
  echo コピーは失敗するかもしれません。その場合は、このファイルを
  echo 右クリック→「管理者として実行」で実行し直してください。
)
set "AE_PANELS="
for /d %%D in ("%ProgramFiles%\Adobe\Adobe After Effects *") do (
  if exist "%%D\Support Files\Scripts\ScriptUI Panels" set "AE_PANELS=%%D\Support Files\Scripts\ScriptUI Panels"
)
if not defined AE_PANELS (
  echo After Effects が見つかりませんでした。この手順はスキップします。
  echo After Effects（2024 / 2025）を入れたあと、もう一度この
  echo ファイルを実行すれば続きがセットアップされます。
  set "RESULT_AE=スキップ（After Effects が見つかりません）"
  goto :after_ae
)
echo コピー先: %AE_PANELS%
copy /y "%RELEASE%\03_AfterEffects\CG_Practical_Lab.jsx" "%AE_PANELS%\" >nul
if %ERRORLEVEL% neq 0 goto :ae_fail
if exist "%AE_PANELS%\Lessons" rmdir /s /q "%AE_PANELS%\Lessons"
xcopy "%RELEASE%\03_AfterEffects\Lessons" "%AE_PANELS%\Lessons\" /e /i /y >nul
if %ERRORLEVEL% neq 0 goto :ae_fail
echo 完了しました。After Effects を（再）起動して、
echo 「ウィンドウ」メニューから「CG_Practical_Lab.jsx」を開いてください。
set "RESULT_AE=完了"
goto :after_ae
:ae_fail
echo コピーに失敗しました。管理者として実行しているか確認のうえ、
echo お手数ですが 00_はじめに.md の「手動で入れる場合
echo （After Effects）」の3ステップをお試しください。
set "RESULT_AE=失敗（手動手順をご覧ください）"
:after_ae

rem ------------------------------------------------------------
rem 3. Unity
rem ------------------------------------------------------------
echo.
echo ============================================================
echo   3/4  Unity のセットアップ
echo ============================================================
set "PROJECT="
set /p "PROJECT=教材を使いたい Unity プロジェクトのフォルダを入力してください（スキップする場合はそのまま Enter）: "
if not defined PROJECT (
  echo プロジェクトが入力されなかったので、この手順はスキップします。
  echo あとから入れる場合は、プロジェクトの Packages フォルダへ
  echo 「02_Unity\com.cg-practical-lab.unity」フォルダをコピーする
  echo だけで完了です。
  set "RESULT_UNITY=スキップ（プロジェクト未入力）"
  goto :after_unity
)
if not exist "%PROJECT%\Assets" (
  echo 注意: %PROJECT% には Assets フォルダが見当たりません。
  echo Unity プロジェクトではないかもしれませんが、コピーは続けます。
)
if not exist "%PROJECT%\Packages" mkdir "%PROJECT%\Packages"
if exist "%PROJECT%\Packages\com.cg-practical-lab.unity" rmdir /s /q "%PROJECT%\Packages\com.cg-practical-lab.unity"
xcopy "%RELEASE%\02_Unity\com.cg-practical-lab.unity" "%PROJECT%\Packages\com.cg-practical-lab.unity\" /e /i /y >nul
if %ERRORLEVEL% neq 0 (
  echo コピーに失敗しました。お手数ですが 00_はじめに.md の
  echo 「手動で入れる場合（Unity）」の3ステップをお試しください。
  set "RESULT_UNITY=失敗（手動手順をご覧ください）"
) else (
  echo 完了しました: %PROJECT%\Packages\com.cg-practical-lab.unity
  echo Unity Editor でプロジェクトを開き、メニュー
  echo 「Window ^> PRACTICAL LAB」からウィンドウを開いてください。
  set "RESULT_UNITY=完了"
)
:after_unity

rem ------------------------------------------------------------
rem 4. 統合アプリ (Hub)
rem ------------------------------------------------------------
echo.
echo ============================================================
echo   4/4  統合アプリのセットアップ
echo ============================================================
set "HUB_DIR=%USERPROFILE%\Documents\CG_PRACTICAL_LAB_Hub"
if defined CPL_HUB_DIR set "HUB_DIR=%CPL_HUB_DIR%"
if not exist "%HUB_DIR%" mkdir "%HUB_DIR%"
xcopy "%RELEASE%\04_Hub" "%HUB_DIR%\" /e /i /y >nul
if %ERRORLEVEL% neq 0 (
  echo コピーに失敗しました。リリースフォルダ内の
  echo 「04_Hub\index.html」を直接開いても同じように使えます。
  set "RESULT_HUB=失敗（04_Hub を直接開いてください）"
  goto :finish
)
echo 統合アプリをコピーしました: %HUB_DIR%
set "RESULT_HUB=完了"
start "" "%HUB_DIR%\index.html"

:finish
echo.
echo ============================================================
echo   おつかれさまでした
echo ============================================================
echo 結果:
echo   Blender        : %RESULT_BLENDER%
echo   After Effects  : %RESULT_AE%
echo   Unity          : %RESULT_UNITY%
echo   統合アプリ     : %RESULT_HUB%
echo.
echo デモプレイは統合アプリ（ブラウザで開いたページ）から始めます。
echo まず Blender を開いて、最初のレッスン BL-00 に進んでください。
echo.
pause
endlocal
