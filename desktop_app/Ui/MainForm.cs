using System;
using System.Drawing;
using System.Windows.Forms;

namespace CgPracticalLab
{
    /// <summary>
    /// メイン画面。タブ4枚（セットアップ / ダッシュボード /
    /// カリキュラム / はじめに）を束ねるだけの薄い器。
    /// </summary>
    public sealed class MainForm : Form
    {
        private readonly AppState _state;
        private readonly DashboardTab _dashboardTab;

        public MainForm()
        {
            _state = AppState.Load();

            Text = "CG PRACTICAL LAB";
            Font = Theme.BaseFont;
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = new Size(980, 660);
            MinimumSize = new Size(760, 520);

            var tabs = new TabControl { Dock = DockStyle.Fill };
            Controls.Add(tabs);

            var setupTab = new SetupTab(_state);
            tabs.TabPages.Add(new TabPage("セットアップ") { Controls = { setupTab } });

            _dashboardTab = new DashboardTab(_state);
            tabs.TabPages.Add(new TabPage("ダッシュボード") { Controls = { _dashboardTab } });

            var curriculumTab = new CurriculumTab(_state);
            tabs.TabPages.Add(new TabPage("カリキュラム") { Controls = { curriculumTab } });

            var introTab = new IntroTab();
            tabs.TabPages.Add(new TabPage("はじめに") { Controls = { introTab } });

            // セットアップで進捗が変わる可能性があるので、タブを開くたびに最新化する
            tabs.SelectedIndexChanged += (sender, e) =>
            {
                if (tabs.SelectedTab != null && tabs.SelectedTab.Controls.Contains(_dashboardTab))
                {
                    _dashboardTab.RefreshData();
                }
            };
        }

        protected override void OnLoad(EventArgs e)
        {
            base.OnLoad(e);
            _dashboardTab.RefreshData();
        }
    }
}
