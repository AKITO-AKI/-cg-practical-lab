using System;
using System.Drawing;
using System.Windows.Forms;
using CgPracticalLab.Core;

namespace CgPracticalLab
{
    /// <summary>
    /// ダッシュボードタブ。
    /// 3ホストの progress.json を読み込んで統合し（統合ルールは
    /// hub_app と同一）、領域ごとと全体の進み具合をカードで表示する。
    /// 進捗率の分母は番号付き + Summary の 888 件で、補足演習（EX）は
    /// 別枠で数える。
    /// </summary>
    public sealed class DashboardTab : UserControl
    {
        private readonly AppState _state;
        private readonly TableLayoutPanel _cardsTable;
        private Label _totalLabel;
        private MeterBar _totalBar;
        private Label _totalDetail;
        private Label _nextStepLabel;
        private Label _filesLabel;

        public DashboardTab(AppState state)
        {
            _state = state;
            Dock = DockStyle.Fill;
            BackColor = Theme.Background;

            var root = new TableLayoutPanel
            {
                Dock = DockStyle.Fill,
                ColumnCount = 1,
                RowCount = 4,
                Padding = new Padding(18, 14, 18, 14),
                BackColor = Theme.Background,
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
                BackColor = Theme.Background,
                Margin = new Padding(0, 0, 0, 12),
            };
            headerPanel.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            headerPanel.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
            headerPanel.Controls.Add(UiFactory.Title("ダッシュボード"), 0, 0);
            var refreshButton = UiFactory.SecondaryButton("進捗を再読み込み");
            refreshButton.Anchor = AnchorStyles.Right;
            refreshButton.Click += (sender, e) => RefreshData();
            headerPanel.Controls.Add(refreshButton, 1, 0);
            root.Controls.Add(headerPanel, 0, 0);

            // 全体の進捗カード
            var totalCard = new CardPanel
            {
                Dock = DockStyle.Top,
                AutoSize = true,
                Margin = new Padding(0, 0, 0, 12),
            };
            var totalTable = new TableLayoutPanel
            {
                Dock = DockStyle.Fill,
                ColumnCount = 2,
                RowCount = 4,
                AutoSize = true,
                BackColor = Theme.Surface,
            };
            totalTable.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 150));
            totalTable.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            totalTable.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            totalTable.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            totalTable.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            totalTable.RowStyles.Add(new RowStyle(SizeType.AutoSize));

            var totalHeading = UiFactory.CardHeading("全体の進捗");
            totalTable.Controls.Add(totalHeading, 0, 0);
            totalTable.SetColumnSpan(totalHeading, 2);

            _totalLabel = new Label
            {
                AutoSize = true,
                Font = Theme.PercentFont,
                ForeColor = Theme.Accent,
                Margin = new Padding(0, 2, 0, 0),
            };
            totalTable.Controls.Add(_totalLabel, 0, 1);
            _totalBar = new MeterBar
            {
                Dock = DockStyle.Fill,
                Height = 16,
                Margin = new Padding(0, 14, 0, 0),
            };
            totalTable.Controls.Add(_totalBar, 1, 1);

            _totalDetail = UiFactory.Muted("");
            _totalDetail.Margin = new Padding(0, 8, 0, 0);
            totalTable.Controls.Add(_totalDetail, 0, 2);
            totalTable.SetColumnSpan(_totalDetail, 2);

            _nextStepLabel = new Label
            {
                Font = Theme.SmallBoldFont,
                ForeColor = Theme.Accent,
                AutoSize = true,
                Margin = new Padding(0, 8, 0, 0),
            };
            totalTable.Controls.Add(_nextStepLabel, 0, 3);
            totalTable.SetColumnSpan(_nextStepLabel, 2);

            totalCard.Controls.Add(totalTable);
            root.Controls.Add(totalCard, 0, 1);

            // 領域ごとのカード（行は RefreshData で作り直す）
            _cardsTable = new TableLayoutPanel
            {
                Dock = DockStyle.Top,
                ColumnCount = 1,
                AutoSize = true,
                BackColor = Theme.Background,
            };
            root.Controls.Add(_cardsTable, 0, 2);

