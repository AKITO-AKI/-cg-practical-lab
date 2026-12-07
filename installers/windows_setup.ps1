# ============================================================
#  CG PRACTICAL LAB かんたんセットアップ (Windows 本体)
#
#  通常は windows_setup.bat をダブルクリックして使います。
#  このファイルが実際のセットアップ処理を行います。
#  ・Blender        … アドオンをインストールして有効化
#  ・After Effects  … パネル用ファイルを所定のフォルダへコピー
#                     （Program Files へのコピーには管理者権限が
#                       必要です。権限がない場合は自動で昇格を
#                       試み、断られたら AE だけスキップします）
#  ・Unity          … フォルダ選択ダイアログでプロジェクトを選ぶと
#                     パッケージをコピー
#  ・統合アプリ     … ドキュメントフォルダへコピーして最後に開く
#
#  入っていないソフトは自動でスキップされます。
#  配布用 ZIP が無い場所（GitHub のリポジトリ ZIP など）で実行した
#  場合は、リポジトリ内のソースフォルダから自動で代替します。
#  何度実行しても大丈夫です（コピーは上書き更新されます）。
#  このスクリプトが消すのは、自分がコピーした先の中身だけです。
#  実行結果は、このファイルと同じ場所の install_log.txt にも
#  記録されます。
#
#  動作環境: Windows 10 / 11 付属の Windows PowerShell 5.1
#  （PowerShell 7 専用の構文は使っていません）
#
#  テスト・保守用の環境変数（通常は使いません。macOS 版と同じ名前）:
#    CPL_BLENDER_BIN   : Blender 実行ファイル (blender.exe) の場所
#    CPL_AE_APP_DIR    : "Adobe After Effects 20xx" フォルダの場所
#    CPL_UNITY_PROJECT : Unity プロジェクトフォルダの場所
#    CPL_HUB_DIR       : 統合アプリのコピー先
#    CPL_NO_ELEVATE=1  : 管理者への昇格を試みない
#    CPL_SKIP_OPEN=1   : 最後に統合アプリを開かない
# ============================================================

