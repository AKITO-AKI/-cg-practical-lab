using System;
using System.Drawing;
using System.IO;
using System.Windows.Forms;

namespace CgPracticalLab
{
    /// <summary>
    /// ペイロード不在案内ダイアログ（v0.1.2）。
    ///
    /// exe 単体コピー・zip 未展開のままの起動で教材ファイル
    /// （01_Blender 等の兄弟フォルダ）が見つからないときに出す。
    /// 「展開してから起動してください」という案内に加え、
    /// 「展開済みフォルダを選ぶ」からリリースルートを指定して
    /// その場で救済できる（選んだフォルダは設定に保存され、
    /// 次回起動時も優先される）。
    ///
    /// 教材なしでもカリキュラム閲覧・進捗表示は使えるため、
    /// このダイアログはアプリの起動自体は止めない
    /// （「このまま続ける」で閉じられる。セットアップ実行時に
    /// まだ不在なら、再度このダイアログが出る）。
    /// </summary>
    public sealed class PayloadMissingDialog : Form
    {
        private readonly AppState _state;
        private readonly Label _errorLabel;
        private readonly Label _detailLabel;

        /// <summary>ダイアログ内で有効なフォルダが選ばれて解決したか。</summary>
        public bool Resolved { get; private set; }

        private PayloadMissingDialog(AppState state)
        {
            _state = state;

            Text = "教材ファイルが見つかりません";
            Font = Theme.BaseFont;
            BackColor = Theme.Background;
            ForeColor = Theme.Text;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = false;
            ShowInTaskbar = false;
            StartPosition = FormStartPosition.CenterParent;
            ClientSize = new Size(560, 430);

            var root = new TableLayoutPanel
            {
                Dock = DockStyle.Fill,
                ColumnCount = 1,
                RowCount = 5,
                Padding = new Padding(20, 16, 20, 16),
                BackColor = Theme.Background,
            };
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
            Controls.Add(root);

            var title = new Label
            {
                Text = "教材ファイルが見つかりません",
                Font = Theme.HeadingFont,
                ForeColor = Theme.Warn,
                AutoSize = true,
                Margin = new Padding(0, 0, 0, 10),
            };
            root.Controls.Add(title, 0, 0);

            var body = UiFactory.Body(
                "zipファイルを展開してから、そのフォルダ内のアプリを起動してください。" +
                "exeだけをコピーしても動きません。" + Environment.NewLine +
                Environment.NewLine +
                "このアプリは、教材ファイル（01_Blender / 02_Unity / 03_AfterEffects）" +
                "と同じフォルダ一式の中で動きます。zipの中から直接起動したり、" +
                "exeだけをデスクトップなどへコピーしたりすると、教材を見つけられません。" +
                Environment.NewLine +
                Environment.NewLine +
                "すでにzipを展開済みの場合は、下の「展開済みフォルダを選ぶ」から" +
                "展開したフォルダ（CG_PRACTICAL_LAB_v0.1）を選んでください。");
            body.Margin = new Padding(0, 0, 0, 10);
            root.Controls.Add(body, 0, 1);

            _detailLabel = new Label
            {
                Font = Theme.SmallFont,
                ForeColor = Theme.TextMuted,
                AutoSize = true,
                Margin = new Padding(0, 0, 0, 6),
            };
            root.Controls.Add(_detailLabel, 0, 2);

            _errorLabel = new Label
            {
                Font = Theme.SmallFont,
                ForeColor = Theme.Error,
                AutoSize = true,
                Visible = false,
                Margin = new Padding(0, 0, 0, 6),
            };
            root.Controls.Add(_errorLabel, 0, 3);

            var buttons = new FlowLayoutPanel
            {
                Dock = DockStyle.Bottom,
                FlowDirection = FlowDirection.RightToLeft,
                AutoSize = true,
                BackColor = Theme.Background,
                Padding = new Padding(0, 8, 0, 0),
            };
            var pickButton = UiFactory.PrimaryButton("展開済みフォルダを選ぶ");
            pickButton.AutoSize = true;
            pickButton.Padding = new Padding(16, 8, 16, 8);
            pickButton.Margin = new Padding(8, 0, 0, 0);
            pickButton.Click += OnPickFolder;
            buttons.Controls.Add(pickButton);

            var continueButton = UiFactory.SecondaryButton("このまま続ける");
            continueButton.Margin = new Padding(8, 0, 0, 0);
            continueButton.Click += (sender, e) =>
            {
                DialogResult = DialogResult.Cancel;
                Close();
            };
            buttons.Controls.Add(continueButton);
            root.Controls.Add(buttons, 0, 4);

            RefreshDetail();
            Resize += (sender, e) =>
            {
                int width = Math.Max(60, ClientSize.Width - 40);
                body.MaximumSize = new Size(width, 0);
                _detailLabel.MaximumSize = new Size(width, 0);
                _errorLabel.MaximumSize = new Size(width, 0);
            };
            body.MaximumSize = new Size(ClientSize.Width - 40, 0);
            _detailLabel.MaximumSize = new Size(ClientSize.Width - 40, 0);
            _errorLabel.MaximumSize = new Size(ClientSize.Width - 40, 0);
        }

        private void RefreshDetail()
        {
            var missing = _state.Payload.MissingPayloadDescriptions();
            string searched = _state.Payload.ReleaseRoot;
            if (string.IsNullOrEmpty(searched))
            {
                searched = _state.Payload.ExeDirectory ?? "";
            }
            _detailLabel.Text =
                "探した場所: " + searched + Environment.NewLine +
                "見つからなかった教材: " + string.Join(" / ", missing);
        }

        private void OnPickFolder(object sender, EventArgs e)
        {
            using (var dialog = new FolderBrowserDialog())
            {
                dialog.Description =
                    "zipを展開したフォルダ（CG_PRACTICAL_LAB_v0.1）を選んでください";
                dialog.UseDescriptionForTitle = true;
                dialog.ShowNewFolderButton = false;
                string initial = _state.Payload.ExeDirectory;
                if (!string.IsNullOrEmpty(initial) && Directory.Exists(initial))
                {
                    dialog.SelectedPath = initial;
                }
                if (dialog.ShowDialog(this) != DialogResult.OK)
                {
                    return;
                }
                if (_state.ApplyReleaseRootPick(dialog.SelectedPath))
                {
                    Resolved = true;
                    DialogResult = DialogResult.OK;
                    Close();
                }
                else
                {
                    _errorLabel.Text =
                        "選ばれたフォルダの中に教材（01_Blender など）が見つかりませんでした。" +
                        "zipを展開したフォルダ（CG_PRACTICAL_LAB_v0.1）を選んでください。";
                    _errorLabel.Visible = true;
                    RefreshDetail();
                }
            }
        }

        /// <summary>
        /// ペイロード不在のときだけダイアログを出す。
        /// 戻り値は「この呼び出しの後にペイロードが解決できているか」。
        /// </summary>
        public static bool ShowIfMissing(IWin32Window owner, AppState state)
        {
            if (state == null || !state.Payload.IsPayloadMissing)
            {
                return true;
            }
            using (var dialog = new PayloadMissingDialog(state))
            {
                dialog.ShowDialog(owner);
            }
            return !state.Payload.IsPayloadMissing;
        }
    }
}
