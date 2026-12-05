using System;
using System.Drawing;
using System.IO;
using System.Windows.Forms;
using CgPracticalLab.Core;

namespace CgPracticalLab
{
    /// <summary>
    /// ダッシュボードタブ。
    /// 3ホストの progress.json を読み込んで統合し（統合ルールは
    /// hub_app と同一）、領域ごとと全体の進み具合を表示する。
    /// 進捗率の分母は番号付き + Summary の 888 件で、補足演習（EX）は
    /// 別枠で数える。
    /// </summary>
    public sealed class DashboardTab : UserControl
    {
        private readonly AppState _state;
        private readonly TableLayoutPanel _cardsTable;
        private Label _totalLabel;
        private ProgressBar _totalBar;
        private Label _totalDetail;
        private Label _filesLabel;

        public DashboardTab(AppState state)
        {
            _state = state;
            Dock = DockStyle.Fill;

            var root = new TableLayoutPanel
            {
                Dock = DockStyle.Fill,
                ColumnCount = 1,
                RowCount = 4,
                Padding = new Padding(16),
            };
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            root.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
            Controls.Add(root);

            var headerPanel = new TableLayoutPanel
            {
                Dock = DockStyle.Top,
                ColumnCount = 2,
                RowCount = 1,
                AutoSize = true,
            };
            headerPanel.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            headerPanel.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
            var title = new Label
            {
                Text = "ダッシュボード",
                Font = Theme.HeadingFont,
                AutoSize = true,
            };
            headerPanel.Controls.Add(title, 0, 0);
            var refreshButton = new Button
            {
                Text = "進捗を再読み込み",
                AutoSize = true,
            };
            refreshButton.Click += (sender, e) => RefreshData();
            headerPanel.Controls.Add(refreshButton, 1, 0);
            root.Controls.Add(headerPanel);

            // 全体の進捗
            var totalGroup = new GroupBox
            {
                Text = "全体の進捗",
                Dock = DockStyle.Top,
                AutoSize = true,
                Padding = new Padding(10),
                Margin = new Padding(0, 8, 0, 10),
            };
            var totalTable = new TableLayoutPanel
            {
                Dock = DockStyle.Fill,
                ColumnCount = 2,
                RowCount = 2,
                AutoSize = true,
            };
            totalTable.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 130));
            totalTable.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            _totalLabel = new Label
            {
                AutoSize = true,
                Font = new Font("Yu Gothic UI", 14F, FontStyle.Bold),
                ForeColor = Theme.Accent,
            };
            totalTable.Controls.Add(_totalLabel, 0, 0);
            _totalBar = new ProgressBar
            {
                Dock = DockStyle.Fill,
                Minimum = 0,
                Maximum = 100,
                Height = 18,
                Margin = new Padding(0, 6, 0, 0),
            };
            totalTable.Controls.Add(_totalBar, 1, 0);
            _totalDetail = new Label
            {
                AutoSize = true,
                ForeColor = Theme.TextMuted,
            };
            totalTable.Controls.Add(_totalDetail, 0, 1);
            totalTable.SetColumnSpan(_totalDetail, 2);
            totalGroup.Controls.Add(totalTable);
            root.Controls.Add(totalGroup);

            // 領域ごとのカード（行は RefreshData で作り直す）
            _cardsTable = new TableLayoutPanel
            {
                Dock = DockStyle.Top,
                ColumnCount = 1,
                AutoSize = true,
            };
            root.Controls.Add(_cardsTable);

