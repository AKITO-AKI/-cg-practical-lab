using System;
using System.Collections.Generic;
using System.Drawing;
using System.Windows.Forms;

namespace CgPracticalLab
{
    /// <summary>
    /// メイン画面。ヘッダー（タイトル＋ナビ）と4画面
    /// （セットアップ / ダッシュボード / カリキュラム / はじめに）を束ねる器。
    /// 標準 TabControl はダークテーマに馴染まないため、
    /// ナビボタン＋表示切り替えで構成する。
    /// </summary>
    public sealed class MainForm : Form
    {
        private readonly AppState _state;
        private readonly SetupTab _setupTab;
        private readonly DashboardTab _dashboardTab;
        private readonly List<NavButton> _navButtons = new List<NavButton>();
        private readonly Dictionary<NavButton, Control> _pages =
            new Dictionary<NavButton, Control>();

        public MainForm()
        {
            _state = AppState.Load();

            Text = "CG PRACTICAL LAB " + AppVersion.Display;
            Font = Theme.BaseFont;
            BackColor = Theme.Background;
            ForeColor = Theme.Text;
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = new Size(1040, 700);
            MinimumSize = new Size(820, 560);

            var root = new TableLayoutPanel
            {
                Dock = DockStyle.Fill,
                ColumnCount = 1,
                RowCount = 3,
                BackColor = Theme.Background,
            };
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
            Controls.Add(root);

            root.Controls.Add(BuildHeader(), 0, 0);

            var divider = new Panel
            {
                Dock = DockStyle.Top,
                Height = 1,
                BackColor = Theme.Border,
            };
            root.Controls.Add(divider, 0, 1);

            var content = new Panel
            {
                Dock = DockStyle.Fill,
                BackColor = Theme.Background,
            };
            root.Controls.Add(content, 0, 2);

            _setupTab = new SetupTab(_state);
            _dashboardTab = new DashboardTab(_state);
            var curriculumTab = new CurriculumTab(_state);
            var introTab = new IntroTab();

            AddPage(content, "セットアップ", _setupTab);
            AddPage(content, "ダッシュボード", _dashboardTab);
            AddPage(content, "カリキュラム", curriculumTab);
            AddPage(content, "はじめに", introTab);

            SelectPage(_navButtons[0]);
        }

        private Control BuildHeader()
        {
            var header = new TableLayoutPanel
            {
                Dock = DockStyle.Top,
                ColumnCount = 2,
                RowCount = 1,
                BackColor = Theme.Header,
                Padding = new Padding(18, 12, 18, 0),
                AutoSize = true,
            };
            header.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
            header.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));

            var titleBlock = new TableLayoutPanel
            {
                ColumnCount = 1,
                RowCount = 2,
                AutoSize = true,
                BackColor = Theme.Header,
                Margin = new Padding(0, 0, 24, 10),
            };
            var title = new Label
            {
                Text = "CG PRACTICAL LAB",
                Font = new Font("Yu Gothic UI", 15F, FontStyle.Bold),
                ForeColor = Theme.Text,
                AutoSize = true,
            };
            titleBlock.Controls.Add(title, 0, 0);
            var subtitle = new Label
            {
                Text = "初心者向けCG教材 ― Blender / Unity / After Effects（" + AppVersion.Display + "）",
                Font = Theme.SmallFont,
                ForeColor = Theme.TextMuted,
                AutoSize = true,
                Margin = new Padding(1, 2, 0, 0),
            };
            titleBlock.Controls.Add(subtitle, 0, 1);
            header.Controls.Add(titleBlock, 0, 0);

            var nav = new FlowLayoutPanel
            {
                Dock = DockStyle.Bottom,
                AutoSize = true,
                FlowDirection = FlowDirection.LeftToRight,
                WrapContents = false,
                BackColor = Theme.Header,
                Margin = new Padding(0),
                Padding = new Padding(0),
            };
            header.Controls.Add(nav, 1, 0);
            // ナビボタンは AddPage でここへ追加する
            _navHost = nav;
            return header;
        }

        private FlowLayoutPanel _navHost;

        private void AddPage(Panel content, string name, Control page)
        {
            page.Dock = DockStyle.Fill;
            page.Visible = false;
            content.Controls.Add(page);

            var button = new NavButton
            {
                Text = name,
                AutoSize = true,
                Margin = new Padding(0),
            };
            button.Click += (sender, e) => SelectPage(button);
            _navHost.Controls.Add(button);
            _navButtons.Add(button);
            _pages[button] = page;
        }

        private void SelectPage(NavButton selected)
        {
            foreach (var pair in _pages)
            {
                bool isSelected = pair.Key == selected;
                pair.Key.Selected = isSelected;
                pair.Value.Visible = isSelected;
                if (isSelected)
                {
                    pair.Value.BringToFront();
                }
            }
            // セットアップで進捗が変わる可能性があるので、開くたびに最新化する
            if (_pages[selected] == _dashboardTab)
            {
                _dashboardTab.RefreshData();
            }
        }

        protected override void OnLoad(EventArgs e)
        {
            base.OnLoad(e);
            _dashboardTab.RefreshData();
            // exe 単体コピー・zip 未展開起動の検出（v0.1.2）。
            // 教材なしでも閲覧はできるため、起動自体は止めない。
            if (_state.Payload.IsPayloadMissing)
            {
                PayloadMissingDialog.ShowIfMissing(this, _state);
                _setupTab.RefreshStatus();
            }
        }
    }
}