[CmdletBinding()]
param(
    # 昇格して再起動した後の自分自身であることを示す目印
    [switch]$ElevatedAttempt
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Continue'

# コンソールの出力エンコーディングを UTF-8 にして、日本語の表示と
# Blender からの出力の取り込みが文字化けしないようにする
try {
    [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
    $OutputEncoding = [Console]::OutputEncoding
} catch {
    # 設定できなくても処理は続ける
}

# ------------------------------------------------------------
# 基本パス（すべてこのスクリプトの場所から組み立てる）
# ------------------------------------------------------------
$script:ScriptDir  = $PSScriptRoot
$script:ReleaseDir = Split-Path -Parent $PSScriptRoot
$script:LogPath    = Join-Path $PSScriptRoot 'install_log.txt'

$script:ResultBlender = '未実施'
$script:ResultAE      = '未実施'
$script:ResultUnity   = '未実施'
$script:ResultHub     = '未実施'

# ------------------------------------------------------------
# ログ出力（画面と install_log.txt の両方へ。ログ書き込みの
# 失敗でセットアップ自体を止めないよう、失敗は握りつぶす）
# ------------------------------------------------------------
function Write-Log {
    param(
        [Parameter(Mandatory = $true)][AllowEmptyString()][string]$Message,
        [string]$Color = ''
    )
    if ($Color -ne '') {
        Write-Host $Message -ForegroundColor $Color
    } else {
        Write-Host $Message
    }
    try {
        $line = $Message + [Environment]::NewLine
        [System.IO.File]::AppendAllText($script:LogPath, $line, (New-Object System.Text.UTF8Encoding($true)))
    } catch {
        # ログに書けなくても処理は続ける
    }
}

function Write-StepHeader {
    param([Parameter(Mandatory = $true)][string]$Title)
    Write-Log ''
    Write-Log '============================================================'
    Write-Log ('  ' + $Title)
    Write-Log '============================================================'
}

# ------------------------------------------------------------
# 管理者権限まわり
# ------------------------------------------------------------
function Test-IsWindows {
    # PowerShell 5.1 は Windows でしか動かない。PowerShell 7 の
    # Linux / macOS でテスト実行された場合の判定も兼ねる。
    if ($PSVersionTable.PSVersion.Major -ge 6) {
        return $IsWindows
    }
    return $true
}

function Test-IsAdmin {
    if (-not (Test-IsWindows)) {
        # Windows 以外でのテスト実行時は「権限あり」として扱う
        return $true
    }
    try {
        $identity  = [System.Security.Principal.WindowsIdentity]::GetCurrent()
        $principal = New-Object System.Security.Principal.WindowsPrincipal($identity)
        return $principal.IsInRole([System.Security.Principal.WindowsBuiltInRole]::Administrator)
    } catch {
        return $false
    }
}

# 管理者でなければ昇格して自分自身を再起動する。
# 戻り値: 'elevated' = 昇格版に処理を引き継いだ（呼び出し側は終了する）
#         'continue' = このまま非管理者で続ける
function Invoke-SelfElevation {
    if (Test-IsAdmin) { return 'continue' }
    if ($ElevatedAttempt) { return 'continue' }
    if ($env:CPL_NO_ELEVATE -eq '1') { return 'continue' }
    if ($env:CPL_SETUP_ELEVATION_TRIED -eq '1') { return 'continue' }
    if (-not (Test-IsWindows)) { return 'continue' }

    Write-Log ''
    Write-Log 'After Effects のセットアップには管理者権限が必要です。'
    Write-Log '「ユーザー アカウント制御」の画面が出たら「はい」を押してください。'
    Write-Log '（キャンセルしても、After Effects 以外はそのままセットアップできます）'
    try {
        $args = '-NoProfile -STA -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -ElevatedAttempt'
        $proc = Start-Process -FilePath 'powershell.exe' -ArgumentList $args -Verb RunAs -Wait -PassThru
        if ($null -ne $proc) {
            exit $proc.ExitCode
        }
        return 'elevated'
    } catch {
        Write-Log '管理者権限が得られなかったので、このまま続けます。' 'Yellow'
        Write-Log 'After Effects の手順だけ、あとで管理者として実行し直す必要があります。'
        return 'continue'
    }
}

# ------------------------------------------------------------
# 1. Blender
# ------------------------------------------------------------
function Find-Blender {
    # 環境変数による明示指定が最優先
    if (-not [string]::IsNullOrEmpty($env:CPL_BLENDER_BIN)) {
        if (Test-Path -LiteralPath $env:CPL_BLENDER_BIN -PathType Leaf) {
            return $env:CPL_BLENDER_BIN
        }
    }
    $pf = $env:ProgramFiles
    if (-not [string]::IsNullOrEmpty($pf)) {
        $base = Join-Path $pf 'Blender Foundation'
        if (Test-Path -LiteralPath $base -PathType Container) {
            # "Blender 4.5" のようなバージョン付きフォルダを新しい順に探す
            $dirs = Get-ChildItem -LiteralPath $base -Directory -ErrorAction SilentlyContinue |
                    Where-Object { $_.Name -like 'Blender *' } |
                    Sort-Object -Property Name -Descending
            foreach ($d in $dirs) {
                $exe = Join-Path $d.FullName 'blender.exe'
                if (Test-Path -LiteralPath $exe -PathType Leaf) { return $exe }
            }
            # バージョンなしフォルダ
            $exe2 = Join-Path $base 'Blender\blender.exe'
            if (Test-Path -LiteralPath $exe2 -PathType Leaf) { return $exe2 }
        }
    }
    # PATH 上の blender
    $cmd = Get-Command 'blender.exe' -ErrorAction SilentlyContinue
    if ($null -eq $cmd) { $cmd = Get-Command 'blender' -ErrorAction SilentlyContinue }
    if ($null -ne $cmd) { return $cmd.Source }
    return $null
}

# リポジトリ直下のフォルダ（GitHub からリポジトリごと入手した場合の
# 配置）を返す。レイアウト: <repo>\release\CG_PRACTICAL_LAB_v0.1.2\
# installers\ がこのスクリプトの場所なので、2つ上がリポジトリ直下。
# リリース ZIP（Drive 配布）から実行した場合は存在しないフォルダに
# なるだけで、呼び出し側は Test-Path で確認してから使う。
function Get-RepoRoot {
    return (Split-Path -Parent (Split-Path -Parent $script:ReleaseDir))
}

# アドオンのソースフォルダ（__init__.py を含む blender_practical_lab
# フォルダ）を探す。見つからなければ $null。
function Find-BlenderAddonSource {
    $candidates = @(
        (Join-Path $script:ReleaseDir '01_Blender\blender_practical_lab'),
        (Join-Path (Get-RepoRoot) 'blender_practical_lab')
    )
    foreach ($c in $candidates) {
        if (Test-Path -LiteralPath (Join-Path $c '__init__.py') -PathType Leaf) {
            return $c
        }
    }
    return $null
}

# ソースフォルダから一時 ZIP を作る。ZIP の直下に blender_practical_lab
# フォルダ自体が入る形にする（Blender の「ディスクからインストール」と
# 同じ構造）。成功したら ZIP のパス、失敗したら $null を返す。
function New-BlenderAddonZip {
    param([Parameter(Mandatory = $true)][string]$SourceDir)
    $tmpRoot = Join-Path ([System.IO.Path]::GetTempPath()) ('cgpl_blender_' + [System.Guid]::NewGuid().ToString('N'))
    try {
        $stage = Join-Path $tmpRoot 'stage'
        $stagedAddon = Join-Path $stage 'blender_practical_lab'
        New-Item -ItemType Directory -Path $stage -Force | Out-Null
        Copy-Item -LiteralPath $SourceDir -Destination $stagedAddon -Recurse -Force -ErrorAction Stop
        # Python のキャッシュは ZIP に入れない
        Get-ChildItem -LiteralPath $stagedAddon -Recurse -Directory -Filter '__pycache__' -ErrorAction SilentlyContinue |
            ForEach-Object { Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction SilentlyContinue }
        $zip = Join-Path $tmpRoot 'blender_practical_lab.zip'
        Compress-Archive -LiteralPath $stagedAddon -DestinationPath $zip -ErrorAction Stop
        return $zip
    } catch {
        Write-Log ('一時 ZIP の作成に失敗しました: ' + $_.Exception.Message) 'Red'
        return $null
    }
}

# インストールに使うアドオン ZIP を決める。
# 戻り値: ZIP のパス（配布 ZIP が無い場合はソースから自動生成する）。
# どちらも無ければ $null。
function Resolve-BlenderAddonZip {
    $zipPath = Join-Path $script:ReleaseDir '01_Blender\blender_practical_lab.zip'
    if (Test-Path -LiteralPath $zipPath -PathType Leaf) {
        return $zipPath
    }
    # 配布 ZIP が無い（GitHub のリポジトリ ZIP から実行した場合など）。
    # ソースフォルダがあれば、そこから一時 ZIP を作って代替する。
    $src = Find-BlenderAddonSource
    if ($null -eq $src) { return $null }
    Write-Log '配布用 ZIP（01_Blender\blender_practical_lab.zip）が見つかり'
    Write-Log 'ませんでした。代わりに、ソースフォルダから一時 ZIP を作成します:'
    Write-Log ('  ' + $src)
    return (New-BlenderAddonZip -SourceDir $src)
}

function Step-Blender {
    Write-StepHeader '1/4  Blender のセットアップ'
    $blenderBin = Find-Blender
    if ($null -eq $blenderBin) {
        Write-Log 'Blender が見つかりませんでした。この手順はスキップします。'
        Write-Log 'Blender 4.5 LTS は https://www.blender.org/download/ から'
        Write-Log '無料で入れられます。入れたあと、もう一度このファイルを'
        Write-Log '実行すれば続きがセットアップされます。'
        $script:ResultBlender = 'スキップ（Blender が見つかりません）'
        return
    }
    Write-Log ('Blender が見つかりました: ' + $blenderBin)
    $zipPath = Resolve-BlenderAddonZip
    if ($null -eq $zipPath) {
        Write-Log 'アドオンの ZIP もソースフォルダも見つかりませんでした。' 'Red'
        Write-Log 'GitHub のリポジトリ ZIP には配布用 ZIP が含まれていません。'
        Write-Log 'お手数ですが、Google Drive で配布しているリリース ZIP'
        Write-Log '（CG_PRACTICAL_LAB_v0.1.2_リリース一式.zip）一式を使って、'
        Write-Log 'もう一度このセットアップを実行してください。'
        $script:ResultBlender = '失敗（アドオンが見つかりません）'
        return
    }
    $pyPath  = Join-Path $script:ScriptDir 'install_blender_addon.py'
    Write-Log 'アドオンをインストールしています（Blender は画面に出ません）…'
    $output = ''
    try {
        $prevEAP = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        $output = (& $blenderBin --background --python $pyPath -- $zipPath 2>&1 | Out-String)
        $ErrorActionPreference = $prevEAP
    } catch {
        Write-Log ('Blender の実行でエラーが発生しました: ' + $_.Exception.Message) 'Red'
    }
    $markerLines = @()
    foreach ($line in ($output -split "`r?`n")) {
        if ($line -match 'CPL_INSTALL_(OK|ERROR)') { $markerLines += $line.Trim() }
    }
    if ($output -match 'CPL_INSTALL_OK') {
        foreach ($m in $markerLines) { Write-Log $m }
        Write-Log '完了しました。Blender を開いて、3D Viewport で N キーを押し、' 'Green'
        Write-Log 'サイドバーの「PRACTICAL LAB」タブを開いてください。'
        $script:ResultBlender = '完了'
    } else {
        Write-Log '自動インストールがうまくいきませんでした。' 'Red'
        Write-Log 'Blender からのメッセージ:'
        foreach ($m in $markerLines) { Write-Log ('  ' + $m) }
        Write-Log 'お手数ですが 00_はじめに.md の「手動で入れる場合（Blender）」'
        Write-Log 'をお試しください。'
        $script:ResultBlender = '失敗（手動手順をご覧ください）'
    }
    # ソースから作った一時 ZIP は片付ける（配布 ZIP には触らない）
    $distZip = Join-Path $script:ReleaseDir '01_Blender\blender_practical_lab.zip'
    if ($zipPath -ne $distZip) {
        try {
            Remove-Item -LiteralPath (Split-Path -Parent $zipPath) -Recurse -Force -ErrorAction SilentlyContinue
        } catch { }
    }
}

# ------------------------------------------------------------
# 2. After Effects
# ------------------------------------------------------------
function Find-AEPanelsDir {
    # 環境変数による明示指定が最優先
    if (-not [string]::IsNullOrEmpty($env:CPL_AE_APP_DIR)) {
        return (Join-Path $env:CPL_AE_APP_DIR 'Support Files\Scripts\ScriptUI Panels')
    }
    $pf = $env:ProgramFiles
    if ([string]::IsNullOrEmpty($pf)) { return $null }
    $adobe = Join-Path $pf 'Adobe'
    if (-not (Test-Path -LiteralPath $adobe -PathType Container)) { return $null }
    $best = $null
    $dirs = Get-ChildItem -LiteralPath $adobe -Directory -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -like 'Adobe After Effects *' } |
            Sort-Object -Property Name
    foreach ($d in $dirs) {
        # 名前の辞書順が新しい順になるよう、最後に残ったものを採用（macOS 版と同じ方針）
        $scripts = Join-Path $d.FullName 'Support Files\Scripts'
        if (Test-Path -LiteralPath $scripts -PathType Container) {
            $best = Join-Path $scripts 'ScriptUI Panels'
        }
    }
    return $best
}

function Step-AfterEffects {
    Write-StepHeader '2/4  After Effects のセットアップ'
    $panels = Find-AEPanelsDir
    if ($null -eq $panels) {
        Write-Log 'After Effects が見つかりませんでした。この手順はスキップします。'
        Write-Log 'After Effects（2024 / 2025）を入れたあと、もう一度この'
        Write-Log 'ファイルを実行すれば続きがセットアップされます。'
        $script:ResultAE = 'スキップ（After Effects が見つかりません）'
        return
    }
    if (-not (Test-IsAdmin)) {
        Write-Log 'この手順には管理者権限が必要ですが、権限が得られていません。' 'Yellow'
        Write-Log ('コピー先: ' + $panels)
        Write-Log 'windows_setup.bat を右クリック →「管理者として実行」で'
        Write-Log '実行し直すと、この手順も自動で行われます。'
        $script:ResultAE = 'スキップ（管理者権限が必要です）'
        return
    }
    Write-Log ('コピー先: ' + $panels)
    $src = Join-Path $script:ReleaseDir '03_AfterEffects'
    try {
        if (-not (Test-Path -LiteralPath $panels -PathType Container)) {
            New-Item -ItemType Directory -Path $panels -Force | Out-Null
        }
        Copy-Item -LiteralPath (Join-Path $src 'CG_Practical_Lab.jsx') -Destination $panels -Force -ErrorAction Stop
        $lessonsDest = Join-Path $panels 'Lessons'
        if (Test-Path -LiteralPath $lessonsDest) {
            # 消すのは自分がコピーした先だけ
            Remove-Item -LiteralPath $lessonsDest -Recurse -Force -ErrorAction Stop
        }
        Copy-Item -LiteralPath (Join-Path $src 'Lessons') -Destination $lessonsDest -Recurse -Force -ErrorAction Stop
        Write-Log '完了しました。After Effects を（再）起動して、' 'Green'
        Write-Log '「ウィンドウ」メニューから「CG_Practical_Lab.jsx」を開いてください。'
        $script:ResultAE = '完了'
    } catch {
        Write-Log ('コピーに失敗しました: ' + $_.Exception.Message) 'Red'
        Write-Log 'お手数ですが 00_はじめに.md の'
        Write-Log '「手動で入れる場合（After Effects）」の3ステップをお試しください。'
        $script:ResultAE = '失敗（手動手順をご覧ください）'
    }
}

# ------------------------------------------------------------
# 3. Unity
# ------------------------------------------------------------
function Select-UnityProject {
    # 環境変数による明示指定が最優先（ダイアログを出さない）
    if (-not [string]::IsNullOrEmpty($env:CPL_UNITY_PROJECT)) {
        return $env:CPL_UNITY_PROJECT
    }
    if (-not (Test-IsWindows)) { return $null }
    try {
        Add-Type -AssemblyName System.Windows.Forms
        $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
        $dialog.Description = 'CG PRACTICAL LAB を使う Unity プロジェクトのフォルダを選んでください'
        $dialog.ShowNewFolderButton = $false
        $result = $dialog.ShowDialog()
        if ($result -eq [System.Windows.Forms.DialogResult]::OK) {
            return $dialog.SelectedPath
        }
        return $null
    } catch {
        Write-Log ('フォルダ選択ダイアログを開けませんでした: ' + $_.Exception.Message) 'Yellow'
        return $null
    }
}

function Step-Unity {
    Write-StepHeader '3/4  Unity のセットアップ'
    Write-Log 'ダイアログが出ます。教材を使いたい Unity プロジェクトの'
    Write-Log 'フォルダを選んでください（あとからでも手動で入れられます）。'
    $project = Select-UnityProject
    if ([string]::IsNullOrEmpty($project)) {
        Write-Log 'プロジェクトが選ばれなかったので、この手順はスキップします。'
        Write-Log 'あとから入れる場合は、プロジェクトの Packages フォルダへ'
        Write-Log '「02_Unity\com.cg-practical-lab.unity」フォルダをコピーする'
        Write-Log 'だけで完了です。'
        $script:ResultUnity = 'スキップ（プロジェクト未選択）'
        return
    }
    $project = $project.TrimEnd('\', '/')
    $hasAssets   = Test-Path -LiteralPath (Join-Path $project 'Assets') -PathType Container
    $hasSettings = Test-Path -LiteralPath (Join-Path $project 'ProjectSettings') -PathType Container
    if (-not ($hasAssets -and $hasSettings)) {
        Write-Log ('注意: ' + $project + ' には Assets / ProjectSettings フォルダが') 'Yellow'
        Write-Log '見当たりません。Unity プロジェクトではないかもしれませんが、コピーは続けます。'
    }
    $packagesDir = Join-Path $project 'Packages'
    $dest = Join-Path $packagesDir 'com.cg-practical-lab.unity'
    $src  = Join-Path $script:ReleaseDir '02_Unity\com.cg-practical-lab.unity'
    if (-not (Test-Path -LiteralPath (Join-Path $src 'package.json') -PathType Leaf)) {
        # リリース側にパッケージが無い場合は、リポジトリ側の正本を使う
        $repoSrc = Join-Path (Join-Path (Get-RepoRoot) 'unity_practical_lab') 'com.cg-practical-lab.unity'
        if (Test-Path -LiteralPath (Join-Path $repoSrc 'package.json') -PathType Leaf) {
            Write-Log 'リリース側のパッケージが見つからなかったため、'
            Write-Log 'リポジトリ側のパッケージを使います:'
            Write-Log ('  ' + $repoSrc)
            $src = $repoSrc
        } else {
            Write-Log 'Unity パッケージが見つかりませんでした。' 'Red'
            Write-Log 'Google Drive で配布しているリリース ZIP 一式を使うか、'
            Write-Log 'リポジトリの unity_practical_lab フォルダがある場所で'
            Write-Log '実行し直してください。'
            $script:ResultUnity = '失敗（パッケージが見つかりません）'
            return
        }
    }
    # 事前チェック：Unity 起動中・OneDrive 配下
    if (Test-Path -LiteralPath (Join-Path $project 'Temp\UnityLockfile') -PathType Leaf) {
        Write-Log 'Unity Editor がこのプロジェクトを開いているようです。' 'Yellow'
        Write-Log 'Unity を閉じてから、もう一度実行してください。'
        $script:ResultUnity = 'スキップ（Unity起動中）'
        return
    }
    if ($project -match '\\OneDrive\\') {
        Write-Log '注意: プロジェクトが OneDrive 配下にあります。' 'Yellow'
        Write-Log '同期中はコピーが失敗しやすいので、OneDrive の同期を'
        Write-Log '一時停止するか、プロジェクトを OneDrive 外へ移すのがおすすめです。'
    }
    # ステージング＋入れ替え方式：失敗しても既存パッケージを壊さない
    $staging = Join-Path $packagesDir 'com.cg-practical-lab.unity.cgpl-staging'
    $backup  = Join-Path $packagesDir 'com.cg-practical-lab.unity.cgpl-backup'
    try {
        if (-not (Test-Path -LiteralPath $packagesDir -PathType Container)) {
            New-Item -ItemType Directory -Path $packagesDir -Force | Out-Null
        }
        foreach ($tmpDir in @($staging, $backup)) {
            if (Test-Path -LiteralPath $tmpDir) {
                Remove-Item -LiteralPath $tmpDir -Recurse -Force -ErrorAction SilentlyContinue
            }
        }
        Copy-Item -LiteralPath $src -Destination $staging -Recurse -Force -ErrorAction Stop
        if (Test-Path -LiteralPath $dest) {
            Rename-Item -LiteralPath $dest -NewName 'com.cg-practical-lab.unity.cgpl-backup' -ErrorAction Stop
        }
        try {
            Rename-Item -LiteralPath $staging -NewName 'com.cg-practical-lab.unity' -ErrorAction Stop
        } catch {
            # 入れ替えに失敗したら旧パッケージを戻す
            if (Test-Path -LiteralPath $backup) {
                Rename-Item -LiteralPath $backup -NewName 'com.cg-practical-lab.unity' -ErrorAction SilentlyContinue
            }
            throw
        }
        if (Test-Path -LiteralPath $backup) {
            Remove-Item -LiteralPath $backup -Recurse -Force -ErrorAction SilentlyContinue
        }
        Write-Log ('完了しました: ' + $dest) 'Green'
        Write-Log 'Unity Editor でプロジェクトを開き、メニュー'
        Write-Log '「Window > PRACTICAL LAB」からウィンドウを開いてください。'
        $script:ResultUnity = '完了'
    } catch {
        Write-Log ('コピーに失敗しました: ' + $_.Exception.Message) 'Red'
        Write-Log 'Unity を閉じているか、OneDrive の同期が止まっているか確認して、'
        Write-Log 'もう一度実行してください。それでも駄目な場合は 00_はじめに.md の'
        Write-Log '「手動で入れる場合（Unity）」の3ステップをお試しください。'
        $script:ResultUnity = '失敗（手動手順をご覧ください）'
    }
}

# ------------------------------------------------------------
# 4. 統合アプリ (Hub)
# ------------------------------------------------------------
function Step-Hub {
    Write-StepHeader '4/4  統合アプリのセットアップ'
    $hubDir = $env:CPL_HUB_DIR
    if ([string]::IsNullOrEmpty($hubDir)) {
        $docs = [System.Environment]::GetFolderPath('MyDocuments')
        $hubDir = Join-Path $docs 'CG_PRACTICAL_LAB_Hub'
    }
    $src = Join-Path $script:ReleaseDir '04_Hub'
    try {
        if (-not (Test-Path -LiteralPath $hubDir -PathType Container)) {
            New-Item -ItemType Directory -Path $hubDir -Force | Out-Null
        }
        Copy-Item -Path (Join-Path $src '*') -Destination $hubDir -Recurse -Force -ErrorAction Stop
        Write-Log ('統合アプリをコピーしました: ' + $hubDir) 'Green'
        $script:ResultHub = '完了'
        if ($env:CPL_SKIP_OPEN -ne '1') {
            try {
                Start-Process (Join-Path $hubDir 'index.html')
            } catch {
                Write-Log 'ブラウザを自動で開けませんでした。index.html を直接開いてください。' 'Yellow'
            }
        }
    } catch {
        Write-Log ('コピーに失敗しました: ' + $_.Exception.Message) 'Red'
        Write-Log 'リリースフォルダ内の「04_Hub\index.html」を直接開いても'
        Write-Log '同じように使えます。'
        $script:ResultHub = '失敗（04_Hub を直接開いてください）'
    }
}

# ------------------------------------------------------------
# 実行本体
# テスト用: 環境変数 CPL_INSTALLER_LIB_ONLY=1 のときは関数定義だけ
# 読み込んで、本体は実行しない（検証ハーネスから使う）
# ------------------------------------------------------------
function Invoke-Main {
    # ログ開始（前回のログに追記する）
    try {
        $stamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
        $header = [Environment]::NewLine + '==== CG PRACTICAL LAB setup ' + $stamp + ' ====' + [Environment]::NewLine
        [System.IO.File]::AppendAllText($script:LogPath, $header, (New-Object System.Text.UTF8Encoding($true)))
    } catch { }

    Write-Log 'CG PRACTICAL LAB かんたんセットアップへようこそ。'
    Write-Log '入っているソフトを自動で見つけて、教材をセットアップします。'

    $elevation = Invoke-SelfElevation
    if ($elevation -eq 'elevated') { return }

    Step-Blender
    Step-AfterEffects
    Step-Unity
    Step-Hub

    Write-StepHeader 'おつかれさまでした'
    Write-Log '結果:'
    Write-Log ('  Blender        : ' + $script:ResultBlender)
    Write-Log ('  After Effects  : ' + $script:ResultAE)
    Write-Log ('  Unity          : ' + $script:ResultUnity)
    Write-Log ('  統合アプリ     : ' + $script:ResultHub)
    Write-Log ''
    Write-Log 'デモプレイは統合アプリ（ブラウザで開いたページ）から始めます。'
    Write-Log 'まず Blender を開いて、最初のレッスン BL-00 に進んでください。'
    Write-Log ('実行ログは ' + $script:LogPath + ' に保存されています。')
}

if ($env:CPL_INSTALLER_LIB_ONLY -ne '1') {
    Invoke-Main
}
