using System;
using System.Drawing;
using System.IO;
using System.Threading.Tasks;
using System.Windows.Forms;
using CgPracticalLab.Core;

namespace CgPracticalLab
{
    /// <summary>
    /// セットアップタブ。
    /// 3ステップ（Blender / After Effects / Unity）の状態をカードで常時表示し、
    /// 「セットアップを実行」1つでまとめて行う
    /// （インストーラースクリプトと同じ処理・同じ順番）。
    /// エラーは学習者向け日本語＋次の一手で示し、詳細はログに残す。
    /// </summary>
    public sealed class SetupTab : UserControl
    {
        private readonly AppState _state;

        private Panel _payloadWarning;
        private Label _payloadWarningText;
        private StepCard _blenderCard;
        private StepCard _aeCard;
        private StepCard _unityCard;
        private TextBox _unityProjectBox;
        private Button _browseButton;
        private Button _runButton;
        private Label _projectHint;
        private TextBox _logBox;

        /// <summary>1ステップの結果（状態＋サマリ文言）。</summary>
        private sealed class StepOutcome
        {
            public StepState State;
            public string Summary;
            public string ResultText;

            public static StepOutcome Done(string summary)
            {
                return new StepOutcome { State = StepState.Done, Summary = summary, ResultText = "完了" };
            }

            public static StepOutcome Skipped(string summary, string reason)
            {
                return new StepOutcome
                {
                    State = StepState.Skipped,
                    Summary = summary,
                    ResultText = "スキップ（" + reason + "）",
                };
            }

            public static StepOutcome Failed(string summary, string reason)
            {
                return new StepOutcome
                {
                    State = StepState.Failed,
                    Summary = summary,
                    ResultText = "失敗（" + reason + "）",
                };
            }
        }

        public SetupTab(AppState state)
        {
            _state = state;
            Dock = DockStyle.Fill;
            BackColor = Theme.Background;
            BuildUi();
            RefreshStatus();
        }