            _filesLabel = new Label
            {
                AutoSize = true,
                ForeColor = Theme.TextMuted,
                Font = Theme.SmallFont,
            };
            root.Controls.Add(_filesLabel);
        }

        /// <summary>進捗ファイルを読み直して表示を更新する。</summary>
        public void RefreshData()
        {
            ProgressStore store;
            try
            {
                store = _state.LoadProgress();
            }
            catch (Exception ex)
            {
                _totalLabel.Text = "-";
                _totalDetail.Text = "進捗の読み込みに失敗しました: " + ex.Message;
                return;
            }

            var total = store.TotalStats();
            _totalLabel.Text = total.Percent + "%";
            _totalBar.Value = Math.Min(100, total.Percent);
            _totalDetail.Text =
                "Clear " + total.Cleared + " / " + total.Total + " 件" +
                "（進行中 " + total.InProgress + " 件）" +
                "　補足演習: " + total.ExCleared + " / " + total.ExTotal + " 件 Clear";

            _cardsTable.Controls.Clear();
            _cardsTable.RowStyles.Clear();
            int row = 0;
            foreach (var domain in _state.Curriculum.Data.Domains)
            {
                var stats = store.StatsFor(domain.Key);
                _cardsTable.RowStyles.Add(new RowStyle(SizeType.AutoSize));
                _cardsTable.Controls.Add(BuildDomainCard(domain, stats), 0, row);
                row += 1;
            }

            // 読み込んだファイルの状態
            var lines = new System.Collections.Generic.List<string>();
            lines.Add("進捗ファイル:");
            foreach (var file in store.LoadedFiles)
            {
                string domainName = DomainDisplayName(file.DomainKey);
                if (file.Error != null)
                {
                    lines.Add("・" + domainName + ": 読み込みエラー（" + file.Error + "）");
                }
                else if (file.Found)
                {
                    string when = file.LastWriteTime.HasValue
                        ? file.LastWriteTime.Value.ToString("yyyy/MM/dd HH:mm")
                        : "-";
                    lines.Add("・" + domainName + ": " + file.Path + "（更新: " + when + "）");
                }
                else
                {
                    lines.Add("・" + domainName + ": まだありません（" + file.Path + "）");
                }
            }
            if (string.IsNullOrEmpty(_state.Settings.UnityProjectPath))
            {
                lines.Add("※ Unity の進捗は、セットアップタブでプロジェクトを選ぶと表示されます。");
            }
            _filesLabel.Text = string.Join(Environment.NewLine, lines.ToArray());
        }

        private Control BuildDomainCard(DomainData domain, DomainStats stats)
        {
            var group = new GroupBox
            {
                Text = domain.Name + " 編（" + domain.Lessons.Count + " レッスン）",
                Dock = DockStyle.Top,
                AutoSize = true,
                Padding = new Padding(10),
                Margin = new Padding(0, 0, 0, 8),
            };
            var table = new TableLayoutPanel
            {
                Dock = DockStyle.Fill,
                ColumnCount = 2,
                RowCount = 2,
                AutoSize = true,
            };
            table.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 130));
            table.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            var percentLabel = new Label
            {
                AutoSize = true,
                Font = new Font("Yu Gothic UI", 12F, FontStyle.Bold),
                ForeColor = Theme.Accent,
                Text = stats.Percent + "%",
            };
            table.Controls.Add(percentLabel, 0, 0);
            var bar = new ProgressBar
            {
                Dock = DockStyle.Fill,
                Minimum = 0,
                Maximum = 100,
                Value = Math.Min(100, stats.Percent),
                Height = 16,
                Margin = new Padding(0, 5, 0, 0),
            };
            table.Controls.Add(bar, 1, 0);
            var detail = new Label
            {
                AutoSize = true,
                ForeColor = Theme.TextMuted,
                Text = "Clear " + stats.Cleared + " / " + stats.Total + " 件" +
                       "（進行中 " + stats.InProgress + " 件）" +
                       (stats.ExTotal > 0
                           ? "　補足演習: " + stats.ExCleared + " / " + stats.ExTotal + " 件"
                           : ""),
            };
            table.Controls.Add(detail, 0, 1);
            table.SetColumnSpan(detail, 2);
            group.Controls.Add(table);
            return group;
        }

        private static string DomainDisplayName(string domainKey)
        {
            switch (domainKey)
            {
                case "blender": return "Blender";
                case "unity": return "Unity";
                case "aftereffects": return "After Effects";
                default: return domainKey;
            }
        }
    }
}