            // 進捗ファイルの状態カード
            var filesCard = new CardPanel
            {
                Dock = DockStyle.Fill,
                Padding = new Padding(14, 12, 14, 12),
            };
            var filesTable = new TableLayoutPanel
            {
                Dock = DockStyle.Fill,
                ColumnCount = 1,
                RowCount = 2,
                BackColor = Theme.Surface,
            };
            filesTable.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            filesTable.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
            filesTable.Controls.Add(UiFactory.CardHeading("進捗ファイルの場所と状態"), 0, 0);
            _filesLabel = UiFactory.SmallMuted("");
            _filesLabel.AutoSize = false;
            _filesLabel.Dock = DockStyle.Fill;
            filesTable.Controls.Add(_filesLabel, 0, 1);
            filesCard.Controls.Add(filesTable);
            root.Controls.Add(filesCard, 0, 3);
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
                _totalBar.Value = 0;
                _totalDetail.Text = "進捗の読み込みに失敗しました。もう一度「進捗を再読み込み」を押してください。";
                _nextStepLabel.Text = "";
                _filesLabel.Text = "詳細: " + FriendlyErrors.Detail(ex);
                return;
            }

            var total = store.TotalStats();
            _totalLabel.Text = total.Percent + "%";
            _totalBar.Value = total.Percent;
            _totalDetail.Text =
                "Clear " + total.Cleared + " / " + total.Total + " 件" +
                "（進行中 " + total.InProgress + " 件）" +
                "　補足演習: " + total.ExCleared + " / " + total.ExTotal + " 件 Clear";
            _nextStepLabel.Text = NextStepHint(total);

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
                    string line = "・" + domainName + ": " + file.Path
                        + "（更新: " + when + "）";
                    if (!string.IsNullOrEmpty(file.Note))
                    {
                        line += " ※" + file.Note;
                    }
                    lines.Add(line);
                }
                else
                {
                    lines.Add("・" + domainName + ": まだありません（" + file.Path + "）");
                }
            }
            bool unityFound = false;
            foreach (var file in store.LoadedFiles)
            {
                if (file.DomainKey == "unity" && file.Found)
                {
                    unityFound = true;
                }
            }
            if (!unityFound)
            {
                lines.Add("※ Unity の進捗はドキュメント内 CG_Practical_Lab\\progress_unity.json を読みます。"
                    + "旧保存先（プロジェクト内 Library）の進捗しか無い場合は、"
                    + "セットアップタブでプロジェクトを選ぶと読み込めます。");
            }
            _filesLabel.Text = string.Join(Environment.NewLine, lines.ToArray());
        }

        /// <summary>いまの状態から「いまやること」の一文を作る（表示だけの案内）。</summary>
        private static string NextStepHint(DomainStats total)
        {
            if (total.Cleared == 0 && total.InProgress == 0)
            {
                return "いまやること: セットアップタブで教材を入れて、Blender の BL-00-01 から始めましょう。";
            }
            if (total.InProgress > 0)
            {
                return "いまやること: 進行中の Module を開いて、手順を進め「確認する」を押してみましょう。";
            }
            if (total.Cleared >= total.Total && total.Total > 0)
            {
                return "全 Module Clear です。おつかれさまでした。補足演習や自分の作品づくりへ進みましょう。";
            }
            return "いまやること: カリキュラムタブで次のレッスンを確認して、続きから進めましょう。";
        }

        private Control BuildDomainCard(DomainData domain, DomainStats stats)
        {
            var card = new CardPanel
            {
                Dock = DockStyle.Top,
                AutoSize = true,
                Margin = new Padding(0, 0, 0, 10),
                Padding = new Padding(14, 12, 14, 12),
            };
            var table = new TableLayoutPanel
            {
                Dock = DockStyle.Fill,
                ColumnCount = 2,
                RowCount = 3,
                AutoSize = true,
                BackColor = Theme.Surface,
            };
            table.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 110));
            table.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            table.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            table.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            table.RowStyles.Add(new RowStyle(SizeType.AutoSize));

            var heading = UiFactory.SubHeading(domain.Name + " 編（" + domain.Lessons.Count + " レッスン）");
            heading.Margin = new Padding(0, 0, 0, 6);
            table.Controls.Add(heading, 0, 0);
            table.SetColumnSpan(heading, 2);

            var percentLabel = new Label
            {
                AutoSize = true,
                Font = new Font("Yu Gothic UI", 14F, FontStyle.Bold),
                ForeColor = Theme.Accent,
                Text = stats.Percent + "%",
                Margin = new Padding(0, 1, 0, 0),
            };
            table.Controls.Add(percentLabel, 0, 1);
            var bar = new MeterBar
            {
                Dock = DockStyle.Fill,
                Height = 14,
                Value = stats.Percent,
                Margin = new Padding(0, 8, 0, 0),
            };
            table.Controls.Add(bar, 1, 1);

            var detail = UiFactory.Muted(
                "Clear " + stats.Cleared + " / " + stats.Total + " 件" +
                "（進行中 " + stats.InProgress + " 件）" +
                (stats.ExTotal > 0
                    ? "　補足演習: " + stats.ExCleared + " / " + stats.ExTotal + " 件"
                    : ""));
            detail.Margin = new Padding(0, 6, 0, 0);
            table.Controls.Add(detail, 0, 2);
            table.SetColumnSpan(detail, 2);

            card.Controls.Add(table);
            return card;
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