        private void BuildUi()
        {
            var root = new TableLayoutPanel
            {
                Dock = DockStyle.Fill,
                ColumnCount = 1,
                RowCount = 6,
                Padding = new Padding(18, 14, 18, 14),
                BackColor = Theme.Background,
            };
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
            Controls.Add(root);

            var title = UiFactory.Title("セットアップ");
            title.Margin = new Padding(0, 0, 0, 2);
            root.Controls.Add(title, 0, 0);

            var intro = UiFactory.Muted(
                "いまやることは「セットアップを実行」を押すだけです。" +
                "入っているソフトを自動で見つけて教材を使える状態にします。" +
                "入っていないソフトは自動でスキップされます。何度実行しても大丈夫です。");
            intro.Margin = new Padding(0, 0, 0, 12);
            root.Controls.Add(intro, 0, 1);
            root.Resize += (sender, e) => UiFactory.WrapTo(intro, root, 36);

            // ---- ペイロード不在の警告（v0.1.2） ----
            _payloadWarning = new Panel
            {
                Dock = DockStyle.Top,
                AutoSize = true,
                BackColor = Theme.Surface,
                BorderStyle = BorderStyle.FixedSingle,
                Padding = new Padding(12, 10, 12, 10),
                Margin = new Padding(0, 0, 0, 12),
                Visible = false,
            };
            var warningTable = new TableLayoutPanel
            {
                Dock = DockStyle.Fill,
                ColumnCount = 2,
                RowCount = 1,
                AutoSize = true,
                BackColor = Theme.Surface,
            };
            warningTable.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            warningTable.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
            _payloadWarningText = new Label
            {
                Font = Theme.BaseFont,
                ForeColor = Theme.Warn,
                AutoSize = true,
                Margin = new Padding(0, 4, 12, 0),
            };
            warningTable.Controls.Add(_payloadWarningText, 0, 0);
            var pickPayloadButton = UiFactory.SecondaryButton("展開済みフォルダを選ぶ");
            pickPayloadButton.Click += OnPickPayloadFolder;
            warningTable.Controls.Add(pickPayloadButton, 1, 0);
            _payloadWarning.Controls.Add(warningTable);
            root.Controls.Add(_payloadWarning, 0, 2);
            root.Resize += (sender, e) =>
                _payloadWarningText.MaximumSize = new Size(
                    Math.Max(60, root.ClientSize.Width - 36 - 24 - 190), 0);

            // ---- 3ステップの状態カード ----
            var steps = new TableLayoutPanel
            {
                Dock = DockStyle.Top,
                ColumnCount = 3,
                RowCount = 1,
                AutoSize = true,
                BackColor = Theme.Background,
                Margin = new Padding(0, 0, 0, 12),
            };
            steps.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 33.33F));
            steps.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 33.33F));
            steps.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 33.34F));
            steps.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            _blenderCard = new StepCard("STEP 1", "Blender") { Dock = DockStyle.Fill };
            _aeCard = new StepCard("STEP 2", "After Effects") { Dock = DockStyle.Fill };
            _unityCard = new StepCard("STEP 3", "Unity") { Dock = DockStyle.Fill };
            _unityCard.Margin = new Padding(0);
            steps.Controls.Add(_blenderCard, 0, 0);
            steps.Controls.Add(_aeCard, 1, 0);
            steps.Controls.Add(_unityCard, 2, 0);
            root.Controls.Add(steps, 0, 3);

            // ---- 実行カード（Unity プロジェクト選択＋実行ボタン） ----
            var actionCard = new CardPanel
            {
                Dock = DockStyle.Top,
                AutoSize = true,
                Margin = new Padding(0, 0, 0, 12),
            };
            var actionTable = new TableLayoutPanel
            {
                Dock = DockStyle.Fill,
                ColumnCount = 3,
                RowCount = 4,
                AutoSize = true,
                BackColor = Theme.Surface,
            };
            actionTable.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 150));
            actionTable.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            actionTable.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
            actionTable.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            actionTable.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            actionTable.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            actionTable.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            actionCard.Controls.Add(actionTable);

            var actionHeading = UiFactory.CardHeading("いまやること");
            actionTable.Controls.Add(actionHeading, 0, 0);
            actionTable.SetColumnSpan(actionHeading, 3);

            var projectLabel = UiFactory.Body("Unity プロジェクト");
            projectLabel.Margin = new Padding(0, 7, 0, 0);
            actionTable.Controls.Add(projectLabel, 0, 1);
            _unityProjectBox = UiFactory.DarkTextBox();
            _unityProjectBox.Dock = DockStyle.Fill;
            _unityProjectBox.ReadOnly = true;
            _unityProjectBox.Text = _state.Settings.UnityProjectPath ?? "";
            _unityProjectBox.Margin = new Padding(0, 3, 8, 3);
            actionTable.Controls.Add(_unityProjectBox, 1, 1);
            _browseButton = UiFactory.SecondaryButton("プロジェクトを選ぶ");
            _browseButton.Margin = new Padding(0, 2, 0, 2);
            _browseButton.Click += OnBrowseUnityProject;
            actionTable.Controls.Add(_browseButton, 2, 1);

            _projectHint = new Label
            {
                Font = Theme.SmallFont,
                ForeColor = Theme.Warn,
                AutoSize = true,
                Visible = false,
                Margin = new Padding(0, 2, 0, 4),
            };
            actionTable.Controls.Add(_projectHint, 0, 2);
            actionTable.SetColumnSpan(_projectHint, 3);
            actionCard.Resize += (sender, e) =>
                _projectHint.MaximumSize = new Size(Math.Max(60, actionCard.Width - 28), 0);

            _runButton = UiFactory.PrimaryButton("セットアップを実行");
            _runButton.Height = 46;
            _runButton.Dock = DockStyle.Fill;
            _runButton.Margin = new Padding(0, 8, 0, 0);
            _runButton.Click += OnRunSetup;
            actionTable.Controls.Add(_runButton, 0, 3);
            actionTable.SetColumnSpan(_runButton, 3);
            root.Controls.Add(actionCard, 0, 4);

            // ---- ログカード ----
            var logCard = new CardPanel
            {
                Dock = DockStyle.Fill,
                Padding = new Padding(14, 12, 14, 12),
            };
            var logTable = new TableLayoutPanel
            {
                Dock = DockStyle.Fill,
                ColumnCount = 1,
                RowCount = 2,
                BackColor = Theme.Surface,
            };
            logTable.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            logTable.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
            var logHeading = UiFactory.CardHeading("ログ（詳しい記録）");
            logTable.Controls.Add(logHeading, 0, 0);
            _logBox = new TextBox
            {
                Dock = DockStyle.Fill,
                Multiline = true,
                ReadOnly = true,
                ScrollBars = ScrollBars.Vertical,
                Font = Theme.LogFont,
                BackColor = Theme.Header,
                ForeColor = Theme.Text,
                BorderStyle = BorderStyle.FixedSingle,
            };
            logTable.Controls.Add(_logBox, 0, 1);
            logCard.Controls.Add(logTable);
            root.Controls.Add(logCard, 0, 5);
        }

        /// <summary>検出状態をステップカードの補足へ反映する（実行結果は消さない）。</summary>
        public void RefreshStatus()
        {
            RefreshPayloadWarning();
            string programFiles = _state.ProgramFiles;

            string blenderExe = HostDetection.FindBlender(programFiles);
            if (blenderExe == null)
            {
                _blenderCard.SetDetectionDetail(
                    "未検出：Blender 4.5 LTS を入れると自動で見つかります");
            }
            else
            {
                bool placed = SetupActions.IsBlenderAddonPlaced(_state.RoamingAppData);
                _blenderCard.SetDetectionDetail(placed
                    ? "検出済み・教材セットアップ済み"
                    : "検出済み（実行するとアドオンを入れます）");
            }

            string panelsDir = HostDetection.FindAePanelsDir(programFiles);
            if (panelsDir == null)
            {
                _aeCard.SetDetectionDetail(
                    "未検出：After Effects 2024 / 2025 が見つかりません");
            }
            else
            {
                bool placed = SetupActions.IsAePanelPlaced(panelsDir);
                _aeCard.SetDetectionDetail(placed
                    ? "検出済み・教材セットアップ済み"
                    : "検出済み（実行するとパネルをコピーします）");
            }

            string hubExe;
            System.Collections.Generic.List<string> editors;
            HostDetection.FindUnity(programFiles, out hubExe, out editors);
            string project = _state.Settings.UnityProjectPath;
            if (hubExe == null && editors.Count == 0)
            {
                _unityCard.SetDetectionDetail(
                    "未検出：Unity Hub / Unity 6.3 LTS が見つかりません");
            }
            else if (string.IsNullOrEmpty(project))
            {
                _unityCard.SetDetectionDetail(
                    "検出済み（プロジェクトを選ぶと教材を入れます）");
            }
            else
            {
                _unityCard.SetDetectionDetail(
                    "検出済み・プロジェクト選択済み");
            }

            RefreshProjectHint();
        }

        /// <summary>
        /// ペイロード不在の警告バナーを更新する（v0.1.2）。
        /// 不在のときだけ表示し、「展開済みフォルダを選ぶ」への導線を出す。
        /// </summary>
        private void RefreshPayloadWarning()
        {
            bool missing = _state.Payload.IsPayloadMissing;
            _payloadWarning.Visible = missing;
            if (missing)
            {
                _payloadWarningText.Text =
                    "教材ファイルが見つかりません。zipファイルを展開してから、そのフォルダ内のアプリを" +
                    "起動してください（exeだけをコピーしても動きません）。" +
                    "展開済みの場合は右のボタンからフォルダを選んでください。";
            }
        }

        private void OnPickPayloadFolder(object sender, EventArgs e)
        {
            bool resolved = PayloadMissingDialog.ShowIfMissing(this, _state);
            RefreshStatus();
            if (resolved)
            {
                Log("教材フォルダを指定しました: " + _state.Payload.ReleaseRoot);
                Log("「セットアップを実行」を押してください。");
            }
        }

        /// <summary>Unity プロジェクトに関する事前注意（OneDrive／起動中）を表示する。</summary>
        private void RefreshProjectHint()
        {
            string project = _state.Settings.UnityProjectPath;
            var hints = new System.Collections.Generic.List<string>();
            if (!string.IsNullOrEmpty(project))
            {
                if (UnityProjectChecks.IsUnderOneDrive(project))
                {
                    hints.Add("注意: このプロジェクトは OneDrive の中にあります。" +
                              "セットアップ前に Unity を閉じ、OneDrive の同期を一時停止すると安定します。" +
                              "プロジェクトを OneDrive の外（例: C:\\UnityProjects）へ移すこともおすすめです。");
                }
                if (UnityProjectChecks.IsUnityEditorRunning(project))
                {
                    hints.Add("Unity Editor が起動中のようです。セットアップ前に Unity Editor を閉じてください。");
                }
                if (Directory.Exists(project) && !UnityProjectChecks.LooksLikeUnityProject(project))
                {
                    hints.Add("注意: このフォルダには Assets / ProjectSettings が見当たりません。" +
                              "Unity プロジェクトのフォルダか確認してください。");
                }
            }
            _projectHint.Text = string.Join(Environment.NewLine, hints.ToArray());
            _projectHint.Visible = hints.Count > 0;
        }

        private void OnBrowseUnityProject(object sender, EventArgs e)
        {
            using (var dialog = new FolderBrowserDialog())
            {
                dialog.Description = "CG PRACTICAL LAB を使う Unity プロジェクトのフォルダを選んでください";
                dialog.ShowNewFolderButton = false;
                if (!string.IsNullOrEmpty(_state.Settings.UnityProjectPath) &&
                    Directory.Exists(_state.Settings.UnityProjectPath))
                {
                    dialog.SelectedPath = _state.Settings.UnityProjectPath;
                }
                if (dialog.ShowDialog(this) == DialogResult.OK)
                {
                    _state.Settings.UnityProjectPath = dialog.SelectedPath;
                    _state.Settings.Save();
                    _unityProjectBox.Text = dialog.SelectedPath;
                    if (!UnityProjectChecks.LooksLikeUnityProject(dialog.SelectedPath))
                    {
                        Log("注意: 選ばれたフォルダには Assets / ProjectSettings が見当たりません。" +
                            "Unity プロジェクトではないかもしれません。");
                    }
                    RefreshStatus();
                }
            }
        }

        private async void OnRunSetup(object sender, EventArgs e)
        {
            // ペイロード不在なら、失敗ログを並べる前に案内ダイアログで救済する
            if (_state.Payload.IsPayloadMissing)
            {
                bool resolved = PayloadMissingDialog.ShowIfMissing(this, _state);
                RefreshStatus();
                if (!resolved)
                {
                    Log("教材ファイルが見つからないため、セットアップを開始できませんでした。");
                    Log("zipファイルを展開して、そのフォルダ内のアプリを起動するか、");
                    Log("上の「展開済みフォルダを選ぶ」から展開したフォルダを指定してください。");
                    return;
                }
                Log("教材フォルダを指定しました: " + _state.Payload.ReleaseRoot);
            }
            _runButton.Enabled = false;
            _browseButton.Enabled = false;
            try
            {
                Log("=== セットアップを開始します ===");

                SetStep(_blenderCard, StepState.Running, "アドオンをインストールしています…");
                var blender = await Task.Run(() => StepBlender());
                SetStep(_blenderCard, blender.State, blender.Summary);

                SetStep(_aeCard, StepState.Running, "パネルをコピーしています…");
                var ae = await StepAfterEffects();
                SetStep(_aeCard, ae.State, ae.Summary);

                SetStep(_unityCard, StepState.Running, "パッケージを配置しています…");
                var unity = await Task.Run(() => StepUnity());
                SetStep(_unityCard, unity.State, unity.Summary);

                Log("");
                Log("結果: Blender: " + blender.ResultText +
                    " / After Effects: " + ae.ResultText +
                    " / Unity: " + unity.ResultText);
                if (blender.State == StepState.Failed ||
                    ae.State == StepState.Failed ||
                    unity.State == StepState.Failed)
                {
                    Log("失敗した手順は、上の案内（次の一手）を試してから、もう一度「セットアップを実行」を押してください。");
                }
                else
                {
                    Log("おつかれさまでした。ダッシュボードタブで進捗の見え方も確認できます。");
                }
            }
            catch (Exception ex)
            {
                Log(FriendlyErrors.Describe(ex, "セットアップ"));
                Log("詳細: " + FriendlyErrors.Detail(ex));
            }
            finally
            {
                _runButton.Enabled = true;
                _browseButton.Enabled = true;
                RefreshStatus();
            }
        }

        private void SetStep(StepCard card, StepState state, string summary)
        {
            if (InvokeRequired)
            {
                BeginInvoke(new Action<StepCard, StepState, string>(SetStep), card, state, summary);
                return;
            }
            card.SetState(state, summary);
        }

        // ---------------- Blender ----------------

        private StepOutcome StepBlender()
        {
            Log("--- STEP 1/3 Blender ---");
            string blenderExe = HostDetection.FindBlender(_state.ProgramFiles);
            if (blenderExe == null)
            {
                Log("Blender が見つかりませんでした。この手順はスキップします。");
                Log("Blender 4.5 LTS は https://www.blender.org/download/ から無料で入れられます。");
                return StepOutcome.Skipped("未検出のためスキップしました", "未検出");
            }
            Log("Blender が見つかりました: " + blenderExe);

            string zipPath = null;
            bool builtFromSource = false;
            try
            {
                string sourceUsed;
                zipPath = _state.Payload.ResolveAddonZip(out builtFromSource, out sourceUsed);
                if (zipPath == null)
                {
                    Log("アドオンの ZIP もソースフォルダも見つかりませんでした。");
                    Log("配布しているリリース ZIP 一式を展開したフォルダから実行するか、上の「展開済みフォルダを選ぶ」から展開したフォルダを指定してください。");
                    return StepOutcome.Failed("教材ファイルが見つかりませんでした", "アドオンが見つかりません");
                }
                if (builtFromSource)
                {
                    Log("配布用 ZIP が無いため、ソースフォルダから一時 ZIP を作成しました:");
                    Log("  " + sourceUsed);
                }

                string pyPath = Path.Combine(
                    Path.GetTempPath(), "cgpl_install_blender_addon.py");
                if (SetupActions.ExtractEmbeddedResource(
                        "CgPracticalLab.install_blender_addon.py", pyPath) == null)
                {
                    Log("導入用スクリプトの取り出しに失敗しました。");
                    Log("アプリを再起動してもう一度実行するか、00_はじめに.md の手動手順をお試しください。");
                    return StepOutcome.Failed("導入用スクリプトを取り出せませんでした", "手動手順をご覧ください");
                }

                Log("アドオンをインストールしています（Blender は画面に出ません）…");
                var result = SetupActions.RunBlenderAddonInstall(blenderExe, pyPath, zipPath);
                foreach (var line in result.Output.Split(new[] { "\r\n", "\n" }, StringSplitOptions.None))
                {
                    if (line.Contains("CPL_INSTALL_OK") || line.Contains("CPL_INSTALL_ERROR"))
                    {
                        Log(line.Trim());
                    }
                }
                if (result.Success)
                {
                    Log("完了しました。Blender を開いて、3D Viewport で N キーを押し、");
                    Log("サイドバーの「PRACTICAL LAB」タブを開いてください。");
                    return StepOutcome.Done("アドオンをインストールしました");
                }
                Log("自動インストールがうまくいきませんでした。");
                Log("Blender を閉じてから再実行するか、00_はじめに.md の「手動で入れる場合（Blender）」をお試しください。");
                return StepOutcome.Failed("自動インストールできませんでした", "手動手順をご覧ください");
            }
            catch (Exception ex)
            {
                Log(FriendlyErrors.Describe(ex, "Blender の教材セットアップ"));
                Log("詳細: " + FriendlyErrors.Detail(ex));
                return StepOutcome.Failed("問題が起きました（ログの案内をご覧ください）", "手動手順をご覧ください");
            }
            finally
            {
                if (zipPath != null)
                {
                    _state.Payload.CleanupTempZip(zipPath, builtFromSource);
                }
            }
        }

        // ---------------- After Effects ----------------

        private async Task<StepOutcome> StepAfterEffects()
        {
            Log("--- STEP 2/3 After Effects ---");
            string panelsDir = HostDetection.FindAePanelsDir(_state.ProgramFiles);
            if (panelsDir == null)
            {
                Log("After Effects が見つかりませんでした。この手順はスキップします。");
                return StepOutcome.Skipped("未検出のためスキップしました", "未検出");
            }
            if (!_state.Payload.HasAePayload)
            {
                Log("AE パネルの教材ファイルが見つかりませんでした: " + _state.Payload.AePayloadDir);
                Log("配布しているリリース ZIP 一式を展開したフォルダから実行するか、上の「展開済みフォルダを選ぶ」から展開したフォルダを指定してください。");
                return StepOutcome.Failed("教材ファイルが見つかりませんでした", "教材ファイルが見つかりません");
            }
            if (SetupActions.IsAdmin())
            {
                return await Task.Run(() =>
                {
                    try
                    {
                        FileOps.CopyAePanel(_state.Payload.AePayloadDir, panelsDir,
                            warning => Log("注意: " + warning));
                        Log("完了しました。コピー先: " + panelsDir);
                        Log("After Effects を（再）起動して、「ウィンドウ」メニューから");
                        Log("「CG_Practical_Lab.jsx」を開いてください。");
                        return StepOutcome.Done("パネルをコピーしました");
                    }
                    catch (Exception ex)
                    {
                        Log(FriendlyErrors.Describe(ex, "After Effects の教材コピー"));
                        Log("詳細: " + FriendlyErrors.Detail(ex));
                        Log("After Effects を閉じてから再実行するか、00_はじめに.md の「手動で入れる場合（After Effects）」をお試しください。");
                        return StepOutcome.Failed("コピーできませんでした", "手動手順をご覧ください");
                    }
                });
            }

            // 管理者でない場合は、自分自身を昇格して AE コピーだけ任せる
            Log("この手順には管理者権限が必要です。");
            Log("「ユーザー アカウント制御」の画面が出たら「はい」を押してください。");
            Log("（キャンセルしても、After Effects 以外はそのままセットアップできます）");
            string message = "";
            bool cancelled = false;
            string payloadRoot = _state.Payload.ReleaseRoot;
            bool ok = await Task.Run(() =>
                AeCopyMode.RunElevated(out message, out cancelled, payloadRoot));
            if (ok)
            {
                foreach (var line in (message ?? "").Split(new[] { "\r\n", "\n" }, StringSplitOptions.None))
                {
                    if (line.Trim().Length > 0)
                    {
                        Log(line.Trim());
                    }
                }
                Log("完了しました。After Effects を（再）起動して、「ウィンドウ」メニューから");
                Log("「CG_Practical_Lab.jsx」を開いてください。");
                return StepOutcome.Done("パネルをコピーしました");
            }
            if (cancelled)
            {
                Log("管理者権限が得られなかったので、この手順はスキップします。");
                Log("あとでこのアプリを右クリック→「管理者として実行」で起動すると、");
                Log("確認なしでコピーできます。");
                return StepOutcome.Skipped("管理者権限が得られなかったためスキップしました", "管理者権限が必要です");
            }
            foreach (var line in (message ?? "").Split(new[] { "\r\n", "\n" }, StringSplitOptions.None))
            {
                if (line.Trim().Length > 0)
                {
                    Log(line.Trim());
                }
            }
            Log("After Effects を閉じてから再実行するか、00_はじめに.md の「手動で入れる場合（After Effects）」をお試しください。");
            return StepOutcome.Failed("コピーできませんでした", "手動手順をご覧ください");
        }

        // ---------------- Unity ----------------

        private StepOutcome StepUnity()
        {
            Log("--- STEP 3/3 Unity ---");
            string project = _state.Settings.UnityProjectPath;
            if (string.IsNullOrEmpty(project))
            {
                Log("Unity プロジェクトが選ばれていません。この手順はスキップします。");
                Log("上の「プロジェクトを選ぶ」から選んで、もう一度実行してください。");
                Log("（手動の場合は、プロジェクトの Packages フォルダへ");
                Log("「02_Unity\\com.cg-practical-lab.unity」フォルダをコピーするだけです）");
                return StepOutcome.Skipped("プロジェクト未選択のためスキップしました", "プロジェクト未選択");
            }

            // 事前チェック: OneDrive 配下なら警告して続行、Unity 起動中ならスキップ
            if (UnityProjectChecks.IsUnderOneDrive(project))
            {
                Log("注意: このプロジェクトは OneDrive の中にあります。同期がファイルを掴んでいると失敗しやすくなります。");
                Log("うまくいかない場合は、Unity を閉じ、OneDrive の同期を一時停止してから再実行してください。");
                Log("プロジェクトを OneDrive の外（例: C:\\UnityProjects）へ移すこともおすすめです。");
            }
            if (UnityProjectChecks.IsUnityEditorRunning(project))
            {
                Log("Unity Editor がこのプロジェクトを開いているようです（Temp/UnityLockfile を検出）。");
                Log("Unity Editor を閉じてから、もう一度「セットアップを実行」を押してください。");
                return StepOutcome.Skipped("Unity 起動中のためスキップしました", "Unity 起動中");
            }
            if (Directory.Exists(project) && !UnityProjectChecks.LooksLikeUnityProject(project))
            {
                Log("注意: 選ばれたフォルダには Assets / ProjectSettings が見当たりません。");
                Log("Unity プロジェクトのフォルダか確認してください（このまま続けます）。");
            }

            string packageDir = _state.Payload.FindUnityPackageDir();
            if (packageDir == null)
            {
                Log("Unity パッケージが見つかりませんでした。");
                Log("配布しているリリース ZIP 一式を展開したフォルダから実行するか、上の「展開済みフォルダを選ぶ」から展開したフォルダを指定してください。");
                return StepOutcome.Failed("教材パッケージが見つかりませんでした", "パッケージが見つかりません");
            }
            try
            {
                FileOps.CopyUnityPackage(packageDir, project,
                    warning => Log("注意: " + warning));
                Log("完了しました: " + Path.Combine(project, "Packages", "com.cg-practical-lab.unity"));
                Log("Unity Editor でプロジェクトを開き、メニュー");
                Log("「Window > PRACTICAL LAB」からウィンドウを開いてください。");
                return StepOutcome.Done("パッケージを配置しました");
            }
            catch (Exception ex)
            {
                Log(FriendlyErrors.Describe(ex, "Unity の教材コピー"));
                Log("詳細: " + FriendlyErrors.Detail(ex));
                Log("手動の場合は、プロジェクトの Packages フォルダへ「02_Unity\\com.cg-practical-lab.unity」をコピーしてください。");
                return StepOutcome.Failed("コピーできませんでした", "手動手順をご覧ください");
            }
        }

        private void Log(string message)
        {
            if (InvokeRequired)
            {
                BeginInvoke(new Action<string>(Log), message);
                return;
            }
            string line = string.IsNullOrEmpty(message)
                ? Environment.NewLine
                : "[" + DateTime.Now.ToString("HH:mm:ss") + "] " + message + Environment.NewLine;
            _logBox.AppendText(line);
        }
    }
}
