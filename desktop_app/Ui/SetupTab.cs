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
    /// ホストアプリの検出状態を表示し、「セットアップを実行」1つで
    /// Blender アドオン導入 / AE パネルコピー / Unity パッケージ配置を
    /// まとめて行う（インストーラースクリプトと同じ処理・同じ順番）。
    /// </summary>
    public sealed class SetupTab : UserControl
    {
        private readonly AppState _state;

        private Label _blenderStatus;
        private Label _blenderDetail;
        private Label _unityStatus;
        private Label _unityDetail;
        private Label _aeStatus;
        private Label _aeDetail;
        private TextBox _unityProjectBox;
        private Button _runButton;
        private TextBox _logBox;

        public SetupTab(AppState state)
        {
            _state = state;
            Dock = DockStyle.Fill;
            BuildUi();
            RefreshStatus();
        }

        private void BuildUi()
        {
            var root = new TableLayoutPanel
            {
                Dock = DockStyle.Fill,
                ColumnCount = 1,
                RowCount = 5,
                Padding = new Padding(16),
            };
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
            Controls.Add(root);

            var title = new Label
            {
                Text = "セットアップ",
                Font = Theme.HeadingFont,
                AutoSize = true,
                Margin = new Padding(0, 0, 0, 4),
            };
            root.Controls.Add(title);

            var intro = new Label
            {
                Text = "入っているソフトを自動で見つけて、教材をセットアップします。" +
                       "入っていないソフトは自動でスキップされます。何度実行しても大丈夫です。",
                AutoSize = true,
                ForeColor = Theme.TextMuted,
                Margin = new Padding(0, 0, 0, 10),
            };
            root.Controls.Add(intro);

            // ---- ホストの状態 ----
            var statusGroup = new GroupBox
            {
                Text = "ソフトの状態",
                Dock = DockStyle.Top,
                AutoSize = true,
                Padding = new Padding(10),
                Margin = new Padding(0, 0, 0, 10),
            };
            var statusTable = new TableLayoutPanel
            {
                Dock = DockStyle.Fill,
                ColumnCount = 3,
                RowCount = 3,
                AutoSize = true,
            };
            statusTable.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 130));
            statusTable.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 210));
            statusTable.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            statusGroup.Controls.Add(statusTable);

            _blenderStatus = new Label { AutoSize = true };
            _blenderDetail = new Label { AutoSize = true, ForeColor = Theme.TextMuted };
            AddStatusRow(statusTable, 0, "Blender", _blenderStatus, _blenderDetail);
            _unityStatus = new Label { AutoSize = true };
            _unityDetail = new Label { AutoSize = true, ForeColor = Theme.TextMuted };
            AddStatusRow(statusTable, 1, "Unity", _unityStatus, _unityDetail);
            _aeStatus = new Label { AutoSize = true };
            _aeDetail = new Label { AutoSize = true, ForeColor = Theme.TextMuted };
            AddStatusRow(statusTable, 2, "After Effects", _aeStatus, _aeDetail);
            root.Controls.Add(statusGroup);

            // ---- Unity プロジェクト + 実行ボタン ----
            var actionPanel = new TableLayoutPanel
            {
                Dock = DockStyle.Top,
                ColumnCount = 3,
                RowCount = 2,
                AutoSize = true,
                Margin = new Padding(0, 0, 0, 10),
            };
            actionPanel.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 130));
            actionPanel.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            actionPanel.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
            var projectLabel = new Label
            {
                Text = "Unity プロジェクト",
                AutoSize = true,
                Anchor = AnchorStyles.Left,
                Margin = new Padding(0, 6, 0, 0),
            };
            actionPanel.Controls.Add(projectLabel, 0, 0);
            _unityProjectBox = new TextBox
            {
                Dock = DockStyle.Fill,
                ReadOnly = true,
                Text = _state.Settings.UnityProjectPath ?? "",
                Margin = new Padding(0, 3, 6, 3),
            };
            actionPanel.Controls.Add(_unityProjectBox, 1, 0);
            var browseButton = new Button
            {
                Text = "プロジェクトを選ぶ",
                AutoSize = true,
                Margin = new Padding(0, 2, 0, 2),
            };
            browseButton.Click += OnBrowseUnityProject;
            actionPanel.Controls.Add(browseButton, 2, 0);

            _runButton = new Button
            {
                Text = "セットアップを実行",
                BackColor = Theme.Accent,
                ForeColor = Color.White,
                FlatStyle = FlatStyle.Flat,
                Font = new Font("Yu Gothic UI", 11F, FontStyle.Bold),
                Height = 42,
                Dock = DockStyle.Fill,
                Margin = new Padding(0, 8, 0, 0),
            };
            _runButton.FlatAppearance.BorderSize = 0;
            _runButton.Click += OnRunSetup;
            actionPanel.Controls.Add(_runButton, 0, 1);
            actionPanel.SetColumnSpan(_runButton, 3);
            root.Controls.Add(actionPanel);

            // ---- ログ ----
            _logBox = new TextBox
            {
                Dock = DockStyle.Fill,
                Multiline = true,
                ReadOnly = true,
                ScrollBars = ScrollBars.Vertical,
                Font = new Font("Yu Gothic UI", 9F),
                BackColor = Color.White,
            };
            root.Controls.Add(_logBox);
        }

        private static void AddStatusRow(
            TableLayoutPanel table, int row, string name, Label status, Label detail)
        {
            var nameLabel = new Label
            {
                Text = name,
                AutoSize = true,
                Font = new Font("Yu Gothic UI", 9F, FontStyle.Bold),
                Margin = new Padding(0, 4, 0, 4),
            };
            table.Controls.Add(nameLabel, 0, row);
            status.Margin = new Padding(0, 4, 0, 4);
            table.Controls.Add(status, 1, row);
            detail.Margin = new Padding(0, 4, 0, 4);
            table.Controls.Add(detail, 2, row);
        }

        /// <summary>検出状態を再表示する。</summary>
        public void RefreshStatus()
        {
            string programFiles = _state.ProgramFiles;

            string blenderExe = HostDetection.FindBlender(programFiles);
            if (blenderExe == null)
            {
                SetStatus(_blenderStatus, "未検出", Theme.WarnAmber);
                _blenderDetail.Text = "Blender 4.5 LTS を入れると自動で見つかります";
            }
            else
            {
                bool placed = SetupActions.IsBlenderAddonPlaced(_state.RoamingAppData);
                SetStatus(_blenderStatus,
                    placed ? "導入済み・教材セットアップ済み" : "導入済み",
                    placed ? Theme.OkGreen : Theme.Accent);
                _blenderDetail.Text = blenderExe;
            }

            string hubExe;
            System.Collections.Generic.List<string> editors;
            HostDetection.FindUnity(programFiles, out hubExe, out editors);
            if (hubExe == null && editors.Count == 0)
            {
                SetStatus(_unityStatus, "未検出", Theme.WarnAmber);
                _unityDetail.Text = "Unity Hub / Unity 6.3 LTS が見つかりません";
            }
            else
            {
                SetStatus(_unityStatus, "導入済み", Theme.Accent);
                var parts = new System.Collections.Generic.List<string>();
                if (hubExe != null)
                {
                    parts.Add("Unity Hub");
                }
                foreach (var editor in editors)
                {
                    parts.Add("Editor " + Path.GetFileName(Path.GetDirectoryName(
                        Path.GetDirectoryName(editor))));
                }
                _unityDetail.Text = string.Join(" / ", parts.ToArray());
            }

            string panelsDir = HostDetection.FindAePanelsDir(programFiles);
            if (panelsDir == null)
            {
                SetStatus(_aeStatus, "未検出", Theme.WarnAmber);
                _aeDetail.Text = "After Effects 2024 / 2025 が見つかりません";
            }
            else
            {
                bool placed = SetupActions.IsAePanelPlaced(panelsDir);
                SetStatus(_aeStatus,
                    placed ? "導入済み・教材セットアップ済み" : "導入済み",
                    placed ? Theme.OkGreen : Theme.Accent);
                _aeDetail.Text = panelsDir;
            }
        }

        private static void SetStatus(Label label, string text, Color color)
        {
            label.Text = text;
            label.ForeColor = color;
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
                    bool looksLikeProject =
                        Directory.Exists(Path.Combine(dialog.SelectedPath, "Assets")) &&
                        Directory.Exists(Path.Combine(dialog.SelectedPath, "ProjectSettings"));
                    if (!looksLikeProject)
                    {
                        Log("注意: 選ばれたフォルダには Assets / ProjectSettings が見当たりません。" +
                            "Unity プロジェクトではないかもしれません。");
                    }
                }
            }
        }

        private async void OnRunSetup(object sender, EventArgs e)
        {
            _runButton.Enabled = false;
            try
            {
                Log("=== セットアップを開始します ===");
                string blenderResult = await Task.Run(() => StepBlender());
                string aeResult = await StepAfterEffects();
                string unityResult = await Task.Run(() => StepUnity());
                Log("");
                Log("結果: Blender: " + blenderResult +
                    " / After Effects: " + aeResult +
                    " / Unity: " + unityResult);
                Log("おつかれさまでした。ダッシュボードタブで進捗の見え方も確認できます。");
            }
            finally
            {
                _runButton.Enabled = true;
                RefreshStatus();
            }
        }

        // ---------------- Blender ----------------

        private string StepBlender()
        {
            Log("--- 1/3 Blender ---");
            string blenderExe = HostDetection.FindBlender(_state.ProgramFiles);
            if (blenderExe == null)
            {
                Log("Blender が見つかりませんでした。この手順はスキップします。");
                Log("Blender 4.5 LTS は https://www.blender.org/download/ から無料で入れられます。");
                return "スキップ（未検出）";
            }
            Log("Blender が見つかりました: " + blenderExe);

            bool builtFromSource;
            string sourceUsed;
            string zipPath = _state.Payload.ResolveAddonZip(out builtFromSource, out sourceUsed);
            if (zipPath == null)
            {
                Log("アドオンの ZIP もソースフォルダも見つかりませんでした。");
                Log("Google Drive で配布しているリリース ZIP 一式から実行してください。");
                return "失敗（アドオンが見つかりません）";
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
                return "失敗";
            }

            Log("アドオンをインストールしています（Blender は画面に出ません）…");
            try
            {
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
                    return "完了";
                }
                Log("自動インストールがうまくいきませんでした。");
                Log("00_はじめに.md の「手動で入れる場合（Blender）」をお試しください。");
                return "失敗（手動手順をご覧ください）";
            }
            finally
            {
                _state.Payload.CleanupTempZip(zipPath, builtFromSource);
            }
        }

        // ---------------- After Effects ----------------

        private async Task<string> StepAfterEffects()
        {
            Log("--- 2/3 After Effects ---");
            string panelsDir = HostDetection.FindAePanelsDir(_state.ProgramFiles);
            if (panelsDir == null)
            {
                Log("After Effects が見つかりませんでした。この手順はスキップします。");
                return "スキップ（未検出）";
            }
            if (!_state.Payload.HasAePayload)
            {
                Log("AE パネルの教材ファイルが見つかりませんでした: " + _state.Payload.AePayloadDir);
                return "失敗（教材ファイルが見つかりません）";
            }
            if (SetupActions.IsAdmin())
            {
                return await Task.Run(() =>
                {
                    try
                    {
                        FileOps.CopyAePanel(_state.Payload.AePayloadDir, panelsDir);
                        Log("完了しました。コピー先: " + panelsDir);
                        Log("After Effects を（再）起動して、「ウィンドウ」メニューから");
                        Log("「CG_Practical_Lab.jsx」を開いてください。");
                        return "完了";
                    }
                    catch (Exception ex)
                    {
                        Log("コピーに失敗しました: " + ex.Message);
                        return "失敗（手動手順をご覧ください）";
                    }
                });
            }

            // 管理者でない場合は、自分自身を昇格して AE コピーだけ任せる
            Log("この手順には管理者権限が必要です。");
            Log("「ユーザー アカウント制御」の画面が出たら「はい」を押してください。");
            Log("（キャンセルしても、After Effects 以外はそのままセットアップできます）");
            string message = "";
            bool cancelled = false;
            bool ok = await Task.Run(() => AeCopyMode.RunElevated(out message, out cancelled));
            if (ok)
            {
                Log("完了しました。" + message);
                Log("After Effects を（再）起動して、「ウィンドウ」メニューから");
                Log("「CG_Practical_Lab.jsx」を開いてください。");
                return "完了";
            }
            if (cancelled)
            {
                Log("管理者権限が得られなかったので、この手順はスキップします。");
                Log("あとでこのアプリを右クリック→「管理者として実行」で起動すると、");
                Log("確認なしでコピーできます。");
                return "スキップ（管理者権限が必要です）";
            }
            Log("コピーに失敗しました: " + message);
            Log("00_はじめに.md の「手動で入れる場合（After Effects）」をお試しください。");
            return "失敗（手動手順をご覧ください）";
        }

        // ---------------- Unity ----------------

        private string StepUnity()
        {
            Log("--- 3/3 Unity ---");
            string project = _state.Settings.UnityProjectPath;
            if (string.IsNullOrEmpty(project))
            {
                Log("Unity プロジェクトが選ばれていません。この手順はスキップします。");
                Log("上の「プロジェクトを選ぶ」から選んで、もう一度実行してください。");
                Log("（手動の場合は、プロジェクトの Packages フォルダへ");
                Log("「02_Unity\\com.cg-practical-lab.unity」フォルダをコピーするだけです）");
                return "スキップ（プロジェクト未選択）";
            }
            string packageDir = _state.Payload.FindUnityPackageDir();
            if (packageDir == null)
            {
                Log("Unity パッケージが見つかりませんでした。");
                Log("Google Drive で配布しているリリース ZIP 一式から実行してください。");
                return "失敗（パッケージが見つかりません）";
            }
            try
            {
                FileOps.CopyUnityPackage(packageDir, project);
                Log("完了しました: " + Path.Combine(project, "Packages", "com.cg-practical-lab.unity"));
                Log("Unity Editor でプロジェクトを開き、メニュー");
                Log("「Window > PRACTICAL LAB」からウィンドウを開いてください。");
                return "完了";
            }
            catch (Exception ex)
            {
                Log("コピーに失敗しました: " + ex.Message);
                return "失敗（手動手順をご覧ください）";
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
